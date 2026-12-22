"""Rutas de los catálogos del listado del MAPA (contrato de la 008: /catalogo/*; REQ-91; R87).

La PWA los descarga con los datos maestros para registrar sin conexión eligiendo de las listas.
Un producto del agricultor está enlazado al del listado si su número de registro coincide
exactamente tras quitar los espacios y pasar a mayúsculas; el prefijo «ES-» no se quita, porque
con y sin él son registros distintos (R87). El enlace se calcula, no se guarda.
"""

from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlmodel import col, select

from cuaderno import modelos
from cuaderno.api.comun import ExplotacionActual, SesionBD
from cuaderno.esquemas.base import Mensaje
from cuaderno.esquemas.catalogo import Codigo, ProductoCatalogo, UsoExplotacion
from cuaderno.servicios.sesiones import usuario_actual

_NO_AUTENTICADO: dict[str, Any] = {"model": Mensaje, "description": "Sin sesión"}

router = APIRouter(
    prefix="/catalogo",
    tags=["catalogo"],
    dependencies=[Depends(usuario_actual)],
    responses={401: _NO_AUTENTICADO},
)


def numero_normalizado(numero: Any) -> Any:
    """Expresión SQL del número de registro sin espacios y en mayúsculas (R87)."""
    return func.upper(func.replace(numero, " ", ""))


@router.get("/cultivos", summary="Catálogo de cultivos del listado (REQ-91)")
def listar_cultivos(s: SesionBD) -> list[Codigo]:
    tabla = modelos.CultivoListado
    filas = s.exec(select(tabla).order_by(col(tabla.nombre), col(tabla.codigo))).all()
    return [Codigo(codigo=f.codigo, nombre=f.nombre) for f in filas]


@router.get("/plagas", summary="Catálogo de plagas del listado (REQ-91)")
def listar_plagas(s: SesionBD) -> list[Codigo]:
    tabla = modelos.PlagaListado
    filas = s.exec(select(tabla).order_by(col(tabla.nombre), col(tabla.codigo))).all()
    return [Codigo(codigo=f.codigo, nombre=f.nombre) for f in filas]


@router.get(
    "/productos",
    summary="Productos del listado, para proponer el nombre y el estado al dar de alta uno "
    "(REQ-91)",
)
def listar_productos(s: SesionBD) -> list[ProductoCatalogo]:
    tabla = modelos.ProductoAutorizado
    filas = s.exec(select(tabla).order_by(col(tabla.numero_registro))).all()
    return [
        ProductoCatalogo(numero_registro=f.numero_registro, nombre=f.nombre, estado=f.estado)
        for f in filas
    ]


@router.get(
    "/usos-explotacion",
    summary="Pares cultivo–plaga autorizados de los productos de la explotación, para ordenar "
    "la lista de plagas (REQ-91; R87)",
)
def listar_usos_explotacion(s: SesionBD, explotacion: ExplotacionActual) -> list[UsoExplotacion]:
    uso = modelos.UsoAutorizado
    producto = modelos.Producto
    numeros = select(numero_normalizado(producto.numero_registro)).where(
        col(producto.explotacion_id) == explotacion.id
    )
    filas = s.exec(
        select(uso.numero_registro, uso.codigo_cultivo, uso.codigo_plaga)
        .where(col(uso.numero_registro).in_(numeros))
        .distinct()
        .order_by(col(uso.numero_registro), col(uso.codigo_cultivo), col(uso.codigo_plaga))
    ).all()
    return [
        UsoExplotacion(numero_registro=n, codigo_cultivo=c, codigo_plaga=p) for n, c, p in filas
    ]
