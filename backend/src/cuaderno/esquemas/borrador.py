"""Esquemas del borrador desde una frase (contrato de la 006: Frase, Extraccion, Mencion; REQ-60 a
REQ-62, REQ-65, REQ-66).

Nada de esto se guarda: la frase y las menciones solo viajan en la petición (REQ-61). Los campos que
una mención no tiene no se envían (el contrato no los admite nulos).
"""

from datetime import date
from typing import Literal

from pydantic import Field, field_validator

from cuaderno.esquemas.base import DatoNoValido, Esquema

MAXIMO_FRASE = 500


class Frase(Esquema):
    frase: str = Field(min_length=1, max_length=MAXIMO_FRASE)

    @field_validator("frase")
    @classmethod
    def _no_en_blanco(cls, valor: str) -> str:
        if not valor.strip():
            raise DatoNoValido("Escribe cómo fue el tratamiento.", "REQ-60")
        return valor


class Mencion(Esquema):
    tipo: Literal["fecha", "parcela", "plaga", "producto", "superficie", "equipo"]
    fragmento: str = Field(description="Texto literal de la frase del que sale la mención (R62)")
    texto: str | None = Field(
        None, description="Parcela, plaga, producto o equipo tal como se dice"
    )
    fecha: date | None = Field(
        None,
        description="Solo en el tipo fecha; nunca posterior a hoy. Una mención de fecha sin ella "
        "es una fecha futura o no reconocida (REQ-65)",
    )
    cantidad: float | None = Field(None, gt=0, description="Cantidad de producto o superficie")
    unidad: Literal["kg", "l", "ha", "otra"] | None = Field(
        None,
        description="Unidad que figura en el fragmento; «otra» si no es kg, l ni ha o no figura. "
        "Con «otra» y sin cantidad, la cantidad de la frase no se ha podido leer (REQ-65)",
    )


class Extraccion(Esquema):
    hoy: date = Field(description="Fecha del día usada para las fechas relativas")
    menciones: list[Mencion]
    consultas_restantes: int = Field(ge=0)
