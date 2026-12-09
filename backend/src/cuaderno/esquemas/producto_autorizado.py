"""Esquemas de productos autorizados (contrato de la 002: ProductoAutorizado, ProductoConCultivos,
UsoAutorizado; REQ-40, REQ-41).

Los textos son los literales del listado del MAPA. `consultar_etiqueta` no interpreta el plazo:
solo dice si es algo más que un número, para remitir a la etiqueta (H3-3).
"""

import re
from datetime import date

from cuaderno.esquemas.base import Esquema

_SOLO_NUMERO = re.compile(r"\s*\d+\s*")


def consultar_etiqueta(plazo: str) -> bool:
    """Verdadero si el plazo literal no es solo un número de días (vacío incluido)."""
    return _SOLO_NUMERO.fullmatch(plazo) is None


class ProductoAutorizado(Esquema):
    numero_registro: str
    nombre: str
    titular: str | None
    formulado: str | None
    estado: str
    fecha_caducidad: date | None
    caducado: bool
    fecha_listado: date


class Cultivo(Esquema):
    codigo: str
    nombre: str


class ProductoConCultivos(ProductoAutorizado):
    condicionamiento: str | None
    cultivos: list[Cultivo]


class UsoAutorizado(Esquema):
    cultivo: str
    agente: str | None
    plazo_seguridad: str
    consultar_etiqueta: bool
    condicionamiento: str | None
    sistema_cultivo: str | None
    ambito: str | None
    tipo_usuario: str | None
