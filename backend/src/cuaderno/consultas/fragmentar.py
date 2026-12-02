"""Fragmentación de las unidades del corpus (T-104; REQ-31, REQ-39; research R21).

Un fragmento por artículo, disposición o anexo. Si pasa de 220 palabras se parte por apartados
(«1. », «2. ») o, en los anexos, por sus epígrafes («4.3.1.- », «Parte I…»); si un apartado sigue
siendo mayor, por párrafos, sin solapamiento y sin cortar ningún párrafo. Unir con saltos de línea
los fragmentos de una unidad devuelve su texto completo: el fragmento es lo que se cita (REQ-39).
"""

import re
from dataclasses import dataclass
from datetime import date
from typing import Protocol

from cuaderno.consultas.fuentes import Parrafo, Unidad

LIMITE_PALABRAS = 220

_APARTADO = re.compile(r"^(\d+)\.\s")
_EPIGRAFE = re.compile(r"^(\d+(?:\.\d+)*)\.?-")


@dataclass(frozen=True)
class Fragmento:
    unidad: str
    apartado: str | None
    titulo: str
    texto: str
    fecha_vigencia: date
    url: str | None


def _palabras(parrafos: list[Parrafo]) -> int:
    return sum(len(p.texto.split()) for p in parrafos)


def _etiqueta(parrafo: Parrafo) -> str:
    if (numero := _EPIGRAFE.match(parrafo.texto)) is not None:
        return numero.group(1)
    if (numero := _APARTADO.match(parrafo.texto)) is not None:
        return numero.group(1)
    return parrafo.texto.rstrip(".:")[:80]


def _grupos(unidad: Unidad) -> list[tuple[str | None, list[Parrafo]]]:
    """Apartados o secciones de la unidad, en orden. Lo anterior al primero va sin etiqueta."""
    hay_secciones = any(p.clase == "seccion" for p in unidad.parrafos)

    def empieza(parrafo: Parrafo) -> bool:
        if hay_secciones:
            return parrafo.clase == "seccion"
        return parrafo.clase == "parrafo" and _APARTADO.match(parrafo.texto) is not None

    grupos: list[tuple[str | None, list[Parrafo]]] = []
    for parrafo in unidad.parrafos:
        if empieza(parrafo):
            grupos.append((_etiqueta(parrafo), [parrafo]))
        elif grupos:
            grupos[-1][1].append(parrafo)
        else:
            grupos.append((None, [parrafo]))
    # Un epígrafe sin texto propio («4.3.- …» seguido de «4.3.1.- …») va con la sección siguiente.
    unidos: list[tuple[str | None, list[Parrafo]]] = []
    pendiente: list[Parrafo] = []
    for etiqueta, parrafos in grupos:
        if hay_secciones and len(parrafos) == 1 and parrafos[0].clase == "seccion":
            pendiente += parrafos
            continue
        unidos.append((etiqueta, pendiente + parrafos))
        pendiente = []
    if pendiente:
        unidos.append((_etiqueta(pendiente[0]), pendiente))
    return unidos


def _por_parrafos(parrafos: list[Parrafo], limite: int) -> list[list[Parrafo]]:
    """Párrafos consecutivos hasta el límite; un párrafo mayor queda solo."""
    partes: list[list[Parrafo]] = []
    for parrafo in parrafos:
        if partes and _palabras(partes[-1]) + len(parrafo.texto.split()) <= limite:
            partes[-1].append(parrafo)
        else:
            partes.append([parrafo])
    return partes


def fragmentar(unidad: Unidad, limite: int = LIMITE_PALABRAS) -> list[Fragmento]:
    """Fragmentos literales de la unidad (R21)."""

    def fragmento(apartado: str | None, parrafos: list[Parrafo]) -> Fragmento:
        return Fragmento(
            unidad=unidad.unidad,
            apartado=apartado,
            titulo=unidad.titulo,
            texto="\n".join(p.texto for p in parrafos),
            fecha_vigencia=unidad.fecha_vigencia,
            url=unidad.url,
        )

    parrafos = list(unidad.parrafos)
    if _palabras(parrafos) <= limite:
        return [fragmento(None, parrafos)]
    grupos = _grupos(unidad)
    if len(grupos) == 1 and grupos[0][0] is None:
        return [fragmento(None, parte) for parte in _por_parrafos(parrafos, limite)]
    return [
        fragmento(etiqueta, parte)
        for etiqueta, grupo in grupos
        for parte in ([grupo] if _palabras(grupo) <= limite else _por_parrafos(grupo, limite))
    ]


class _ConTexto(Protocol):
    @property
    def unidad(self) -> str: ...

    @property
    def titulo(self) -> str: ...

    @property
    def texto(self) -> str: ...


def texto_busqueda(norma: str, fragmento: _ConTexto) -> str:
    """Texto con el que se busca: «norma, unidad. título» y el texto literal (R21)."""
    return f"{norma}, {fragmento.unidad}. {fragmento.titulo}\n{fragmento.texto}"
