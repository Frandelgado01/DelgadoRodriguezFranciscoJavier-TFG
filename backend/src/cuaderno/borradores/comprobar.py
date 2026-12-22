"""Comprobación de las menciones que devuelve el modelo (T-303 de la 006; REQ-62, REQ-65; R62).

Función pura, sin red ni base de datos. Una mención llega al formulario solo si se apoya en la
frase (SC-602):

- su `tipo` es uno de los de R61 y su `fragmento` está en la frase, normalizados los dos:
  minúsculas, sin tildes y con espacios simples;
- su `texto` está en su fragmento, y su `cantidad` figura en él en cifra o en letra («2» y «dos»
  valen para 2; «20», no): precisión 2;
- su `fecha` es una fecha ISO que no es posterior a la del día (REQ-65).

Una cantidad que no se apoya en el fragmento se quita, con su unidad, pero la mención sigue si le
queda su valor (el producto sin cantidad). Una unidad que no es la del tipo (kg o l en el producto,
ha en la superficie) pasa a `otra` (REQ-65). De lo descartado se devuelve solo cuánto por regla,
nunca su texto (R66).
"""

import re
import unicodedata
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any, Literal

TipoMencion = Literal["fecha", "parcela", "plaga", "producto", "superficie", "equipo"]
TIPOS: tuple[TipoMencion, ...] = ("fecha", "parcela", "plaga", "producto", "superficie", "equipo")
CON_TEXTO = frozenset({"parcela", "plaga", "producto", "equipo"})
UNIDADES = {"producto": frozenset({"kg", "l"}), "superficie": frozenset({"ha"})}

Regla = Literal["formato", "tipo", "fragmento", "texto", "fecha", "cantidad"]

# Números en letra que puede tener una cantidad dictada; «medio» y «media» son 0,5.
_EN_LETRA = {
    "un": 1, "uno": 1, "una": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6,
    "siete": 7, "ocho": 8, "nueve": 9, "diez": 10, "once": 11, "doce": 12, "trece": 13,
    "catorce": 14, "quince": 15, "dieciseis": 16, "diecisiete": 17, "dieciocho": 18,
    "diecinueve": 19, "veinte": 20, "treinta": 30, "cuarenta": 40, "cincuenta": 50,
    "sesenta": 60, "setenta": 70, "ochenta": 80, "noventa": 90, "cien": 100, "ciento": 100,
}  # fmt: skip
_MEDIO = Decimal("0.5")
_CIFRA = re.compile(r"\d+(?:[.,]\d+)?")
_PALABRA = re.compile(r"[a-z]+")


@dataclass(frozen=True)
class Mencion:
    """Mención comprobada: lo que dice la frase, con el fragmento literal del que sale."""

    tipo: TipoMencion
    fragmento: str
    texto: str | None = None
    fecha: date | None = None
    cantidad: Decimal | None = None
    unidad: str | None = None


@dataclass(frozen=True)
class Comprobacion:
    menciones: tuple[Mencion, ...] = ()
    descartadas: dict[Regla, int] = field(default_factory=dict)
    """Cuántos valores se han descartado por cada regla; nunca su texto (R66)."""


def normalizar(texto: str) -> str:
    """Minúsculas, sin tildes y con espacios simples (R62)."""
    sin_tildes = "".join(
        c for c in unicodedata.normalize("NFD", texto) if not unicodedata.combining(c)
    )
    return " ".join(sin_tildes.lower().split())


def numeros(fragmento: str) -> set[Decimal]:
    """Números del fragmento en cifra («2», «2,5») o en letra («dos», «medio», «dos y medio»)."""
    texto = normalizar(fragmento)
    valores = {Decimal(n.replace(",", ".")) for n in _CIFRA.findall(texto)}
    palabras = _PALABRA.findall(texto)
    for i, palabra in enumerate(palabras):
        if palabra in ("medio", "media"):
            valores.add(_MEDIO)
        valor = _EN_LETRA.get(palabra)
        if valor is None:
            continue
        valores.add(Decimal(valor))
        if palabras[i + 1 : i + 3] in (["y", "medio"], ["y", "media"]):
            valores.add(valor + _MEDIO)
    for cifra in _CIFRA.finditer(texto):
        if texto[cifra.end() :].startswith((" y medio", " y media")):
            valores.add(Decimal(cifra.group().replace(",", ".")) + _MEDIO)
    return {v.normalize() for v in valores}


def _texto(datos: Mapping[str, Any]) -> str | None:
    valor = datos.get("texto")
    return valor if isinstance(valor, str) and valor.strip() else None


def _fecha(valor: object, hoy: date) -> date | None:
    if not isinstance(valor, str):
        return None
    try:
        fecha = date.fromisoformat(valor)
    except ValueError:
        return None
    if len(valor) != 10 or fecha > hoy:
        return None
    return fecha


def _cantidad(valor: object, fragmento: str) -> Decimal | None:
    if isinstance(valor, bool) or not isinstance(valor, int | float):
        return None
    try:
        cantidad = Decimal(str(valor))
    except InvalidOperation:
        return None
    if cantidad <= 0 or cantidad.normalize() not in numeros(fragmento):
        return None
    return cantidad.normalize()


def _una(datos: object, frase: str, hoy: date) -> tuple[Mencion | None, Regla | None]:
    """La mención comprobada (o ninguna) y la regla por la que se ha descartado algo."""
    if not isinstance(datos, Mapping):
        return None, "formato"
    tipo = datos.get("tipo")
    if tipo not in TIPOS:
        return None, "tipo"
    fragmento = datos.get("fragmento")
    if not isinstance(fragmento, str) or not normalizar(fragmento):
        return None, "fragmento"
    if normalizar(fragmento) not in frase:
        return None, "fragmento"
    if tipo == "fecha":
        fecha = _fecha(datos.get("fecha"), hoy)
        if fecha is None:
            return None, "fecha"
        return Mencion("fecha", fragmento, fecha=fecha), None
    texto = None
    if tipo in CON_TEXTO:
        texto = _texto(datos)
        if texto is None or normalizar(texto) not in normalizar(fragmento):
            return None, "texto"
    mencion = Mencion(tipo, fragmento, texto)
    if tipo not in UNIDADES:
        return mencion, None
    if "cantidad" not in datos and tipo == "producto":
        return mencion, None
    cantidad = _cantidad(datos.get("cantidad"), fragmento)
    if cantidad is None:
        # La superficie se queda sin valor; el producto sigue, sin cantidad ni unidad.
        return (None if tipo == "superficie" else mencion), "cantidad"
    unidad = datos.get("unidad")
    unidad = unidad if unidad in UNIDADES[tipo] else "otra"
    return Mencion(tipo, fragmento, texto, cantidad=cantidad, unidad=unidad), None


def comprobar(frase: str, menciones: Sequence[object], hoy: date) -> Comprobacion:
    """Las menciones que se apoyan en la frase, en su orden, y lo descartado por regla."""
    normalizada = normalizar(frase)
    conservadas: list[Mencion] = []
    descartadas: Counter[Regla] = Counter()
    for datos in menciones:
        mencion, regla = _una(datos, normalizada, hoy)
        if mencion is not None:
            conservadas.append(mencion)
        if regla is not None:
            descartadas[regla] += 1
    return Comprobacion(tuple(conservadas), dict(descartadas))
