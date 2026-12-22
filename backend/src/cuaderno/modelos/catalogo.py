"""Catálogos de cultivos y plagas del listado del MAPA (data-model de la 008; REQ-91; R87).

Se rellenan en la importación con los códigos y los nombres literales que aparecen en los usos.
"""

from sqlmodel import Field, SQLModel


class CultivoListado(SQLModel, table=True):
    __tablename__ = "cultivo_listado"

    codigo: str = Field(primary_key=True)  # 16 cifras en pares (R82)
    nombre: str


class PlagaListado(SQLModel, table=True):
    __tablename__ = "plaga_listado"

    codigo: str = Field(primary_key=True)  # segmentos con puntos (R82)
    nombre: str
