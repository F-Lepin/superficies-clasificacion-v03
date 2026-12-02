"""Hectáreas de los métodos anuales (un ráster nacional por año) dentro de cada ecorregión.

La ecorregión de un píxel sale de la huella de los rásteres de tipo "ecorregion": los píxeles
con dato en alguna banda de alguno de ellos. Así el método anual se cuenta sobre el mismo
territorio que los otros. Los rásteres anuales tienen que estar en la misma grilla (misma
resolución y un desplazamiento entero de píxeles); no se remuestrean.

El parcial tiene el mismo formato que el de calcular.py, con un año por ráster anual.
"""

from __future__ import annotations

import csv
import time
from collections import defaultdict
from multiprocessing import get_context
from pathlib import Path

import numpy as np
import rasterio
from rasterio.windows import Window

from . import calcular
from .area import hectareas_por_fila
from .calcular import MAX_CLASE
from .config import Config
from .rasters import listar, listar_anuales


def calcular_huella(rutas: list[Path], destino: Path, filas: int) -> np.ndarray:
    with rasterio.open(rutas[0]) as ref:
        perfil = ref.profile
        alto, ancho = ref.height, ref.width
    huella = np.zeros((alto, ancho), dtype=bool)
    for ruta in rutas:
        with rasterio.open(ruta) as src:
            # Los GeoTIFF de distintos orígenes difieren en ~1e-14° por redondeo; un píxel mide ~2,7e-4°.
            mismo_origen = all(abs(a - b) < 1e-9 for a, b in zip(src.transform[:6], perfil["transform"][:6]))
            if not mismo_origen or (src.height, src.width) != (alto, ancho):
                raise RuntimeError(f"{ruta.name} no tiene la grilla de {rutas[0].name}")
            for banda in range(1, src.count + 1):
                for fila0 in range(0, alto, filas):
                    n = min(filas, alto - fila0)
                    huella[fila0 : fila0 + n] |= src.read(banda, window=Window(0, fila0, ancho, n)) != 0
    perfil.update(count=1, dtype="uint8", nodata=None, compress="deflate", tiled=True,
                  blockxsize=512, blockysize=512, BIGTIFF="IF_SAFER")
    destino.parent.mkdir(parents=True, exist_ok=True)
    temporal = destino.with_name(destino.stem + ".tmp.tif")
    with rasterio.open(temporal, "w", **perfil) as dst:
        dst.write(huella.view(np.uint8), 1)
    temporal.replace(destino)
    return huella


def leer_huella(rutas: list[Path], destino: Path, filas: int) -> np.ndarray:
    if destino.exists():
        with rasterio.open(destino) as src:
            return src.read(1).view(bool)
    return calcular_huella(rutas, destino, filas)


def desplazamiento(origen, destino) -> tuple[int, int]:
    """Columna y fila del ráster origen donde empieza la grilla destino."""
    if not (np.isclose(origen.a, destino.a, rtol=0, atol=1e-12) and np.isclose(origen.e, destino.e, rtol=0, atol=1e-12)):
        raise RuntimeError("los rásteres anuales tienen otra resolución que los de ecorregión")
    columna = (destino.c - origen.c) / origen.a
    fila = (destino.f - origen.f) / origen.e
    if abs(columna - round(columna)) > 1e-3 or abs(fila - round(fila)) > 1e-3:
        raise RuntimeError("los rásteres anuales no están alineados con la grilla de ecorregión")
    return round(columna), round(fila)


def procesar(metodo: str, eco: str, rutas_eco: list[Path], anuales: dict[int, Path],
             salida: Path, huella_ruta: Path, filas: int) -> str:
    t0 = time.perf_counter()
    with rasterio.open(rutas_eco[0]) as ref:
        transform, alto, ancho = ref.transform, ref.height, ref.width
        region = calcular.mascara_regiones(ref)
    huella = leer_huella(rutas_eco, huella_ruta, filas)
    ha_fila = hectareas_por_fila(transform, alto)
    esperado = float((huella.sum(axis=1) * ha_fila).sum()) * len(anuales)
    n_regiones = len(calcular._CODIGOS)
    anios = sorted(anuales)
    acumulado = np.zeros((len(anios), n_regiones, MAX_CLASE), dtype=np.float64)
    for k, anio in enumerate(anios):
        with rasterio.open(anuales[anio]) as src:
            col0, fila_base = desplazamiento(src.transform, transform)
            for fila0 in range(0, alto, filas):
                n = min(filas, alto - fila0)
                dentro = huella[fila0 : fila0 + n].ravel()
                if not dentro.any():
                    continue
                ventana = Window(col0, fila_base + fila0, ancho, n)
                fuera_del_raster = (
                    col0 < 0 or fila_base + fila0 < 0
                    or col0 + ancho > src.width or fila_base + fila0 + n > src.height
                )
                clases = src.read(1, window=ventana, boundless=fuera_del_raster, fill_value=0).ravel()[dentro]
                if clases.size and int(clases.max()) >= MAX_CLASE:
                    raise RuntimeError(f"{anuales[anio].name}: código {int(clases.max())} fuera de rango")
                indice = region[fila0 : fila0 + n].ravel()[dentro].astype(np.int32) * MAX_CLASE + clases
                pesos = np.repeat(ha_fila[fila0 : fila0 + n], ancho)[dentro]
                acumulado[k] += np.bincount(
                    indice, weights=pesos, minlength=n_regiones * MAX_CLASE
                ).reshape(n_regiones, MAX_CLASE)
    obtenido = float(acumulado.sum())
    if abs(obtenido - esperado) > 0.05:
        raise RuntimeError(f"{metodo}_{eco}: área {obtenido:.2f} ha distinta de {esperado:.2f} ha")

    salida.parent.mkdir(parents=True, exist_ok=True)
    temporal = salida.with_suffix(".tmp")
    with temporal.open("w", newline="") as handle:
        escritor = csv.writer(handle)
        escritor.writerow(["codregion", "anio", "pixel_id", "hectareas"])
        for k, anio in enumerate(anios):
            regiones, pixeles = np.nonzero(acumulado[k])
            for indice_region, pixel in zip(regiones, pixeles):
                escritor.writerow(
                    [int(calcular._CODIGOS[indice_region]), anio, int(pixel), f"{acumulado[k, indice_region, pixel]:.6f}"]
                )
    temporal.replace(salida)
    return f"OK {metodo}_{eco} {time.perf_counter() - t0:.0f}s"


def _trabajo(argumentos) -> str:
    return procesar(*argumentos)


def ejecutar(
    config: Config,
    metodos: list[str] | None = None,
    ecos: list[str] | None = None,
    forzar: bool = False,
    procesos: int | None = None,
) -> None:
    anuales = config.metodos_tipo("anual", metodos)
    if not anuales:
        return
    por_eco: dict[str, list[Path]] = defaultdict(list)
    for raster in listar(config, None, ecos):
        por_eco[raster.ecoregion].append(raster.ruta)
    if not por_eco:
        raise SystemExit("Los métodos anuales necesitan los rásteres por ecorregión para la huella.")
    tareas = []
    for metodo in anuales:
        archivos = listar_anuales(config, metodo)
        if not archivos:
            raise SystemExit(f"No hay rásteres *_AAAA.tif en {config.rasters / metodo.carpeta}.")
        for eco, rutas in sorted(por_eco.items()):
            salida = config.parciales / f"{metodo.nombre}_{eco}.csv"
            if salida.exists() and not forzar:
                print(f"ya calculado {metodo.nombre}_{eco}", flush=True)
                continue
            tareas.append((metodo.nombre, eco, rutas, archivos, salida, config.huellas / f"{eco}.tif",
                           config.filas_por_bloque))
    if not tareas:
        return
    n = max(1, min(procesos or config.procesos, len(tareas)))
    print(f"calculando {len(tareas)} ecorregiones de métodos anuales con {n} procesos", flush=True)
    contexto = get_context("spawn")
    with contexto.Pool(n, initializer=calcular._iniciar, initargs=(config,)) as pool:
        for mensaje in pool.imap_unordered(_trabajo, tareas):
            print(mensaje, flush=True)
