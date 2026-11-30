from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Metodo:
    nombre: str
    carpeta: str
    drive: str


@dataclass(frozen=True)
class Config:
    rasters: Path
    manifiesto: Path
    leyenda: Path
    regiones: Path
    trabajo: Path
    resultados: Path
    metodos: dict[str, Metodo]
    campo_codigo: str
    campo_nombre: str
    orden_regiones: list[int]
    anio_inicio: int
    anio_fin: int
    procesos: int
    filas_por_bloque: int
    reclasificacion: dict[int, int]

    @property
    def parciales(self) -> Path:
        return self.trabajo / "parciales"

    @property
    def tablas(self) -> Path:
        return self.resultados / "tablas"

    @property
    def nombre_series(self) -> str:
        return f"series_temporales_{self.anio_inicio}_{self.anio_fin}"

    @property
    def anios_graficos(self) -> list[int]:
        return list(range(self.anio_inicio, self.anio_fin + 1))


def cargar(ruta: Path | None = None) -> Config:
    ruta = ruta or RAIZ / "config.toml"
    with ruta.open("rb") as handle:
        datos = tomllib.load(handle)
    base = ruta.resolve().parent

    def ruta_de(clave: str) -> Path:
        valor = Path(datos["rutas"][clave]).expanduser()
        return valor if valor.is_absolute() else base / valor

    metodos = {
        nombre: Metodo(nombre, valores["carpeta"], valores.get("drive", ""))
        for nombre, valores in datos["metodos"].items()
    }
    return Config(
        rasters=ruta_de("rasters"),
        manifiesto=ruta_de("manifiesto"),
        leyenda=ruta_de("leyenda"),
        regiones=ruta_de("regiones"),
        trabajo=ruta_de("trabajo"),
        resultados=ruta_de("resultados"),
        metodos=metodos,
        campo_codigo=datos["regiones"]["campo_codigo"],
        campo_nombre=datos["regiones"]["campo_nombre"],
        orden_regiones=list(datos["regiones"]["orden"]),
        anio_inicio=int(datos["graficos"]["inicio"]),
        anio_fin=int(datos["graficos"]["fin"]),
        procesos=int(datos["calculo"]["procesos"]),
        filas_por_bloque=int(datos["calculo"]["filas_por_bloque"]),
        reclasificacion={
            int(origen): int(destino)
            for origen, destino in datos.get("reclasificacion", {}).items()
        },
    )
