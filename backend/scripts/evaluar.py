"""Evaluación con las preguntas de referencia: SC-101 a SC-106 y SC-108 (T-114, T-135; REQ-43; R28).

Por omisión mide el conjunto de **ajuste**; el final se mide una sola vez (T-137), y solo si se pide
con `--conjunto final`. Sin `--tope` no se llama a ningún modelo.

    # Vectores de las preguntas (necesita el modelo; se versionan para el CI):
    CUADERNO_MODELO=/ruta/al/modelo uv run python scripts/evaluar.py --generar-vectores

    # SC-101 con el corpus cargado (scripts/cargar_corpus.py) y los vectores versionados; es lo que
    # hace el CI. Sin `--exigir`, un SC-101 por debajo del 90 % no hace fallar el script:
    uv run python scripts/evaluar.py [--conjunto ajuste] [--informe fichero.md] [--exigir]

    # Llamadas y gasto estimados, sin llamar a nada ni necesitar la clave o la base de datos:
    uv run python scripts/evaluar.py --simular [--linea-base vectores]

    # Evaluación de las respuestas con la API de Claude (con permiso del alumno). Para antes de la
    # llamada que superaría el tope (USD), guarda el informe parcial y termina con el código 2.
    # Escribe el informe (.md) y los resultados (.json, con el mismo nombre):
    CUADERNO_CLAVE_ANTHROPIC=... uv run python scripts/evaluar.py --tope 1.50 \
        [--linea-base vectores] [--informe evaluacion/informes/fichero.md] [--nota "A11: ..."]

    # 10 respuestas al azar (semilla fija) para que el alumno marque cada afirmación:
    uv run python scripts/evaluar.py --exportar-etiquetado resultados.json --salida etiquetas.yaml

    # Acuerdo entre las etiquetas del alumno y el juez:
    uv run python scripts/evaluar.py --acuerdo resultados.json etiquetas.yaml

La clave se lee de `CUADERNO_CLAVE_ANTHROPIC` y nunca se escribe en la salida ni en los informes.
"""

import argparse
import os
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import yaml
from sqlalchemy import create_engine

from cuaderno.config import ZONA_HORARIA
from cuaderno.consultas.codificador import cargar_e5
from cuaderno.consultas.evaluacion import (
    DESCRIPCION_BUSQUEDA,
    UMBRAL_SC101,
    CodificadorPrecalculado,
    Gasto,
    ResultadoSC101,
    a_json,
    calcular_acuerdo,
    comprobar_conjuntos,
    de_json,
    elegir_busqueda,
    evaluar,
    exportar_etiquetado,
    informe_respuestas,
    leer_preguntas,
    medir_sc101,
    modo,
    simular,
    texto_simulacion,
)
from cuaderno.consultas.generar import NoDisponible, crear_cliente

RAIZ = Path(__file__).resolve().parents[2]
PREGUNTAS = RAIZ / "evaluacion" / "preguntas.yaml"
VECTORES = RAIZ / "evaluacion" / "vectores_preguntas.npy"
INFORMES = RAIZ / "evaluacion" / "informes"


def _informe_sc101(conjunto: str, busqueda: str, resultado: ResultadoSC101) -> str:
    estado = "cumple" if resultado.cumple else "no cumple"
    lineas = [
        f"# SC-101, conjunto de {conjunto}",
        "",
        f"Fecha: {datetime.now(ZONA_HORARIA).date().isoformat()}. Búsqueda: "
        f"{DESCRIPCION_BUSQUEDA[busqueda]}, sobre la instantánea `corpus/`.",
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


def _escribir(fichero: Path, texto: str) -> None:
    fichero.parent.mkdir(parents=True, exist_ok=True)
    fichero.write_text(texto, encoding="utf-8", newline="\n")


def _argumentos() -> argparse.Namespace:
    argumentos = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    argumentos.add_argument("--conjunto", choices=["ajuste", "final"], default="ajuste")
    argumentos.add_argument("--generar-vectores", action="store_true")
    argumentos.add_argument("--informe", type=Path, default=None)
    argumentos.add_argument("--exigir", action="store_true", help="falla si no llega al 90 %%")
    argumentos.add_argument("--tope", type=float, default=None, help="USD; sin él no se llama")
    argumentos.add_argument("--simular", action="store_true", help="no llama a nada")
    argumentos.add_argument("--linea-base", choices=["vectores"], default=None)
    argumentos.add_argument("--exportar-etiquetado", type=Path, metavar="RESULTADOS_JSON")
    argumentos.add_argument("--salida", type=Path, default=None)
    argumentos.add_argument(
        "--nota", action="append", default=[], help="nota para el informe (fallos conocidos)"
    )
    argumentos.add_argument(
        "--acuerdo", type=Path, nargs=2, metavar=("RESULTADOS_JSON", "ETIQUETAS")
    )
    opciones = argumentos.parse_args()
    if opciones.tope is not None and opciones.tope <= 0:
        argumentos.error("--tope tiene que ser mayor que 0")
    return opciones


def main() -> int:
    opciones = _argumentos()

    if opciones.exportar_etiquetado is not None:
        evaluacion = de_json(opciones.exportar_etiquetado.read_text(encoding="utf-8"))
        texto = yaml.safe_dump(
            exportar_etiquetado(evaluacion), allow_unicode=True, sort_keys=False, width=100
        )
        cabecera = "# Pon «respaldada: true» o «respaldada: false» en cada afirmación.\n"
        if opciones.salida is None:
            print(cabecera + texto)
        else:
            _escribir(opciones.salida, cabecera + texto)
        return 0
    if opciones.acuerdo is not None:
        resultados, etiquetas = opciones.acuerdo
        evaluacion = de_json(resultados.read_text(encoding="utf-8"))
        acuerdo = calcular_acuerdo(
            evaluacion, yaml.safe_load(etiquetas.read_text(encoding="utf-8")) or []
        )
        kappa = "no calculable" if acuerdo.kappa is None else f"{acuerdo.kappa:.2f}"
        print(
            f"Acuerdo entre el alumno y el juez: {acuerdo.coincidencias} de {acuerdo.total} "
            f"afirmaciones ({acuerdo.porcentaje:.1f} %); kappa de Cohen: {kappa}."
        )
        return 0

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

    elegidas = [p for p in preguntas if p.conjunto == opciones.conjunto]
    busqueda = opciones.linea_base or "hibrida"
    que_hacer = modo(opciones.tope, opciones.simular)
    if que_hacer == "simular":
        print(texto_simulacion(simular(elegidas), opciones.conjunto, busqueda))
        return 0

    codificador = CodificadorPrecalculado(textos, np.load(VECTORES, allow_pickle=False))
    motor = create_engine(os.environ["URL_BASE_DATOS"])

    if que_hacer == "recuperacion":
        recuperados: dict[str, list[tuple[str, str]]] = {}
        with motor.connect() as conexion:
            buscar_fragmentos = elegir_busqueda(conexion, codificador, opciones.linea_base)
            for p in elegidas:
                recuperados[p.id] = [(r.norma_id, r.unidad) for r in buscar_fragmentos(p.pregunta)]
        resultado = medir_sc101(elegidas, normas, recuperados)
        informe = _informe_sc101(opciones.conjunto, busqueda, resultado)
        print(informe)
        if opciones.informe is not None:
            _escribir(opciones.informe, informe)
        return 1 if opciones.exigir and not resultado.cumple else 0

    try:
        cliente = crear_cliente(os.environ.get("CUADERNO_CLAVE_ANTHROPIC"))
    except NoDisponible:
        print("Falta la clave de la API de Claude (CUADERNO_CLAVE_ANTHROPIC).", file=sys.stderr)
        return 1
    fecha = datetime.now(ZONA_HORARIA).date()
    with motor.connect() as conexion:
        evaluacion = evaluar(
            elegidas,
            normas,
            elegir_busqueda(conexion, codificador, opciones.linea_base),
            cliente,
            Gasto(tope=opciones.tope),
            conjunto=opciones.conjunto,
            busqueda=busqueda,
            fecha=fecha,
        )
    informe = informe_respuestas(evaluacion, opciones.nota)
    destino = (
        opciones.informe or INFORMES / f"{fecha.isoformat()}-{opciones.conjunto}-{busqueda}.md"
    )
    _escribir(destino, informe)
    _escribir(destino.with_suffix(".json"), a_json(evaluacion))
    print(informe)
    print(f"Informe en {destino} y resultados en {destino.with_suffix('.json')}")
    if evaluacion.parada:
        print(evaluacion.parada, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
