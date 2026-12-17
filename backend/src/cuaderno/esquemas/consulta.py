"""Esquemas de las consultas normativas (contrato de la 002: Pregunta, Respuesta, Cita,
LimiteAlcanzado, Limite, Norma; REQ-30 a REQ-39, REQ-42).

Nada de esto se guarda: la pregunta y la respuesta solo viajan en la petición (REQ-35).
"""

from datetime import date, datetime
from typing import Literal

from pydantic import Field, field_validator

from cuaderno.esquemas.base import DatoNoValido, Esquema

MAXIMO_PREGUNTA = 500


class Pregunta(Esquema):
    pregunta: str = Field(min_length=1, max_length=MAXIMO_PREGUNTA)

    @field_validator("pregunta")
    @classmethod
    def _no_en_blanco(cls, valor: str) -> str:
        if not valor.strip():
            raise DatoNoValido("Escribe tu pregunta.", "REQ-30")
        return valor


class Bloque(Esquema):
    texto: str
    citas: list[int] = Field(description="Posiciones en `citas`")


class Cita(Esquema):
    norma: str
    unidad: str
    apartado: str | None
    extracto: str = Field(description="Literal, dentro de `texto`")
    texto: str = Field(description="Fragmento literal completo")
    fecha_actualizacion: date
    organismo: str
    url_oficial: str


class Respuesta(Esquema):
    estado: Literal["respondida", "parcial", "sin_respaldo", "fuera_de_ambito"]
    bloques: list[Bloque]
    citas: list[Cita]
    aviso: str = Field(description="Carácter informativo y fuente de los textos (REQ-33)")
    restantes: int = Field(ge=0, le=20)


class LimiteAlcanzado(Esquema):
    mensaje: str
    disponible_en: datetime


class Limite(Esquema):
    usadas: int = Field(ge=0)
    maximo: Literal[20] = 20


class Norma(Esquema):
    id: str
    titulo_corto: str
    titulo: str
    ambito: Literal["europeo", "estatal", "autonomico"]
    organismo: str
    url_oficial: str
    fecha_actualizacion: date
    nota_cobertura: str | None
