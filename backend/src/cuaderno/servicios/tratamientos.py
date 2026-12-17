"""Registro y lista de tratamientos fitosanitarios (REQ-01 a REQ-06, REQ-10, REQ-17; R4, R14).

Cada registro se guarda en una sola transacción: tratamiento, parcelas tratadas, productos aplicados
y el cambio `creacion` del historial con la instantánea completa.
"""

import uuid
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy.dialects.postgresql import insert
from sqlmodel import Session, col, func, select

from cuaderno import modelos
from cuaderno.config import ZONA_HORARIA
from cuaderno.dominio.dosis import calcular_dosis
from cuaderno.dominio.validacion import DatosNoValidos, ErrorRegla, validar_tratamiento
from cuaderno.esquemas.tratamiento import (
    CompletarEficacia,
    DatosTratamiento,
    PaginaTratamientos,
    ParcelaTratada,
    ProductoAplicado,
    Tratamiento,
    TratamientoNuevo,
)
from cuaderno.modelos.maestro import DatoMaestro

# Lo que puede ir adelantado el reloj del dispositivo respecto al del servidor (R14).
TOLERANCIA_RELOJ = timedelta(minutes=5)


def _de_la_explotacion[T: DatoMaestro](
    s: Session, modelo: type[T], ids: Iterable[uuid.UUID], explotacion_id: uuid.UUID
) -> dict[uuid.UUID, T]:
    """Los elementos con esos ids que son de la explotación, activos o no."""
    consulta = select(modelo).where(
        col(modelo.id).in_(set(ids)), col(modelo.explotacion_id) == explotacion_id
    )
    return {fila.id: fila for fila in s.exec(consulta)}


def _no_disponible(
    fila: DatoMaestro | None, campo: str, nombre: str, articulo: str
) -> ErrorRegla | None:
    """Error si el elemento no es de la explotación (REQ-20) o está de baja (REQ-17)."""
    if fila is None:
        mensaje = f"{articulo} {nombre} no existe en tu explotación."
        return {"campo": campo, "mensaje": mensaje, "req": "REQ-20"}
    if fila.estado != "activa":
        mensaje = f"{articulo} {nombre} está de baja y no se puede usar en un tratamiento nuevo."
        return {"campo": campo, "mensaje": mensaje, "req": "REQ-17"}
    return None


def _errores_persona(persona: modelos.Persona | None, campo: str, tipo: str) -> list[ErrorRegla]:
    error = _no_disponible(persona, campo, "persona", "Esta")
    if error is not None:
        return [error]
    if persona is not None and persona.tipo != tipo:
        articulo = "un aplicador" if tipo == "aplicador" else "un asesor"
        mensaje = f"{persona.nombre} no está dado de alta como {tipo}: elige {articulo}."
        return [{"campo": campo, "mensaje": mensaje, "req": "REQ-01"}]
    return []


def _errores_de_la_base(
    s: Session,
    datos: DatosTratamiento,
    explotacion_id: uuid.UUID,
    parcelas: dict[uuid.UUID, modelos.Parcela],
) -> list[ErrorRegla]:
    """Elementos de otra explotación, de baja o del tipo que no toca (REQ-01, REQ-17, REQ-20)."""
    candidatos: list[ErrorRegla | None] = [
        _no_disponible(parcelas.get(linea.parcela_id), f"parcelas.{i}.parcelaId", "parcela", "Esta")
        for i, linea in enumerate(datos.parcelas)
    ]
    ids_personas = [i for i in (datos.aplicador_id, datos.asesor_id) if i is not None]
    personas = _de_la_explotacion(s, modelos.Persona, ids_personas, explotacion_id)
    candidatos += _errores_persona(personas.get(datos.aplicador_id), "aplicadorId", "aplicador")
    if datos.asesor_id is not None:
        candidatos += _errores_persona(personas.get(datos.asesor_id), "asesorId", "asesor")
    equipos = _de_la_explotacion(s, modelos.Equipo, [datos.equipo_id], explotacion_id)
    candidatos.append(_no_disponible(equipos.get(datos.equipo_id), "equipoId", "equipo", "Este"))
    productos = _de_la_explotacion(
        s, modelos.Producto, [p.producto_id for p in datos.productos], explotacion_id
    )
    candidatos += [
        _no_disponible(
            productos.get(linea.producto_id), f"productos.{i}.productoId", "producto", "Este"
        )
        for i, linea in enumerate(datos.productos)
    ]
    return [error for error in candidatos if error is not None]


MENSAJE_CULTIVO = "Este cultivo no está en el listado del MAPA: elígelo de la lista."
MENSAJE_PLAGA = "Esta plaga no está en el listado del MAPA: elígela de la lista o elige «otra»."


def _errores_del_listado(s: Session, datos: DatosTratamiento) -> list[ErrorRegla]:
    """Cultivos y plaga que no están en los catálogos del listado del MAPA (REQ-91)."""
    pedidos = {linea.codigo_cultivo for linea in datos.parcelas}
    cultivos = set(
        s.exec(
            select(modelos.CultivoListado.codigo).where(
                col(modelos.CultivoListado.codigo).in_(pedidos)
            )
        )
    )
    errores: list[ErrorRegla] = [
        {"campo": f"parcelas.{i}.codigoCultivo", "mensaje": MENSAJE_CULTIVO, "req": "REQ-91"}
        for i, linea in enumerate(datos.parcelas)
        if linea.codigo_cultivo not in cultivos
    ]
    if datos.codigo_plaga is not None and s.get(modelos.PlagaListado, datos.codigo_plaga) is None:
        errores.append({"campo": "codigoPlaga", "mensaje": MENSAJE_PLAGA, "req": "REQ-91"})
    return errores


def validar_borrador(
    s: Session, datos: DatosTratamiento, explotacion_id: uuid.UUID, ahora: datetime
) -> None:
    """Las comprobaciones del registro salvo las del guardado, para comprobar un borrador sin
    guardarlo (R84 de la 008); lanza DatosNoValidos con todos los errores."""
    parcelas = _de_la_explotacion(
        s, modelos.Parcela, [p.parcela_id for p in datos.parcelas], explotacion_id
    )
    errores = validar_tratamiento(
        datos.model_dump(mode="json", by_alias=True),
        hoy=ahora.astimezone(ZONA_HORARIA).date(),
        superficies={str(id_): p.superficie for id_, p in parcelas.items()},
    )
    errores += _errores_de_la_base(s, datos, explotacion_id, parcelas)
    errores += _errores_del_listado(s, datos)
    if errores:
        raise DatosNoValidos(errores)


def _errores_de_registro(
    registrado_en: datetime, fecha_registro: date, fecha: date, ahora: datetime
) -> list[ErrorRegla]:
    """El momento del guardado no puede ser futuro, salvo la tolerancia, ni anterior a la fecha."""
    if registrado_en > ahora + TOLERANCIA_RELOJ:
        mensaje = "El momento en que se anotó es posterior a ahora: revisa la hora del dispositivo."
    elif fecha_registro < fecha:
        mensaje = "El momento en que se anotó es anterior a la fecha del tratamiento."
    else:
        return []
    return [{"campo": "registradoEn", "mensaje": mensaje, "req": "REQ-09"}]


def _instantanea(datos: TratamientoNuevo) -> dict[str, Any]:
    """Instantánea completa del tratamiento para el historial, sin datos calculados (R15)."""
    instantanea: dict[str, Any] = datos.model_dump(mode="json", by_alias=True)
    instantanea["registradoEn"] = datos.registrado_en.astimezone(UTC).isoformat()
    return instantanea


MENSAJE_ID_OCUPADO = (
    "Ya existe otro tratamiento con este identificador y distintos datos. Vuelve a guardarlo."
)


def _ya_registrado(
    s: Session, datos: TratamientoNuevo, explotacion_id: uuid.UUID
) -> modelos.Tratamiento | None:
    """El tratamiento con ese id si es un reintento; None si no hay ninguno (REQ-06; R4).

    Se compara con la instantánea de la creación: el tratamiento pudo cambiar después. Responde 409
    si tiene otro contenido o es de otra explotación.
    """
    tratamiento = s.get(modelos.Tratamiento, datos.id)
    if tratamiento is None:
        return None
    creacion = s.exec(
        select(modelos.Cambio).where(
            col(modelos.Cambio.tratamiento_id) == datos.id,
            col(modelos.Cambio.tipo) == "creacion",
        )
    ).one()
    if tratamiento.explotacion_id != explotacion_id or creacion.datos_nuevos != _instantanea(datos):
        raise HTTPException(status.HTTP_409_CONFLICT, MENSAJE_ID_OCUPADO)
    return tratamiento


def registrar(
    s: Session, datos: TratamientoNuevo, explotacion_id: uuid.UUID, ahora: datetime
) -> tuple[modelos.Tratamiento, bool]:
    """Guarda el tratamiento y dice si es nuevo; lanza DatosNoValidos con todos los errores.

    Un reintento no se vuelve a validar: ya está guardado, aunque después se diera de baja su
    parcela.
    """
    existente = _ya_registrado(s, datos, explotacion_id)
    if existente is not None:
        return existente, False

    parcelas = _de_la_explotacion(
        s, modelos.Parcela, [p.parcela_id for p in datos.parcelas], explotacion_id
    )
    # Un reloj adelantado no cambia el día en que se anotó (R14).
    fecha_registro = min(datos.registrado_en, ahora).astimezone(ZONA_HORARIA).date()
    errores = validar_tratamiento(
        datos.model_dump(mode="json", by_alias=True),
        hoy=ahora.astimezone(ZONA_HORARIA).date(),
        superficies={str(id_): p.superficie for id_, p in parcelas.items()},
    )
    if not any(error["campo"] == "fecha" for error in errores):
        errores += _errores_de_registro(datos.registrado_en, fecha_registro, datos.fecha, ahora)
    errores += _errores_de_la_base(s, datos, explotacion_id, parcelas)
    errores += _errores_del_listado(s, datos)
    if errores:
        raise DatosNoValidos(errores)

    tratamiento = modelos.Tratamiento(
        **datos.model_dump(exclude={"parcelas", "productos"}),
        explotacion_id=explotacion_id,
        fecha_registro=fecha_registro,
        recibido_en=ahora,
    )
    # Espera a que termine un registro simultáneo con el mismo id: de varios reintentos a la vez
    # solo uno lo crea y los demás lo encuentran ya guardado con sus líneas.
    creado = s.exec(
        insert(modelos.Tratamiento)
        .values(**tratamiento.model_dump())
        .on_conflict_do_nothing(index_elements=["id"])
        .returning(col(modelos.Tratamiento.id))
    ).first()
    if creado is None:
        s.rollback()
        existente = _ya_registrado(s, datos, explotacion_id)
        assert existente is not None  # noqa: S101 (el conflicto es con una fila confirmada)
        return existente, False
    for parcela in datos.parcelas:
        linea = parcela.model_dump()
        linea["superficie_tratada"] = Decimal(str(parcela.superficie_tratada))
        s.add(modelos.TratamientoParcela(tratamiento_id=datos.id, **linea))
    for producto in datos.productos:
        linea = producto.model_dump()
        linea["cantidad"] = Decimal(str(producto.cantidad))
        s.add(modelos.TratamientoProducto(tratamiento_id=datos.id, **linea))
    s.add(
        modelos.Cambio(
            id=datos.id,  # la creación no lleva idOperacion: su operación es el propio registro
            tratamiento_id=datos.id,
            tipo="creacion",
            version_base=0,
            version_resultante=1,
            datos_nuevos=_instantanea(datos),
            realizado_en=datos.registrado_en,
            recibido_en=ahora,
        )
    )
    s.commit()
    return s.get_one(modelos.Tratamiento, datos.id), True


MENSAJE_YA_TIENE_EFICACIA = (
    "Este tratamiento ya tiene la eficacia anotada, quizá desde otro dispositivo: "
    "no se ha cambiado."
)
MENSAJE_OTRA_VERSION = (
    "Este tratamiento ha cambiado desde que lo descargaste: no se ha cambiado la eficacia."
)


def completar_eficacia(
    s: Session,
    tratamiento_id: uuid.UUID,
    datos: CompletarEficacia,
    explotacion_id: uuid.UUID,
    ahora: datetime,
) -> modelos.Tratamiento:
    """Guarda la eficacia de un tratamiento que no la tiene (REQ-93; R90 de la 008).

    Idempotente por `idOperacion`: un reintento encuentra el cambio y no lo aplica otra vez (R4). Si
    la versión no coincide o ya hay eficacia responde 409 sin sobrescribir ni marcar conflicto.
    """
    tratamiento = s.exec(
        select(modelos.Tratamiento)
        .where(col(modelos.Tratamiento.id) == tratamiento_id)
        .with_for_update()
    ).first()
    if tratamiento is None or tratamiento.explotacion_id != explotacion_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No existe en tu explotación.")
    hecho = s.get(modelos.Cambio, datos.id_operacion)
    if hecho is not None:
        if hecho.tratamiento_id != tratamiento_id:
            raise HTTPException(status.HTTP_409_CONFLICT, MENSAJE_ID_OCUPADO)
        return tratamiento
    if tratamiento.eficacia is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, MENSAJE_YA_TIENE_EFICACIA)
    if tratamiento.version != datos.version_base:
        raise HTTPException(status.HTTP_409_CONFLICT, MENSAJE_OTRA_VERSION)
    ultimo = s.exec(
        select(modelos.Cambio)
        .where(col(modelos.Cambio.tratamiento_id) == tratamiento_id)
        .order_by(col(modelos.Cambio.version_base).desc())
    ).first()
    assert ultimo is not None  # noqa: S101 (todo tratamiento tiene su cambio de creación)
    anterior = ultimo.datos_nuevos
    tratamiento.eficacia = datos.eficacia
    tratamiento.version += 1
    s.add(tratamiento)
    s.add(
        modelos.Cambio(
            id=datos.id_operacion,
            tratamiento_id=tratamiento_id,
            tipo="correccion",
            version_base=datos.version_base,
            version_resultante=tratamiento.version,
            datos_anteriores=anterior,
            datos_nuevos=anterior | {"eficacia": datos.eficacia},
            realizado_en=ahora,
            recibido_en=ahora,
        )
    )
    s.commit()
    s.refresh(tratamiento)
    return tratamiento


def a_esquema(s: Session, t: modelos.Tratamiento) -> Tratamiento:
    return a_esquemas(s, [t])[0]


def a_esquemas(s: Session, filas: Sequence[modelos.Tratamiento]) -> list[Tratamiento]:
    """Tratamientos con sus líneas: parcelas por número de orden y productos por nombre.

    Las líneas de todos se leen con dos consultas, para que una página no haga una por tratamiento.
    """
    ids = [t.id for t in filas]
    parcelas: dict[uuid.UUID, list[ParcelaTratada]] = {id_: [] for id_ in ids}
    lineas_parcela = s.exec(
        select(modelos.TratamientoParcela, modelos.Parcela.numero_orden)
        .join(modelos.Parcela)
        .where(col(modelos.TratamientoParcela.tratamiento_id).in_(ids))
        .order_by(col(modelos.Parcela.numero_orden))
    )
    superficies: dict[uuid.UUID, list[Decimal]] = {id_: [] for id_ in ids}
    for linea, numero_orden in lineas_parcela:
        superficies[linea.tratamiento_id].append(linea.superficie_tratada)
        parcelas[linea.tratamiento_id].append(
            ParcelaTratada(
                parcela_id=linea.parcela_id,
                numero_orden=numero_orden,
                superficie_tratada=float(linea.superficie_tratada),
                cultivo_especie=linea.cultivo_especie,
                cultivo_variedad=linea.cultivo_variedad,
                producto_semilla=linea.producto_semilla,
                codigo_cultivo=linea.codigo_cultivo,
            )
        )
    productos: dict[uuid.UUID, list[ProductoAplicado]] = {id_: [] for id_ in ids}
    lineas_producto = s.exec(
        select(modelos.TratamientoProducto)
        .join(modelos.Producto)
        .where(col(modelos.TratamientoProducto.tratamiento_id).in_(ids))
        .order_by(col(modelos.Producto.nombre_comercial), col(modelos.Producto.id))
    )
    for aplicado in lineas_producto:
        (dosis,) = calcular_dosis(
            [(aplicado.cantidad, aplicado.unidad_medida)], superficies[aplicado.tratamiento_id]
        )
        productos[aplicado.tratamiento_id].append(
            ProductoAplicado(
                producto_id=aplicado.producto_id,
                cantidad=float(aplicado.cantidad),
                unidad_medida=aplicado.unidad_medida,  # type: ignore[arg-type]
                dosis_por_hectarea=float(dosis.por_hectarea),
                unidad_dosis=dosis.unidad,  # type: ignore[arg-type]
            )
        )
    return [
        Tratamiento(
            id=t.id,
            registrado_en=t.registrado_en.astimezone(UTC),
            fecha=t.fecha,
            problema=t.problema,
            codigo_plaga=t.codigo_plaga,
            aplicador_id=t.aplicador_id,
            asesor_id=t.asesor_id,
            equipo_id=t.equipo_id,
            parcelas=parcelas[t.id],
            productos=productos[t.id],
            eficacia=t.eficacia,  # type: ignore[arg-type]
            observaciones=t.observaciones,
            version=t.version,
            en_conflicto=t.en_conflicto,
        )
        for t in filas
    ]


@dataclass(frozen=True)
class Filtros:
    """Filtros de la lista (REQ-10). El del estado llega en T-54."""

    desde: date | None = None
    hasta: date | None = None
    parcela_id: uuid.UUID | None = None
    producto_id: uuid.UUID | None = None


def listar(
    s: Session, explotacion_id: uuid.UUID, filtros: Filtros, pagina: int, tamano: int
) -> PaginaTratamientos:
    """Página de tratamientos de la explotación, del más reciente al más antiguo, y el total."""
    tabla = modelos.Tratamiento
    condiciones = [col(tabla.explotacion_id) == explotacion_id]
    if filtros.desde is not None:
        condiciones.append(col(tabla.fecha) >= filtros.desde)
    if filtros.hasta is not None:
        condiciones.append(col(tabla.fecha) <= filtros.hasta)
    if filtros.parcela_id is not None:
        lineas = select(modelos.TratamientoParcela.tratamiento_id).where(
            col(modelos.TratamientoParcela.parcela_id) == filtros.parcela_id
        )
        condiciones.append(col(tabla.id).in_(lineas))
    if filtros.producto_id is not None:
        lineas = select(modelos.TratamientoProducto.tratamiento_id).where(
            col(modelos.TratamientoProducto.producto_id) == filtros.producto_id
        )
        condiciones.append(col(tabla.id).in_(lineas))
    total = s.exec(select(func.count()).select_from(tabla).where(*condiciones)).one()
    filas = s.exec(
        select(tabla)
        .where(*condiciones)
        .order_by(col(tabla.fecha).desc(), col(tabla.registrado_en).desc(), col(tabla.id))
        .offset((pagina - 1) * tamano)
        .limit(tamano)
    ).all()
    return PaginaTratamientos(elementos=a_esquemas(s, filas), total=total)
