"""Esquemas de los catálogos del listado (contrato de la 008: /catalogo/*; REQ-91; research R87)."""

from cuaderno.esquemas.base import Esquema


class Codigo(Esquema):
    """Cultivo o plaga del listado, con su código y su nombre literal."""

    codigo: str
    nombre: str


class ProductoCatalogo(Esquema):
    """Producto del listado, para proponer el nombre oficial y el estado al dar de alta uno."""

    numero_registro: str
    nombre: str
    estado: str


class UsoExplotacion(Esquema):
    """Par cultivo–plaga autorizado de un producto de la explotación (con el número del listado)."""

    numero_registro: str
    codigo_cultivo: str
    codigo_plaga: str
