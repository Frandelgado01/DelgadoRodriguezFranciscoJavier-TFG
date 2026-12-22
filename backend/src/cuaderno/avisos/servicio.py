"""Cálculo de los avisos con los datos de la base (T-216; REQ-80, REQ-86, REQ-87; R80, R84, R91).

Lee el tratamiento (o el borrador), los productos del listado enlazados por su número de registro
normalizado (R87), los demás tratamientos de la explotación para el intervalo (para un borrador,
solo los de las mismas parcelas y productos; T-231) y la fecha del listado, y llama a las reglas
puras de `reglas.py`. Los avisos no se guardan: se calculan en cada petición, así que un listado
nuevo o una corrección los cambian sin más (R91).

`para_preguntar` prepara la pregunta al asistente desde un aviso (T-227; REQ-88; R86).

Las fuentes de norma se buscan en el corpus de la 002: el art. 16 y el anexo III del RD
1311/2012 y el RLG 7 del anexo I del RD 1049/2022 (R80). Si no están cargados, el aviso sale solo
con la fuente del listado.
"""

import uuid
from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from sqlmodel import Session, col, func, select

from cuaderno import modelos
from cuaderno.avisos import pregunta, reglas
from cuaderno.consultas.buscar import Resultado
from cuaderno.consultas.servicio import Contexto
from cuaderno.dominio.dosis import calcular_dosis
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
from cuaderno.modelos.catalogo import CultivoListado, PlagaListado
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
    reglas.NORMA_ANEXO3: _Cita(
        "BOE-A-2012-11605",
        "anexo III",
        # Con la letra: la Parte II, de los usos no agrarios, lo repite como «i.».
        "j. Valoración de la eficacia del tratamiento.",
    ),
    reglas.NORMA_RLG7: _Cita(
        "BOE-A-2022-23049",
        "anexo I",
        # La errata «productos fitosanitario» es del texto oficial.
        "el cumplimiento de las condiciones establecidas en la autorización de comercialización de "
        "productos fitosanitario y especificadas en la etiqueta",
    ),
}


def _fragmento(s: Session, clave: str) -> tuple[Fragmento, Norma] | None:
    donde = CITAS[clave]
    return s.exec(
        select(Fragmento, Norma)
        .join(Norma)
        .where(
            col(Fragmento.norma_id) == donde.norma_id,
            col(Fragmento.unidad) == donde.unidad,
            col(Fragmento.texto).contains(donde.extracto),
        )
        .order_by(col(Fragmento.orden))
    ).first()


def _cita(s: Session, clave: str) -> Cita | None:
    donde = CITAS[clave]
    fila = _fragmento(s, clave)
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


def _por_parcela(guardados: Iterable[_Guardado]) -> dict[str, list[_Guardado]]:
    resultado: dict[str, list[_Guardado]] = defaultdict(list)
    for g in guardados:
        for parcela in g.datos.parcelas:
            resultado[parcela.parcela_id].append(g)
    return resultado


def _otros_comparables(
    s: Session, datos: reglas.Tratamiento, excluido: uuid.UUID | None, explotacion_id: uuid.UUID
) -> list[reglas.OtroTratamiento]:
    """Los otros tratamientos no anulados con alguna de sus parcelas y de sus productos (REQ-85).

    Son los únicos que cuentan para el intervalo. El número de registro se compara aquí, con la
    misma función que las reglas, y no en la base, para que el resultado sea el mismo.
    """
    buscados = {reglas.numero_comparable(p.numero_registro) for p in datos.productos}
    numeros = {
        id_: numero
        for id_, numero in s.exec(
            select(modelos.Producto.id, modelos.Producto.numero_registro).where(
                col(modelos.Producto.explotacion_id) == explotacion_id
            )
        )
        if reglas.numero_comparable(numero) in buscados
    }
    filas = s.exec(
        select(
            col(modelos.Tratamiento.id),
            col(modelos.Tratamiento.fecha),
            col(modelos.TratamientoParcela.parcela_id),
            col(modelos.TratamientoProducto.producto_id),
        )
        .join(
            modelos.TratamientoParcela,
            col(modelos.TratamientoParcela.tratamiento_id) == col(modelos.Tratamiento.id),
        )
        .join(
            modelos.TratamientoProducto,
            col(modelos.TratamientoProducto.tratamiento_id) == col(modelos.Tratamiento.id),
        )
        .where(
            col(modelos.Tratamiento.explotacion_id) == explotacion_id,
            col(modelos.Tratamiento.anulado).is_(False),
            col(modelos.TratamientoParcela.parcela_id).in_(
                [uuid.UUID(p.parcela_id) for p in datos.parcelas]
            ),
            col(modelos.TratamientoProducto.producto_id).in_(numeros),
        )
    ).all()
    fechas: dict[uuid.UUID, date] = {}
    parcelas: dict[uuid.UUID, set[str]] = defaultdict(set)
    aplicados: dict[uuid.UUID, set[str]] = defaultdict(set)
    for id_, fecha, parcela_id, producto_id in filas:
        if id_ == excluido:
            continue
        fechas[id_] = fecha
        parcelas[id_].add(str(parcela_id))
        aplicados[id_].add(numeros[producto_id])
    return [
        reglas.OtroTratamiento(fecha, frozenset(parcelas[id_]), frozenset(aplicados[id_]))
        for id_, fecha in fechas.items()
    ]


# --- Esquemas ---


type _Citas = dict[str, Cita | None]
"""Citas de las normas ya leídas en la petición."""


def _fuentes(s: Session, fuentes: Sequence[reglas.Fuente], citas: _Citas) -> list[FuenteAviso]:
    resultado: list[FuenteAviso] = []
    for fuente in fuentes:
        if isinstance(fuente, reglas.FuenteNorma):
            if fuente.clave not in citas:
                citas[fuente.clave] = _cita(s, fuente.clave)
            cita = citas[fuente.clave]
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


def _a_esquemas(
    s: Session, avisos: Sequence[reglas.Aviso], citas: _Citas | None = None
) -> list[Aviso]:
    """Los avisos del contrato; con varios tratamientos, `citas` evita leer cada norma otra vez."""
    leidas = {} if citas is None else citas
    return [
        Aviso(
            tipo=a.tipo,
            gravedad=a.gravedad,
            parcela_id=None if a.parcela_id is None else uuid.UUID(a.parcela_id),
            numero_registro=a.numero_registro,
            mensaje=a.mensaje,
            que_hacer=a.que_hacer,
            fecha_listado=a.fecha_listado,
            fuentes=_fuentes(s, a.fuentes, leidas),
        )
        for a in avisos
    ]


def _calcular(
    s: Session,
    datos: reglas.Tratamiento,
    otros: Sequence[reglas.OtroTratamiento],
    hoy: date,
    *,
    guardado: bool,
) -> list[reglas.Aviso]:
    return reglas.calcular_avisos(
        datos,
        _listado(s, (p.numero_registro for p in datos.productos)),
        otros,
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
    otros = _otros_comparables(s, datos, borrador.id, explotacion_id)
    avisos = _calcular(s, datos, otros, hoy, guardado=False)
    return ListaAvisos(avisos=_a_esquemas(s, avisos))


def de_tratamiento(
    s: Session, tratamiento_id: uuid.UUID, explotacion_id: uuid.UUID, hoy: date
) -> AvisosTratamiento:
    """Avisos de un tratamiento guardado de la explotación; ninguno si está anulado."""
    guardados = _guardados(s, explotacion_id)
    este = next((g for g in guardados if g.id == tratamiento_id), None)
    if este is None:
        return AvisosTratamiento(tratamiento_id=tratamiento_id, avisos=[])
    avisos = _calcular(s, este.datos, _otros(guardados, este.id), hoy, guardado=True)
    return AvisosTratamiento(tratamiento_id=tratamiento_id, avisos=_a_esquemas(s, avisos))


def de_explotacion(s: Session, explotacion_id: uuid.UUID, hoy: date) -> list[AvisosTratamiento]:
    """Los tratamientos con avisos, del más reciente al más antiguo (H1-11)."""
    guardados = _guardados(s, explotacion_id)
    # Una sola lectura por petición, no una por tratamiento (T-231).
    listado = _listado(s, {numero for g in guardados for numero in g.numeros})
    fecha_listado = _fecha_listado(s)
    citas: _Citas = {}
    por_parcela = _por_parcela(guardados)
    resultado = []
    for g in guardados:
        # Para el intervalo solo cuentan los de sus parcelas (REQ-85).
        vecinos = {o.id: o for p in g.datos.parcelas for o in por_parcela[p.parcela_id]}
        avisos = reglas.calcular_avisos(
            g.datos,
            listado,
            _otros(list(vecinos.values()), g.id),
            fecha_listado=fecha_listado,
            hoy=hoy,
            guardado=True,
        )
        if avisos:
            resultado.append(
                AvisosTratamiento(tratamiento_id=g.id, avisos=_a_esquemas(s, avisos, citas))
            )
    return resultado


# --- Preguntar al asistente desde un aviso (R86) ---


@dataclass(frozen=True)
class AvisoPreguntado:
    pregunta: str
    contexto: Contexto


def _es_el_aviso(
    a: reglas.Aviso, tipo: str, parcela_id: uuid.UUID | None, numero: str | None
) -> bool:
    if a.tipo != tipo or a.parcela_id != (None if parcela_id is None else str(parcela_id)):
        return False
    if numero is None:
        return True
    return a.numero_registro is not None and reglas.numero_comparable(
        a.numero_registro
    ) == reglas.numero_comparable(numero)


def _fragmentos_de_normas(s: Session, fuentes: Sequence[reglas.Fuente]) -> list[Resultado]:
    resultado = []
    for fuente in fuentes:
        if not isinstance(fuente, reglas.FuenteNorma):
            continue
        fila = _fragmento(s, fuente.clave)
        if fila is None:
            continue
        f, norma = fila
        resultado.append(
            Resultado(
                fragmento_id=f.id,
                norma_id=f.norma_id,
                titulo_corto=norma.titulo_corto,
                unidad=f.unidad,
                apartado=f.apartado,
                titulo=f.titulo,
                texto=f.texto,
                fecha_vigencia=f.fecha_vigencia,
                url=f.url,
            )
        )
    return resultado


def _productos(
    datos: reglas.Tratamiento, numero: str | None, s: Session
) -> list[pregunta.ProductoPreguntado]:
    """El del aviso, o todos si es de todo el tratamiento, con su dosis."""
    listado = _listado(s, (p.numero_registro for p in datos.productos))
    por_numero = {reglas.numero_comparable(n): d for n, d in listado.items()}
    dosis = calcular_dosis(
        [(p.cantidad, p.unidad) for p in datos.productos], [x.superficie for x in datos.parcelas]
    )
    resultado = []
    for p, d in zip(datos.productos, dosis, strict=True):
        comparable = reglas.numero_comparable(p.numero_registro)
        if numero is not None and comparable != reglas.numero_comparable(numero):
            continue
        del_listado = por_numero.get(comparable)
        nombre = del_listado.nombre if del_listado else p.nombre
        texto = f"{reglas.numero_en_espanol(d.por_hectarea)} {d.unidad}"
        resultado.append(pregunta.ProductoPreguntado(nombre, p.numero_registro, texto))
    return resultado


def para_preguntar(
    s: Session,
    tratamiento_id: uuid.UUID,
    explotacion_id: uuid.UUID,
    hoy: date,
    tipo: str,
    parcela_id: uuid.UUID | None,
    numero_registro: str | None,
) -> AvisoPreguntado | None:
    """La pregunta y las fuentes del aviso; None si el tratamiento ya no lo tiene (REQ-88)."""
    guardados = _guardados(s, explotacion_id)
    este = next((g for g in guardados if g.id == tratamiento_id), None)
    if este is None:
        return None
    avisos = _calcular(s, este.datos, _otros(guardados, este.id), hoy, guardado=True)
    aviso = next((a for a in avisos if _es_el_aviso(a, tipo, parcela_id, numero_registro)), None)
    if aviso is None:
        return None
    datos = este.datos
    parcelas = [p for p in datos.parcelas if aviso.parcela_id in (None, p.parcela_id)]
    codigos = [p.codigo_cultivo for p in parcelas if p.codigo_cultivo]
    cultivos = s.exec(
        select(CultivoListado.nombre).where(col(CultivoListado.codigo).in_(codigos))
    ).all()
    plaga = None if datos.codigo_plaga is None else s.get(PlagaListado, datos.codigo_plaga)
    usos = [f for f in aviso.fuentes if isinstance(f, reglas.FuenteListado)]
    fragmentos = [*pregunta.fragmentos_de_usos(usos), *_fragmentos_de_normas(s, aviso.fuentes)]
    productos = _productos(datos, aviso.numero_registro, s)
    texto = pregunta.componer(
        aviso.tipo,
        aviso.mensaje,
        datos.fecha,
        sorted(set(cultivos)),
        None if plaga is None else plaga.nombre,
        productos,
        usos_totales=len(usos),
    )
    normas = [pregunta.norma_listado(aviso.fecha_listado)] if aviso.fecha_listado else []
    admitidos = pregunta.valores_admitidos(
        aviso.mensaje, datos.fecha, productos, [f.titulo_corto for f in fragmentos]
    )
    return AvisoPreguntado(
        texto, Contexto(fragmentos, normas, admitidos, pregunta.MENSAJE_SIN_EXPLICACION)
    )
