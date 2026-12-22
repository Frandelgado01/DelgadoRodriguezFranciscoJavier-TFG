"""Evaluación de los avisos con los tratamientos de referencia (T-225; REQ-92; SC-801; R88).

Lee `evaluacion/tratamientos.yaml`, revisado por el alumno, calcula los avisos de cada tratamiento
con las reglas de T-214 y los compara con los esperados: tipo y, si es de una parcela, cuál. Sin
base de datos, sin red y sin Claude: el resultado es el mismo en cada ejecución. Los productos del
fichero son los del listado, copiados sin cambios, y se interpretan como en la importación.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

import yaml

from cuaderno.avisos import reglas
from cuaderno.servicios.productos_autorizados import ErrorListado, ProductoListado, leer_productos

Aviso = tuple[str, str | None]
"""Tipo de aviso y, si es de una parcela, su id."""


class ErrorReferencia(Exception):
    """El fichero de tratamientos de referencia no es válido."""


@dataclass(frozen=True)
class Caso:
    id: str
    caso: str
    revisada: bool
    tratamiento: reglas.Tratamiento
    otros: tuple[reglas.OtroTratamiento, ...]
    esperados: tuple[Aviso, ...]


@dataclass(frozen=True)
class Referencia:
    fecha_listado: date
    hoy: date
    productos: dict[str, reglas.DatosProducto]
    tratamientos: list[Caso]


@dataclass(frozen=True)
class Fila:
    id: str
    revisada: bool
    esperados: tuple[Aviso, ...]
    obtenidos: tuple[Aviso, ...]
    coincide: bool


# --- Lectura ---


def _fecha(valor: Any, donde: str) -> date:
    if isinstance(valor, date):
        return valor
    try:
        return date.fromisoformat(str(valor))
    except ValueError as error:
        raise ErrorReferencia(f"{donde}: «{valor}» no es una fecha AAAA-MM-DD") from error


def _texto(valor: Any, donde: str) -> str:
    """Texto obligatorio; un código sin comillas que YAML lee como número no vale (8.10, 8.1)."""
    if not isinstance(valor, str) or not valor:
        raise ErrorReferencia(f"{donde}: tiene que ser un texto entre comillas: {valor!r}")
    return valor


def _decimal(valor: Any, donde: str) -> Decimal:
    if isinstance(valor, bool) or not isinstance(valor, int | float | str):
        raise ErrorReferencia(f"{donde}: no es un número: {valor!r}")
    try:
        return Decimal(str(valor))
    except InvalidOperation as error:
        raise ErrorReferencia(f"{donde}: no es un número: {valor!r}") from error


def _lista(datos: dict[str, Any], clave: str, donde: str) -> list[Any]:
    valor = datos.get(clave)
    if not isinstance(valor, list):
        raise ErrorReferencia(f"{donde}: falta la lista «{clave}»")
    return valor


def _datos_producto(p: ProductoListado) -> reglas.DatosProducto:
    usos = tuple(
        reglas.UsoListado(
            codigo_cultivo=u.codigo_cultivo,
            cultivo=u.cultivo,
            codigo_plaga=u.codigo_plaga,
            plaga=u.plaga,
            dosis_min=u.dosis_min,
            dosis_max=u.dosis_max,
            unidad_dosis=u.unidad_dosis,
            aplicaciones=u.aplicaciones,
            intervalo=u.intervalo,
            intervalo_min_dias=u.intervalo_min_dias,
            condicionamiento=u.condicionamiento,
        )
        for u in p.usos
    )
    return reglas.DatosProducto(
        p.numero_registro, p.nombre, p.estado, p.fecha_caducidad, p.fecha_cancelacion, usos
    )


def _esperado(datos: Any, donde: str) -> Aviso:
    if not isinstance(datos, dict):
        raise ErrorReferencia(f"{donde}: el aviso esperado no es un objeto")
    tipo = _texto(datos.get("tipo"), f"{donde}, tipo")
    if tipo not in reglas.ORDEN_TIPOS:
        raise ErrorReferencia(f"{donde}: «{tipo}» no es un tipo de aviso")
    parcela = datos.get("parcela")
    return tipo, None if parcela is None else _texto(parcela, f"{donde}, parcela")


def _caso(datos: Any, posicion: int) -> Caso:
    donde = f"tratamiento {posicion}"
    if not isinstance(datos, dict):
        raise ErrorReferencia(f"{donde}: no es un objeto")
    id_ = _texto(datos.get("id"), f"{donde}, id")
    donde = f"tratamiento {id_}"
    plaga = datos.get("plaga")
    tratamiento = reglas.Tratamiento(
        fecha=_fecha(datos.get("fecha"), f"{donde}, fecha"),
        eficacia=datos.get("eficacia"),
        codigo_plaga=None if plaga is None else _texto(plaga, f"{donde}, plaga"),
        parcelas=tuple(
            reglas.Parcela(
                _texto(p.get("id"), f"{donde}, parcela"),
                _texto(p.get("cultivo"), f"{donde}, cultivo"),
                _decimal(p.get("superficie"), f"{donde}, superficie"),
            )
            for p in _lista(datos, "parcelas", donde)
        ),
        productos=tuple(
            reglas.ProductoAplicado(
                _texto(p.get("numero_registro"), f"{donde}, número de registro"),
                _texto(p.get("nombre"), f"{donde}, nombre"),
                _decimal(p.get("cantidad"), f"{donde}, cantidad"),
                _texto(p.get("unidad"), f"{donde}, unidad"),
            )
            for p in _lista(datos, "productos", donde)
        ),
    )
    otros = tuple(
        reglas.OtroTratamiento(
            _fecha(o.get("fecha"), f"{donde}, otro tratamiento"),
            frozenset(_texto(x, f"{donde}, otro tratamiento") for x in o.get("parcelas") or []),
            frozenset(_texto(x, f"{donde}, otro tratamiento") for x in o.get("productos") or []),
        )
        for o in datos.get("otros") or []
    )
    esperados = tuple(_esperado(e, donde) for e in _lista(datos, "esperados", donde))
    return Caso(
        id=id_,
        caso=str(datos.get("caso") or ""),
        # Solo cuenta como revisado si el alumno lo ha marcado explícitamente.
        revisada=datos.get("revisada") is True,
        tratamiento=tratamiento,
        otros=otros,
        esperados=tuple(sorted(esperados, key=_orden)),
    )


def cargar(ruta: Path) -> Referencia:
    """Lee y comprueba el fichero entero; si algo no cuadra, ErrorReferencia."""
    try:
        datos = yaml.safe_load(ruta.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, yaml.YAMLError) as error:
        raise ErrorReferencia(f"No se puede leer {ruta}: {error}") from error
    if not isinstance(datos, dict):
        raise ErrorReferencia("El fichero no es un objeto con «tratamientos» y «productos»")
    tratamientos = _lista(datos, "tratamientos", "El fichero")
    try:
        productos = leer_productos(_lista(datos, "productos", "El fichero"))
    except ErrorListado as error:
        raise ErrorReferencia(f"Productos: {error}") from error
    return Referencia(
        fecha_listado=_fecha(datos.get("fecha_listado"), "fecha_listado"),
        hoy=_fecha(datos.get("hoy"), "hoy"),
        productos={p.numero_registro: _datos_producto(p) for p in productos},
        tratamientos=[_caso(t, i) for i, t in enumerate(tratamientos, start=1)],
    )


# --- Cálculo ---


def _orden(aviso: Aviso) -> tuple[str, str]:
    return aviso[0], aviso[1] or ""


def evaluar(referencia: Referencia) -> list[Fila]:
    filas = []
    for caso in referencia.tratamientos:
        avisos = reglas.calcular_avisos(
            caso.tratamiento,
            referencia.productos,
            caso.otros,
            fecha_listado=referencia.fecha_listado,
            hoy=referencia.hoy,
        )
        obtenidos = tuple(sorted(((a.tipo, a.parcela_id) for a in avisos), key=_orden))
        filas.append(
            Fila(caso.id, caso.revisada, caso.esperados, obtenidos, obtenidos == caso.esperados)
        )
    return filas


# --- Tabla y código de salida ---


def _celda(avisos: Sequence[Aviso]) -> str:
    if not avisos:
        return "—"
    return ", ".join(tipo if parcela is None else f"{tipo} ({parcela})" for tipo, parcela in avisos)


def _si(valor: bool) -> str:
    return "sí" if valor else "no"


def tabla(filas: Sequence[Fila]) -> str:
    """Tabla en Markdown con una fila por tratamiento y el total."""
    lineas = [
        "| Tratamiento | Revisado | Esperados | Obtenidos | Coincide |",
        "| --- | --- | --- | --- | --- |",
    ]
    for f in filas:
        lineas.append(
            f"| {f.id} | {_si(f.revisada)} | {_celda(f.esperados)} | {_celda(f.obtenidos)} "
            f"| {_si(f.coincide)} |"
        )
    coinciden = sum(f.coincide for f in filas)
    porcentaje = round(100 * coinciden / len(filas)) if filas else 0
    sin_revisar = sum(not f.revisada for f in filas)
    lineas += [
        "",
        f"Coinciden {coinciden} de {len(filas)} ({porcentaje} %). Sin revisar: {sin_revisar}.",
    ]
    return "\n".join(lineas) + "\n"


def codigo_salida(filas: Sequence[Fila]) -> int:
    """1 si alguno no coincide o está sin revisar (SC-801: el CI falla por debajo del 100 %)."""
    return 0 if all(f.coincide and f.revisada for f in filas) else 1
