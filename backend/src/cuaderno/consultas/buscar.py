"""Búsqueda de los fragmentos que responden a una pregunta (T-111; REQ-31; research R23).

- Por vectores: exacta, por producto interno en pgvector, sin índice aproximado.
- Por texto: búsqueda de PostgreSQL en español con las palabras de la pregunta unidas con «o».
- Las dos listas de 50 se funden con RRF (k = 60) y se devuelven los 20 primeros, sin repetidos y
  en un orden estable. No hay umbral de similitud: la abstención se decide al validar la respuesta.
"""

import re
import uuid
from collections.abc import Hashable, Sequence
from dataclasses import dataclass
from datetime import date
from typing import Any

import numpy as np
from numpy.typing import NDArray
from sqlalchemy import Connection, func, literal_column, select

from cuaderno.consultas.codificador import Codificador
from cuaderno.modelos.corpus import Fragmento, Norma

CANDIDATOS = 50
K_RRF = 60
RESULTADOS = 20


_FRAGMENTO = Fragmento.__table__  # type: ignore[attr-defined]
_NORMA = Norma.__table__  # type: ignore[attr-defined]
_PALABRA = re.compile(r"\w+")


@dataclass(frozen=True)
class Resultado:
    fragmento_id: uuid.UUID
    norma_id: str
    titulo_corto: str
    unidad: str
    apartado: str | None
    titulo: str
    texto: str
    fecha_vigencia: date
    url: str


def fusionar_rrf[T: Hashable](
    listas: Sequence[Sequence[T]], k: int = K_RRF, limite: int = RESULTADOS
) -> list[T]:
    """Reciprocal Rank Fusion: puntuación = Σ 1 / (k + puesto), con el puesto desde 1.

    A igual puntuación va antes el que aparece antes al recorrer las listas en orden.
    """
    puntos: dict[T, float] = {}
    for lista in listas:
        for puesto, elemento in enumerate(lista, start=1):
            puntos[elemento] = puntos.get(elemento, 0.0) + 1.0 / (k + puesto)
    aparicion = {elemento: i for i, elemento in enumerate(puntos)}
    ordenados = sorted(puntos, key=lambda e: (-puntos[e], aparicion[e]))
    return ordenados[:limite]


def buscar_vectores(
    conexion: Connection, vector: NDArray[np.float32], limite: int = CANDIDATOS
) -> list[uuid.UUID]:
    """Fragmentos de mayor producto interno con el vector (exacta, sin índice)."""
    distancia = _FRAGMENTO.c.vector.max_inner_product(vector)
    consulta = (
        select(_FRAGMENTO.c.id)
        .order_by(distancia, _FRAGMENTO.c.norma_id, _FRAGMENTO.c.orden)
        .limit(limite)
    )
    return list(conexion.execute(consulta).scalars())


def consulta_texto(pregunta: str) -> str:
    """Palabras de la pregunta unidas con «o» para `to_tsquery` (solo letras y números)."""
    return " | ".join(_PALABRA.findall(pregunta.lower()))


def buscar_texto(conexion: Connection, pregunta: str, limite: int = CANDIDATOS) -> list[uuid.UUID]:
    """Fragmentos con alguna palabra de la pregunta, por `ts_rank_cd`, en español."""
    palabras = consulta_texto(pregunta)
    if not palabras:
        return []
    tsquery = func.to_tsquery(literal_column("'spanish'"), palabras)
    busqueda = _FRAGMENTO.c.busqueda
    consulta = (
        select(_FRAGMENTO.c.id)
        .where(busqueda.op("@@")(tsquery))
        .order_by(
            func.ts_rank_cd(busqueda, tsquery).desc(), _FRAGMENTO.c.norma_id, _FRAGMENTO.c.orden
        )
        .limit(limite)
    )
    return list(conexion.execute(consulta).scalars())


def buscar(
    conexion: Connection,
    codificador: Codificador,
    pregunta: str,
    limite: int = RESULTADOS,
    *,
    solo_vectores: bool = False,
) -> list[Resultado]:
    """Los fragmentos para responder a la pregunta, fundiendo vectores y texto con RRF (R23).

    Con `solo_vectores`, los primeros por vectores, sin texto ni RRF: es la línea base de la
    evaluación (R28) y la API no lo usa.
    """
    vector = codificador.preguntas([pregunta])[0]
    if solo_vectores:
        ids = buscar_vectores(conexion, vector, limite)
    else:
        ids = fusionar_rrf(
            [buscar_vectores(conexion, vector), buscar_texto(conexion, pregunta)], limite=limite
        )
    if not ids:
        return []
    consulta = (
        select(
            _FRAGMENTO.c.id,
            _FRAGMENTO.c.norma_id,
            _NORMA.c.titulo_corto,
            _FRAGMENTO.c.unidad,
            _FRAGMENTO.c.apartado,
            _FRAGMENTO.c.titulo,
            _FRAGMENTO.c.texto,
            _FRAGMENTO.c.fecha_vigencia,
            _FRAGMENTO.c.url,
        )
        .join(_NORMA, _NORMA.c.id == _FRAGMENTO.c.norma_id)
        .where(_FRAGMENTO.c.id.in_(ids))
    )
    filas: dict[Any, Resultado] = {
        fila.id: Resultado(
            fragmento_id=fila.id,
            norma_id=fila.norma_id,
            titulo_corto=fila.titulo_corto,
            unidad=fila.unidad,
            apartado=fila.apartado,
            titulo=fila.titulo,
            texto=fila.texto,
            fecha_vigencia=fila.fecha_vigencia,
            url=fila.url,
        )
        for fila in conexion.execute(consulta)
    }
    return [filas[i] for i in ids]
