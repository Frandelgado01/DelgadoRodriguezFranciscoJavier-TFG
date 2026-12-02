"""Evaluación de la recuperación con las preguntas de referencia: SC-101 (T-114; REQ-43; R28).

Parte sin modelo de lenguaje; la evaluación de las respuestas (SC-102 a SC-106) se añade en T-135.

    # Vectores de las preguntas (necesita el modelo; se versionan para el CI):
    CUADERNO_MODELO=/ruta/al/modelo uv run python scripts/evaluar.py --generar-vectores

    # SC-101 con el corpus cargado (scripts/cargar_corpus.py) y los vectores versionados:
    uv run python scripts/evaluar.py [--conjunto ajuste] [--informe fichero.md] [--exigir]

Por omisión mide el conjunto de **ajuste**. El final se mide una sola vez (T-137), y solo si se pide
con `--conjunto final`. Sin `--exigir`, un SC-101 por debajo del 90 % no hace fallar el script (el
CI no se pone en rojo por esto hasta H11); sí falla si el fichero de preguntas no es válido.
"""

import argparse
import os
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
from sqlalchemy import create_engine

from cuaderno.config import ZONA_HORARIA
from cuaderno.consultas.buscar import buscar
from cuaderno.consultas.codificador import cargar_e5
from cuaderno.consultas.evaluacion import (
    UMBRAL_SC101,
    CodificadorPrecalculado,
    ResultadoSC101,
    comprobar_conjuntos,
    leer_preguntas,
    medir_sc101,
)

RAIZ = Path(__file__).resolve().parents[2]
PREGUNTAS = RAIZ / "evaluacion" / "preguntas.yaml"
VECTORES = RAIZ / "evaluacion" / "vectores_preguntas.npy"


def _informe(conjunto: str, resultado: ResultadoSC101) -> str:
    estado = "cumple" if resultado.cumple else "no cumple"
    lineas = [
        f"# SC-101, conjunto de {conjunto}",
        "",
        f"Fecha: {datetime.now(ZONA_HORARIA).date().isoformat()}. Búsqueda de R23 (vectores y "
        "texto con RRF, 20 fragmentos) sobre la instantánea `corpus/`.",
        "",
        f"**SC-101: {resultado.aciertos} de {resultado.total} preguntas con respuesta "
        f"({resultado.porcentaje:.1f} %); umbral {UMBRAL_SC101:.0f} %: {estado}.**",
        "",
    ]
    if resultado.fallos:
        lineas += ["| Pregunta | Esperado | Obtenido (20 fragmentos) |", "| --- | --- | --- |"]
        for f in resultado.fallos:
            obtenido = "; ".join(dict.fromkeys(f.obtenido))
            lineas.append(f"| {f.id}: {f.pregunta} | {'; '.join(f.esperado)} | {obtenido} |")
    else:
        lineas.append("Sin fallos.")
    return "\n".join(lineas) + "\n"


def main() -> int:
    argumentos = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    argumentos.add_argument("--conjunto", choices=["ajuste", "final"], default="ajuste")
    argumentos.add_argument("--generar-vectores", action="store_true")
    argumentos.add_argument("--informe", type=Path, default=None)
    argumentos.add_argument("--exigir", action="store_true", help="falla si no llega al 90 %%")
    opciones = argumentos.parse_args()

    normas, preguntas = leer_preguntas(PREGUNTAS)
    if problemas := comprobar_conjuntos(preguntas):
        for problema in problemas:
            print(f"Preguntas no válidas: {problema}", file=sys.stderr)
        return 1
    textos = [p.pregunta for p in preguntas]

    if opciones.generar_vectores:
        codificador_real = cargar_e5(Path(os.environ["CUADERNO_MODELO"]))
        np.save(VECTORES, codificador_real.preguntas(textos))
        print(f"Vectores de {len(textos)} preguntas en {VECTORES.relative_to(RAIZ)}")
        return 0

    codificador = CodificadorPrecalculado(textos, np.load(VECTORES, allow_pickle=False))
    elegidas = [p for p in preguntas if p.conjunto == opciones.conjunto]
    motor = create_engine(os.environ["URL_BASE_DATOS"])
    recuperados: dict[str, list[tuple[str, str]]] = {}
    with motor.connect() as conexion:
        for p in elegidas:
            resultados = buscar(conexion, codificador, p.pregunta)
            recuperados[p.id] = [(r.norma_id, r.unidad) for r in resultados]
    resultado = medir_sc101(elegidas, normas, recuperados)
    informe = _informe(opciones.conjunto, resultado)
    print(informe)
    if opciones.informe is not None:
        opciones.informe.parent.mkdir(parents=True, exist_ok=True)
        opciones.informe.write_text(informe, encoding="utf-8", newline="\n")
    return 1 if opciones.exigir and not resultado.cumple else 0


if __name__ == "__main__":
    sys.exit(main())
