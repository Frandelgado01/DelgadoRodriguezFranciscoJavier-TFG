"""Rutas de los avisos (contrato de la 008: /avisos*; REQ-80, REQ-86, REQ-87; research R84).

Los avisos se calculan en cada petición y no se guardan (R83); comprobar un borrador no guarda
nada ni cuenta para el límite de consultas de la 002.
"""

import uuid
from datetime import date

from fastapi import APIRouter, HTTPException, status

from cuaderno import modelos
from cuaderno.api.comun import NO_ENCONTRADO, VALIDACION, ExplotacionActual, RelojAPI, SesionBD
from cuaderno.api.consultas import (
    LIMITE_Y_FALLOS,
    ClienteClaude_,
    UsuarioActual,
    atender,
)
from cuaderno.avisos import servicio
from cuaderno.config import ZONA_HORARIA
from cuaderno.esquemas.aviso import AvisosTratamiento, Borrador, ListaAvisos, PreguntaAviso
from cuaderno.esquemas.consulta import Respuesta
from cuaderno.servicios.sesiones import buscar_en_explotacion
from cuaderno.servicios.tratamientos import validar_borrador

router = APIRouter(tags=["avisos"])


def _hoy(reloj: RelojAPI) -> date:
    return reloj.ahora().astimezone(ZONA_HORARIA).date()


@router.post(
    "/avisos/comprobar",
    summary="Comprobar un borrador sin guardarlo (REQ-80 a REQ-86; R84)",
    description="Mismos datos que POST /tratamientos (el id y registradoEn son opcionales). No "
    "guarda nada ni cuenta para el límite. Lo usan el formulario al pulsar «Guardar» y la 006.",
    responses={422: VALIDACION},
)
def comprobar_borrador(
    borrador: Borrador, s: SesionBD, explotacion: ExplotacionActual, reloj: RelojAPI
) -> ListaAvisos:
    validar_borrador(s, borrador, explotacion.id, reloj.ahora())
    return servicio.comprobar(s, borrador, explotacion.id, _hoy(reloj))


@router.get(
    "/tratamientos/{id}/avisos",
    summary="Avisos de un tratamiento guardado (REQ-80, REQ-87)",
    responses={404: NO_ENCONTRADO},
)
def avisos_de_tratamiento(
    id: uuid.UUID, s: SesionBD, explotacion: ExplotacionActual, reloj: RelojAPI
) -> AvisosTratamiento:
    buscar_en_explotacion(s, modelos.Tratamiento, id, explotacion.id)
    return servicio.de_tratamiento(s, id, explotacion.id, _hoy(reloj))


@router.get("/avisos", summary="Avisos abiertos de la explotación, por tratamiento (REQ-80)")
def avisos_de_la_explotacion(
    s: SesionBD, explotacion: ExplotacionActual, reloj: RelojAPI
) -> list[AvisosTratamiento]:
    return servicio.de_explotacion(s, explotacion.id, _hoy(reloj))


AVISO_QUE_YA_NO_ESTA = (
    "Este aviso ya no está: puede que se haya corregido su causa. Vuelve a abrir el cuaderno."
)


@router.post(
    "/avisos/pregunta",
    response_model=Respuesta,
    summary="Preguntar al asistente por un aviso (REQ-88; R86)",
    description="Responde como POST /consultas de la 002 y cuenta para el mismo límite. Solo salen "
    "del servidor el producto, el cultivo, la plaga, la fecha, la dosis, el aviso y sus fuentes, "
    "sin el condicionamiento de los usos. No busca en el corpus: el asistente solo recibe las "
    "fuentes de ese aviso.",
    responses={404: NO_ENCONTRADO, 422: VALIDACION, **LIMITE_Y_FALLOS},
)
def preguntar_por_un_aviso(
    datos: PreguntaAviso,
    usuario: UsuarioActual,
    explotacion: ExplotacionActual,
    s: SesionBD,
    reloj: RelojAPI,
    cliente: ClienteClaude_,
) -> object:
    buscar_en_explotacion(s, modelos.Tratamiento, datos.tratamiento_id, explotacion.id)
    preparada = servicio.para_preguntar(
        s,
        datos.tratamiento_id,
        explotacion.id,
        _hoy(reloj),
        datos.tipo,
        datos.parcela_id,
        datos.numero_registro,
    )
    if preparada is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, AVISO_QUE_YA_NO_ESTA)
    return atender(s, usuario, preparada.pregunta, reloj, None, cliente, preparada.contexto)
