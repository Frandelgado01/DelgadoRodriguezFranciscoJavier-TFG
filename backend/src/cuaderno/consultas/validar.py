"""Validación de la respuesta del modelo (T-116; REQ-31, REQ-32, REQ-34, REQ-39; research R25).

Funciones puras. El orden de R25:

1. La respuesta empieza con `ESTADO: RESPONDIDA`, `PARCIAL`, `SIN_RESPALDO` o `FUERA_DE_AMBITO`; se
   interpreta y se quita. Si falta o no es válida, cuenta como `SIN_RESPALDO`.
2. Con `SIN_RESPALDO` o `FUERA_DE_AMBITO` no se muestra el texto del modelo, sino un mensaje fijo.
3. Con `RESPONDIDA` o `PARCIAL`, si no hay ninguna cita válida → `SIN_RESPALDO`.
4. Si un bloque sin cita contiene una cantidad, se descarta toda la respuesta. Las palabras de
   tiempo sin cantidad («ese plazo corre…») no cuentan.

Las preguntas desde un aviso de la 008 traen valores admitidos (REQ-88): los que ha calculado el
servidor, que no cuentan como cantidad si están enteros y con su unidad.

Además, una cita cuyo texto no coincide con el fragmento guardado descarta la respuesta (H2-2). El
extracto, la norma y la unidad salen siempre del fragmento guardado, no de lo que escribe el modelo.
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

from cuaderno.consultas.buscar import Resultado

Estado = Literal["respondida", "parcial", "sin_respaldo", "fuera_de_ambito"]

# Por qué no hay respuesta que mostrar: abstención del modelo o regla que la descarta.
Motivo = Literal[
    "abstencion_sin_respaldo",
    "abstencion_fuera_de_ambito",
    "sin_estado",
    "cantidad_sin_cita",
    "cita_no_valida",
    "sin_citas",
]

MENSAJE_SIN_RESPALDO = (
    "No lo he encontrado en la normativa incluida en el servicio, así que no puedo darte una "
    "respuesta. Consulta el texto oficial o a tu asesor."
)
MENSAJE_FUERA_DE_AMBITO = (
    "Solo respondo dudas sobre la normativa europea aplicable, la estatal y la de Castilla-La "
    "Mancha incluida en el servicio. No recomiendo productos ni cantidades ni identifico plagas o "
    "enfermedades: para eso consulta a tu asesor."
)

_MARCADOR = re.compile(r"\A\s*ESTADO:[ \t]*([A-Z_]+)[ \t]*(?:\r?\n|\Z)")
_ESTADOS: dict[str, Estado] = {
    "RESPONDIDA": "respondida",
    "PARCIAL": "parcial",
    "SIN_RESPALDO": "sin_respaldo",
    "FUERA_DE_AMBITO": "fuera_de_ambito",
}
# Cantidades (R25, regla 4). «Un», «uno» y «una» solos no cuentan: suelen ser artículos.
_CARDINALES = (
    "cero dos tres cuatro cinco seis siete ocho nueve diez once doce trece catorce quince "
    "diecis[ée]is diecisiete dieciocho diecinueve veinte veinti(?:uno|una|ún|un) veintid[óo]s "
    "veintitr[ée]s veinticuatro veinticinco veintis[ée]is veintisiete veintiocho veintinueve "
    "treinta cuarenta cincuenta sesenta setenta ochenta noventa cien ciento cient[oa]s "
    "(?:dos|tres|cuatro|seis|ocho)cient[oa]s quinient[oa]s setecient[oa]s novecient[oa]s "
    "mil miles mill[óo]n millones medi[oa] mitad doble triple"
)
_ORDINALES = (
    "primer(?:[oa]s?)? segund[oa]s? tercer(?:[oa]s?)? cuart[oa]s? quint[oa]s? sext[oa]s? "
    "s[ée]ptim[oa]s? octav[oa]s? noven[oa]s? d[ée]cim[oa]s?"
)
_UNIDADES_DE_TIEMPO = "minutos? horas? d[íi]as? semanas? mes(?:es)? a[ñn]os?"
_PERIODOS = (
    "(?:anual|mensual|semestral|trimestral|quincenal|semanal)(?:es|mente)? diari[oa]s? diariamente "
    "semestres? trimestres? quincenas? bienios? trienios? d[ée]cadas?"
)


def _alternativas(palabras: str) -> str:
    return "(?:" + "|".join(palabras.split()) + ")"


_UNIDAD = _alternativas(_UNIDADES_DE_TIEMPO)
_CANTIDAD = re.compile(
    r"\d"
    rf"|\b{_alternativas(_CARDINALES)}\b"
    rf"|\b(?:una?(?:\s+(?:sol[oa]|[úu]nic[oa]))?|{_alternativas(_ORDINALES)})\s+{_UNIDAD}\b"
    rf"|\b{_alternativas(_PERIODOS)}\b"
    # Frecuencias: «cada mes», «todos los años», «una vez al año».
    rf"|\b(?:cada|todos\s+los|todas\s+las)\s+{_UNIDAD}\b"
    rf"|\b(?:vez|veces)\s+(?:al|a\s+la|por)\s+{_UNIDAD}\b"
    r"|\bun\s+par\s+de\b"
    r"|\b(?:al|el)\s+d[íi]a\s+siguiente\b|\bmismo\s+d[íi]a\b",
    re.IGNORECASE,
)
# Contienen «diario» o «medio», pero no dan ningún dato. «Diario Oficial» solo con mayúsculas,
# para no confundirlo con el adjetivo («un control diario oficial»).
_EXCEPCIONES = re.compile(
    r"\bDiario\s+Oficial\b|(?i:\bmedio\s+ambiente\b)|(?i:\bpor\s+medio\s+de\b)"
)
_ESPACIOS = re.compile(r"\s+")


@dataclass(frozen=True)
class Parte:
    """Unidad mínima que se puede citar: una línea con texto del fragmento y su posición."""

    inicio: int
    fin: int
    texto: str


@dataclass(frozen=True)
class CitaModelo:
    """Cita de la API: el resultado (fragmento) citado y el rango de sus partes, `[inicio, fin)`."""

    resultado: int
    inicio: int
    fin: int
    texto_citado: str


@dataclass(frozen=True)
class BloqueModelo:
    texto: str
    citas: tuple[CitaModelo, ...] = ()


@dataclass(frozen=True)
class Bloque:
    texto: str
    citas: tuple[int, ...] = ()
    """Posiciones en `RespuestaValidada.citas`."""


@dataclass(frozen=True)
class CitaValidada:
    fragmento: Resultado
    extracto: str
    """Literal, dentro de `fragmento.texto`."""


@dataclass(frozen=True)
class RespuestaValidada:
    estado: Estado
    bloques: tuple[Bloque, ...]
    citas: tuple[CitaValidada, ...] = ()
    motivo: Motivo | None = None
    """Solo si no hay respuesta. No sale en la API."""


class _SinRespaldo(Exception):
    def __init__(self, motivo: Motivo) -> None:
        super().__init__(motivo)
        self.motivo = motivo


def partes(texto: str) -> list[Parte]:
    """Las líneas con texto del fragmento, en orden, con su posición en él."""
    resultado = []
    posicion = 0
    for linea in texto.split("\n"):
        if linea.strip():
            resultado.append(Parte(posicion, posicion + len(linea), linea))
        posicion += len(linea) + 1
    return resultado


def _sin_admitidos(texto: str, admitidos: Sequence[str]) -> str:
    """Quita los valores admitidos: ni parte de otro número, ni con otra unidad detrás."""
    if not admitidos:
        return texto
    valores = "|".join(
        r"\s+".join(map(re.escape, v.split())) for v in sorted(admitidos, key=len, reverse=True)
    )
    return re.sub(
        rf"(?<![\w,./-])(?:{valores})(?![\w/-]|[,.]\d|\s*(?:%|(?:[kmc]?[gl]|{_UNIDAD})\b))",
        "|",
        texto,
        flags=re.IGNORECASE,
    )


def contiene_cifra_o_plazo(texto: str, admitidos: Sequence[str] = ()) -> bool:
    """Si el texto tiene una cantidad: un número, en cifra o en letra, o un periodo (R25).

    Los valores `admitidos` no cuentan (REQ-88 de la 008).
    """
    texto = _sin_admitidos(texto, admitidos)
    # Se cambian por un signo, y no por nada, para no unir las palabras de los lados.
    return _CANTIDAD.search(_EXCEPCIONES.sub("|", texto)) is not None


def _fija(estado: Estado, motivo: Motivo) -> RespuestaValidada:
    mensaje = MENSAJE_FUERA_DE_AMBITO if estado == "fuera_de_ambito" else MENSAJE_SIN_RESPALDO
    return RespuestaValidada(estado=estado, bloques=(Bloque(mensaje),), motivo=motivo)


def _normalizar(texto: str) -> str:
    return _ESPACIOS.sub("", texto)


def _extracto(cita: CitaModelo, fragmentos: Sequence[Resultado]) -> CitaValidada:
    if not 0 <= cita.resultado < len(fragmentos):
        raise _SinRespaldo("cita_no_valida")
    fragmento = fragmentos[cita.resultado]
    lista = partes(fragmento.texto)
    if not 0 <= cita.inicio < cita.fin <= len(lista):
        raise _SinRespaldo("cita_no_valida")
    citadas = lista[cita.inicio : cita.fin]
    # La API devuelve las partes citadas unidas; se comparan sin tener en cuenta los espacios.
    if _normalizar(cita.texto_citado) != _normalizar("".join(p.texto for p in citadas)):
        raise _SinRespaldo("cita_no_valida")
    return CitaValidada(fragmento, fragmento.texto[citadas[0].inicio : citadas[-1].fin])


def validar(
    bloques: Sequence[BloqueModelo],
    fragmentos: Sequence[Resultado],
    admitidos: Sequence[str] = (),
) -> RespuestaValidada:
    """Estado, bloques y citas que se pueden mostrar, o el mensaje fijo que corresponda (R25)."""
    if not bloques:
        return _fija("sin_respaldo", "sin_estado")
    marcador = _MARCADOR.match(bloques[0].texto)
    estado = _ESTADOS.get(marcador.group(1)) if marcador else None
    if estado is None or marcador is None:
        return _fija("sin_respaldo", "sin_estado")
    if estado == "sin_respaldo":
        return _fija(estado, "abstencion_sin_respaldo")
    if estado == "fuera_de_ambito":
        return _fija(estado, "abstencion_fuera_de_ambito")

    primero = BloqueModelo(bloques[0].texto[marcador.end() :].lstrip(), bloques[0].citas)
    citas: list[CitaValidada] = []
    claves: dict[tuple[int, int, int], int] = {}
    resultado: list[Bloque] = []
    try:
        for bloque in [primero, *bloques[1:]]:
            if not bloque.citas:
                if contiene_cifra_o_plazo(bloque.texto, admitidos):
                    raise _SinRespaldo("cantidad_sin_cita")
                if bloque.texto:
                    resultado.append(Bloque(bloque.texto))
                continue
            posiciones: list[int] = []
            for cita in bloque.citas:
                validada = _extracto(cita, fragmentos)  # cada cita se comprueba, aunque se repita
                clave = (cita.resultado, cita.inicio, cita.fin)
                if clave not in claves:
                    claves[clave] = len(citas)
                    citas.append(validada)
                if claves[clave] not in posiciones:
                    posiciones.append(claves[clave])
            resultado.append(Bloque(bloque.texto, tuple(posiciones)))
    except _SinRespaldo as error:
        return _fija("sin_respaldo", error.motivo)
    if not citas:
        return _fija("sin_respaldo", "sin_citas")
    return RespuestaValidada(estado=estado, bloques=tuple(resultado), citas=tuple(citas))
