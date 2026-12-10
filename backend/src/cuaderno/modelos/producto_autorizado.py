"""Productos autorizados del listado del MAPA (data-model de la 002; REQ-40, REQ-41; research R27).

Independientes de `producto` (001), que es el catálogo del agricultor. Los textos son literales
del listado; no hay columna numérica del plazo porque no se calcula con él (REQ-40). Los índices
están en la migración 0010.
"""

from datetime import date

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
    fecha_listado: date


class UsoAutorizado(SQLModel, table=True):
    __tablename__ = "uso_autorizado"

    id: int | None = Field(default=None, primary_key=True)
    numero_registro: str = Field(
        foreign_key="producto_autorizado.numero_registro", ondelete="CASCADE", nullable=False
    )
    codigo_cultivo: str
    cultivo: str
    agente: str | None = None  # plaga o enfermedad
    plazo_seguridad: str  # literal; puede estar vacío
    condicionamiento: str | None = None
    sistema_cultivo: str | None = None
    ambito: str | None = None
    tipo_usuario: str | None = None
