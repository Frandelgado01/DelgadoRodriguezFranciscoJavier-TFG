"""Modelos de las tablas (data-model.md).

Importar este paquete registra todas las tablas en `SQLModel.metadata` (Alembic y las pruebas).
"""

from cuaderno.modelos.consumo import ConsumoConsulta
from cuaderno.modelos.corpus import Fragmento, Norma
from cuaderno.modelos.cuentas import (
    Explotacion,
    IntentoAcceso,
    Sesion,
    TokenRestablecimiento,
    Usuario,
)
from cuaderno.modelos.equipo import Equipo
from cuaderno.modelos.parcela import Parcela
from cuaderno.modelos.persona import Persona
from cuaderno.modelos.producto import Producto
from cuaderno.modelos.producto_autorizado import ProductoAutorizado, UsoAutorizado
from cuaderno.modelos.tratamiento import (
    Cambio,
    Tratamiento,
    TratamientoParcela,
    TratamientoProducto,
)

__all__ = [
    "Cambio",
    "ConsumoConsulta",
    "Equipo",
    "Explotacion",
    "Fragmento",
    "IntentoAcceso",
    "Norma",
    "Parcela",
    "Persona",
    "Producto",
    "ProductoAutorizado",
    "Sesion",
    "TokenRestablecimiento",
    "Tratamiento",
    "TratamientoParcela",
    "TratamientoProducto",
    "UsoAutorizado",
    "Usuario",
]
