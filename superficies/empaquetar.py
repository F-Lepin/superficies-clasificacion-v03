"""Zip con las figuras y las tablas, para compartir fuera del repositorio."""

from __future__ import annotations

import zipfile
from pathlib import Path

from .config import Config


def ejecutar(config: Config) -> Path:
    figuras = config.resultados / config.nombre_series
    if not figuras.exists():
        raise SystemExit(f"No existe {figuras}. Corre primero la etapa figuras.")
    salida = config.resultados / f"{config.nombre_series}.zip"
    salida.unlink(missing_ok=True)
    with zipfile.ZipFile(salida, "w", compression=zipfile.ZIP_DEFLATED) as archivo:
        for ruta in sorted(figuras.rglob("*")):
            if ruta.is_file():
                archivo.write(ruta, ruta.relative_to(config.resultados))
        for ruta in sorted(config.tablas.glob("superficie_*")):
            archivo.write(ruta, Path("tablas") / ruta.name)
    print(f"zip: {salida} ({salida.stat().st_size / 1e6:.1f} MB)", flush=True)
    return salida
