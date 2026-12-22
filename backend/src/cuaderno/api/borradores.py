"""Ruta del borrador desde una frase (contrato de la 006: /borradores/frase; REQ-60 a REQ-62,
REQ-65 a REQ-68).

La frase y las menciones no se guardan ni se escriben en los registros (REQ-61). El cliente de
Claude es el de la 002 (`obtener_cliente_claude`), que las pruebas sustituyen por un doble; sin
clave, 503. No usa el modelo de búsqueda, así que responde aunque se esté cargando (R65).
"""

from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import JSONResponse

from cuaderno import modelos
from cuaderno.api.comun import VALIDACION, RelojAPI, SesionBD
from cuaderno.api.consultas import MENSAJE_LIMITE, obtener_cliente_claude
from cuaderno.borradores.servicio import preparar
from cuaderno.consultas import limite
from cuaderno.consultas.generar import ClienteClaude, NoDisponible
from cuaderno.esquemas.base import Mensaje
from cuaderno.esquemas.borrador import Extraccion, Frase, Mencion
from cuaderno.esquemas.consulta import LimiteAlcanzado
from cuaderno.servicios.sesiones import usuario_actual

router = APIRouter(tags=["borradores"])

MENSAJE_NO_DISPONIBLE = (
    "Ahora mismo no se puede preparar el borrador. Inténtalo de nuevo dentro de un rato o sigue "
    "con el formulario."
)


@router.post(
    "/borradores/frase",
    response_model=Extraccion,
    response_model_exclude_none=True,
    summary="Extraer de una frase los datos de un tratamiento (REQ-60 a REQ-62, REQ-65, REQ-66)",
    description="Envía al modelo solo la frase y la fecha del día, calculada por la API en hora "
    "peninsular. Devuelve solo las menciones cuyo fragmento está en la frase. Cuenta para el "
    "límite diario de la 002 salvo si responde 422, 429 o 503. No lee ni escribe el cuaderno.",
    responses={
        401: {"model": Mensaje, "description": "Sin sesión"},
        422: VALIDACION,
        429: {"model": LimiteAlcanzado, "description": "Se ha llegado al límite diario (REQ-66)"},
        503: {
            "model": Mensaje,
            "description": "Sin clave, fallo del servicio o respuesta del modelo no válida; no "
            "cuenta (REQ-67)",
        },
    },
)
def preparar_borrador(
    datos: Frase,
    usuario: Annotated[modelos.Usuario, Depends(usuario_actual)],
    s: SesionBD,
    reloj: RelojAPI,
    cliente: Annotated[ClienteClaude | None, Depends(obtener_cliente_claude)],
) -> Any:
    try:
        borrador = preparar(s, usuario.id, datos.frase, reloj.ahora(), cliente)
    except limite.LimiteAlcanzado as error:
        cuerpo = LimiteAlcanzado(mensaje=MENSAJE_LIMITE, disponible_en=error.disponible_en)
        return JSONResponse(
            cuerpo.model_dump(mode="json", by_alias=True), status.HTTP_429_TOO_MANY_REQUESTS
        )
    except NoDisponible:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, MENSAJE_NO_DISPONIBLE) from None
    return Extraccion(
        hoy=borrador.hoy,
        menciones=[
            Mencion(
                tipo=m.tipo,
                fragmento=m.fragmento,
                texto=m.texto,
                fecha=m.fecha,
                cantidad=None if m.cantidad is None else float(m.cantidad),
                unidad=m.unidad,  # type: ignore[arg-type]  # «otra» si no es kg, l ni ha (R62)
            )
            for m in borrador.menciones
        ],
        consultas_restantes=borrador.restantes,
    )
