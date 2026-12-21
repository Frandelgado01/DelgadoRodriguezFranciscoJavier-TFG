"""Une los pasos de una consulta (T-122; REQ-30 a REQ-39; research R23 a R26).

1. Reserva la consulta en el límite diario (REQ-36); sin cupo, `LimiteAlcanzado`.
2. Busca los fragmentos (R23) y pide la respuesta al modelo (R24). Si algo falla, devuelve el cupo
   y lanza `NoDisponible` (REQ-37).
3. Suma los tokens al consumo y valida la respuesta (R25).

Una pregunta desde un aviso de la 008 (R86) trae además sus propias fuentes: van primero entre los
resultados de búsqueda, citables como los demás, y sus «normas» (el listado del MAPA) dan la fecha y
el organismo de sus citas.

No guarda ni registra la pregunta ni la respuesta (REQ-35); de una pregunta desde un aviso que se
queda sin respuesta registra solo el motivo (REQ-88 de la 008). No toca las tablas del cuaderno
(REQ-38): solo escribe en `consumo_consulta`.
"""

import logging
import uuid
from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import datetime

from sqlalchemy import case
from sqlmodel import Session, col, select

from cuaderno.consultas import limite
from cuaderno.consultas.buscar import Resultado, buscar
from cuaderno.consultas.codificador import Codificador
from cuaderno.consultas.generar import ClienteClaude, Generacion, NoDisponible, generar
from cuaderno.consultas.validar import Bloque, RespuestaValidada, validar
from cuaderno.modelos.corpus import Norma

# El registro de uvicorn, que sale en `docker compose logs api`.
registro = logging.getLogger("uvicorn.error")

_ORDEN_AMBITO = case(
    {"europeo": 0, "estatal": 1, "autonomico": 2}, value=col(Norma.ambito), else_=3
)


@dataclass(frozen=True)
class Contexto:
    """Fuentes que se añaden a las de la búsqueda (preguntas desde un aviso de la 008)."""

    fragmentos: Sequence[Resultado] = ()
    normas: Sequence[Norma] = ()
    admitidos: Sequence[str] = ()
    """Valores que calcula el servidor y que la respuesta puede dar sin cita (REQ-88)."""
    sin_respuesta: str | None = None
    """Lo que se dice si no hay respuesta que mostrar, en vez de los mensajes de la 002."""


@dataclass(frozen=True)
class Consulta:
    respuesta: RespuestaValidada
    normas: dict[str, Norma]
    """Normas del corpus por id, para la fecha y el organismo de cada cita."""
    aviso: str
    restantes: int


def normas(s: Session) -> list[Norma]:
    """Normas incluidas: europeas, estatales y autonómicas, y en cada grupo por título."""
    return list(s.exec(select(Norma).order_by(_ORDEN_AMBITO, col(Norma.titulo_corto))).all())


def aviso(fuentes: Sequence[Norma], aparte: Sequence[Norma] = ()) -> str:
    """Carácter informativo y fuente de los textos con su última actualización (REQ-33).

    `aparte`: fuentes que no son normativa (el listado del MAPA en las preguntas de la 008), cada
    una con su propia fecha (REQ-88).
    """
    texto = (
        "Respuesta informativa: no sustituye al asesoramiento de un técnico. Los textos "
        "consolidados son meramente informativos y no tienen valor jurídico."
    )
    if not fuentes:
        return texto
    organismos = list(dict.fromkeys(n.organismo for n in fuentes))
    lista = (
        organismos[0]
        if len(organismos) == 1
        else ", ".join(organismos[:-1]) + " y " + organismos[-1]
    )
    fecha = max(n.fecha_actualizacion for n in fuentes)
    texto = f"{texto} Fuente de los textos: {lista} (actualizados el {fecha:%d/%m/%Y})."
    for n in aparte:
        texto += f" {n.titulo_corto}: {n.organismo}, del {n.fecha_actualizacion:%d/%m/%Y}."
    return texto


def _redactar(
    s: Session,
    pregunta: str,
    codificador: Codificador | None,
    cliente: ClienteClaude | None,
    contexto: Contexto,
) -> tuple[list[Resultado], Generacion]:
    if codificador is None or cliente is None:
        raise NoDisponible("Falta el modelo de búsqueda o la clave de la API")
    try:
        fragmentos = buscar(s.connection(), codificador, pregunta)
    except Exception as error:  # cualquier fallo de la búsqueda se informa igual (REQ-37)
        s.rollback()
        raise NoDisponible(type(error).__name__) from error
    propios = {f.fragmento_id for f in contexto.fragmentos}
    fragmentos = [*contexto.fragmentos, *(f for f in fragmentos if f.fragmento_id not in propios)]
    return fragmentos, generar(cliente, pregunta, fragmentos)


def responder(
    s: Session,
    usuario_id: uuid.UUID,
    pregunta: str,
    ahora: datetime,
    codificador: Codificador | None,
    cliente: ClienteClaude | None,
    contexto: Contexto = Contexto(),  # noqa: B008  (inmutable)
) -> Consulta:
    dia = limite.reservar(s, usuario_id, ahora)
    try:
        fragmentos, generacion = _redactar(s, pregunta, codificador, cliente, contexto)
    except NoDisponible:
        limite.devolver(s, usuario_id, dia)
        raise
    limite.anotar_tokens(s, usuario_id, dia, generacion.tokens_entrada, generacion.tokens_salida)
    respuesta = validar(generacion.bloques, fragmentos, contexto.admitidos)
    if contexto.sin_respuesta and respuesta.estado in ("sin_respaldo", "fuera_de_ambito"):
        registro.info("Pregunta desde un aviso sin respuesta: %s", respuesta.motivo)
        respuesta = replace(respuesta, bloques=(Bloque(contexto.sin_respuesta),))
    todas = normas(s)
    por_id = {n.id: n for n in [*todas, *contexto.normas]}
    citadas = {c.fragmento.norma_id for c in respuesta.citas}
    # Sin ninguna cita de la normativa, la fuente es todo el corpus en que se ha buscado.
    fuentes = [n for n in todas if n.id in citadas] or todas
    aparte = [n for n in contexto.normas if not citadas or n.id in citadas]
    restantes = limite.MAXIMO - limite.usadas(s, usuario_id, dia)
    return Consulta(respuesta, por_id, aviso(fuentes, aparte), max(restantes, 0))
