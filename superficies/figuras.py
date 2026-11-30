"""Figuras PNG de series temporales por unidad, método y grupo de nivel 1."""

from __future__ import annotations

import shutil
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter, MultipleLocator

from . import series
from .config import Config


def formato_hectareas(maximo: float):
    if maximo >= 1_000_000:
        return lambda v, _p: f"{v / 1_000_000:.1f}".replace(".", ",") + " Mha"
    if maximo >= 10_000:
        return lambda v, _p: f"{v / 1_000:.0f} mil ha"
    return lambda v, _p: f"{v:.0f} ha"


def dibujar(ruta: Path, titulo: str, anios: list[int], lineas: list[tuple[str, str, list[float]]]) -> None:
    fig, ax = plt.subplots(figsize=(11, 6))
    for etiqueta, color, valores in lineas:
        ax.plot(anios, valores, color=color, linewidth=1.8, label=etiqueta)
    ax.set_title(titulo, loc="left", fontsize=13, pad=12)
    ax.set_xlabel("Año")
    ax.set_ylabel("Superficie")
    ax.set_xlim(anios[0], anios[-1])
    ax.xaxis.set_major_locator(MultipleLocator(5))
    maximo = max(max(valores) for _e, _c, valores in lineas)
    ax.yaxis.set_major_formatter(FuncFormatter(formato_hectareas(maximo)))
    ax.grid(axis="y", color="#e6e6e6", linewidth=0.8)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(loc="center left", bbox_to_anchor=(1.02, 0.5), frameon=False, fontsize=9)
    fig.tight_layout()
    ruta.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(ruta, dpi=130, bbox_inches="tight")
    plt.close(fig)


def _lineas_clases(datos, vista, metodo, unidad, ids):
    cero = [0.0] * len(datos["anios"])
    lineas = []
    for pixel in ids:
        valores = vista.valores.get((metodo, unidad, pixel), cero)
        if max(valores) > 0:
            lineas.append((datos["nombres"][pixel], datos["colores"][pixel], valores))
    return lineas


def figuras_unidad(carpeta: Path, titulo: str, datos, vista, metodo: str, unidad: str) -> int:
    anios = datos["anios"]
    periodo = f"{anios[0]}–{anios[-1]}"
    escritas = 0
    niveles = []
    for grupo in datos["grupos"]:
        lineas = _lineas_clases(datos, vista, metodo, unidad, grupo.ids)
        if lineas:
            total = [sum(valores[i] for _e, _c, valores in lineas) for i in range(len(anios))]
            niveles.append((grupo.nombre, grupo.color, total))
    if niveles:
        dibujar(carpeta / "00_grupos_nivel1.png", f"{titulo}\nGrupos de nivel 1, {periodo}", anios, niveles)
        escritas += 1
    otros = [datos["sin_leyenda"]] if datos["sin_leyenda"] else []
    for grupo in datos["grupos"] + otros:
        lineas = _lineas_clases(datos, vista, metodo, unidad, grupo.ids)
        if lineas:
            dibujar(carpeta / f"{grupo.slug}.png", f"{titulo}\n{grupo.nombre}, {periodo}", anios, lineas)
            escritas += 1
    return escritas


def nombre_carpeta_region(indice: int, codigo: str, nombre: str) -> str:
    corto = nombre
    for prefijo in ("Región de ", "Región del ", "Región "):
        corto = corto.removeprefix(prefijo)
    corto = corto.replace(" ", "_").replace("'", "")
    return f"{indice:02d}_{int(codigo):02d}_{corto}"


def ejecutar(config: Config) -> None:
    datos = series.cargar(config)
    raiz = config.resultados / config.nombre_series
    if raiz.exists():
        shutil.rmtree(raiz)
    total = 0
    con_figuras = {nombre for nombre, metodo in config.metodos.items() if metodo.figuras}
    eco = datos["vistas"]["eco"]
    for unidad in eco.unidades:
        for metodo in con_figuras.intersection(unidad.metodos):
            total += figuras_unidad(
                raiz / "ecoregion" / metodo / unidad.clave,
                f"{unidad.etiqueta} · {metodo}",
                datos, eco, metodo, unidad.clave,
            )
    region = datos["vistas"]["region"]
    for indice, unidad in enumerate(region.unidades, start=1):
        for metodo in con_figuras.intersection(unidad.metodos):
            total += figuras_unidad(
                raiz / "region" / metodo / nombre_carpeta_region(indice, unidad.clave, unidad.etiqueta),
                f"{unidad.etiqueta} · {metodo}",
                datos, region, metodo, unidad.clave,
            )
    nacional = datos["vistas"]["nacional"]
    for metodo in con_figuras.intersection(nacional.unidades[0].metodos):
        total += figuras_unidad(
            raiz / "nacional" / metodo,
            f"Chile, suma de ecorregiones · {metodo}",
            datos, nacional, metodo, "CL",
        )
    sin = datos["sin_leyenda"]
    etiquetas = {("region", u.clave): u.etiqueta for u in region.unidades}
    etiquetas[("nacional", "CL")] = "Chile"
    avisos = [
        f"{etiquetas.get(clave, clave[1])}: {metodo} no tiene {', '.join(ecos)}, "
        "así que cubre menos territorio que el otro método."
        for clave, huecos in datos["faltantes"].items()
        for metodo, ecos in huecos.items()
    ]
    (raiz / "LEEME.txt").write_text(
        "\n".join(
            [
                f"Series de superficie {config.anio_inicio}–{config.anio_fin}.",
                "ecoregion/, region/ y nacional/ separan reglas y hmm.",
                "Las regiones van de norte a sur.",
                "00_grupos_nivel1.png muestra los grupos de nivel 1 con superficie.",
                "Los otros archivos desagregan cada grupo en las clases que aparecen en el ráster.",
                *(
                    [f"{sin.slug}.png reúne los códigos {', '.join(map(str, sin.ids))}, que la leyenda no nombra."]
                    if sin
                    else []
                ),
                "Reclasificación aplicada: "
                + ", ".join(f"{o} -> {d}" for o, d in config.reclasificacion.items()) + ".",
                "Eje vertical en hectáreas. Mha = millones de hectáreas.",
                *avisos,
                "",
            ]
        ),
        encoding="utf-8",
    )
    print(f"figuras: {total} en {raiz}", flush=True)
