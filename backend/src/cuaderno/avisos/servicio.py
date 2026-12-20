"""Cálculo de los avisos con los datos de la base (T-216; REQ-80, REQ-86, REQ-87; R80, R84, R91).

Lee el tratamiento (o el borrador), los productos del listado enlazados por su número de registro
normalizado (R87), los demás tratamientos de la explotación para el intervalo y la fecha del
listado, y llama a las reglas puras de `reglas.py`. Los avisos no se guardan: se calculan en cada
petición, así que un listado nuevo o una corrección los cambian sin más (R91).

Las fuentes de norma se buscan en el corpus de la 002: el art. 16 del RD 1311/2012 y el RLG 7 del
anexo I del RD 1049/2022 (R80). Si no están cargados, el aviso sale solo con la fuente del listado.
"""

import uuid
from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from sqlmodel import Session, col, func, select

from cuaderno import modelos
from cuaderno.avisos import reglas
from cuaderno.esquemas.aviso import (
    Aviso,
    AvisosTratamiento,
    Borrador,
    FuenteAviso,
    FuenteNorma,
    FuenteUso,
    ListaAvisos,
)
from cuaderno.esquemas.consulta import Cita
from cuaderno.modelos.corpus import Fragmento, Norma
from cuaderno.modelos.producto_autorizado import ProductoAutorizado, UsoAutorizado


@dataclass(frozen=True)
class _Cita:
    """Dónde está en el corpus el fragmento de cada norma y qué frase literal se cita."""

    norma_id: str
    unidad: str
    extracto: str


CITAS = {
    reglas.NORMA_ART16: _Cita(
        "BOE-A-2012-11605",
        "artículo 16",
        "cada explotación agraria mantendrá actualizado el registro de tratamientos fitosanitarios",
    ),
    reglas.NORMA_RLG7: _Cita(
        "BOE-A-2022-23049",
        "anexo I",
        # La errata «productos fitosanitario» es del texto oficial.
        "el cumplimiento de las condiciones establecidas en la autorización de comercialización de "
        "productos fitosanitario y especificadas en la etiqueta",
    ),
}


def _cita(s: Session, clave: str) -> Cita | None:
    donde = CITAS[clave]
    fila = s.exec(
        select(Fragmento, Norma)
        .join(Norma)
        .where(
            col(Fragmento.norma_id) == donde.norma_id,
            col(Fragmento.unidad) == donde.unidad,
            col(Fragmento.texto).contains(donde.extracto),
        )
        .order_by(col(Fragmento.orden))
    ).first()
    if fila is None:
        return None
    fragmento, norma = fila
    return Cita(
        norma=norma.titulo_corto,
        unidad=fragmento.unidad,
        apartado=fragmento.apartado,
        extracto=donde.extracto,
        texto=fragmento.texto,
        fecha_actualizacion=norma.fecha_actualizacion,
        organismo=norma.organismo,
        url_oficial=fragmento.url,
    )


# --- Datos de la base para las reglas ---


def _normalizado(columna: object) -> object:
    return func.upper(func.replace(columna, " ", ""))


def _listado(s: Session, numeros: Iterable[str]) -> dict[str, reglas.DatosProducto]:
    """Productos del listado enlazados con esos números de registro, con sus usos (R87)."""
    buscados = {reglas.numero_comparable(n) for n in numeros}
    if not buscados:
        return {}
    productos = s.exec(
        select(ProductoAutorizado).where(
            _normalizado(col(ProductoAutorizado.numero_registro)).in_(buscados)  # type: ignore[attr-defined]
        )
    ).all()
    usos: dict[str, list[reglas.UsoListado]] = defaultdict(list)
    for u in s.exec(
        select(UsoAutorizado)
        .where(col(UsoAutorizado.numero_registro).in_([p.numero_registro for p in productos]))
        .order_by(col(UsoAutorizado.id))
    ):
        usos[u.numero_registro].append(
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
        )
    return {
        p.numero_registro: reglas.DatosProducto(
            numero_registro=p.numero_registro,
            nombre=p.nombre,
            estado=p.estado,
            fecha_caducidad=p.fecha_caducidad,
            fecha_cancelacion=p.fecha_cancelacion,
            usos=tuple(usos[p.numero_registro]),
        )
        for p in productos
    }


def _fecha_listado(s: Session) -> date | None:
    return s.exec(select(func.max(ProductoAutorizado.fecha_listado))).one()


@dataclass(frozen=True)
class _Guardado:
    id: uuid.UUID
    datos: reglas.Tratamiento
    numeros: frozenset[str]


def _guardados(s: Session, explotacion_id: uuid.UUID) -> list[_Guardado]:
    """Los tratamientos no anulados de la explotación, del más reciente al más antiguo."""
    filas = s.exec(
        select(modelos.Tratamiento)
        .where(
            col(modelos.Tratamiento.explotacion_id) == explotacion_id,
            col(modelos.Tratamiento.anulado).is_(False),
        )
        .order_by(col(modelos.Tratamiento.fecha).desc(), col(modelos.Tratamiento.id))
    ).all()
    ids = [t.id for t in filas]
    parcelas: dict[uuid.UUID, list[reglas.Parcela]] = defaultdict(list)
    for linea in s.exec(
        select(modelos.TratamientoParcela)
        .where(col(modelos.TratamientoParcela.tratamiento_id).in_(ids))
        .order_by(col(modelos.TratamientoParcela.parcela_id))
    ):
        parcelas[linea.tratamiento_id].append(
            reglas.Parcela(str(linea.parcela_id), linea.codigo_cultivo, linea.superficie_tratada)
        )
    productos: dict[uuid.UUID, list[reglas.ProductoAplicado]] = defaultdict(list)
    for aplicado, producto in s.exec(
        select(modelos.TratamientoProducto, modelos.Producto)
        .join(modelos.Producto)
        .where(col(modelos.TratamientoProducto.tratamiento_id).in_(ids))
        .order_by(col(modelos.Producto.numero_registro), col(modelos.Producto.id))
    ):
        productos[aplicado.tratamiento_id].append(
            reglas.ProductoAplicado(
                producto.numero_registro,
                producto.nombre_comercial,
                aplicado.cantidad,
                aplicado.unidad_medida,
            )
        )
    return [
        _Guardado(
            t.id,
            reglas.Tratamiento(
                fecha=t.fecha,
                eficacia=t.eficacia,
                codigo_plaga=t.codigo_plaga,
                parcelas=tuple(parcelas[t.id]),
                productos=tuple(productos[t.id]),
            ),
            frozenset(p.numero_registro for p in productos[t.id]),
        )
        for t in filas
    ]


def _otros(
    guardados: Sequence[_Guardado], excluido: uuid.UUID | None
) -> list[reglas.OtroTratamiento]:
    return [
        reglas.OtroTratamiento(
            fecha=g.datos.fecha,
            parcela_ids=frozenset(p.parcela_id for p in g.datos.parcelas),
            numeros=g.numeros,
        )
        for g in guardados
        if g.id != excluido
    ]


# --- Esquemas ---


def _fuentes(s: Session, fuentes: Sequence[reglas.Fuente]) -> list[FuenteAviso]:
    resultado: list[FuenteAviso] = []
    for fuente in fuentes:
        if isinstance(fuente, reglas.FuenteNorma):
            cita = _cita(s, fuente.clave)
            if cita is not None:
                resultado.append(FuenteNorma(cita=cita))
            continue
        datos = FuenteUso(
            numero_registro=fuente.numero_registro,
            producto=fuente.producto,
            estado=fuente.estado,
            fecha_listado=fuente.fecha_listado,
        )
        uso = fuente.uso
        if uso is not None:
            datos = datos.model_copy(
                update={
                    "cultivo": uso.cultivo,
                    "plaga": uso.plaga,
                    "dosis_min": None if uso.dosis_min is None else float(uso.dosis_min),
                    "dosis_max": None if uso.dosis_max is None else float(uso.dosis_max),
                    "unidad_dosis": uso.unidad_dosis,
                    "aplicaciones": uso.aplicaciones,
                    "intervalo": uso.intervalo,
                    "condicionamiento": uso.condicionamiento,
                }
            )
        resultado.append(datos)
    return resultado


def _a_esquemas(s: Session, avisos: Sequence[reglas.Aviso]) -> list[Aviso]:
    return [
        Aviso(
            tipo=a.tipo,
            gravedad=a.gravedad,
            parcela_id=None if a.parcela_id is None else uuid.UUID(a.parcela_id),
            mensaje=a.mensaje,
            que_hacer=a.que_hacer,
            fecha_listado=a.fecha_listado,
            fuentes=_fuentes(s, a.fuentes),
        )
        for a in avisos
    ]


def _calcular(
    s: Session,
    datos: reglas.Tratamiento,
    guardados: Sequence[_Guardado],
    excluido: uuid.UUID | None,
    hoy: date,
    *,
    guardado: bool,
) -> list[reglas.Aviso]:
    return reglas.calcular_avisos(
        datos,
        _listado(s, (p.numero_registro for p in datos.productos)),
        _otros(guardados, excluido),
        fecha_listado=_fecha_listado(s),
        hoy=hoy,
        guardado=guardado,
    )


# --- Operaciones ---


def comprobar(s: Session, borrador: Borrador, explotacion_id: uuid.UUID, hoy: date) -> ListaAvisos:
    """Avisos de un borrador ya validado, sin guardar nada (R84)."""
    ids = [linea.producto_id for linea in borrador.productos]
    productos = {
        p.id: p for p in s.exec(select(modelos.Producto).where(col(modelos.Producto.id).in_(ids)))
    }
    datos = reglas.Tratamiento(
        fecha=borrador.fecha,
        eficacia=borrador.eficacia,
        codigo_plaga=borrador.codigo_plaga,
        parcelas=tuple(
            reglas.Parcela(
                str(linea.parcela_id),
                linea.codigo_cultivo,
                Decimal(str(linea.superficie_tratada)),
            )
            for linea in borrador.parcelas
        ),
        productos=tuple(
            reglas.ProductoAplicado(
                productos[linea.producto_id].numero_registro,
                productos[linea.producto_id].nombre_comercial,
                Decimal(str(linea.cantidad)),
                linea.unidad_medida,
            )
            for linea in borrador.productos
        ),
    )
    guardados = _guardados(s, explotacion_id)
    avisos = _calcular(s, datos, guardados, borrador.id, hoy, guardado=False)
    return ListaAvisos(avisos=_a_esquemas(s, avisos))


def de_tratamiento(
    s: Session, tratamiento_id: uuid.UUID, explotacion_id: uuid.UUID, hoy: date
) -> AvisosTratamiento:
    """Avisos de un tratamiento guardado de la explotación; ninguno si está anulado."""
    guardados = _guardados(s, explotacion_id)
    este = next((g for g in guardados if g.id == tratamiento_id), None)
    if este is None:
        return AvisosTratamiento(tratamiento_id=tratamiento_id, avisos=[])
    avisos = _calcular(s, este.datos, guardados, este.id, hoy, guardado=True)
    return AvisosTratamiento(tratamiento_id=tratamiento_id, avisos=_a_esquemas(s, avisos))


def de_explotacion(s: Session, explotacion_id: uuid.UUID, hoy: date) -> list[AvisosTratamiento]:
    """Los tratamientos con avisos, del más reciente al más antiguo (H1-11)."""
    guardados = _guardados(s, explotacion_id)
    resultado = []
    for g in guardados:
        avisos = _calcular(s, g.datos, guardados, g.id, hoy, guardado=True)
        if avisos:
            resultado.append(AvisosTratamiento(tratamiento_id=g.id, avisos=_a_esquemas(s, avisos)))
    return resultado
