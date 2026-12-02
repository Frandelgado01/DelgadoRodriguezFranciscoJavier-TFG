"""Corpus de normativa (data-model de la 002, «Corpus»; REQ-31, REQ-39, REQ-42).

Las restricciones CHECK, la columna generada y los índices están en la migración 0009, que es la que
crea el esquema.
"""

import uuid
from datetime import date
from typing import Any

from pgvector.sqlalchemy import Vector
from sqlalchemy import Column, Computed
from sqlalchemy.dialects.postgresql import TSVECTOR
from sqlmodel import Field, SQLModel

from cuaderno.consultas.codificador import DIMENSION


class Norma(SQLModel, table=True):
    id: str = Field(primary_key=True)  # identificador oficial: BOE-A-2012-11605, DOUE-L-…
    titulo_corto: str
    titulo: str
    ambito: str  # CHECK IN ('europeo', 'estatal', 'autonomico')
    organismo: str
    url_oficial: str
    fecha_actualizacion: date
    fecha_carga: date
    huella: str  # SHA-256 de la fuente
    nota_cobertura: str | None = None


class Fragmento(SQLModel, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    norma_id: str = Field(foreign_key="norma.id", ondelete="CASCADE", nullable=False)
    unidad: str  # «artículo 16», «anexo III»
    apartado: str | None = None
    orden: int  # ≥ 1; UNIQUE (norma_id, orden)
    titulo: str
    texto: str  # literal; es lo que se cita
    fecha_vigencia: date
    url: str
    vector: Any = Field(sa_column=Column(Vector(DIMENSION), nullable=False))
    busqueda: Any = Field(
        default=None,
        sa_column=Column(
            TSVECTOR, Computed("to_tsvector('spanish', titulo || ' ' || texto)", persisted=True)
        ),
    )
