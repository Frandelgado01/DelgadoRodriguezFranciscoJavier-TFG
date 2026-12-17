"""Evalúa los avisos con los tratamientos de referencia (T-225; REQ-92; SC-801; research R88).

Uso: uv run python scripts/evaluar_avisos.py [fichero] [--informe ruta.md]

Sin base de datos, sin red y sin Claude. Escribe la tabla en la salida (y en `--informe`, si se da)
y termina con 0 si todos coinciden y están revisados, 1 si no y 2 si el fichero no es válido.
"""

import argparse
import sys
from pathlib import Path

from cuaderno.avisos.evaluacion import ErrorReferencia, cargar, codigo_salida, evaluar, tabla

POR_DEFECTO = Path(__file__).resolve().parents[2] / "evaluacion" / "tratamientos.yaml"


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    sys.stderr.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    argumentos = argparse.ArgumentParser(description=__doc__)
    argumentos.add_argument("fichero", nargs="?", type=Path, default=POR_DEFECTO)
    argumentos.add_argument("--informe", type=Path, help="Fichero Markdown donde guardar la tabla")
    opciones = argumentos.parse_args()
    try:
        filas = evaluar(cargar(opciones.fichero))
    except ErrorReferencia as error:
        print(f"Fichero de tratamientos no válido: {error}", file=sys.stderr)
        return 2
    texto = tabla(filas)
    sys.stdout.write(texto)
    if opciones.informe is not None:
        opciones.informe.parent.mkdir(parents=True, exist_ok=True)
        opciones.informe.write_text(texto, encoding="utf-8", newline="\n")
    return codigo_salida(filas)


if __name__ == "__main__":
    sys.exit(main())
