"""Importación del listado de productos autorizados del MAPA (T-129; REQ-40, REQ-41; research R27).

El fichero es el JSON «Productos Autorizados para el Cuaderno de Explotaciones Agrarias»: una lista
`Productos`, cada uno con `DATOSPRODUCTO` y, si los tiene, `USOS`. Se guardan los textos
**literales** (el plazo de seguridad, sin recortar ni interpretar); un texto opcional vacío o
ausente queda NULL, salvo el plazo, que se guarda vacío tal cual. El fichero no trae su fecha: la
da quien importa.

`leer_listado` comprueba todo el fichero antes de tocar la base de datos, e `importar` sustituye la
importación anterior en una sola transacción: si algo falla, queda la anterior.
"""

import json
from dataclasses import asdict, dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Any

from sqlalchemy import Engine, delete, insert
from sqlalchemy.exc import SQLAlchemyError

from cuaderno.modelos.producto_autorizado import ProductoAutorizado, UsoAutorizado


class ErrorListado(Exception):
    """El fichero no es un listado válido o no se ha podido guardar; no se ha cambiado nada."""


@dataclass(frozen=True)
class UsoListado:
    codigo_cultivo: str
    cultivo: str
    agente: str | None
    plazo_seguridad: str
    condicionamiento: str | None
    sistema_cultivo: str | None
    ambito: str | None
    tipo_usuario: str | None


@dataclass(frozen=True)
class ProductoListado:
    numero_registro: str
    nombre: str
    titular: str | None
    formulado: str | None
    estado: str
    fecha_caducidad: date | None
    condicionamiento: str | None
    usos: tuple[UsoListado, ...]


@dataclass(frozen=True)
class ResultadoImportacion:
    productos: int
    usos: int


# --- Lectura ---


def _texto(datos: dict[str, Any], clave: str, donde: str) -> str:
    """Texto obligatorio y no vacío."""
    valor = datos.get(clave)
    if not isinstance(valor, str) or not valor.strip():
        raise ErrorListado(f"{donde}: falta «{clave}»")
    return valor


def _opcional(datos: dict[str, Any], clave: str, donde: str) -> str | None:
    """Texto opcional, literal; ausente o vacío, None."""
    valor = datos.get(clave)
    if valor is None or valor == "":
        return None
    if not isinstance(valor, str):
        raise ErrorListado(f"{donde}: «{clave}» no es un texto")
    return valor


def _fecha(datos: dict[str, Any], clave: str, donde: str) -> date | None:
    valor = _opcional(datos, clave, donde)
    if valor is None:
        return None
    try:
        return datetime.strptime(valor, "%Y/%m/%d").date()
    except ValueError as error:
        raise ErrorListado(f"{donde}: «{clave}» no es una fecha AAAA/MM/DD: {valor!r}") from error


def _uso(datos: Any, donde: str) -> UsoListado:
    if not isinstance(datos, dict):
        raise ErrorListado(f"{donde}: el uso no es un objeto")
    plazo = datos.get("Plazo Seguridad")
    if not isinstance(plazo, str):
        raise ErrorListado(f"{donde}: falta «Plazo Seguridad»")
    return UsoListado(
        codigo_cultivo=_texto(datos, "CodigoCultivo", donde),
        cultivo=_texto(datos, "Cultivo", donde),
        agente=_opcional(datos, "Agente", donde),
        plazo_seguridad=plazo,
        condicionamiento=_opcional(datos, "CondicionamientoEspecifico", donde),
        sistema_cultivo=_opcional(datos, "SistemaCultivo", donde),
        ambito=_opcional(datos, "Ambito", donde),
        tipo_usuario=_opcional(datos, "TipoUsuario", donde),
    )


def _producto(datos: Any, posicion: int) -> ProductoListado:
    donde = f"producto {posicion}"
    if not isinstance(datos, dict) or not isinstance(datos.get("DATOSPRODUCTO"), dict):
        raise ErrorListado(f"{donde}: falta «DATOSPRODUCTO»")
    dp: dict[str, Any] = datos["DATOSPRODUCTO"]
    numero = _texto(dp, "Num_Registro", donde)
    donde = f"producto {numero}"
    usos = datos.get("USOS") or []
    if not isinstance(usos, list):
        raise ErrorListado(f"{donde}: «USOS» no es una lista")
    return ProductoListado(
        numero_registro=numero,
        nombre=_texto(dp, "Nombre", donde),
        titular=_opcional(dp, "Titular", donde),
        formulado=_opcional(dp, "Formulado", donde),
        estado=_texto(dp, "Estado", donde),
        fecha_caducidad=_fecha(dp, "Fecha_Caducidad", donde),
        condicionamiento=_opcional(dp, "Condicionamiento", donde),
        usos=tuple(_uso(u, f"{donde}, uso {i}") for i, u in enumerate(usos, start=1)),
    )


def leer_listado(ruta: Path) -> list[ProductoListado]:
    """Lee y comprueba el fichero entero; si algo no cuadra, ErrorListado."""
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ErrorListado(f"No se puede leer el listado: {error}") from error
    if not isinstance(datos, dict) or not isinstance(datos.get("Productos"), list):
        raise ErrorListado("El fichero no tiene la lista «Productos»")
    return [_producto(p, i) for i, p in enumerate(datos["Productos"], start=1)]


# --- Importación ---


def importar(
    motor: Engine, productos: list[ProductoListado], fecha_listado: date
) -> ResultadoImportacion:
    """Sustituye los productos y usos guardados por los del listado, en una transacción."""
    tabla_producto = ProductoAutorizado.__table__  # type: ignore[attr-defined]
    tabla_uso = UsoAutorizado.__table__  # type: ignore[attr-defined]
    filas_producto: list[dict[str, Any]] = []
    filas_uso: list[dict[str, Any]] = []
    for p in productos:
        fila = asdict(p)
        del fila["usos"]
        filas_producto.append({**fila, "fecha_listado": fecha_listado})
        filas_uso.extend({**asdict(u), "numero_registro": p.numero_registro} for u in p.usos)
    try:
        with motor.begin() as conexion:
            conexion.execute(delete(tabla_uso))
            conexion.execute(delete(tabla_producto))
            if filas_producto:
                conexion.execute(insert(tabla_producto), filas_producto)
            if filas_uso:
                conexion.execute(insert(tabla_uso), filas_uso)
    except SQLAlchemyError as error:
        raise ErrorListado(
            f"No se ha podido guardar el listado: {str(error).splitlines()[0]}"
        ) from error
    return ResultadoImportacion(productos=len(filas_producto), usos=len(filas_uso))
