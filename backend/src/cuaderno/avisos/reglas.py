"""Reglas de los avisos del cuaderno (T-214; REQ-80 a REQ-87; research R83).

Funciones puras: reciben el tratamiento (o el borrador), los datos del listado de sus productos,
los otros tratamientos de las mismas parcelas, la fecha del listado y la de hoy, y devuelven los
avisos en un orden fijo. Sin base de datos, sin red y sin IA: los mismos datos dan siempre el mismo
resultado (REQ-86). Los mensajes salen de plantillas en lenguaje llano.

- Eficacia (REQ-81): falta o ha vencido el plazo de un mes (R89).
- Producto (REQ-82): no figura, cancelado en la fecha del tratamiento o con la fecha de caducidad
  anterior; se dice solo lo que da el listado y se remite a la etiqueta o al asesor.
- Cultivo y plaga (REQ-83), por parcela, con la jerarquía de códigos (R82).
- Dosis (REQ-84), una para todo el tratamiento, solo en kg/ha o l/ha con la misma unidad.
- Intervalo (REQ-85), por parcela, con otros tratamientos del mismo producto antes o después.
- Con varios usos aplicables se compara con el más permisivo (REQ-86).
- Sin el cultivo del listado (tratamientos anteriores a la 008) solo se avisa de que faltan datos.
- El consejo (REQ-87) solo dice «corrige el tratamiento» antes de guardarlo: uno ya guardado no se
  puede corregir en la aplicación, solo completar su eficacia (REQ-93).
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal
from typing import Literal

from cuaderno.avisos.codigos import cubre_cultivo, cubre_plaga
from cuaderno.avisos.listado import dosis_comparable
from cuaderno.avisos.plazo import vencimiento_eficacia
from cuaderno.dominio.dosis import calcular_dosis

TipoAviso = Literal[
    "falta_eficacia",
    "eficacia_vencida",
    "producto_no_figura",
    "producto_cancelado",
    "producto_caducado",
    "faltan_datos_listado",
    "cultivo_no_autorizado",
    "plaga_no_autorizada",
    "dosis_superior",
    "intervalo_menor",
]
Gravedad = Literal["falta", "posible_incumplimiento"]

# Orden fijo (REQ-86): primero los posibles incumplimientos; dentro, el orden de los tipos del
# contrato de la 008.
ORDEN_TIPOS: tuple[TipoAviso, ...] = (
    "falta_eficacia",
    "eficacia_vencida",
    "producto_no_figura",
    "producto_cancelado",
    "producto_caducado",
    "faltan_datos_listado",
    "cultivo_no_autorizado",
    "plaga_no_autorizada",
    "dosis_superior",
    "intervalo_menor",
)
ORDEN_GRAVEDAD: tuple[Gravedad, ...] = ("posible_incumplimiento", "falta")

# Normas citadas (R80); el servicio busca su fragmento en el corpus.
NORMA_ART16 = "rd1311_art16"  # RD 1311/2012, art. 16: registro y plazo de un mes
NORMA_ANEXO3 = "rd1311_anexo3"  # RD 1311/2012, anexo III, Parte I: nombra la eficacia (T-233)
NORMA_RLG7 = "rd1049_rlg7"  # RD 1049/2022, anexo I, RLG 7: condiciones de la autorización

# Unidad de la cantidad del tratamiento con la que se compara cada unidad de dosis (R81).
UNIDAD_CANTIDAD = {"Kg/ha": "kg", "l/ha": "L"}


@dataclass(frozen=True)
class UsoListado:
    """Uso autorizado de un producto, con sus literales y lo interpretado en la importación."""

    codigo_cultivo: str
    cultivo: str
    codigo_plaga: str
    plaga: str | None
    dosis_min: Decimal | None
    dosis_max: Decimal | None
    unidad_dosis: str
    aplicaciones: str
    intervalo: str
    intervalo_min_dias: int | None
    condicionamiento: str | None


@dataclass(frozen=True)
class DatosProducto:
    """Producto del listado con sus usos."""

    numero_registro: str
    nombre: str
    estado: str
    fecha_caducidad: date | None
    fecha_cancelacion: date | None
    usos: tuple[UsoListado, ...]


@dataclass(frozen=True)
class Parcela:
    parcela_id: str
    codigo_cultivo: str | None
    superficie: Decimal


@dataclass(frozen=True)
class ProductoAplicado:
    """Producto del tratamiento: el número de registro que anotó el agricultor y su cantidad."""

    numero_registro: str
    nombre: str
    cantidad: Decimal
    unidad: str  # «kg» o «L»


@dataclass(frozen=True)
class Tratamiento:
    fecha: date
    eficacia: str | None
    codigo_plaga: str | None
    parcelas: tuple[Parcela, ...]
    productos: tuple[ProductoAplicado, ...]


@dataclass(frozen=True)
class OtroTratamiento:
    """Otro tratamiento de la explotación, para el intervalo: su fecha, parcelas y productos."""

    fecha: date
    parcela_ids: frozenset[str]
    numeros: frozenset[str]  # números de registro de sus productos, tal como se anotaron


@dataclass(frozen=True)
class FuenteListado:
    """Datos del producto en el listado y, si es de un uso, el uso literal (REQ-87)."""

    numero_registro: str
    producto: str
    estado: str
    fecha_listado: date
    uso: UsoListado | None
    fecha_cancelacion: date | None = None  # solo en el aviso que causa cada fecha (REQ-82)
    fecha_caducidad: date | None = None


@dataclass(frozen=True)
class FuenteNorma:
    """Norma del corpus que respalda el aviso (R80)."""

    clave: str


Fuente = FuenteListado | FuenteNorma

# El art. 16 da el plazo, pero no nombra la eficacia; el anexo III, sí.
FUENTES_EFICACIA = (FuenteNorma(NORMA_ART16), FuenteNorma(NORMA_ANEXO3))


@dataclass(frozen=True)
class Aviso:
    tipo: TipoAviso
    gravedad: Gravedad
    mensaje: str
    que_hacer: str
    fuentes: tuple[Fuente, ...]
    parcela_id: str | None = None
    fecha_listado: date | None = None
    numero_registro: str | None = None  # producto del aviso, para ordenar y para la pregunta (H14)


# --- Formato ---


def numero_comparable(numero_registro: str) -> str:
    """Sin espacios y en mayúsculas, sin quitar «ES-» (R87)."""
    return "".join(numero_registro.split()).upper()


def _fecha(valor: date) -> str:
    return valor.strftime("%d/%m/%Y")


def numero_en_espanol(valor: Decimal) -> str:
    """«2,5» o «0,5»: con coma y sin ceros de más."""
    texto = format(valor.normalize(), "f")
    return texto.replace(".", ",")


def _lista(nombres: Sequence[str]) -> str:
    unicos = sorted(set(nombres))
    if len(unicos) == 1:
        return f"«{unicos[0]}»"
    return ", ".join(f"«{n}»" for n in unicos[:-1]) + f" y «{unicos[-1]}»"


QUE_HACER_LISTADO = (
    "Revisa la etiqueta del producto o consulta a tu asesor. "
    "Si te equivocaste al anotarlo, corrige el tratamiento."
)
QUE_HACER_SIN_CULTIVO = "Si quieres comprobarlo, corrige el tratamiento y elige el cultivo."
# Los mismos consejos cuando el tratamiento ya está guardado.
QUE_HACER_GUARDADO = {
    QUE_HACER_LISTADO: (
        "Revisa la etiqueta del producto o consulta a tu asesor. "
        "Un tratamiento ya guardado no se puede corregir en la aplicación."
    ),
    QUE_HACER_SIN_CULTIVO: (
        "Compruébalo tú en la etiqueta del producto o consulta a tu asesor. "
        "Un tratamiento ya guardado no se puede corregir en la aplicación."
    ),
}


# --- Reglas ---


def _eficacia(t: Tratamiento, hoy: date) -> list[Aviso]:
    if t.eficacia is not None:
        return []
    vence = vencimiento_eficacia(t.fecha)
    if hoy > vence:
        return [
            Aviso(
                tipo="eficacia_vencida",
                gravedad="falta",
                mensaje=(
                    "Falta anotar la eficacia del tratamiento. El plazo de un mes venció el "
                    f"{_fecha(vence)}."
                ),
                que_hacer="Anótala cuanto antes desde el detalle del tratamiento.",
                fuentes=FUENTES_EFICACIA,
            )
        ]
    return [
        Aviso(
            tipo="falta_eficacia",
            gravedad="falta",
            mensaje=(
                "Falta anotar la eficacia del tratamiento. Tienes hasta el "
                f"{_fecha(vence)} (un mes desde el tratamiento)."
            ),
            que_hacer="Cuando veas el resultado, anótala desde el detalle del tratamiento.",
            fuentes=FUENTES_EFICACIA,
        )
    ]


def _fuente(d: DatosProducto, fecha_listado: date, u: UsoListado | None = None) -> FuenteListado:
    return FuenteListado(d.numero_registro, d.nombre, d.estado, fecha_listado, u)


def _con_usos(
    d: DatosProducto, usos: Sequence[UsoListado], fecha_listado: date
) -> tuple[Fuente, ...]:
    return tuple(_fuente(d, fecha_listado, u) for u in usos) + (FuenteNorma(NORMA_RLG7),)


def _producto(
    t: Tratamiento, p: ProductoAplicado, d: DatosProducto, fecha_listado: date
) -> list[Aviso]:
    """REQ-82: cancelado en la fecha del tratamiento o con la fecha de caducidad anterior."""
    comun = {
        "gravedad": "posible_incumplimiento",
        "que_hacer": (
            "El listado no dice si se podía usar. Revisa la etiqueta del producto o consulta a tu "
            "asesor."
        ),
        "fecha_listado": fecha_listado,
        "numero_registro": d.numero_registro,
    }
    fuente = _fuente(d, fecha_listado)
    avisos: list[Aviso] = []
    if d.fecha_cancelacion is not None and d.fecha_cancelacion <= t.fecha:
        avisos.append(
            Aviso(
                tipo="producto_cancelado",
                mensaje=(
                    f"En el listado del MAPA del {_fecha(fecha_listado)}, «{d.nombre}» "
                    f"(nº {d.numero_registro}) figura como cancelado desde el "
                    f"{_fecha(d.fecha_cancelacion)}, antes del tratamiento ({_fecha(t.fecha)})."
                ),
                fuentes=(
                    replace(fuente, fecha_cancelacion=d.fecha_cancelacion),
                    FuenteNorma(NORMA_RLG7),
                ),
                **comun,  # type: ignore[arg-type]
            )
        )
    if d.fecha_caducidad is not None and d.fecha_caducidad < t.fecha:
        avisos.append(
            Aviso(
                tipo="producto_caducado",
                mensaje=(
                    f"En el listado del MAPA del {_fecha(fecha_listado)}, la fecha de caducidad de "
                    f"«{d.nombre}» (nº {d.numero_registro}) es el {_fecha(d.fecha_caducidad)}, "
                    f"anterior al tratamiento ({_fecha(t.fecha)}). Su estado es «{d.estado}»"
                    + (": puede estar en renovación." if d.estado == "Vigente" else ".")
                ),
                fuentes=(
                    replace(fuente, fecha_caducidad=d.fecha_caducidad),
                    FuenteNorma(NORMA_RLG7),
                ),
                **comun,  # type: ignore[arg-type]
            )
        )
    return avisos


def _usos_parcela(
    t: Tratamiento, p: ProductoAplicado, d: DatosProducto, parcela: Parcela, fecha_listado: date
) -> tuple[list[Aviso], list[UsoListado]]:
    """REQ-83: avisos de cultivo o plaga de una parcela y los usos que le aplican."""
    codigo = parcela.codigo_cultivo or ""
    del_cultivo = [u for u in d.usos if cubre_cultivo(u.codigo_cultivo, codigo)]
    comun = {
        "gravedad": "posible_incumplimiento",
        "que_hacer": QUE_HACER_LISTADO,
        "parcela_id": parcela.parcela_id,
        "fecha_listado": fecha_listado,
        "numero_registro": d.numero_registro,
    }
    nombre = f"«{d.nombre}» (nº {d.numero_registro})"
    if not d.usos:
        aviso = Aviso(
            tipo="cultivo_no_autorizado",
            mensaje=f"{nombre} no tiene usos autorizados en el listado del MAPA.",
            fuentes=_con_usos(d, [], fecha_listado),
            **comun,  # type: ignore[arg-type]
        )
        return [aviso], []
    if not del_cultivo:
        aviso = Aviso(
            tipo="cultivo_no_autorizado",
            mensaje=(
                f"{nombre} no figura autorizado para el cultivo de esta parcela. Según el listado, "
                f"está autorizado en {_lista([u.cultivo for u in d.usos])}."
            ),
            fuentes=_con_usos(d, d.usos, fecha_listado),
            **comun,  # type: ignore[arg-type]
        )
        return [aviso], []
    if t.codigo_plaga is None:
        return [], del_cultivo
    aplicables = [u for u in del_cultivo if cubre_plaga(u.codigo_plaga, t.codigo_plaga)]
    if not aplicables:
        plagas = [u.plaga or u.codigo_plaga for u in del_cultivo]
        aviso = Aviso(
            tipo="plaga_no_autorizada",
            mensaje=(
                f"{nombre} no figura autorizado contra esta plaga en el cultivo de esta parcela. "
                f"En ese cultivo está autorizado contra {_lista(plagas)}."
            ),
            fuentes=_con_usos(d, del_cultivo, fecha_listado),
            **comun,  # type: ignore[arg-type]
        )
        return [aviso], []
    return [], aplicables


def _dosis(
    t: Tratamiento,
    p: ProductoAplicado,
    d: DatosProducto,
    aplicables: Sequence[UsoListado],
    fecha_listado: date,
) -> list[Aviso]:
    """REQ-84: la dosis del tratamiento frente a la máxima más permisiva comparable.

    Si la máxima está en kg/ha o l/ha pero la cantidad, en la otra unidad, no se compara y se dice
    por qué con un aviso informativo de faltan datos (T-235).
    """
    por_hectarea = [
        u for u in aplicables if u.dosis_max is not None and dosis_comparable(u.unidad_dosis)
    ]
    comparables = [u for u in por_hectarea if UNIDAD_CANTIDAD.get(u.unidad_dosis) == p.unidad]
    if not comparables and por_hectarea:
        unidades = sorted({u.unidad_dosis for u in por_hectarea})
        return [
            Aviso(
                tipo="faltan_datos_listado",
                gravedad="falta",
                mensaje=(
                    f"No se ha comprobado la dosis de «{d.nombre}» (nº {d.numero_registro}): la "
                    f"cantidad está en {p.unidad} y la dosis máxima del listado, en "
                    f"{_lista(unidades)}, así que no se pueden comparar."
                ),
                que_hacer=QUE_HACER_LISTADO,
                fuentes=_con_usos(d, por_hectarea, fecha_listado),
                fecha_listado=fecha_listado,
                numero_registro=d.numero_registro,
            )
        ]
    if not comparables:
        return []
    [dosis] = calcular_dosis([(p.cantidad, p.unidad)], [x.superficie for x in t.parcelas])
    maxima = max(u.dosis_max for u in comparables if u.dosis_max is not None)
    if dosis.por_hectarea <= maxima:
        return []
    return [
        Aviso(
            tipo="dosis_superior",
            gravedad="posible_incumplimiento",
            mensaje=(
                f"La dosis de «{d.nombre}» (nº {d.numero_registro}) es de "
                f"{numero_en_espanol(dosis.por_hectarea)} {dosis.unidad}, mayor que la máxima "
                f"autorizada para este uso ({numero_en_espanol(maxima)} {dosis.unidad})."
            ),
            que_hacer=QUE_HACER_LISTADO,
            fuentes=_con_usos(d, comparables, fecha_listado),
            fecha_listado=fecha_listado,
            numero_registro=d.numero_registro,
        )
    ]


def _intervalo(
    t: Tratamiento,
    d: DatosProducto,
    parcela: Parcela,
    aplicables: Sequence[UsoListado],
    otros: Sequence[OtroTratamiento],
    fecha_listado: date,
) -> list[Aviso]:
    """REQ-85: otro tratamiento del mismo producto en la parcela a menos días que el intervalo."""
    con_intervalo = [u for u in aplicables if u.intervalo_min_dias is not None]
    if not con_intervalo:
        return []
    minimo = min(u.intervalo_min_dias for u in con_intervalo if u.intervalo_min_dias is not None)
    numero = numero_comparable(d.numero_registro)
    cercanos = sorted(
        (abs((o.fecha - t.fecha).days), o.fecha)
        for o in otros
        if parcela.parcela_id in o.parcela_ids
        and numero in {numero_comparable(n) for n in o.numeros}
    )
    if not cercanos or cercanos[0][0] >= minimo:
        return []
    dias, fecha = cercanos[0]
    return [
        Aviso(
            tipo="intervalo_menor",
            gravedad="posible_incumplimiento",
            mensaje=(
                f"En esta parcela hay otro tratamiento con «{d.nombre}» (nº {d.numero_registro}) "
                f"el {_fecha(fecha)}, a {dias} días de este. El intervalo mínimo autorizado entre "
                f"aplicaciones es de {minimo} días."
            ),
            que_hacer=QUE_HACER_LISTADO,
            fuentes=_con_usos(d, con_intervalo, fecha_listado),
            parcela_id=parcela.parcela_id,
            fecha_listado=fecha_listado,
            numero_registro=d.numero_registro,
        )
    ]


def _del_listado(
    t: Tratamiento,
    productos: Mapping[str, DatosProducto],
    otros: Sequence[OtroTratamiento],
    fecha_listado: date,
) -> list[Aviso]:
    if any(not p.codigo_cultivo for p in t.parcelas):
        return [
            Aviso(
                tipo="faltan_datos_listado",
                gravedad="falta",
                mensaje=(
                    "Este tratamiento no tiene el cultivo del listado del MAPA, así que no se "
                    "puede comprobar con los usos autorizados."
                ),
                que_hacer=QUE_HACER_SIN_CULTIVO,
                fuentes=(FuenteNorma(NORMA_RLG7),),
            )
        ]
    por_numero = {numero_comparable(n): d for n, d in productos.items()}
    avisos: list[Aviso] = []
    for p in t.productos:
        d = por_numero.get(numero_comparable(p.numero_registro))
        if d is None:
            avisos.append(
                Aviso(
                    tipo="producto_no_figura",
                    gravedad="posible_incumplimiento",
                    mensaje=(
                        f"«{p.nombre}» (nº {p.numero_registro}) no figura en el listado del MAPA "
                        f"del {_fecha(fecha_listado)}."
                    ),
                    que_hacer=(
                        "Comprueba el número de registro en la etiqueta. Si es correcto, consulta "
                        "a tu asesor."
                    ),
                    fuentes=(FuenteNorma(NORMA_RLG7),),
                    fecha_listado=fecha_listado,
                    numero_registro=p.numero_registro,
                )
            )
            continue
        avisos += _producto(t, p, d, fecha_listado)
        aplicables_todas: list[UsoListado] = []
        for parcela in t.parcelas:
            del_uso, aplicables = _usos_parcela(t, p, d, parcela, fecha_listado)
            avisos += del_uso
            avisos += _intervalo(t, d, parcela, aplicables, otros, fecha_listado)
            aplicables_todas += [u for u in aplicables if u not in aplicables_todas]
        avisos += _dosis(t, p, d, aplicables_todas, fecha_listado)
    return avisos


def _clave(aviso: Aviso) -> tuple[int, int, str, str, str]:
    return (
        ORDEN_GRAVEDAD.index(aviso.gravedad),
        ORDEN_TIPOS.index(aviso.tipo),
        aviso.parcela_id or "",
        aviso.numero_registro or "",
        aviso.mensaje,
    )


def calcular_avisos(
    tratamiento: Tratamiento,
    productos: Mapping[str, DatosProducto],
    otros: Sequence[OtroTratamiento],
    *,
    fecha_listado: date | None,
    hoy: date,
    guardado: bool = False,
) -> list[Aviso]:
    """Avisos del tratamiento en orden fijo. Sin listado importado, solo los de la eficacia.

    Con `guardado`, los consejos no proponen corregirlo.
    """
    avisos = _eficacia(tratamiento, hoy)
    if fecha_listado is not None:
        avisos += _del_listado(tratamiento, productos, otros, fecha_listado)
    if guardado:
        avisos = [
            replace(a, que_hacer=QUE_HACER_GUARDADO.get(a.que_hacer, a.que_hacer)) for a in avisos
        ]
    return sorted(avisos, key=_clave)
