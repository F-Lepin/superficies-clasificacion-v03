"""Uso: python -m superficies <etapa> [opciones]

Etapas, en orden: descargar, calcular, tablas, figuras, visor, empaquetar.
"todo" corre todas. Las etapas desde tablas usan todos los parciales calculados.
"""

from __future__ import annotations

import argparse
import time
from pathlib import Path

from . import anual, calcular, config, descargar, empaquetar, figuras, tablas, visor

ETAPAS = ["descargar", "calcular", "tablas", "figuras", "visor", "empaquetar"]


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m superficies", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("etapa", choices=ETAPAS + ["todo"])
    parser.add_argument("--config", type=Path, help="archivo TOML (por defecto config.toml en la raíz)")
    parser.add_argument("--metodo", action="append", help="limita descargar y calcular a un método; se puede repetir")
    parser.add_argument("--eco", action="append", help="limita calcular a una ecorregión, por ejemplo e06")
    parser.add_argument("--procesos", type=int, help="procesos para calcular (por defecto el de config.toml)")
    parser.add_argument("--forzar", action="store_true", help="recalcula aunque exista el parcial")
    args = parser.parse_args()

    cfg = config.cargar(args.config)
    desconocidos = set(args.metodo or []) - set(cfg.metodos)
    if desconocidos:
        parser.error(f"método desconocido: {', '.join(sorted(desconocidos))}. Opciones: {', '.join(cfg.metodos)}")

    etapas = ETAPAS if args.etapa == "todo" else [args.etapa]
    for etapa in etapas:
        t0 = time.perf_counter()
        print(f"== {etapa} ==", flush=True)
        if etapa == "descargar":
            descargar.ejecutar(cfg, args.metodo)
        elif etapa == "calcular":
            calcular.ejecutar(cfg, args.metodo, args.eco, args.forzar, args.procesos)
            anual.ejecutar(cfg, args.metodo, args.eco, args.forzar, args.procesos)
        elif etapa == "tablas":
            tablas.ejecutar(cfg)
        elif etapa == "figuras":
            figuras.ejecutar(cfg)
        elif etapa == "visor":
            visor.ejecutar(cfg)
        elif etapa == "empaquetar":
            empaquetar.ejecutar(cfg)
        print(f"   {etapa} listo en {time.perf_counter() - t0:.0f} s", flush=True)


if __name__ == "__main__":
    main()
