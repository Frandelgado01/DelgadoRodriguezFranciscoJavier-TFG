"""Rutas de productos autorizados (contrato de la 002: /productos-autorizados*; REQ-40, REQ-41).

Leen las tablas del listado del MAPA (research R27). Devuelven los textos literales: no calculan,
resumen ni eligen entre plazos (REQ-40). Si un producto no figura lo dicen, sin proponer otro
(REQ-41, H3-6).
"""

from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Path, Query, status
from sqlalchemy import func
from sqlmodel import Session, and_, col, or_, select

from cuaderno import modelos
from cuaderno.api.comun import VALIDACION, RelojAPI, SesionBD
from cuaderno.esquemas.base import Mensaje
from cuaderno.esquemas.producto_autorizado import (
    Cultivo,
    ProductoAutorizado,
    ProductoConCultivos,
    UsoAutorizado,
    consultar_etiqueta,
)
from cuaderno.reloj import Reloj
from cuaderno.servicios.sesiones import usuario_actual

router = APIRouter(
    prefix="/productos-autorizados",
    tags=["productos-autorizados"],
    dependencies=[Depends(usuario_actual)],
)

MAXIMO_RESULTADOS = 20
MENSAJE_NO_FIGURA = (
    "El producto no figura en el listado de productos autorizados del MAPA. "
    "Comprueba el número de registro o el nombre."
)
_NO_AUTENTICADO: dict[str, Any] = {"model": Mensaje, "description": "Sin sesión"}
_NO_FIGURA: dict[str, Any] = {
    "model": Mensaje,
    "description": "El producto no figura en el listado",
}

NumeroRegistro = Annotated[str, Path(alias="numeroRegistro", min_length=1, max_length=30)]


def _producto(p: modelos.ProductoAutorizado, reloj: Reloj) -> dict[str, Any]:
    """Campos comunes; caducado si la fecha de caducidad es anterior a hoy (Europe/Madrid)."""
    return {
        "numero_registro": p.numero_registro,
        "nombre": p.nombre,
        "titular": p.titular,
        "formulado": p.formulado,
        "estado": p.estado,
        "fecha_caducidad": p.fecha_caducidad,
        "caducado": p.fecha_caducidad is not None and p.fecha_caducidad < reloj.hoy(),
        "fecha_listado": p.fecha_listado,
    }


def _buscar_producto(s: Session, numero: str) -> modelos.ProductoAutorizado:
    producto = s.get(modelos.ProductoAutorizado, numero)
    if producto is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, MENSAJE_NO_FIGURA)
    return producto


@router.get(
    "",
    summary="Buscar productos por número de registro o nombre (REQ-40, REQ-41)",
    description="Número de registro exacto o palabras del nombre, sin distinguir mayúsculas ni "
    f"tildes. Hasta {MAXIMO_RESULTADOS} productos; vacío si no figura ninguno.",
    responses={401: _NO_AUTENTICADO, 422: VALIDACION},
)
def buscar_productos(
    s: SesionBD,
    reloj: RelojAPI,
    busqueda: Annotated[str, Query(min_length=2, max_length=100)],
) -> list[ProductoAutorizado]:
    texto = busqueda.strip()
    producto = modelos.ProductoAutorizado
    nombre = func.unaccent(col(producto.nombre))
    # Cada palabra escrita tiene que estar en el nombre, en cualquier orden.
    palabras = [
        nombre.ilike(func.unaccent("%" + _escapar_like(p) + "%"), escape="\\")
        for p in texto.split()
    ]
    consulta = (
        select(producto)
        .where(or_(func.upper(col(producto.numero_registro)) == texto.upper(), and_(*palabras)))
        .order_by(col(producto.nombre), col(producto.numero_registro))
        .limit(MAXIMO_RESULTADOS)
    )
    return [ProductoAutorizado(**_producto(p, reloj)) for p in s.exec(consulta).all()]


def _escapar_like(texto: str) -> str:
    """El texto del agricultor se busca tal cual: % y _ no son comodines."""
    return texto.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


@router.get(
    "/{numeroRegistro}",
    summary="Producto y cultivos en que está autorizado (REQ-40, REQ-41)",
    responses={401: _NO_AUTENTICADO, 404: _NO_FIGURA},
)
def obtener_producto(
    numero_registro: NumeroRegistro, s: SesionBD, reloj: RelojAPI
) -> ProductoConCultivos:
    producto = _buscar_producto(s, numero_registro)
    uso = modelos.UsoAutorizado
    cultivos = s.exec(
        select(uso.codigo_cultivo, uso.cultivo)
        .where(uso.numero_registro == numero_registro)
        .distinct()
        .order_by(col(uso.cultivo), col(uso.codigo_cultivo))
    ).all()
    return ProductoConCultivos(
        **_producto(producto, reloj),
        condicionamiento=producto.condicionamiento,
        cultivos=[Cultivo(codigo=codigo, nombre=nombre) for codigo, nombre in cultivos],
    )


@router.get(
    "/{numeroRegistro}/usos",
    summary="Usos de un producto en un cultivo, con su plazo de seguridad literal (REQ-40)",
    description="Todos los usos, en el orden del listado; vacío si no está autorizado en ese "
    "cultivo. El plazo no se calcula, resume ni elige.",
    responses={401: _NO_AUTENTICADO, 404: _NO_FIGURA, 422: VALIDACION},
)
def listar_usos(
    numero_registro: NumeroRegistro,
    s: SesionBD,
    codigo_cultivo: Annotated[str, Query(min_length=1, max_length=30)],
) -> list[UsoAutorizado]:
    _buscar_producto(s, numero_registro)
    uso = modelos.UsoAutorizado
    filas = s.exec(
        select(uso)
        .where(uso.numero_registro == numero_registro, uso.codigo_cultivo == codigo_cultivo)
        .order_by(col(uso.id))
    ).all()
    return [
        UsoAutorizado(
            cultivo=u.cultivo,
            agente=u.agente,
            plazo_seguridad=u.plazo_seguridad,
            consultar_etiqueta=consultar_etiqueta(u.plazo_seguridad),
            condicionamiento=u.condicionamiento,
            sistema_cultivo=u.sistema_cultivo,
            ambito=u.ambito,
            tipo_usuario=u.tipo_usuario,
        )
        for u in filas
    ]
