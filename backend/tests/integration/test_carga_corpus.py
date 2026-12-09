"""Esquema del corpus y carga de la instantánea (T-107; REQ-42; data-model, «Corpus»).

Escenarios de la historia 4: repetir la carga no cambia nada (H4-1); una norma modificada deja solo
su redacción nueva, con su fecha (H4-2, H2-4); un fallo a mitad conserva la versión anterior (H4-3).
"""

import uuid
from dataclasses import replace
from datetime import date
from pathlib import Path

import numpy as np
import pytest
from sqlalchemy import Engine, text
from sqlalchemy.exc import DBAPIError

from cuaderno.consultas.codificador import DIMENSION, CodificadorFalso
from cuaderno.consultas.corpus import (
    FragmentoInstantanea,
    Instantanea,
    NormaInstantanea,
    cargar,
    escribir_instantanea,
    leer_instantanea,
)

HOY = date(2026, 12, 2)


def _norma(id_: str = "BOE-A-2012-11605", huella: str = "a" * 64) -> NormaInstantanea:
    return NormaInstantanea(
        id=id_,
        titulo_corto="RD 1311/2012",
        titulo="Real Decreto 1311/2012, de 14 de septiembre, por el que se establece el marco de "
        "actuación para conseguir un uso sostenible de los productos fitosanitarios.",
        ambito="estatal",
        organismo="Agencia Estatal Boletín Oficial del Estado",
        url_oficial=f"https://www.boe.es/buscar/act.php?id={id_}",
        fecha_actualizacion=date(2025, 12, 19),
        huella=huella,
        nota_cobertura=None,
    )


def _fragmento(norma_id: str, orden: int, texto: str, vigencia: date) -> FragmentoInstantanea:
    return FragmentoInstantanea(
        norma_id=norma_id,
        orden=orden,
        unidad=f"artículo {orden}",
        apartado=None,
        titulo="Limpieza de los equipos de tratamiento",
        texto=texto,
        fecha_vigencia=vigencia,
        url=f"https://www.boe.es/buscar/act.php?id={norma_id}#a{orden}",
    )


def _instantanea(*partes: tuple[NormaInstantanea, list[FragmentoInstantanea]]) -> Instantanea:
    normas = [n for n, _ in partes]
    fragmentos = [f for _, fs in partes for f in fs]
    vectores = CodificadorFalso().pasajes([f.texto for f in fragmentos])
    return Instantanea(normas=normas, fragmentos=fragmentos, vectores=vectores)


ORIGINAL = [
    _fragmento(
        "BOE-A-2012-11605",
        1,
        "c) Los equipos de tratamiento se guardarán resguardados de la lluvia.",
        date(2012, 9, 16),
    ),
    _fragmento("BOE-A-2012-11605", 2, "Redacción anterior del artículo.", date(2012, 9, 16)),
]


def _filas(bd: Engine, consulta: str) -> list[tuple[object, ...]]:
    with bd.connect() as conexion:
        return [tuple(f) for f in conexion.execute(text(consulta))]


# --- Esquema ---


def test_extensiones_vector_y_unaccent(bd: Engine) -> None:
    """REQ-42 (R30): la migración crea las extensiones que usa el corpus."""
    extensiones = {f[0] for f in _filas(bd, "SELECT extname FROM pg_extension")}
    assert {"vector", "unaccent"} <= extensiones


def _insertar_norma(bd: Engine, **cambios: object) -> None:
    valores: dict[str, object] = {
        "id": "BOE-A-2012-11605",
        "titulo_corto": "RD 1311/2012",
        "titulo": "Real Decreto 1311/2012",
        "ambito": "estatal",
        "organismo": "Agencia Estatal Boletín Oficial del Estado",
        "url_oficial": "https://www.boe.es/buscar/act.php?id=BOE-A-2012-11605",
        "fecha_actualizacion": date(2025, 12, 19),
        "fecha_carga": HOY,
        "huella": "a" * 64,
    } | cambios
    columnas = ", ".join(valores)
    marcadores = ", ".join(f":{c}" for c in valores)
    with bd.begin() as conexion:
        conexion.execute(text(f"INSERT INTO norma ({columnas}) VALUES ({marcadores})"), valores)  # noqa: S608


def _insertar_fragmento(bd: Engine, **cambios: object) -> None:
    valores: dict[str, object] = {
        "id": uuid.uuid4(),
        "norma_id": "BOE-A-2012-11605",
        "unidad": "artículo 39",
        "orden": 1,
        "titulo": "Limpieza de los equipos de tratamiento",
        "texto": "c) Los equipos de tratamiento se guardarán resguardados de la lluvia.",
        "fecha_vigencia": date(2012, 9, 16),
        "url": "https://www.boe.es/buscar/act.php?id=BOE-A-2012-11605#a39",
        "vector": str(np.ones(DIMENSION).tolist()),
    } | cambios
    columnas = ", ".join(valores)
    marcadores = ", ".join(f":{c}" for c in valores)
    with bd.begin() as conexion:
        conexion.execute(
            text(f"INSERT INTO fragmento ({columnas}) VALUES ({marcadores})"),  # noqa: S608
            valores,
        )


@pytest.mark.parametrize(
    "cambios",
    [{"ambito": "provincial"}, {"titulo_corto": None}, {"huella": None}],
    ids=["ambito-desconocido", "sin-titulo-corto", "sin-huella"],
)
def test_restricciones_de_norma(bd: Engine, cambios: dict[str, object]) -> None:
    """REQ-42 (data-model): ámbito europeo, estatal o autonómico; campos obligatorios."""
    with pytest.raises(DBAPIError):
        _insertar_norma(bd, **cambios)


@pytest.mark.parametrize(
    "cambios",
    [
        {"texto": ""},
        {"texto": "   "},
        {"orden": 0},
        {"norma_id": "BOE-A-1999-1"},
        {"vector": str([1.0, 2.0])},
        {"url": None},
    ],
    ids=[
        "texto-vacio",
        "texto-en-blanco",
        "orden-0",
        "norma-inexistente",
        "vector-corto",
        "sin-url",
    ],
)
def test_restricciones_de_fragmento(bd: Engine, cambios: dict[str, object]) -> None:
    """REQ-42, REQ-39 (data-model): texto no vacío, orden ≥ 1, norma existente, vector de 768."""
    _insertar_norma(bd)
    with pytest.raises(DBAPIError):
        _insertar_fragmento(bd, **cambios)


def test_orden_unico_por_norma_y_borrado_en_cascada(bd: Engine) -> None:
    """REQ-42 (data-model): UNIQUE (norma_id, orden); borrar la norma borra sus fragmentos."""
    _insertar_norma(bd)
    _insertar_fragmento(bd)
    with pytest.raises(DBAPIError):
        _insertar_fragmento(bd)
    with bd.begin() as conexion:
        conexion.execute(text("DELETE FROM norma"))
    assert _filas(bd, "SELECT count(*) FROM fragmento") == [(0,)]


def test_la_columna_de_busqueda_se_genera_en_espanol(bd: Engine) -> None:
    """REQ-31 (R23): `busqueda` = to_tsvector('spanish', titulo || ' ' || texto)."""
    _insertar_norma(bd)
    _insertar_fragmento(bd)
    filas = _filas(
        bd,
        "SELECT count(*) FROM fragmento "
        "WHERE busqueda @@ to_tsquery('spanish', 'guardar & lluvia & limpieza')",
    )
    assert filas == [(1,)]


# --- Instantánea en disco ---


def test_la_instantanea_se_escribe_y_se_lee_igual(tmp_path: Path) -> None:
    """REQ-42 (R20): normas.json, fragmentos.jsonl y vectores.npy, en el mismo orden."""
    instantanea = _instantanea((_norma(), ORIGINAL))
    escribir_instantanea(tmp_path, instantanea)
    assert {p.name for p in tmp_path.iterdir()} == {
        "normas.json",
        "fragmentos.jsonl",
        "vectores.npy",
    }
    leida = leer_instantanea(tmp_path)
    assert leida.normas == instantanea.normas
    assert leida.fragmentos == instantanea.fragmentos
    assert np.array_equal(leida.vectores, instantanea.vectores)
    assert leida.vectores.dtype == np.float32


def test_una_instantanea_con_vectores_de_otro_tamano_no_se_lee(tmp_path: Path) -> None:
    """REQ-42: fragmentos y vectores tienen que corresponderse uno a uno."""
    instantanea = _instantanea((_norma(), ORIGINAL))
    escribir_instantanea(tmp_path, replace(instantanea, vectores=instantanea.vectores[:1]))
    with pytest.raises(ValueError, match="vectores"):
        leer_instantanea(tmp_path)


# --- Carga ---


def _textos(bd: Engine) -> list[tuple[object, ...]]:
    return _filas(
        bd, "SELECT norma_id, orden, texto, fecha_vigencia FROM fragmento ORDER BY norma_id, orden"
    )


def test_cargar_inserta_normas_y_fragmentos_con_su_vector(bd: Engine) -> None:
    """REQ-42: la carga deja la norma, sus fragmentos y sus vectores."""
    resultado = cargar(bd, _instantanea((_norma(), ORIGINAL)), HOY)
    assert resultado.cargadas == ["BOE-A-2012-11605"]
    assert len(_textos(bd)) == 2
    [(fecha_carga, huella)] = _filas(bd, "SELECT fecha_carga, huella FROM norma")
    assert fecha_carga == HOY
    assert huella == "a" * 64
    [(dimension,)] = _filas(bd, "SELECT DISTINCT vector_dims(vector) FROM fragmento")
    assert dimension == DIMENSION


def test_repetir_la_carga_sin_cambios_no_cambia_nada(bd: Engine) -> None:
    """REQ-42 (H4-1): misma huella → no se toca la norma ni se duplican fragmentos."""
    instantanea = _instantanea((_norma(), ORIGINAL))
    cargar(bd, instantanea, HOY)
    antes = _filas(bd, "SELECT id, texto FROM fragmento ORDER BY orden")
    resultado = cargar(bd, instantanea, date(2026, 12, 3))
    assert resultado.cargadas == []
    assert resultado.sin_cambios == ["BOE-A-2012-11605"]
    assert _filas(bd, "SELECT id, texto FROM fragmento ORDER BY orden") == antes
    assert _filas(bd, "SELECT fecha_carga FROM norma") == [(HOY,)]


def test_una_norma_modificada_deja_solo_su_redaccion_nueva_con_su_fecha(bd: Engine) -> None:
    """REQ-42 (H4-2, H2-4): se sustituyen todos sus fragmentos; las demás normas no cambian."""
    otra = _norma("BOE-A-2021-7689", huella="b" * 64)
    otra_fragmentos = [_fragmento(otra.id, 1, "Texto de la otra norma.", date(2021, 11, 10))]
    cargar(bd, _instantanea((_norma(), ORIGINAL), (otra, otra_fragmentos)), HOY)
    nueva = [
        _fragmento("BOE-A-2012-11605", 1, "Redacción vigente del artículo.", date(2025, 11, 23)),
    ]
    resultado = cargar(
        bd,
        _instantanea((_norma(huella="c" * 64), nueva), (otra, otra_fragmentos)),
        date(2026, 12, 3),
    )
    assert resultado.cargadas == ["BOE-A-2012-11605"]
    assert resultado.sin_cambios == ["BOE-A-2021-7689"]
    assert _textos(bd) == [
        ("BOE-A-2012-11605", 1, "Redacción vigente del artículo.", date(2025, 11, 23)),
        ("BOE-A-2021-7689", 1, "Texto de la otra norma.", date(2021, 11, 10)),
    ]
    assert ("c" * 64,) in _filas(bd, "SELECT huella FROM norma")


def test_un_fallo_a_mitad_conserva_la_version_anterior_e_informa(bd: Engine) -> None:
    """REQ-42 (H4-3): un fragmento no válido a mitad de la norma deshace toda su carga."""
    cargar(bd, _instantanea((_norma(), ORIGINAL)), HOY)
    antes = _textos(bd)
    rota = [
        _fragmento("BOE-A-2012-11605", 1, "Redacción nueva.", date(2025, 11, 23)),
        _fragmento("BOE-A-2012-11605", 2, "", date(2025, 11, 23)),
    ]
    otra = _norma("BOE-A-2021-7689", huella="b" * 64)
    otra_fragmentos = [_fragmento(otra.id, 1, "Texto de la otra norma.", date(2021, 11, 10))]
    resultado = cargar(
        bd, _instantanea((_norma(huella="c" * 64), rota), (otra, otra_fragmentos)), HOY
    )
    assert [norma for norma, _ in resultado.fallidas] == ["BOE-A-2012-11605"]
    assert resultado.cargadas == ["BOE-A-2021-7689"]
    assert [f for f in _textos(bd) if f[0] == "BOE-A-2012-11605"] == antes
    assert ("a" * 64,) in _filas(bd, "SELECT huella FROM norma")


def test_forzar_recarga_aunque_la_huella_no_cambie(bd: Engine) -> None:
    """REQ-42: si cambia la fragmentación y no la fuente, se puede recargar a la fuerza."""
    cargar(bd, _instantanea((_norma(), ORIGINAL)), HOY)
    nueva = [_fragmento("BOE-A-2012-11605", 1, "Otra fragmentación.", date(2012, 9, 16))]
    resultado = cargar(bd, _instantanea((_norma(), nueva)), HOY, forzar=True)
    assert resultado.cargadas == ["BOE-A-2012-11605"]
    assert [f[2] for f in _textos(bd)] == ["Otra fragmentación."]
