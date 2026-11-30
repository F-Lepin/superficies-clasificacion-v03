"""Hectáreas por región, píxel y año de cada ráster.

Cada ráster se lee una sola vez. El resultado parcial guarda los códigos del
ráster sin reclasificar, incluido el 0 (nodata), y la región -1 para lo que cae
fuera de los polígonos administrativos.
"""

from __future__ import annotations

import csv
import time
from multiprocessing import get_context
from pathlib import Path

import geopandas as gpd
import numpy as np
import rasterio
from rasterio.features import rasterize
from rasterio.windows import Window
from shapely.geometry import box

from .area import hectareas_por_fila
from .config import Config
from .rasters import Raster, listar

FUERA = -1
# Códigos de clase del ráster: uint16 en la práctica bajo 256.
MAX_CLASE = 256

_REGIONES = None
_CODIGOS = None


def cargar_regiones(config: Config):
    regiones = gpd.read_file(config.regiones).to_crs(4326)
    regiones["geometry"] = regiones.geometry.make_valid()
    regiones["quemar"] = np.arange(1, len(regiones) + 1, dtype=np.int16)
    codigos = np.full(len(regiones) + 1, FUERA, dtype=np.int32)
    codigos[1:] = regiones[config.campo_codigo].astype(int).to_numpy()
    return regiones, codigos


def _iniciar(config: Config) -> None:
    global _REGIONES, _CODIGOS
    _REGIONES, _CODIGOS = cargar_regiones(config)


def _poligonos(geom, valor):
    if geom is None or geom.is_empty:
        return
    if geom.geom_type == "GeometryCollection":
        for parte in geom.geoms:
            yield from _poligonos(parte, valor)
    elif geom.geom_type in ("Polygon", "MultiPolygon"):
        yield geom, valor


def mascara_regiones(src) -> np.ndarray:
    """Índice de región en cada píxel, asignado por el centro del píxel."""
    b = src.bounds
    borde = abs(src.transform.a)
    recorte = _REGIONES.clip(box(b.left - borde, b.bottom - borde, b.right + borde, b.top + borde))
    formas = [
        parte
        for geom, valor in zip(recorte.geometry, recorte.quemar)
        for parte in _poligonos(geom, int(valor))
    ]
    if not formas:
        return np.zeros((src.height, src.width), dtype=np.uint8)
    return rasterize(
        formas,
        out_shape=(src.height, src.width),
        transform=src.transform,
        fill=0,
        dtype="uint8",
    )


def procesar(raster: Raster, salida: Path, filas_por_bloque: int) -> str:
    t0 = time.perf_counter()
    with rasterio.open(raster.ruta) as src:
        anios = [int(desc[1:]) for desc in src.descriptions]
        alto, ancho, bandas = src.height, src.width, src.count
        ha_fila = hectareas_por_fila(src.transform, alto)
        esperado = float(ha_fila.sum()) * ancho * bandas
        region = mascara_regiones(src)
        n_regiones = len(_CODIGOS)
        acumulado = np.zeros((bandas, n_regiones, MAX_CLASE), dtype=np.float64)
        for banda in range(bandas):
            for fila0 in range(0, alto, filas_por_bloque):
                n = min(filas_por_bloque, alto - fila0)
                clases = src.read(banda + 1, window=Window(0, fila0, ancho, n)).ravel()
                if clases.size and int(clases.max()) >= MAX_CLASE:
                    raise RuntimeError(f"{raster.ruta.name}: código {int(clases.max())} fuera de rango")
                indice = region[fila0 : fila0 + n].ravel().astype(np.int32) * MAX_CLASE + clases
                pesos = np.repeat(ha_fila[fila0 : fila0 + n], ancho)
                acumulado[banda] += np.bincount(
                    indice, weights=pesos, minlength=n_regiones * MAX_CLASE
                ).reshape(n_regiones, MAX_CLASE)
    obtenido = float(acumulado.sum())
    if abs(obtenido - esperado) > 0.05:
        raise RuntimeError(f"{raster.ruta.name}: área {obtenido:.2f} ha distinta de {esperado:.2f} ha")

    salida.parent.mkdir(parents=True, exist_ok=True)
    temporal = salida.with_suffix(".tmp")
    with temporal.open("w", newline="") as handle:
        escritor = csv.writer(handle)
        escritor.writerow(["codregion", "anio", "pixel_id", "hectareas"])
        for banda, anio in enumerate(anios):
            regiones, pixeles = np.nonzero(acumulado[banda])
            for indice_region, pixel in zip(regiones, pixeles):
                escritor.writerow(
                    [
                        int(_CODIGOS[indice_region]),
                        anio,
                        int(pixel),
                        f"{acumulado[banda, indice_region, pixel]:.6f}",
                    ]
                )
    temporal.replace(salida)
    return f"OK {raster.clave} {time.perf_counter() - t0:.0f}s"


def _trabajo(argumentos) -> str:
    raster, salida, filas = argumentos
    return procesar(raster, salida, filas)


def ejecutar(
    config: Config,
    metodos: list[str] | None = None,
    ecos: list[str] | None = None,
    forzar: bool = False,
    procesos: int | None = None,
) -> None:
    if not config.metodos_tipo("ecorregion", metodos):
        return
    rasters = listar(config, metodos, ecos)
    if not rasters:
        raise SystemExit(f"No hay rásteres en {config.rasters}. Corre primero la etapa descargar.")
    pendientes = []
    for raster in rasters:
        salida = config.parciales / f"{raster.clave}.csv"
        if salida.exists() and not forzar:
            print(f"ya calculado {raster.clave}", flush=True)
            continue
        pendientes.append((raster, salida, config.filas_por_bloque))
    if not pendientes:
        return
    n = max(1, min(procesos or config.procesos, len(pendientes)))
    print(f"calculando {len(pendientes)} rásteres con {n} procesos", flush=True)
    contexto = get_context("spawn")
    with contexto.Pool(n, initializer=_iniciar, initargs=(config,)) as pool:
        for mensaje in pool.imap_unordered(_trabajo, pendientes):
            print(mensaje, flush=True)
