"""Evaluación del borrador por frase con las frases de referencia (T-313 de la 006; REQ-69; R68).

Sin `--real` no se llama a ningún modelo ni hace falta la clave:

    # Exporta evaluacion/frases.json para la prueba de Vitest, con las respuestas simuladas o con
    # las grabadas en la pasada real (--respuestas). Una prueba comprueba que está al día:
    uv run python scripts/evaluar_frases.py [--respuestas ruta]

Con `--real`, y solo con permiso del alumno, se llama a la API de Claude. Se niega si queda alguna
frase de referencia sin revisar o si las llamadas pasarían de --max-llamadas, y para antes de la
llamada que podría pasar de --tope (USD). Graba las respuestas, los tokens, el gasto y los tiempos
en evaluacion/informes/AAAA-MM-DD-frases-respuestas.json (o AAAA-MM-DD-ajuste-respuestas.json):

    # Prueba previa con las 5 frases de ajuste (T-314):
    CUADERNO_CLAVE_ANTHROPIC=... uv run python scripts/evaluar_frases.py --real --conjunto ajuste \
        --repeticiones 1 --max-llamadas 5 --tope 0.02
    # Pasada real única (T-316): 22 frases por 3 repeticiones, 66 llamadas (el límite por omisión):
    CUADERNO_CLAVE_ANTHROPIC=... uv run python scripts/evaluar_frases.py --real --tope 0.10

La clave se lee de `CUADERNO_CLAVE_ANTHROPIC` y nunca se escribe en la salida ni en los ficheros.
"""

import argparse
import json
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

from cuaderno.borradores.evaluacion import (
    MAX_LLAMADAS,
    ErrorFrases,
    cargar,
    cargar_respuestas,
    exportar,
    pasada_real,
    sin_revisar,
)
from cuaderno.config import ZONA_HORARIA
from cuaderno.consultas.generar import NoDisponible, crear_cliente

RAIZ = Path(__file__).resolve().parents[2]
FRASES = RAIZ / "evaluacion" / "frases.yaml"
SIMULADAS = RAIZ / "evaluacion" / "respuestas-simuladas.yaml"
JSON_PWA = RAIZ / "evaluacion" / "frases.json"
INFORMES = RAIZ / "evaluacion" / "informes"


def _escribir_json(fichero: Path, datos: Any) -> None:
    fichero.parent.mkdir(parents=True, exist_ok=True)
    texto = json.dumps(datos, ensure_ascii=False, indent=2) + "\n"
    fichero.write_text(texto, encoding="utf-8", newline="\n")


def _argumentos() -> argparse.Namespace:
    argumentos = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    argumentos.add_argument("--respuestas", type=Path, default=SIMULADAS)
    argumentos.add_argument("--real", action="store_true", help="llama a la API de Claude")
    argumentos.add_argument("--conjunto", choices=["frases", "ajuste"], default="frases")
    argumentos.add_argument("--repeticiones", type=int, default=3)
    argumentos.add_argument("--max-llamadas", type=int, default=MAX_LLAMADAS)
    argumentos.add_argument("--tope", type=float, default=0.10, help="USD (SC-605)")
    opciones = argumentos.parse_args()
    if opciones.tope <= 0 or opciones.repeticiones < 1 or opciones.max_llamadas < 1:
        argumentos.error("--tope, --repeticiones y --max-llamadas tienen que ser mayores que 0")
    return opciones


def _exportar(conjunto: dict[str, Any], ruta: Path) -> int:
    ruta = ruta.resolve()
    datos = exportar(conjunto, cargar_respuestas(ruta), ruta.relative_to(RAIZ).as_posix())
    _escribir_json(JSON_PWA, datos)
    print(f"{datos['aviso']}\nExportadas {len(datos['frases'])} frases en {JSON_PWA}")
    if pendientes := sin_revisar(conjunto):
        print(f"Frases sin revisar (T-315): {', '.join(pendientes)}")
    return 0


def _real(conjunto: dict[str, Any], opciones: argparse.Namespace) -> int:
    # Antes de crear el cliente: con frases sin revisar no se llega a leer la clave.
    if opciones.conjunto == "frases" and (pendientes := sin_revisar(conjunto)):
        print(f"No se hace la pasada real: hay frases sin revisar: {', '.join(pendientes)}")
        return 2
    try:
        cliente = crear_cliente(os.environ.get("CUADERNO_CLAVE_ANTHROPIC"))
    except NoDisponible:
        print("Falta la clave de la API de Claude (CUADERNO_CLAVE_ANTHROPIC).", file=sys.stderr)
        return 1
    fecha = datetime.now(ZONA_HORARIA).date()
    resultado = pasada_real(
        conjunto,
        cliente,
        elegidas=opciones.conjunto,
        repeticiones=opciones.repeticiones,
        max_llamadas=opciones.max_llamadas,
        tope=opciones.tope,
        fecha=fecha,
    )
    destino = INFORMES / f"{fecha.isoformat()}-{opciones.conjunto}-respuestas.json"
    _escribir_json(destino, resultado)
    gasto = resultado["gasto"]
    print(
        f"Respuestas en {destino}: {gasto['usd']:.4f} USD, {gasto['tokens_entrada']} tokens de "
        f"entrada y {gasto['tokens_salida']} de salida."
    )
    if resultado["parada"]:
        print(resultado["parada"], file=sys.stderr)
        return 2
    return 0


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    sys.stderr.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    opciones = _argumentos()
    try:
        conjunto = cargar(FRASES)
        return (
            _real(conjunto, opciones) if opciones.real else _exportar(conjunto, opciones.respuestas)
        )
    except ErrorFrases as error:
        print(f"No se puede evaluar: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
