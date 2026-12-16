"""Búsqueda de fragmentos: vectores, texto y fusión RRF (T-110; REQ-31; research R23)."""

from datetime import date
from pathlib import Path

import numpy as np
from numpy.typing import NDArray
from sqlalchemy import Engine

from cuaderno.consultas.buscar import (
    CANDIDATOS,
    K_RRF,
    RESULTADOS,
    buscar,
    buscar_texto,
    buscar_vectores,
    fusionar_rrf,
)
from cuaderno.consultas.codificador import DIMENSION, CodificadorFalso
from cuaderno.consultas.corpus import (
    FragmentoInstantanea,
    Instantanea,
    NormaInstantanea,
    cargar,
)
from cuaderno.consultas.fragmentar import fragmentar, texto_busqueda
from cuaderno.consultas.fuentes import leer_boe

DATOS = Path(__file__).resolve().parents[1] / "datos" / "corpus"
HOY = date(2026, 12, 2)
NORMA = NormaInstantanea(
    id="BOE-A-2012-11605",
    titulo_corto="RD 1311/2012",
    titulo="Real Decreto 1311/2012",
    ambito="estatal",
    organismo="Agencia Estatal Boletín Oficial del Estado",
    url_oficial="https://www.boe.es/buscar/act.php?id=BOE-A-2012-11605",
    fecha_actualizacion=date(2025, 12, 19),
    huella="a" * 64,
)


def _cargar(bd: Engine, textos: list[str], vectores: NDArray[np.float32]) -> None:
    fragmentos = [
        FragmentoInstantanea(
            norma_id=NORMA.id,
            orden=i + 1,
            unidad=f"artículo {i + 1}",
            apartado=None,
            titulo="Título",
            texto=texto,
            fecha_vigencia=date(2012, 9, 16),
            url=f"{NORMA.url_oficial}#a{i + 1}",
        )
        for i, texto in enumerate(textos)
    ]
    resultado = cargar(bd, Instantanea([NORMA], fragmentos, vectores), HOY)
    assert resultado.fallidas == []


def _unidades(bd: Engine, ids: list[object]) -> list[str]:
    from sqlalchemy import text

    with bd.connect() as conexion:
        filas = dict(
            conexion.execute(
                text("SELECT id, unidad FROM fragmento WHERE id = ANY(:ids)"), {"ids": ids}
            ).all()
        )
    return [filas[i] for i in ids]


def _aleatorios(n: int, semilla: int = 7) -> NDArray[np.float32]:
    v = np.random.default_rng(semilla).standard_normal((n, DIMENSION))
    return (v / np.linalg.norm(v, axis=1, keepdims=True)).astype(np.float32)


# --- Parámetros de R23 ---


def test_parametros_de_r23() -> None:
    """REQ-31 (R23): listas de 50, RRF con k = 60 y 20 fragmentos al modelo."""
    assert (CANDIDATOS, K_RRF, RESULTADOS) == (50, 60, 20)


# --- Vectores ---


def test_la_busqueda_por_vectores_es_exacta(bd: Engine) -> None:
    """REQ-31 (R23): el orden es el del producto interno calculado sobre todos los fragmentos."""
    vectores = _aleatorios(120)
    _cargar(bd, [f"Texto {i}" for i in range(120)], vectores)
    pregunta = _aleatorios(1, semilla=11)[0]
    esperado = [f"artículo {i + 1}" for i in np.argsort(-(vectores @ pregunta))[:CANDIDATOS]]
    with bd.connect() as conexion:
        ids = buscar_vectores(conexion, pregunta)
    assert len(ids) == CANDIDATOS
    assert _unidades(bd, ids) == esperado


# --- Texto ---


def test_la_busqueda_por_texto_une_las_palabras_con_o_y_en_espanol(bd: Engine) -> None:
    """REQ-31 (R23): basta una palabra en común, con raíces del español («guardo», «guardarán»)."""
    _cargar(
        bd,
        [
            "c) Los equipos de tratamiento se guardarán resguardados de la lluvia.",
            "Sin perjuicio de la lluvia caída.",
            "Será aplicable a partir del 1 de enero de 2026.",
        ],
        _aleatorios(3),
    )
    with bd.connect() as conexion:
        ids = buscar_texto(conexion, "¿Dónde guardo el equipo cuando hay lluvias?")
    assert _unidades(bd, ids) == ["artículo 1", "artículo 2"]


def test_la_busqueda_por_texto_no_se_rompe_con_signos(bd: Engine) -> None:
    """REQ-31: comillas, barras o símbolos de tsquery en la pregunta no dan error."""
    _cargar(bd, ["Los equipos de tratamiento."], _aleatorios(1))
    with bd.connect() as conexion:
        assert buscar_texto(conexion, 'equipos\' & | ! ( ) : * \\ "<->"') != []
        assert buscar_texto(conexion, "¿?¡!") == []
        assert buscar_texto(conexion, "de la el") == []


# --- Fusión RRF ---


def test_rrf_con_k_60_sobre_dos_listas_conocidas() -> None:
    """REQ-31 (R23): puntuación = Σ 1/(60 + puesto); c está en las dos listas y gana."""
    assert fusionar_rrf([["a", "b", "c"], ["c", "d"]]) == ["c", "a", "b", "d"]


def test_rrf_empates_en_orden_estable() -> None:
    """REQ-31: b y d puntúan igual (1/62); va antes el que aparece antes al recorrer las listas."""
    assert fusionar_rrf([["a", "b"], ["c", "d"]]) == ["a", "c", "b", "d"]
    assert fusionar_rrf([["c", "d"], ["a", "b"]]) == ["c", "a", "d", "b"]


def test_rrf_sin_repetidos_y_con_limite() -> None:
    """REQ-31 (R23): como mucho el límite, sin repetir fragmentos."""
    primera = [str(i) for i in range(50)]
    segunda = [str(i) for i in range(25, 75)]
    fusion = fusionar_rrf([primera, segunda], limite=20)
    assert len(fusion) == 20
    assert len(set(fusion)) == 20


# --- Búsqueda completa ---


def test_buscar_devuelve_como_mucho_20_sin_repetidos_y_en_orden_estable(bd: Engine) -> None:
    """REQ-31 (R23): 20 resultados, sin repetidos; la misma pregunta da siempre el mismo orden."""
    textos = [f"Los equipos de tratamiento número {i}." for i in range(60)]
    _cargar(bd, textos, CodificadorFalso().pasajes(textos))
    with bd.connect() as conexion:
        primera = buscar(conexion, CodificadorFalso(), "equipos de tratamiento")
        segunda = buscar(conexion, CodificadorFalso(), "equipos de tratamiento")
    assert len(primera) == RESULTADOS
    assert len({r.fragmento_id for r in primera}) == RESULTADOS
    assert [r.fragmento_id for r in primera] == [r.fragmento_id for r in segunda]
    assert all(r.titulo_corto == "RD 1311/2012" for r in primera)


def test_sin_palabras_en_comun_devuelve_los_de_los_vectores(bd: Engine) -> None:
    """REQ-31 (R23): si el texto no encuentra nada, quedan los 20 primeros por vectores."""
    vectores = _aleatorios(40)
    _cargar(bd, [f"Texto {i}" for i in range(40)], vectores)
    codificador = CodificadorFalso()
    with bd.connect() as conexion:
        resultados = buscar(conexion, codificador, "xyzzy plugh")
        por_vectores = buscar_vectores(conexion, codificador.preguntas(["xyzzy plugh"])[0])
    assert [r.fragmento_id for r in resultados] == por_vectores[:RESULTADOS]


def test_req43_linea_base_solo_vectores_sin_texto_ni_rrf(bd: Engine) -> None:
    """REQ-43 (R28, línea base): con `solo_vectores`, los 20 primeros por vectores; el fragmento que
    solo
    encuentra el texto no entra por la fusión."""
    textos = [f"Texto {i}" for i in range(40)]
    textos[39] = "Los equipos de tratamiento se inspeccionan."
    _cargar(bd, textos, _aleatorios(40))
    codificador = CodificadorFalso()
    pregunta = "equipos de tratamiento"
    with bd.connect() as conexion:
        solo = buscar(conexion, codificador, pregunta, solo_vectores=True)
        por_vectores = buscar_vectores(conexion, codificador.preguntas([pregunta])[0])
        por_texto = buscar_texto(conexion, pregunta)
        hibrida = buscar(conexion, codificador, pregunta)
    assert [r.fragmento_id for r in solo] == por_vectores[:RESULTADOS]
    assert por_texto[0] in [r.fragmento_id for r in hibrida]


def test_el_articulo_40_suprimido_no_aparece_nunca(bd: Engine) -> None:
    """REQ-31, REQ-42 (H1-13): con las muestras reales del BOE, una pregunta sobre el almacenamiento
    nunca devuelve el artículo 40 del RD 1311/2012, ni su redacción anterior."""
    unidades = leer_boe((DATOS / "boe_texto.xml").read_bytes(), HOY, NORMA.id)
    fragmentos = [
        FragmentoInstantanea(
            norma_id=NORMA.id,
            orden=i + 1,
            unidad=f.unidad,
            apartado=f.apartado,
            titulo=f.titulo,
            texto=f.texto,
            fecha_vigencia=f.fecha_vigencia,
            url=f.url or NORMA.url_oficial,
        )
        for i, f in enumerate(f for u in unidades for f in fragmentar(u))
    ]
    codificador = CodificadorFalso()
    vectores = codificador.pasajes([texto_busqueda("RD 1311/2012", f) for f in fragmentos])
    cargar(bd, Instantanea([NORMA], fragmentos, vectores), HOY)
    pregunta = "¿Cómo tiene que ser el armario o cuarto donde almaceno los fitosanitarios?"
    with bd.connect() as conexion:
        resultados = buscar(conexion, codificador, pregunta)
    assert resultados
    assert all(r.unidad != "artículo 40" for r in resultados)
    assert all("Redacción anterior" not in r.texto for r in resultados)
