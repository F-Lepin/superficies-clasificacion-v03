from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .config import Config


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
    for nombre, metodo in config.metodos.items():
        if metodos and nombre not in metodos:
            continue
        for ruta in sorted((config.rasters / metodo.carpeta).glob("*.tif")):
            eco = ruta.name.split("_")[1]
            if ecos and eco not in ecos:
                continue
            salida.append(Raster(nombre, eco, ruta))
    return salida
