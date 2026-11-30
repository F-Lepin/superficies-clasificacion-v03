"""Descarga los GeoTIFF desde las carpetas públicas de Drive listadas en el manifiesto."""

from __future__ import annotations

import json
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from .config import Config

URL = "https://drive.usercontent.google.com/download?id={id}&export=download&confirm=t"
# TIFF y BigTIFF, little y big endian. Drive devuelve HTML cuando falla.
CABECERAS_TIFF = (b"II*\x00", b"MM\x00*", b"II+\x00", b"MM\x00+")


def es_tiff(ruta: Path) -> bool:
    if not ruta.exists() or ruta.stat().st_size < 1024:
        return False
    with ruta.open("rb") as handle:
        return handle.read(4) in CABECERAS_TIFF


def bajar(item: dict, destino: Path) -> str:
    if es_tiff(destino):
        return f"ya existe {destino.name}"
    parcial = destino.with_suffix(destino.suffix + ".part")
    parcial.unlink(missing_ok=True)
    destino.parent.mkdir(parents=True, exist_ok=True)
    pedido = urllib.request.Request(URL.format(id=item["id"]), headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(pedido, timeout=300) as respuesta:
        if "text/html" in respuesta.headers.get("Content-Type", ""):
            raise RuntimeError("Drive respondió HTML; revisa que el archivo sea público")
        total = int(respuesta.headers.get("Content-Length") or 0)
        recibido = 0
        with parcial.open("wb") as salida:
            while bloque := respuesta.read(4 * 1024 * 1024):
                salida.write(bloque)
                recibido += len(bloque)
    if total and recibido != total:
        parcial.unlink(missing_ok=True)
        raise RuntimeError(f"incompleto {recibido}/{total} bytes")
    if not es_tiff(parcial):
        parcial.unlink(missing_ok=True)
        raise RuntimeError("el archivo descargado no es un GeoTIFF")
    parcial.replace(destino)
    return f"descargado {destino.name} ({recibido / 1e6:.0f} MB)"


def ejecutar(config: Config, metodos: list[str] | None = None, hilos: int = 4) -> None:
    manifiesto = json.loads(config.manifiesto.read_text())
    carpetas = {
        metodo.carpeta
        for nombre, metodo in config.metodos.items()
        if not metodos or nombre in metodos
    }
    items = [item for item in manifiesto if item["folder"] in carpetas]
    print(f"{len(items)} archivos en el manifiesto -> {config.rasters}", flush=True)
    errores = []
    with ThreadPoolExecutor(max_workers=hilos) as pool:
        futuros = {
            pool.submit(bajar, item, config.rasters / item["folder"] / item["name"]): item
            for item in items
        }
        for futuro in as_completed(futuros):
            item = futuros[futuro]
            try:
                print(futuro.result(), flush=True)
            except Exception as error:
                errores.append(item["name"])
                print(f"ERROR {item['name']}: {error}", flush=True)
    if errores:
        raise SystemExit(f"fallaron {len(errores)} descargas: {', '.join(errores)}")
