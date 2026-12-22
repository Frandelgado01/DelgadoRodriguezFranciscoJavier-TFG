"""Importación del listado de productos autorizados del MAPA (T-129; REQ-40, REQ-41; research R27).

Ampliada en la 008 (T-202; REQ-82 a REQ-85, REQ-91; research R81 y R87 de la 008): plaga con su
código, dosis, aplicaciones, intervalo y fecha de cancelación, y catálogos de cultivos y plagas.

El fichero es el JSON «Productos Autorizados para el Cuaderno de Explotaciones Agrarias»: una lista
`Productos`, cada uno con `DATOSPRODUCTO` y, si los tiene, `USOS`. Se guardan los textos
**literales** (el plazo de seguridad, sin recortar ni interpretar); un texto opcional vacío o
ausente queda NULL, salvo el plazo, que se guarda vacío tal cual. El fichero no trae su fecha: la
da quien importa.

`leer_listado` comprueba todo el fichero antes de tocar la base de datos, e `importar` sustituye la
importación anterior en una sola transacción: si algo falla, queda la anterior. Los catálogos se
actualizan en la misma transacción, y un código que ya no aparece en los usos se borra.
"""

import json
from dataclasses import asdict, dataclass
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

from sqlalchemy import Engine, Table, delete, insert, select
from sqlalchemy.dialects.postgresql import insert as insert_pg
from sqlalchemy.exc import SQLAlchemyError

from cuaderno.avisos.listado import intervalo_min_dias
from cuaderno.modelos.catalogo import CultivoListado, PlagaListado
from cuaderno.modelos.producto_autorizado import ProductoAutorizado, UsoAutorizado
from cuaderno.modelos.tratamiento import Tratamiento, TratamientoParcela


class ErrorListado(Exception):
    """El fichero no es un listado válido o no se ha podido guardar; no se ha cambiado nada."""


@dataclass(frozen=True)
class UsoListado:
    codigo_cultivo: str
    cultivo: str
    codigo_plaga: str
    plaga: str | None
    plazo_seguridad: str
    dosis_min: Decimal | None
    dosis_max: Decimal | None
    unidad_dosis: str
    aplicaciones: str
    intervalo: str
    intervalo_min_dias: int | None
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
    fecha_cancelacion: date | None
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


def _literal(datos: dict[str, Any], clave: str, donde: str) -> str:
    """Texto obligatorio que puede estar vacío, literal."""
    valor = datos.get(clave)
    if not isinstance(valor, str):
        raise ErrorListado(f"{donde}: falta «{clave}»")
    return valor


def _numero(datos: dict[str, Any], clave: str, donde: str) -> Decimal | None:
    """Número tal como viene (la dosis); ausente o null, None."""
    valor = datos.get(clave)
    if valor is None:
        return None
    if isinstance(valor, bool) or not isinstance(valor, int | float):
        raise ErrorListado(f"{donde}: «{clave}» no es un número: {valor!r}")
    return Decimal(str(valor))


def _uso(datos: Any, donde: str) -> UsoListado:
    if not isinstance(datos, dict):
        raise ErrorListado(f"{donde}: el uso no es un objeto")
    intervalo = _literal(datos, "IntervaloAplicaciones", donde)
    return UsoListado(
        # Los códigos, sin espacios a los lados: el listado del 18/12/2026 trae «1.2.1.1 » (T-234).
        codigo_cultivo=_texto(datos, "CodigoCultivo", donde).strip(),
        cultivo=_texto(datos, "Cultivo", donde),
        codigo_plaga=_texto(datos, "CodigoAgente", donde).strip(),
        plaga=_opcional(datos, "Agente", donde),
        plazo_seguridad=_literal(datos, "Plazo Seguridad", donde),
        dosis_min=_numero(datos, "Dosis_Min", donde),
        dosis_max=_numero(datos, "Dosis_Max", donde),
        unidad_dosis=_literal(datos, "Unidad Medida dosis", donde),
        aplicaciones=_literal(datos, "Aplicaciones", donde),
        intervalo=intervalo,
        intervalo_min_dias=intervalo_min_dias(intervalo),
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
        fecha_cancelacion=_fecha(dp, "Fecha_Cancelacion", donde),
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
    return leer_productos(datos["Productos"])


def leer_productos(productos: list[Any]) -> list[ProductoListado]:
    """Productos tal como vienen en el listado, con la interpretación de la importación.

    La usa también la evaluación de los avisos (T-225 de la 008), que copia los productos del
    listado en `evaluacion/tratamientos.yaml`.
    """
    return [_producto(p, i) for i, p in enumerate(productos, start=1)]


# --- Importación ---


_USOS_CATALOGO: list[tuple[Table, str]] = [
    (TratamientoParcela.__table__, "codigo_cultivo"),  # type: ignore[attr-defined]
    (Tratamiento.__table__, "codigo_plaga"),  # type: ignore[attr-defined]
]
"""Columnas de los tratamientos que usan cada catálogo, en el orden de `importar`."""


def _catalogo(productos: list[ProductoListado], codigo: str, nombre: str) -> dict[str, str]:
    """Códigos de los usos con el primer nombre con que aparecen (cultivos o plagas)."""
    catalogo: dict[str, str] = {}
    for p in productos:
        for u in p.usos:
            catalogo.setdefault(getattr(u, codigo), getattr(u, nombre) or getattr(u, codigo))
    return catalogo


def importar(
    motor: Engine, productos: list[ProductoListado], fecha_listado: date
) -> ResultadoImportacion:
    """Sustituye productos, usos y catálogos por los del listado, en una transacción."""
    tabla_producto = ProductoAutorizado.__table__  # type: ignore[attr-defined]
    tabla_uso = UsoAutorizado.__table__  # type: ignore[attr-defined]
    catalogos: list[tuple[Table, dict[str, str]]] = [
        (CultivoListado.__table__, _catalogo(productos, "codigo_cultivo", "cultivo")),  # type: ignore[attr-defined]
        (PlagaListado.__table__, _catalogo(productos, "codigo_plaga", "plaga")),  # type: ignore[attr-defined]
    ]
    filas_producto: list[dict[str, Any]] = []
    filas_uso: list[dict[str, Any]] = []
    for p in productos:
        fila = asdict(p)
        del fila["usos"]
        filas_producto.append({**fila, "fecha_listado": fecha_listado})
        filas_uso.extend({**asdict(u), "numero_registro": p.numero_registro} for u in p.usos)
    try:
        with motor.begin() as conexion:
            for tabla, catalogo in catalogos:
                if catalogo:
                    nuevas = insert_pg(tabla)
                    conexion.execute(
                        nuevas.on_conflict_do_update(
                            index_elements=["codigo"], set_={"nombre": nuevas.excluded.nombre}
                        ),
                        [{"codigo": c, "nombre": n} for c, n in catalogo.items()],
                    )
            conexion.execute(delete(tabla_uso))
            conexion.execute(delete(tabla_producto))
            if filas_producto:
                conexion.execute(insert(tabla_producto), filas_producto)
            if filas_uso:
                conexion.execute(insert(tabla_uso), filas_uso)
            for (tabla, catalogo), (usada_en, columna) in zip(
                catalogos, _USOS_CATALOGO, strict=True
            ):
                # Un código que ya no aparece se borra, salvo que lo use un tratamiento (REQ-91).
                en_uso = select(usada_en.c[columna]).where(usada_en.c[columna] == tabla.c.codigo)
                conexion.execute(
                    delete(tabla).where(tabla.c.codigo.not_in(list(catalogo)), ~en_uso.exists())
                )
    except SQLAlchemyError as error:
        raise ErrorListado(
            f"No se ha podido guardar el listado: {str(error).splitlines()[0]}"
        ) from error
    return ResultadoImportacion(productos=len(filas_producto), usos=len(filas_uso))
