"""Evaluación de la recuperación: preguntas de referencia y SC-101 (T-113; REQ-43; research R28).

Las comprobaciones sobre `evaluacion/preguntas.yaml` solo miran el formato, los conjuntos y la marca
de revisión; no calculan nada con el conjunto final (se mide una sola vez, en T-137).
"""

from pathlib import Path

import numpy as np
import pytest

from cuaderno.consultas.evaluacion import (
    CodificadorPrecalculado,
    Esperado,
    FormatoNoValido,
    Pregunta,
    comprobar_conjuntos,
    leer_preguntas,
    medir_sc101,
)

FICHERO = Path(__file__).resolve().parents[3] / "evaluacion" / "preguntas.yaml"


def _pregunta(
    id_: str,
    conjunto: str = "ajuste",
    texto: str | None = None,
    esperado: list[Esperado] | None = None,
    revisada: bool = True,
) -> Pregunta:
    return Pregunta(
        id=id_,
        conjunto=conjunto,
        pregunta=texto or f"Pregunta {id_}",
        respuesta_esperada="",
        esperado=esperado if esperado is not None else [Esperado("RD 1311/2012", "artículo 39")],
        revisada=revisada,
    )


# --- Fichero real ---


def test_el_fichero_de_preguntas_tiene_el_formato_esperado() -> None:
    """REQ-43 (R28): 15 de ajuste y 40 finales (30 con respuesta y 10 sin ella), ids únicos."""
    normas, preguntas = leer_preguntas(FICHERO)
    assert normas["RD 1311/2012"] == "BOE-A-2012-11605"
    assert len({p.id for p in preguntas}) == len(preguntas) == 55
    ajuste = [p for p in preguntas if p.conjunto == "ajuste"]
    finales = [p for p in preguntas if p.conjunto == "final"]
    assert len(ajuste) == 15
    assert len(finales) == 40
    assert sum(1 for p in finales if p.esperado) == 30
    assert all(e.norma in normas for p in preguntas for e in p.esperado)


def test_ninguna_pregunta_esta_en_los_dos_conjuntos() -> None:
    """REQ-43 (H4-4): el conjunto final no contiene preguntas del de ajuste."""
    _, preguntas = leer_preguntas(FICHERO)
    assert comprobar_conjuntos(preguntas) == []


def test_todas_las_finales_estan_revisadas_por_el_alumno() -> None:
    """REQ-43: cada pregunta final lleva `revisada: true`."""
    _, preguntas = leer_preguntas(FICHERO)
    assert all(p.revisada for p in preguntas if p.conjunto == "final")


# --- Comprobaciones con casos construidos ---


def test_detecta_la_misma_pregunta_en_los_dos_conjuntos() -> None:
    """REQ-43 (H4-4): misma pregunta (sin distinguir mayúsculas, tildes ni signos) en ambos."""
    preguntas = [
        _pregunta("A01", "ajuste", "¿Puedo dejar el atomizador al raso?"),
        _pregunta("F01", "final", "¿puedo dejar el ATOMIZADOR al raso"),
    ]
    assert comprobar_conjuntos(preguntas) == ["F01 repite la pregunta de A01"]


def test_detecta_ids_repetidos_y_finales_sin_revisar() -> None:
    """REQ-43: ids únicos y marca de revisión en las finales."""
    preguntas = [
        _pregunta("F01", "final"),
        _pregunta("F01", "final", "Otra"),
        _pregunta("F02", "final", "Y otra", revisada=False),
    ]
    assert comprobar_conjuntos(preguntas) == [
        "F01 está repetido",
        "F02 no está revisada por el alumno",
    ]


@pytest.mark.parametrize(
    "contenido",
    [
        "preguntas: []\n",
        "normas: {}\npreguntas:\n  - id: A01\n    conjunto: ajuste\n",
        "normas: {}\npreguntas:\n  - id: A01\n    conjunto: otro\n    pregunta: x\n"
        "    esperado: []\n    revisada: true\n",
        'normas: {"RD 1311/2012": BOE-A-2012-11605}\npreguntas:\n'
        "  - id: A01\n    conjunto: ajuste\n"
        "    pregunta: x\n    esperado:\n      - norma: RD 9/2099\n        unidad: artículo 1\n"
        "    revisada: true\n",
    ],
    ids=["sin-normas", "sin-pregunta", "conjunto-desconocido", "norma-desconocida"],
)
def test_un_fichero_mal_formado_se_rechaza(tmp_path: Path, contenido: str) -> None:
    """REQ-43: un error de formato se dice, no se mide con datos incompletos."""
    fichero = tmp_path / "preguntas.yaml"
    fichero.write_text(contenido, encoding="utf-8")
    with pytest.raises(FormatoNoValido):
        leer_preguntas(fichero)


# --- SC-101 ---

NORMAS = {"RD 1311/2012": "BOE-A-2012-11605", "RD 285/2021": "BOE-A-2021-7689"}


def test_sc101_sobre_un_caso_conocido() -> None:
    """REQ-43 (SC-101): 2 de 3 preguntas con respuesta tienen su artículo entre los recuperados;
    la que no tiene respuesta no cuenta."""
    preguntas = [
        _pregunta("A01", esperado=[Esperado("RD 1311/2012", "artículo 39")]),
        _pregunta(
            "A02",
            esperado=[
                Esperado("RD 1311/2012", "artículo 21"),
                Esperado("RD 285/2021", "artículo 7"),
            ],
        ),
        _pregunta("A03", esperado=[Esperado("RD 285/2021", "artículo 4")]),
        _pregunta("A13", esperado=[]),
    ]
    recuperados = {
        "A01": [("BOE-A-2012-11605", "artículo 16"), ("BOE-A-2012-11605", "artículo 39")],
        "A02": [("BOE-A-2021-7689", "artículo 7")],
        "A03": [("BOE-A-2012-11605", "artículo 4")],
        "A13": [("BOE-A-2012-11605", "artículo 1")],
    }
    resultado = medir_sc101(preguntas, NORMAS, recuperados)
    assert (resultado.aciertos, resultado.total) == (2, 3)
    assert resultado.porcentaje == pytest.approx(66.67, abs=0.01)
    assert not resultado.cumple
    [fallo] = resultado.fallos
    assert fallo.id == "A03"
    assert fallo.esperado == ["RD 285/2021, artículo 4"]
    assert fallo.obtenido == ["BOE-A-2012-11605, artículo 4"]


def test_sc101_cumple_con_el_90_por_ciento() -> None:
    """REQ-43 (SC-101): el umbral es el 90 % de las preguntas con respuesta."""
    preguntas = [_pregunta(f"A{i:02}") for i in range(10)]
    recuperados = {p.id: [("BOE-A-2012-11605", "artículo 39")] for p in preguntas}
    recuperados["A00"] = []
    resultado = medir_sc101(preguntas, NORMAS, recuperados)
    assert resultado.porcentaje == 90.0
    assert resultado.cumple


# --- Vectores precalculados de las preguntas ---


def test_el_codificador_precalculado_devuelve_el_vector_de_cada_pregunta() -> None:
    """REQ-43 (R28): el CI mide SC-101 sin el modelo, con los vectores versionados."""
    vectores = np.eye(2, 768, dtype=np.float32)
    codificador = CodificadorPrecalculado(["¿Uno?", "¿Dos?"], vectores)
    assert np.array_equal(codificador.preguntas(["¿Dos?"])[0], vectores[1])
    with pytest.raises(KeyError):
        codificador.preguntas(["¿Tres?"])
    with pytest.raises(NotImplementedError):
        codificador.pasajes(["texto"])


def test_el_codificador_precalculado_exige_un_vector_por_pregunta() -> None:
    """REQ-43: si el fichero de vectores no corresponde a las preguntas, se dice."""
    with pytest.raises(ValueError, match="vectores"):
        CodificadorPrecalculado(["¿Uno?", "¿Dos?"], np.zeros((1, 768), dtype=np.float32))
