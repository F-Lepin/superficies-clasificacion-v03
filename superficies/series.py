"""Series anuales por unidad, método y clase, compartidas por figuras y visor."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

import pandas as pd

from . import leyenda
from .config import Config

# La paleta de la leyenda tiene tonos casi blancos (21, 61) que no se ven sobre fondo blanco.
COLOR_CLASE = {
    3: "#1f8d49", 67: "#8fd19e",
    11: "#519799", 12: "#c4a35a", 63: "#7d9b32", 66: "#8a7340", 73: "#2f9e6b", 82: "#26abab", 16: "#1d6a62",
    15: "#d4b85a", 18: "#e974ed", 19: "#c27ba0", 36: "#8e4d9b", 21: "#e0a15a", 9: "#7a5900",
    79: "#5c5420", 80: "#8a7a12", 83: "#ab8231",
    23: "#e07a5f", 61: "#c98b8b", 92: "#d98a45", 24: "#9b2c2c", 25: "#6e3b32",
    33: "#2c4fe0", 34: "#5ec4d4", 27: "#9e9e9e",
}
COLOR_GRUPO = {"1": "#1f8d49", "2": "#8a7340", "3": "#9b4d7c", "4": "#c44536", "5": "#2c4fe0", "6": "#9e9e9e"}
GRISES = ["#4d4d4d", "#7a7a7a", "#a3a3a3", "#c2c2c2"]
SIN_LEYENDA = "Códigos sin leyenda"


@dataclass
class Grupo:
    nombre: str
    slug: str
    color: str
    ids: list[int]
    nivel2: list[Grupo] = field(default_factory=list)


@dataclass
class Unidad:
    clave: str
    etiqueta: str
    metodos: list[str]


@dataclass
class Vista:
    nombre: str
    unidades: list[Unidad]
    valores: dict[tuple[str, str, int], list[float]] = field(default_factory=dict)


def slug(texto: str) -> str:
    plano = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    numero = re.match(r"\s*(\d+)", plano)
    cuerpo = re.sub(r"^\s*[\d.]+\s*", "", plano)
    cuerpo = re.sub(r"[^a-zA-Z0-9]+", "_", cuerpo).strip("_").lower()
    return f"{int(numero.group(1)):02d}_{cuerpo}" if numero else cuerpo


def _valores(tabla: pd.DataFrame, unidad: str, anios: list[int]) -> dict[tuple[str, str, int], list[float]]:
    """Series por método, unidad y clase. Los años que el método no tiene quedan en NaN."""
    tabla = tabla[tabla["anio"].isin(anios) & (tabla["pixel_id"] != 0)]
    ancho = tabla.pivot_table(
        index=["metodo", unidad, "pixel_id"], columns="anio", values="hectareas", aggfunc="sum"
    ).reindex(columns=anios)
    for metodo, anios_metodo in tabla.groupby("metodo")["anio"].unique().items():
        filas = ancho.index.get_level_values("metodo") == metodo
        columnas = [a for a in anios if a in set(anios_metodo)]
        ancho.loc[filas, columnas] = ancho.loc[filas, columnas].fillna(0.0)
    return {(m, str(u), int(p)): fila.tolist() for (m, u, p), fila in ancho.iterrows()}


def periodos(tabla: pd.DataFrame, anios: list[int]) -> dict[str, tuple[int, int]]:
    """Primer y último año de los métodos que no cubren todo el período de los gráficos."""
    disponibles = tabla[tabla["anio"].isin(anios)].groupby("metodo")["anio"].agg(["min", "max", "nunique"])
    return {
        metodo: (int(fila["min"]), int(fila["max"]))
        for metodo, fila in disponibles.iterrows()
        if fila["nunique"] < len(anios)
    }


def _nivel2(ids: list[int], clases: dict[int, leyenda.Clase]) -> list[Grupo]:
    """Agrupa los códigos de un grupo de nivel 1 por su clase de nivel 2, en el orden de la leyenda."""
    por_padre: dict[int, list[int]] = {}
    for pixel in ids:
        clase = clases.get(pixel)
        padre = clase.nivel2 if clase and clase.nivel2 is not None else pixel
        por_padre.setdefault(padre, []).append(pixel)
    return [
        Grupo(clases[p].clase if p in clases else f"pixel {p}", f"c{p}", COLOR_CLASE.get(p, "#4d4d4d"), hijos)
        for p, hijos in por_padre.items()
    ]


def cargar(config: Config):
    anios = config.anios_graficos
    clases = leyenda.cargar(config.leyenda)
    por_eco = pd.read_csv(config.tablas / "superficie_por_clase_anio.csv")
    por_region = pd.read_csv(config.tablas / "superficie_por_region_clase_anio.csv")
    nacional = pd.read_csv(config.tablas / "superficie_nacional_por_clase_anio.csv")
    por_region = por_region[por_region["codregion"] > 0]
    nacional = nacional.assign(nacional="CL")

    presentes = sorted(
        set(por_eco["pixel_id"]) | set(por_region["pixel_id"]) | set(nacional["pixel_id"])
    )
    presentes = [p for p in presentes if p != 0]
    grupos: list[Grupo] = []
    for clase in clases.values():
        if clase.nivel != 1:
            continue
        ids = [c.pixel_id for c in clases.values() if c.grupo_nivel1 == clase.clase and c.pixel_id in presentes]
        if ids:
            numero = clase.clase.split(".")[0].strip()
            grupos.append(Grupo(clase.clase, slug(clase.clase), COLOR_GRUPO.get(numero, "#4d4d4d"), ids, _nivel2(ids, clases)))
    sin_nombre = [p for p in presentes if p not in clases]
    nombres = {p: clases[p].clase for p in presentes if p in clases}
    colores = {p: COLOR_CLASE.get(p, "#4d4d4d") for p in nombres}
    for i, pixel in enumerate(sin_nombre):
        nombres[pixel] = f"pixel {pixel} sin leyenda"
        colores[pixel] = GRISES[i % len(GRISES)]

    metodos_eco = por_eco.groupby("ecoregion")["metodo"].unique()
    vista_eco = Vista(
        "Ecorregión",
        [
            Unidad(eco, f"Ecorregión {eco.lstrip('e')}", [m for m in config.metodos if m in metodos_eco[eco]])
            for eco in sorted(metodos_eco.index)
        ],
        _valores(por_eco, "ecoregion", anios),
    )
    etiquetas_region = dict(zip(por_region["codregion"], por_region["region"]))
    metodos_region = por_region.groupby("codregion")["metodo"].unique()
    vista_region = Vista(
        "Región administrativa",
        [
            Unidad(str(codigo), etiquetas_region[codigo], [m for m in config.metodos if m in metodos_region[codigo]])
            for codigo in config.orden_regiones
            if codigo in etiquetas_region
        ],
        _valores(por_region, "codregion", anios),
    )
    vista_nacional = Vista(
        "Nacional",
        [Unidad("CL", "Chile, suma de ecorregiones", [m for m in config.metodos if m in set(nacional["metodo"])])],
        _valores(nacional, "nacional", anios),
    )
    region_eco = pd.read_csv(
        config.tablas / "superficie_por_region_ecoregion_clase_anio.csv",
        usecols=["metodo", "ecoregion", "codregion"],
    ).drop_duplicates()
    cobertura = {
        ("region", str(codigo)): {m: set(t["ecoregion"]) for m, t in grupo.groupby("metodo")}
        for codigo, grupo in region_eco[region_eco["codregion"] > 0].groupby("codregion")
    }
    cobertura[("nacional", "CL")] = {m: set(t["ecoregion"]) for m, t in por_eco.groupby("metodo")}
    faltantes = {}
    for clave, por_metodo in cobertura.items():
        todas = set().union(*por_metodo.values())
        huecos = {m: sorted(todas - por_metodo.get(m, set())) for m in config.metodos}
        huecos = {m: ecos for m, ecos in huecos.items() if ecos}
        if huecos:
            faltantes[clave] = huecos

    sin_leyenda = None
    if sin_nombre:
        sin_leyenda = Grupo(
            SIN_LEYENDA, f"{len(grupos) + 1:02d}_sin_leyenda", COLOR_GRUPO["6"], sin_nombre,
            [Grupo(nombres[p], f"c{p}", colores[p], [p]) for p in sin_nombre],
        )
    return {
        "anios": anios,
        "grupos": grupos,
        "sin_leyenda": sin_leyenda,
        "nombres": nombres,
        "colores": colores,
        "niveles": {p: clases[p].nivel if p in clases else None for p in nombres},
        "vistas": {"eco": vista_eco, "region": vista_region, "nacional": vista_nacional},
        "faltantes": faltantes,
        "periodos": periodos(nacional, anios),
    }
