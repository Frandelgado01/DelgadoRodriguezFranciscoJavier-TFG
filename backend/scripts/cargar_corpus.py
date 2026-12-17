"""Carga la instantánea del corpus (`corpus/`) en la base de datos (T-108; REQ-42; research R20).

Uso, desde backend/:  uv run python scripts/cargar_corpus.py [--corpus ../corpus] [--forzar]

Usa URL_BASE_DATOS (ver .env.example). Cada norma se carga en su transacción: si su huella no ha
cambiado no se toca; si falla, conserva su versión anterior y el script termina con código 1.
"""

import argparse
import os
import sys
from datetime import datetime
from pathlib import Path

from sqlalchemy import create_engine

from cuaderno.config import ZONA_HORARIA
from cuaderno.consultas.corpus import cargar, leer_instantanea

RAIZ = Path(__file__).resolve().parents[2]


def main() -> int:
    argumentos = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    argumentos.add_argument("--corpus", type=Path, default=RAIZ / "corpus")
    argumentos.add_argument(
        "--forzar", action="store_true", help="recargar aunque la huella no haya cambiado"
    )
    opciones = argumentos.parse_args()
    instantanea = leer_instantanea(opciones.corpus)
    motor = create_engine(os.environ["URL_BASE_DATOS"])
    hoy = datetime.now(ZONA_HORARIA).date()
    resultado = cargar(motor, instantanea, hoy, forzar=opciones.forzar)
    for norma in resultado.cargadas:
        print(f"Cargada: {norma}")
    for norma in resultado.sin_cambios:
        print(f"Sin cambios: {norma}")
    for norma, error in resultado.fallidas:
        print(f"FALLO en {norma} (se conserva la versión anterior): {error}", file=sys.stderr)
    return 1 if resultado.fallidas else 0


if __name__ == "__main__":
    sys.exit(main())
