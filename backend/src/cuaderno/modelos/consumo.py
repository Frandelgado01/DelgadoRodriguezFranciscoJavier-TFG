"""Consumo de consultas por cuenta y día (data-model de la 002, «Límite y consumo»; REQ-36).

Sin texto de la pregunta ni de la respuesta (REQ-35). Las restricciones CHECK están en la
migración 0011.
"""

import uuid
from datetime import date

from sqlmodel import Field, SQLModel


class ConsumoConsulta(SQLModel, table=True):
    __tablename__ = "consumo_consulta"

    usuario_id: uuid.UUID = Field(foreign_key="usuario.id", primary_key=True, ondelete="RESTRICT")
    dia: date = Field(primary_key=True)  # día en Europe/Madrid
    consultas: int  # entre 0 y 20
    tokens_entrada: int = 0
    tokens_salida: int = 0
