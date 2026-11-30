"""Arma las tablas finales (CSV y XLSX) a partir de los resultados parciales."""

from __future__ import annotations

from pathlib import Path

import geopandas as gpd
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter

from . import leyenda
from .calcular import FUERA
from .config import Config

ZONA_FUERA = "Fuera de las regiones administrativas"
ANCHOS = {
    "metodo": 12, "ecoregion": 12, "codregion": 12, "region": 48, "zona": 20, "regiones": 70, "anio": 10,
    "pixel_id": 12, "clase": 42, "nivel": 10, "grupo_nivel1": 42, "hectareas": 16,
}
ENTEROS = {"anio", "pixel_id", "codregion", "nivel"}


def leer_parciales(config: Config) -> pd.DataFrame:
    partes = []
    for ruta in sorted(config.parciales.glob("*.csv")):
        metodo, eco = ruta.stem.split("_", 1)
        if metodo not in config.metodos:
            continue
        tabla = pd.read_csv(ruta)
        tabla["pixel_id"] = tabla["pixel_id"].replace(config.metodos[metodo].reclasificacion)
        tabla.insert(0, "ecoregion", eco)
        tabla.insert(0, "metodo", metodo)
        partes.append(tabla)
    if not partes:
        raise SystemExit(f"No hay resultados en {config.parciales}. Corre primero la etapa calcular.")
    datos = pd.concat(partes, ignore_index=True)
    datos["pixel_id"] = datos["pixel_id"].replace(config.reclasificacion)
    return datos.groupby(
        ["metodo", "ecoregion", "codregion", "anio", "pixel_id"], as_index=False
    )["hectareas"].sum()


def nombres_regiones(config: Config) -> dict[int, str]:
    tabla = gpd.read_file(config.regiones, columns=[config.campo_codigo, config.campo_nombre], ignore_geometry=True)
    nombres = {
        int(codigo): str(nombre).strip()
        for codigo, nombre in zip(tabla[config.campo_codigo], tabla[config.campo_nombre])
    }
    nombres[FUERA] = ZONA_FUERA
    return nombres


def agregar_clases(datos: pd.DataFrame, config: Config) -> pd.DataFrame:
    clases = leyenda.cargar(config.leyenda)
    descripcion = {
        pixel: leyenda.describir(int(pixel), clases) for pixel in datos["pixel_id"].unique()
    }
    datos = datos.copy()
    datos["clase"] = datos["pixel_id"].map(lambda p: descripcion[p][0])
    datos["nivel"] = datos["pixel_id"].map(lambda p: descripcion[p][1])
    datos["grupo_nivel1"] = datos["pixel_id"].map(lambda p: descripcion[p][2])
    return datos


def ordenar(tabla: pd.DataFrame, config: Config) -> pd.DataFrame:
    orden = {codigo: i for i, codigo in enumerate(config.orden_regiones + [0, FUERA])}
    claves = [c for c in ("metodo", "ecoregion") if c in tabla]
    if "codregion" in tabla:
        tabla = tabla.assign(_orden=tabla["codregion"].map(lambda c: orden.get(c, len(orden))))
        claves.append("_orden")
    elif "zona" in tabla:
        tabla = tabla.assign(_orden=tabla["zona"].map(list(config.zonas).index))
        claves.append("_orden")
    claves.append("anio")
    claves.append("pixel_id" if "pixel_id" in tabla else "grupo_nivel1")
    return tabla.sort_values(claves).drop(columns=["_orden"], errors="ignore").reset_index(drop=True)


def guardar(tabla: pd.DataFrame, ruta: Path) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    tabla.to_csv(ruta.with_suffix(".csv"), index=False, float_format="%.6f")
    libro = Workbook()
    hoja = libro.active
    hoja.title = ruta.stem[:31]
    columnas = list(tabla.columns)
    hoja.append(columnas)
    for celda in hoja[1]:
        celda.font = Font(bold=True)
    for fila in tabla.itertuples(index=False):
        valores = []
        for columna, valor in zip(columnas, fila):
            if columna in ENTEROS:
                valores.append(int(valor) if str(valor) != "" else None)
            elif columna == "hectareas":
                valores.append(float(valor))
            else:
                valores.append(valor)
        hoja.append(valores)
    columna_ha = get_column_letter(columnas.index("hectareas") + 1)
    for celda in hoja[columna_ha][1:]:
        celda.number_format = "#,##0.00"
    for i, nombre in enumerate(columnas, start=1):
        hoja.column_dimensions[get_column_letter(i)].width = ANCHOS.get(nombre, 18)
    hoja.freeze_panes = "A2"
    hoja.auto_filter.ref = f"A1:{get_column_letter(len(columnas))}{hoja.max_row}"
    libro.save(ruta.with_suffix(".xlsx"))
    print(f"{ruta.stem}: {len(tabla)} filas", flush=True)


def ejecutar(config: Config) -> None:
    datos = agregar_clases(leer_parciales(config), config)
    datos["region"] = datos["codregion"].map(nombres_regiones(config)).fillna("")
    columnas_clase = ["pixel_id", "clase", "nivel", "grupo_nivel1"]
    clasificado = datos[datos["pixel_id"] != 0]

    por_eco = datos.groupby(["metodo", "ecoregion", "anio", *columnas_clase], as_index=False)["hectareas"].sum()
    nacional = clasificado.groupby(["metodo", "anio", *columnas_clase], as_index=False)["hectareas"].sum()
    nivel1_eco = clasificado.groupby(["metodo", "ecoregion", "anio", "grupo_nivel1"], as_index=False)["hectareas"].sum()
    region_eco = clasificado.groupby(
        ["metodo", "ecoregion", "codregion", "region", "anio", *columnas_clase], as_index=False
    )["hectareas"].sum()
    region = clasificado.groupby(
        ["metodo", "codregion", "region", "anio", *columnas_clase], as_index=False
    )["hectareas"].sum()
    nivel1_region = clasificado.groupby(
        ["metodo", "codregion", "region", "anio", "grupo_nivel1"], as_index=False
    )["hectareas"].sum()

    salidas = {
        "superficie_por_clase_anio": por_eco,
        "superficie_nacional_por_clase_anio": nacional,
        "superficie_nivel1_anio": nivel1_eco,
        "superficie_por_region_ecoregion_clase_anio": region_eco,
        "superficie_por_region_clase_anio": region,
        "superficie_por_region_nivel1_anio": nivel1_region,
    }
    if config.zonas:
        zona_de = {codigo: zona for zona, codigos in config.zonas.items() for codigo in codigos}
        con_zona = clasificado.assign(zona=clasificado["codregion"].map(zona_de)).dropna(subset=["zona"])
        nombres = nombres_regiones(config)
        regiones = {zona: "; ".join(nombres[c] for c in codigos) for zona, codigos in config.zonas.items()}
        zona = con_zona.groupby(["metodo", "zona", "anio", *columnas_clase], as_index=False)["hectareas"].sum()
        nivel1_zona = con_zona.groupby(["metodo", "zona", "anio", "grupo_nivel1"], as_index=False)["hectareas"].sum()
        for nombre, tabla in (("superficie_por_zona_clase_anio", zona), ("superficie_por_zona_nivel1_anio", nivel1_zona)):
            tabla.insert(2, "regiones", tabla["zona"].map(regiones))
            salidas[nombre] = tabla
    for nombre, tabla in salidas.items():
        guardar(ordenar(tabla, config), config.tablas / nombre)
