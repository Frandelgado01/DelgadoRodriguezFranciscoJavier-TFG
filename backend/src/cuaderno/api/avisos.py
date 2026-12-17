"""Rutas de los avisos (contrato de la 008: /avisos*; REQ-80, REQ-86, REQ-87; research R84).

Los avisos se calculan en cada petición y no se guardan (R83); comprobar un borrador no guarda
nada ni cuenta para el límite de consultas de la 002.
"""

import uuid
from datetime import date

from fastapi import APIRouter

from cuaderno import modelos
from cuaderno.api.comun import NO_ENCONTRADO, VALIDACION, ExplotacionActual, RelojAPI, SesionBD
from cuaderno.avisos import servicio
from cuaderno.config import ZONA_HORARIA
from cuaderno.esquemas.aviso import AvisosTratamiento, Borrador, ListaAvisos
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
