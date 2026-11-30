from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from openpyxl import load_workbook


@dataclass(frozen=True)
class Clase:
    pixel_id: int
    clase: str
    nivel: int | None
    grupo_nivel1: str
    nivel2: int | None = None


def cargar(ruta: Path) -> dict[int, Clase]:
    """Lee la hoja de leyenda: B = nombre en español, D = pixel id, G = nivel.

    El grupo de nivel 1 es la última clase de nivel 1 que aparece arriba de la fila;
    la clase de nivel 2 de una fila de nivel 3 es la última de nivel 2 arriba de ella.
    `nivel2` es el pixel id de la clase de nivel 2 a la que pertenece (ella misma si es de nivel 2).
    """
    libro = load_workbook(ruta, read_only=True, data_only=True)
    hoja = libro.worksheets[0]
    clases: dict[int, Clase] = {}
    grupo = ""
    padre: int | None = None
    for fila in hoja.iter_rows(min_col=2, max_col=7, values_only=True):
        nombre, _ingles, pixel, _hex, _nuevo, nivel = fila
        if pixel is None or not str(pixel).strip().isdigit():
            continue
        nombre = str(nombre or "").strip()
        nivel = int(nivel) if nivel is not None and str(nivel).strip().isdigit() else None
        if nivel == 1:
            grupo, padre = nombre, None
        elif nivel == 2:
            padre = int(pixel)
        clases[int(pixel)] = Clase(int(pixel), nombre, nivel, grupo, padre if nivel in (2, 3) else None)
    libro.close()
    return clases


def describir(pixel_id: int, clases: dict[int, Clase]) -> tuple[str, str, str]:
    """Devuelve clase, nivel y grupo de nivel 1 como texto para las tablas."""
    if pixel_id == 0:
        return "nodata", "", ""
    clase = clases.get(pixel_id)
    if clase is None:
        etiqueta = f"pixel {pixel_id} sin leyenda"
        return etiqueta, "", etiqueta
    nivel = "" if clase.nivel is None else str(clase.nivel)
    return clase.clase, nivel, clase.grupo_nivel1
