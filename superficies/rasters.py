from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from .config import Config, Metodo


@dataclass(frozen=True)
class Raster:
    metodo: str
    ecoregion: str
    ruta: Path

    @property
    def clave(self) -> str:
        return f"{self.metodo}_{self.ecoregion}"


def listar(config: Config, metodos: list[str] | None = None, ecos: list[str] | None = None) -> list[Raster]:
    """Rásteres {metodo}_{eco}_*.tif dentro de la carpeta de cada método."""
    salida = []
    for metodo in config.metodos_tipo("ecorregion", metodos):
        for ruta in sorted((config.rasters / metodo.carpeta).glob("*.tif")):
            eco = ruta.name.split("_")[1]
            if ecos and eco not in ecos:
                continue
            salida.append(Raster(metodo.nombre, eco, ruta))
    return salida


def listar_anuales(config: Config, metodo: Metodo) -> dict[int, Path]:
    """Rásteres *_AAAA.tif de un método anual, por año."""
    anuales = {}
    for ruta in sorted((config.rasters / metodo.carpeta).glob("*.tif")):
        anio = re.search(r"(\d{4})\.tif$", ruta.name)
        if anio:
            anuales[int(anio.group(1))] = ruta
    return anuales
