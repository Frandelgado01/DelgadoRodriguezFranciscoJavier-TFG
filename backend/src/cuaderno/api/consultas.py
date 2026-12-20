"""Rutas de las consultas normativas (contrato de la 002: /consultas*, /normas; REQ-30 a REQ-39,
REQ-42).

La pregunta y la respuesta no se guardan ni se escriben en los registros (REQ-35). El codificador y
el cliente de Claude son dependencias: las pruebas los sustituyen por dobles y nunca llaman a la
API. La clave se lee de `CUADERNO_CLAVE_ANTHROPIC` (R26); sin ella, 503. El modelo de búsqueda se
carga al arrancar, en segundo plano (R22, T-140); mientras carga, 503 sin contar.
"""

import os
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import JSONResponse

from cuaderno import modelos
from cuaderno.api.comun import VALIDACION, RelojAPI, SesionBD
from cuaderno.consultas import limite
from cuaderno.consultas.carga import CargaCodificador, Estado
from cuaderno.consultas.codificador import Codificador, ModeloNoValido, cargar_e5
from cuaderno.consultas.generar import ClienteClaude, NoDisponible, crear_cliente
from cuaderno.consultas.servicio import Consulta, Contexto, normas, responder
from cuaderno.esquemas.base import Mensaje
from cuaderno.esquemas.consulta import (
    Bloque,
    Cita,
    Limite,
    LimiteAlcanzado,
    Norma,
    Pregunta,
    Respuesta,
)
from cuaderno.servicios.sesiones import usuario_actual

router = APIRouter(tags=["consultas"])

MENSAJE_NO_DISPONIBLE = (
    "Ahora mismo no se puede preparar la respuesta. Inténtalo de nuevo dentro de un rato."
)
MENSAJE_PREPARANDO = "El asistente se está preparando. Vuelve a intentarlo en un minuto."
MENSAJE_LIMITE = (
    "Has llegado al máximo de consultas de hoy. Podrás volver a preguntar a partir de la "
    "medianoche, hora peninsular."
)
_NO_AUTENTICADO: dict[str, Any] = {"model": Mensaje, "description": "Sin sesión"}

UsuarioActual = Annotated[modelos.Usuario, Depends(usuario_actual)]
LIMITE_Y_FALLOS: dict[int | str, dict[str, Any]] = {
    429: {"model": LimiteAlcanzado, "description": "Se ha llegado al límite diario (REQ-36)"},
    503: {
        "model": Mensaje,
        "description": "No se ha podido buscar o redactar la respuesta; se puede reintentar "
        "(REQ-37)",
    },
}


def cargar_modelo() -> Codificador:
    """El codificador e5 de `CUADERNO_MODELO`, con sus huellas comprobadas (R22)."""
    directorio = os.environ.get("CUADERNO_MODELO")
    if not directorio:
        raise ModeloNoValido("CUADERNO_MODELO no está definida")
    return cargar_e5(Path(directorio))


carga = CargaCodificador(cargar_modelo)
"""La inicia el arranque de la aplicación (`cuaderno.main`)."""


def obtener_codificador() -> Codificador | None:
    """El codificador si está listo; None sin modelo. Mientras carga, 503 sin contar (REQ-37)."""
    if carga.estado == Estado.CARGANDO:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, MENSAJE_PREPARANDO)
    return carga.codificador


@lru_cache(maxsize=1)
def _cliente(clave: str) -> ClienteClaude:
    return crear_cliente(clave)


def obtener_cliente_claude() -> ClienteClaude | None:
    """Cliente de la API con la clave de `.env`; None si no hay clave."""
    try:
        return _cliente(os.environ.get("CUADERNO_CLAVE_ANTHROPIC", ""))
    except NoDisponible:
        return None


def _respuesta(consulta: Consulta) -> Respuesta:
    citas = []
    for cita in consulta.respuesta.citas:
        fragmento = cita.fragmento
        norma = consulta.normas[fragmento.norma_id]
        citas.append(
            Cita(
                norma=fragmento.titulo_corto,
                unidad=fragmento.unidad,
                apartado=fragmento.apartado,
                extracto=cita.extracto,
                texto=fragmento.texto,
                fecha_actualizacion=norma.fecha_actualizacion,
                organismo=norma.organismo,
                url_oficial=fragmento.url,
            )
        )
    return Respuesta(
        estado=consulta.respuesta.estado,
        bloques=[Bloque(texto=b.texto, citas=list(b.citas)) for b in consulta.respuesta.bloques],
        citas=citas,
        aviso=consulta.aviso,
        restantes=consulta.restantes,
    )


@router.post(
    "/consultas",
    response_model=Respuesta,
    summary="Preguntar una duda normativa (REQ-30 a REQ-39)",
    description="Cuenta para el límite diario, salvo si responde 422 o 503 (también mientras se "
    "carga el modelo de búsqueda, al arrancar). Las respuestas sin "
    "cita válida, o con cifras sin cita, no se devuelven; en su lugar, estado sin_respaldo.",
    responses={
        401: _NO_AUTENTICADO,
        422: VALIDACION,
        **LIMITE_Y_FALLOS,
    },
)
def preguntar(
    datos: Pregunta,
    usuario: UsuarioActual,
    s: SesionBD,
    reloj: RelojAPI,
    codificador: Annotated[Codificador | None, Depends(obtener_codificador)],
    cliente: Annotated[ClienteClaude | None, Depends(obtener_cliente_claude)],
) -> Any:
    return atender(s, usuario, datos.pregunta, reloj, codificador, cliente)


Codificador_ = Annotated[Codificador | None, Depends(obtener_codificador)]
ClienteClaude_ = Annotated[ClienteClaude | None, Depends(obtener_cliente_claude)]


def atender(
    s: SesionBD,
    usuario: modelos.Usuario,
    pregunta: str,
    reloj: RelojAPI,
    codificador: Codificador | None,
    cliente: ClienteClaude | None,
    contexto: Contexto = Contexto(),  # noqa: B008  (inmutable)
) -> Any:
    """Responde como POST /consultas: la respuesta validada, 429 con el límite o 503 (REQ-36,
    REQ-37). También lo usan las preguntas desde un aviso de la 008 (REQ-88)."""
    try:
        consulta = responder(s, usuario.id, pregunta, reloj.ahora(), codificador, cliente, contexto)
    except limite.LimiteAlcanzado as error:
        cuerpo = LimiteAlcanzado(mensaje=MENSAJE_LIMITE, disponible_en=error.disponible_en)
        return JSONResponse(
            cuerpo.model_dump(mode="json", by_alias=True), status.HTTP_429_TOO_MANY_REQUESTS
        )
    except NoDisponible:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, MENSAJE_NO_DISPONIBLE) from None
    return _respuesta(consulta)


@router.get(
    "/consultas/limite",
    summary="Consultas que quedan hoy (REQ-36)",
    responses={401: _NO_AUTENTICADO},
)
def consultar_limite(usuario: UsuarioActual, s: SesionBD, reloj: RelojAPI) -> Limite:
    return Limite(usadas=limite.usadas(s, usuario.id, limite.dia_de(reloj.ahora())))


@router.get(
    "/normas",
    summary="Normas incluidas y su fecha de actualización (REQ-33, REQ-42)",
    responses={401: _NO_AUTENTICADO},
    dependencies=[Depends(usuario_actual)],
)
def listar_normas(s: SesionBD) -> list[Norma]:
    return [
        Norma(
            id=n.id,
            titulo_corto=n.titulo_corto,
            titulo=n.titulo,
            ambito=n.ambito,  # type: ignore[arg-type]  # CHECK en la migración 0009
            organismo=n.organismo,
            url_oficial=n.url_oficial,
            fecha_actualizacion=n.fecha_actualizacion,
            nota_cobertura=n.nota_cobertura,
        )
        for n in normas(s)
    ]
