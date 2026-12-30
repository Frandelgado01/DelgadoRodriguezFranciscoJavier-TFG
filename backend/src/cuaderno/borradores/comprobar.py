"""Comprobación de las menciones que devuelve el modelo (T-303 de la 006; REQ-62, REQ-65; R62).

Función pura, sin red ni base de datos. Una mención llega al formulario solo si se apoya en la
frase (SC-602):

- su `tipo` es uno de los de R61 y su `fragmento` está en la frase, normalizados los dos:
  minúsculas, sin tildes y con espacios simples, y sin empezar ni acabar a mitad de una palabra o
  de un número («5 litros» no está en «2,5 litros»);
- su `texto` está en su fragmento, y su `cantidad` figura en él en cifra o en letra («2» y «dos»
  valen para 2; «20», no): precisión 2. Cada número da un solo valor, no sus partes: «dos litros y
  medio» vale 2,5, y no 2 ni 0,5; un número en letra que no se sabe leer entero no da ninguno;
- su `fecha` es una fecha ISO que no es posterior a la del día (REQ-65). Si no lo es, o falta, se
  quita y la mención queda con su fragmento y sin fecha (corrección de T-303, 2026-12-30).

Una cantidad que no se apoya en el fragmento (o, en un producto, con más de un número sin contar
los de su nombre) se quita, pero la mención sigue, sin cantidad y con la unidad `otra`, para que la
PWA deje el campo vacío y marcado. La unidad tiene que figurar en el fragmento («5 l» nunca da kg);
la que no figura o no es la del tipo (kg o l en el producto, ha en la superficie) pasa a `otra`
(REQ-65). De lo descartado se devuelve solo cuánto por regla, nunca su texto (R66).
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

# Números en letra que se saben leer (R62). «medio» y «media» son 0,5.
_UNIDADES = {
    "un": 1, "uno": 1, "una": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6,
    "siete": 7, "ocho": 8, "nueve": 9,
}  # fmt: skip
_DIEZ_A_VEINTINUEVE = {
    "diez": 10, "once": 11, "doce": 12, "trece": 13, "catorce": 14, "quince": 15,
    "dieciseis": 16, "diecisiete": 17, "dieciocho": 18, "diecinueve": 19, "veinte": 20,
    "veintiun": 21, "veintiuno": 21, "veintiuna": 21, "veintidos": 22, "veintitres": 23,
    "veinticuatro": 24, "veinticinco": 25, "veintiseis": 26, "veintisiete": 27,
    "veintiocho": 28, "veintinueve": 29,
}  # fmt: skip
_DECENAS = {
    "treinta": 30, "cuarenta": 40, "cincuenta": 50, "sesenta": 60, "setenta": 70,
    "ochenta": 80, "noventa": 90,
}  # fmt: skip
_CENTENAS = {
    "ciento": 100, "doscientos": 200, "trescientos": 300, "cuatrocientos": 400,
    "quinientos": 500, "seiscientos": 600, "setecientos": 700, "ochocientos": 800,
    "novecientos": 900,
}  # fmt: skip
_CENTENAS |= {k[:-2] + "as": v for k, v in _CENTENAS.items() if k.endswith("os")}
# Palabras de número que no se saben leer: el número entero queda sin valor.
_NO_LEIDAS = re.compile(r"cero|mil|millon(es)?|billon(es)?|veinti\w+|dieci\w+|\w+cient[oa]s")
_MEDIO = Decimal("0.5")
_PIEZA = re.compile(r"\d+(?:[.,]\d+)*|[^\W\d_]+")
_CIFRA = re.compile(r"\d+(?:[.,]\d+)?")
# Un punto seguido de exactamente tres cifras separa los miles; la coma es la decimal (R62).
_MILES = re.compile(r"\d+(?:\.\d{3})+(?:,\d+)?")
# «litro y medio» y «kilo y medio», sin número delante, valen 1,5 (R62).
_UNO_Y_MEDIO = frozenset({"litro", "kilo"})
# Una cantidad con «cuarto» o «cuartos» no se lee (R62).
_CUARTOS = frozenset({"cuarto", "cuartos"})
# Palabras con las que la unidad figura en el fragmento (R62; corrección de la unidad y envases).
_EN_EL_FRAGMENTO = {
    "kg": frozenset({"kg", "kilo", "kilos", "kilogramo", "kilogramos"}),
    "l": frozenset({"l", "litro", "litros"}),
    "ha": frozenset({"ha", "hectarea", "hectareas"}),
}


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


def _es_palabra_de_numero(pieza: str) -> bool:
    return (
        pieza in _UNIDADES
        or pieza in _DIEZ_A_VEINTINUEVE
        or pieza in _DECENAS
        or pieza in _CENTENAS
        or pieza == "cien"
        or _NO_LEIDAS.fullmatch(pieza) is not None
    )


def _menor_de_cien(piezas: list[str]) -> int | None:
    """«cinco», «quince», «veintitrés», «treinta y cinco», «veinte y dos»; si no, ninguno."""
    if len(piezas) == 1:
        valor = _UNIDADES.get(piezas[0]) or _DIEZ_A_VEINTINUEVE.get(piezas[0])
        return valor or _DECENAS.get(piezas[0])
    if len(piezas) == 3 and piezas[1] == "y" and piezas[2] in _UNIDADES:
        decena = _DECENAS.get(piezas[0]) or (20 if piezas[0] == "veinte" else None)
        return None if decena is None else decena + _UNIDADES[piezas[2]]
    return None


def _en_letra(piezas: list[str]) -> int | None:
    """El valor de un número en letra de 1 a 999 leído entero; si no se sabe leer, ninguno."""
    if piezas == ["cien"]:
        return 100
    if piezas and piezas[0] in _CENTENAS:
        if len(piezas) == 1:
            return None if piezas[0] == "ciento" else _CENTENAS[piezas[0]]
        resto = _menor_de_cien(piezas[1:])
        return None if resto is None else _CENTENAS[piezas[0]] + resto
    return _menor_de_cien(piezas)


def _y_medio(piezas: list[str], i: int) -> int:
    """Cuántas piezas ocupa «y medio» detrás de un número («2 y medio», «dos litros y medio»)."""
    for salto in (0, 1):
        resto = piezas[i + salto : i + salto + 2]
        if len(resto) == 2 and resto[0] == "y" and resto[1] in ("medio", "media"):
            entre = piezas[i] if salto else ""
            if not (entre == "y" or entre[:1].isdigit() or _es_palabra_de_numero(entre)):
                return salto + 2
    return 0


def _sigue_el_numero(piezas: list[str], i: int) -> bool:
    """La pieza i es parte del número en letra anterior: otra palabra de número o «y» con una."""
    siguiente = piezas[i + 1] if i + 1 < len(piezas) else ""
    pieza = piezas[i] if i < len(piezas) else ""
    return _es_palabra_de_numero(pieza) or (pieza == "y" and _es_palabra_de_numero(siguiente))


def _cifra(pieza: str) -> Decimal | None:
    """«1.000» y «1.000,5»: miles; «1.5» y «2,5»: decimales; otra cosa no se lee."""
    if _MILES.fullmatch(pieza):
        return Decimal(pieza.replace(".", "").replace(",", "."))
    if _CIFRA.fullmatch(pieza):
        return Decimal(pieza.replace(",", "."))
    return None


def numeros(fragmento: str) -> set[Decimal]:
    """Los valores de los números del fragmento que se saben leer (ver `_lecturas`)."""
    return {valor for valor in _lecturas(fragmento) if valor is not None}


def _lecturas(fragmento: str) -> list[Decimal | None]:
    """Un elemento por cada número del fragmento, con su valor o None si no se sabe leer.

    Números, cada uno con un solo valor: en cifra («2», «2,5», «1.000»), en letra
    («dos», «treinta y cinco», «medio») o con «y medio» («dos litros y medio», «2 y medio» y «litro
    y medio»: 2,5 y 1,5). Un número no da el valor de sus partes, el que no se sabe leer entero no
    da ninguno, y con «cuarto» o «cuartos» el fragmento no da ninguno (R62)."""
    piezas = _PIEZA.findall(normalizar(fragmento))
    if _CUARTOS.intersection(piezas):
        return [None]
    valores: list[Decimal | None] = []
    i = 0
    while i < len(piezas):
        pieza = piezas[i]
        valor: Decimal | None = None
        if pieza[0].isdigit():
            fin, valor = i + 1, _cifra(pieza)
        elif pieza in ("medio", "media"):
            fin, valor = i + 1, _MEDIO
        elif _es_palabra_de_numero(pieza):
            fin = i + 1
            while _sigue_el_numero(piezas, fin):
                fin += 1
            entero = _en_letra(piezas[i:fin])
            valor = None if entero is None else Decimal(entero)
        elif pieza in _UNO_Y_MEDIO and piezas[i + 1 : i + 3] == ["y", "medio"]:
            valores.append(Decimal("1.5"))
            i += 3
            continue
        else:
            i += 1
            continue
        medio = _y_medio(piezas, fin) if pieza not in ("medio", "media") else 0
        valores.append(None if valor is None else (valor + _MEDIO if medio else valor).normalize())
        i = fin + medio
    return valores


def _en_bordes(fragmento: str, frase: str) -> bool:
    """El fragmento está en la frase y no empieza ni acaba a mitad de una palabra o de un número
    («5 litros» no está en «2,5 litros»), los dos normalizados (R62)."""
    if not fragmento:
        return False
    dentro: set[int] = set()
    for pieza in _PIEZA.finditer(frase):
        dentro.update(range(pieza.start() + 1, pieza.end()))
    inicio = frase.find(fragmento)
    while inicio != -1:
        if inicio not in dentro and inicio + len(fragmento) not in dentro:
            return True
        inicio = frase.find(fragmento, inicio + 1)
    return False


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


def _cantidad(valor: object, fragmento: str, nombre: str | None) -> Decimal | None:
    """La cantidad, si es uno de los números del fragmento. Con `nombre` (el del producto tal como
    se dice), sus números no cuentan y tiene que quedar uno solo: «2 garrafas de 5 litros» no da
    2, ni 5, ni 10 (R62, decisión del alumno)."""
    if isinstance(valor, bool) or not isinstance(valor, int | float):
        return None
    try:
        cantidad = Decimal(str(valor))
    except InvalidOperation:
        return None
    texto = normalizar(fragmento)
    if nombre is not None:
        texto = texto.replace(normalizar(nombre), " ", 1)
    lecturas = _lecturas(texto)
    if nombre is not None and len(lecturas) != 1:
        return None
    if cantidad <= 0 or cantidad.normalize() not in lecturas:
        return None
    return cantidad.normalize()


def _unidad(dicha: object, tipo: str, fragmento: str) -> str:
    """La unidad del modelo si es la del tipo y figura en el fragmento; si no, «otra» (R62)."""
    if not isinstance(dicha, str) or dicha not in UNIDADES[tipo]:
        return "otra"
    piezas = set(_PIEZA.findall(normalizar(fragmento)))
    return dicha if piezas & _EN_EL_FRAGMENTO[dicha] else "otra"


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
    if not _en_bordes(normalizar(fragmento), frase):
        return None, "fragmento"
    if tipo == "fecha":
        fecha = _fecha(datos.get("fecha"), hoy)
        if fecha is None:
            # Se quita la fecha y queda el fragmento, para que la PWA la deje vacía y marcada.
            return Mencion("fecha", fragmento), "fecha"
        return Mencion("fecha", fragmento, fecha=fecha), None
    texto = None
    if tipo in CON_TEXTO:
        texto = _texto(datos)
        if texto is None or normalizar(texto) not in normalizar(fragmento):
            return None, "texto"
    mencion = Mencion(tipo, fragmento, texto)
    if tipo not in UNIDADES:
        return mencion, None
    if datos.get("cantidad") is None and tipo == "producto":
        return mencion, None
    cantidad = _cantidad(datos.get("cantidad"), fragmento, texto if tipo == "producto" else None)
    if cantidad is None:
        # No desaparece sin avisar: sin cantidad y con la unidad «otra», la PWA deja el campo
        # vacío y marcado (REQ-65).
        return Mencion(tipo, fragmento, texto, unidad="otra"), "cantidad"
    unidad = _unidad(datos.get("unidad"), tipo, fragmento)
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
