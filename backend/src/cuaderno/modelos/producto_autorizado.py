"""Productos autorizados del listado del MAPA (data-model de la 002 y la 008).

REQ-40 y REQ-41 de la 002; REQ-82 a REQ-85 de la 008; research R27 de la 002 y R81 de la 008.

Independientes de `producto` (001), que es el catálogo del agricultor. Los textos son literales
del listado; no hay columna numérica del plazo porque no se calcula con él (REQ-40). La dosis y el
intervalo se guardan literales y, para los avisos, interpretados en la importación (R81 de la 008).
Los índices y las restricciones están en las migraciones 0010 y 0012.
"""

from datetime import date
from decimal import Decimal

from sqlalchemy import CheckConstraint, Column, Numeric, SmallInteger
from sqlmodel import Field, SQLModel


class ProductoAutorizado(SQLModel, table=True):
    __tablename__ = "producto_autorizado"

    numero_registro: str = Field(primary_key=True)
    nombre: str
    titular: str | None = None
    formulado: str | None = None
    estado: str  # literal: «Vigente», «Cancelado»
    fecha_caducidad: date | None = None
    condicionamiento: str | None = None
    fecha_cancelacion: date | None = None  # REQ-82
    fecha_listado: date


class UsoAutorizado(SQLModel, table=True):
    __tablename__ = "uso_autorizado"
    __table_args__ = (
        CheckConstraint("intervalo_min_dias > 0", name="uso_autorizado_intervalo_positivo"),
    )

    id: int | None = Field(default=None, primary_key=True)
    numero_registro: str = Field(
        foreign_key="producto_autorizado.numero_registro", ondelete="CASCADE", nullable=False
    )
    codigo_cultivo: str
    cultivo: str
    codigo_plaga: str = Field(foreign_key="plaga_listado.codigo", nullable=False)  # REQ-83
    plaga: str | None = None  # «Agente» del listado: plaga o enfermedad
    plazo_seguridad: str  # literal; puede estar vacío
    dosis_min: Decimal | None = Field(default=None, sa_column=Column(Numeric(12, 4)))
    dosis_max: Decimal | None = Field(default=None, sa_column=Column(Numeric(12, 4)))  # REQ-84
    unidad_dosis: str  # literal: «Kg/ha», «%», «(ver nota)»…
    aplicaciones: str  # literal; el máximo de aplicaciones queda para próximos pasos
    intervalo: str  # literal
    intervalo_min_dias: int | None = Field(default=None, sa_column=Column(SmallInteger))  # REQ-85
    condicionamiento: str | None = None
    sistema_cultivo: str | None = None
    ambito: str | None = None
    tipo_usuario: str | None = None
