"""Importa el listado de productos autorizados del MAPA (T-129; REQ-40, REQ-41; research R27).

Uso, desde backend/:  uv run python scripts/importar_productos.py <fichero.json> --fecha AAAA-MM-DD

El fichero es el JSON «Listado completo de Productos Autorizados para el Cuaderno de Explotaciones
Agrarias» y no se versiona (unos 50 MB). `--fecha` es la del listado, que el fichero no trae.
Usa URL_BASE_DATOS (ver .env.example). Sustituye la importación anterior en una transacción: si
falla, la conserva y termina con código 1.
"""

import argparse
import os
import sys
from datetime import date
from pathlib import Path

from sqlalchemy import create_engine

from cuaderno.servicios.productos_autorizados import ErrorListado, importar, leer_listado


def main() -> int:
    argumentos = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    argumentos.add_argument("fichero", type=Path)
    argumentos.add_argument(
        "--fecha", type=date.fromisoformat, required=True, help="fecha del listado (AAAA-MM-DD)"
    )
    opciones = argumentos.parse_args()
    motor = create_engine(os.environ["URL_BASE_DATOS"])
    try:
        resultado = importar(motor, leer_listado(opciones.fichero), opciones.fecha)
    except ErrorListado as error:
        print(f"FALLO (se conserva la importación anterior): {error}", file=sys.stderr)
        return 1
    print(
        f"Importados {resultado.productos} productos y {resultado.usos} usos "
        f"del listado del {opciones.fecha:%d/%m/%Y}."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
