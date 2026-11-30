"""Visor HTML autocontenido: datos y Plotly van dentro del archivo."""

from __future__ import annotations

import json
import math
from pathlib import Path

import plotly

from . import series
from .config import Config

PLANTILLA = Path(__file__).with_name("plantilla_visor.html")
CORTO = {"eco": "Ecorregión", "region": "Región", "nacional": "Nacional"}


def datos_visor(config: Config) -> dict:
    datos = series.cargar(config)
    anios = datos["anios"]
    metodos = [m for m in config.metodos if any(m in u.metodos for v in datos["vistas"].values() for u in v.unidades)]

    def grupo(g):
        return {
            "nombre": g.nombre,
            "slug": g.slug,
            "color": g.color,
            "ids": [str(i) for i in g.ids],
            "nivel2": [grupo(s) for s in g.nivel2],
        }

    vistas = {}
    for clave, vista in datos["vistas"].items():
        vistas[clave] = {
            "corto": CORTO[clave],
            "unidades": [{"clave": u.clave, "etiqueta": u.etiqueta, "metodos": u.metodos} for u in vista.unidades],
            "valores": {
                f"{m}|{u}|{p}": [None if math.isnan(v) else round(v, 1) for v in valores]
                for (m, u, p), valores in vista.valores.items()
            },
        }
    sin = datos["sin_leyenda"]
    partes_pie = [
        f"Fuente: rásteres {', '.join(config.metodos[m].carpeta for m in metodos)} "
        f"(bandas y{anios[0]}–y{anios[-1]}) y la leyenda MapBiomas Chile.",
    ]
    if config.reclasificacion:
        partes_pie.append(
            "Reclasificación aplicada: " + ", ".join(f"{o} se contó como {d}" for o, d in config.reclasificacion.items()) + "."
        )
    if sin:
        partes_pie.append(f"Los códigos {', '.join(map(str, sin.ids))} no tienen nombre en la leyenda.")
    for m in metodos:
        propia = config.metodos[m].reclasificacion
        if propia:
            partes_pie.append(
                f"En {config.metodos[m].nombre_visible}, además: "
                + ", ".join(f"{o} se contó como {d}" for o, d in propia.items()) + "."
            )
    anuales = [config.metodos[m].nombre_visible for m in metodos if config.metodos[m].tipo == "anual"]
    if anuales:
        partes_pie.append(
            f"{' y '.join(anuales)} se contó dentro de la huella de las ecorregiones de los otros métodos, "
            "sobre la misma grilla."
        )
    partes_pie.append(
        "La vista nacional suma ecorregiones. Cada píxel se asignó a la región administrativa que cubre su centro."
    )
    return {
        "titulo": f"Superficie por clase, {anios[0]}–{anios[-1]}",
        "pie": " ".join(partes_pie),
        "anios": anios,
        # Los métodos anuales no se eligen solos: se superponen sobre el gráfico de los demás.
        "metodos": [m for m in metodos if config.metodos[m].tipo != "anual"],
        "superponer": [m for m in metodos if config.metodos[m].tipo == "anual"],
        "etiquetas_metodo": {m: config.metodos[m].nombre_visible for m in metodos},
        "periodos": {m: list(p) for m, p in datos["periodos"].items() if m in metodos},
        "grupos": [grupo(g) for g in datos["grupos"]],
        "sin_leyenda": grupo(sin) if sin else None,
        "clases": {
            str(p): {"nombre": datos["nombres"][p], "color": datos["colores"][p], "nivel": datos["niveles"][p]}
            for p in datos["nombres"]
        },
        "vistas": vistas,
        "faltantes": {f"{v}|{u}": huecos for (v, u), huecos in datos["faltantes"].items()},
    }


def ejecutar(config: Config) -> Path:
    datos = datos_visor(config)
    js = (Path(plotly.__file__).parent / "package_data" / "plotly.min.js").read_text(encoding="utf-8")
    contenido = json.dumps(datos, ensure_ascii=False, separators=(",", ":"))
    html = (
        PLANTILLA.read_text(encoding="utf-8")
        .replace("__TITULO__", datos["titulo"])
        .replace("__DATA__", contenido.replace("</", "<\\/"))
        .replace("__PLOTLY__", js.replace("</script", "<\\/script"))
    )
    salida = config.resultados / f"visor_superficies_{config.anio_inicio}_{config.anio_fin}.html"
    salida.parent.mkdir(parents=True, exist_ok=True)
    salida.write_text(html, encoding="utf-8")
    print(f"visor: {salida} ({salida.stat().st_size / 1e6:.1f} MB)", flush=True)
    return salida
