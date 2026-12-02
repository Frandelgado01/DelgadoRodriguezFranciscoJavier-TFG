"""Muestra los fragmentos que la búsqueda encuentra para una pregunta (T-111; REQ-31; research R23).

Uso, desde backend/, con el corpus cargado (scripts/cargar_corpus.py) y el modelo descargado:

    CUADERNO_MODELO=/ruta/al/modelo uv run python scripts/buscar.py "¿Puedo tratar sin carné?"

No llama a la API de Claude: solo busca (vectores y texto con RRF) y muestra los 20 fragmentos.
"""

import argparse
import os
import sys
from pathlib import Path

from sqlalchemy import create_engine

from cuaderno.consultas.buscar import buscar
from cuaderno.consultas.codificador import cargar_e5


def main() -> int:
    argumentos = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    argumentos.add_argument("pregunta")
    argumentos.add_argument("--caracteres", type=int, default=240, help="extracto que se muestra")
    opciones = argumentos.parse_args()
    codificador = cargar_e5(Path(os.environ["CUADERNO_MODELO"]))
    motor = create_engine(os.environ["URL_BASE_DATOS"])
    with motor.connect() as conexion:
        resultados = buscar(conexion, codificador, opciones.pregunta)
    print(f"Pregunta: {opciones.pregunta}\n")
    for puesto, r in enumerate(resultados, start=1):
        donde = r.unidad + (f", apartado {r.apartado}" if r.apartado else "")
        texto = " ".join(r.texto.split())
        if len(texto) > opciones.caracteres:
            texto = texto[: opciones.caracteres] + "…"
        print(f"{puesto:2}. {r.titulo_corto}, {donde} ({r.titulo})")
        print(f"    {texto}")
        print(f"    {r.url}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
