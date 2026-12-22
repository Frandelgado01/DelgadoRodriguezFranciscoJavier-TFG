"""Pruebas de las reglas de los avisos, sin base de datos (T-213; REQ-81 a REQ-86; research R83).

Funciones puras: reciben el tratamiento, los datos del listado de sus productos, los otros
tratamientos de las mismas parcelas, la fecha del listado y la de hoy, y devuelven los avisos en
un orden fijo. Los usos son datos de prueba con la forma del listado del MAPA.
"""

from dataclasses import replace
from datetime import date
from decimal import Decimal

from cuaderno.avisos.reglas import (
    NORMA_ANEXO3,
    NORMA_ART16,
    NORMA_RLG7,
    Aviso,
    DatosProducto,
    FuenteListado,
    FuenteNorma,
    OtroTratamiento,
    Parcela,
    ProductoAplicado,
    Tratamiento,
    UsoListado,
    calcular_avisos,
)

VID = "0101020700000000"
VID_VINIFICACION = "0101020702000000"
VID_MESA = "0101020701000000"
TRIGO = "0102010100000000"
MILDIU = "8.48.5.3"
OIDIOS = "8.30"
OIDIO_VID = "8.30.2.6"
POLILLA = "6.2.4.22.14"

LISTADO = date(2026, 11, 23)
HOY = date(2026, 4, 1)
FECHA = date(2026, 3, 15)


def uso(**cambios: object) -> UsoListado:
    base = UsoListado(
        codigo_cultivo=VID,
        cultivo="Vid",
        codigo_plaga=MILDIU,
        plaga="Mildiu de la vid",
        dosis_min=Decimal("1"),
        dosis_max=Decimal("2"),
        unidad_dosis="Kg/ha",
        aplicaciones="3",
        intervalo="10 días",
        intervalo_min_dias=10,
        condicionamiento=None,
    )
    return replace(base, **cambios)  # type: ignore[arg-type]


def producto(*usos: UsoListado, **cambios: object) -> DatosProducto:
    base = DatosProducto(
        numero_registro="ES-00123",
        nombre="NORDOX 75 WG",
        estado="Vigente",
        fecha_caducidad=date(2030, 12, 31),
        fecha_cancelacion=None,
        usos=usos or (uso(),),
    )
    return replace(base, **cambios)  # type: ignore[arg-type]


def tratamiento(**cambios: object) -> Tratamiento:
    base = Tratamiento(
        fecha=FECHA,
        eficacia="buena",
        codigo_plaga=MILDIU,
        parcelas=(Parcela(parcela_id="par-1", codigo_cultivo=VID, superficie=Decimal("1")),),
        productos=(
            ProductoAplicado(
                numero_registro="ES-00123", nombre="Cobre", cantidad=Decimal("2"), unidad="kg"
            ),
        ),
    )
    return replace(base, **cambios)  # type: ignore[arg-type]


def avisos(
    t: Tratamiento | None = None,
    productos: list[DatosProducto] | None = None,
    otros: list[OtroTratamiento] | None = None,
    fecha_listado: date | None = LISTADO,
    hoy: date = HOY,
    guardado: bool = False,
) -> list[Aviso]:
    datos = productos if productos is not None else [producto()]
    return calcular_avisos(
        t or tratamiento(),
        {d.numero_registro: d for d in datos},
        otros or [],
        fecha_listado=fecha_listado,
        hoy=hoy,
        guardado=guardado,
    )


def tipos(lista: list[Aviso]) -> list[tuple[str, str | None]]:
    return [(a.tipo, a.parcela_id) for a in lista]


# --- H1-1: sin avisos ---


def test_req86_h1_1_tratamiento_correcto_sin_avisos() -> None:
    """REQ-86 (H1-1): autorizado para el cultivo y la plaga, dentro de la dosis y con eficacia."""
    assert avisos() == []


# --- H1-2: eficacia (REQ-81) ---


def test_req81_h1_2_falta_la_eficacia_con_su_vencimiento() -> None:
    """REQ-81 (H1-2): falta la eficacia; dice que vence el 15/04/2026 y cita el art. 16."""
    [aviso] = avisos(tratamiento(eficacia=None))
    assert (aviso.tipo, aviso.gravedad, aviso.parcela_id) == ("falta_eficacia", "falta", None)
    assert "15/04/2026" in aviso.mensaje
    assert aviso.fecha_listado is None
    assert aviso.fuentes == (FuenteNorma(NORMA_ART16), FuenteNorma(NORMA_ANEXO3))
    assert aviso.que_hacer


def test_req81_h1_2_el_ultimo_dia_aun_no_ha_vencido() -> None:
    """REQ-81: el día del vencimiento todavía está en plazo."""
    assert tipos(avisos(tratamiento(eficacia=None), hoy=date(2026, 4, 15))) == [
        ("falta_eficacia", None)
    ]


def test_req81_h1_2_eficacia_vencida() -> None:
    """REQ-81 (H1-2): pasado el plazo avisa de que ha vencido, con la fecha."""
    [aviso] = avisos(tratamiento(eficacia=None), hoy=date(2026, 4, 16))
    assert (aviso.tipo, aviso.gravedad) == ("eficacia_vencida", "falta")
    assert "15/04/2026" in aviso.mensaje


def test_req81_la_eficacia_se_avisa_aunque_no_haya_listado() -> None:
    """REQ-81: el aviso de la eficacia no depende del listado; sin listado no hay otros."""
    assert tipos(avisos(tratamiento(eficacia=None), fecha_listado=None)) == [
        ("falta_eficacia", None)
    ]


# --- H1-3 y H1-4: cultivo y plaga (REQ-83) ---


def test_req83_h1_3_cultivo_no_autorizado_con_los_autorizados() -> None:
    """REQ-83 (H1-3): el producto no está autorizado en trigo; dice en qué cultivos sí."""
    datos = producto(uso(), uso(codigo_cultivo=VID_MESA, cultivo="Vid de mesa"))
    t = tratamiento(
        parcelas=(Parcela(parcela_id="par-1", codigo_cultivo=TRIGO, superficie=Decimal("1")),)
    )
    [aviso] = avisos(t, [datos])
    assert (aviso.tipo, aviso.gravedad, aviso.parcela_id) == (
        "cultivo_no_autorizado",
        "posible_incumplimiento",
        "par-1",
    )
    assert "Vid" in aviso.mensaje and "Vid de mesa" in aviso.mensaje
    assert aviso.fecha_listado == LISTADO
    assert FuenteNorma(NORMA_RLG7) in aviso.fuentes
    assert {f.uso for f in aviso.fuentes if isinstance(f, FuenteListado)} == set(datos.usos)


def test_req83_h1_4_plaga_no_autorizada_para_el_cultivo() -> None:
    """REQ-83 (H1-4): autorizado en vid contra el mildiu, no contra la polilla."""
    [aviso] = avisos(tratamiento(codigo_plaga=POLILLA))
    assert (aviso.tipo, aviso.parcela_id) == ("plaga_no_autorizada", "par-1")
    assert "Mildiu de la vid" in aviso.mensaje
    assert aviso.fecha_listado == LISTADO


def test_req83_el_uso_general_cubre_el_concreto() -> None:
    """REQ-83: un uso en «Vid» contra «Oídios» cubre «Vid de vinificación» y «Oídio de la vid»."""
    datos = producto(uso(codigo_plaga=OIDIOS, plaga="Oídios"))
    t = tratamiento(
        codigo_plaga=OIDIO_VID,
        parcelas=(
            Parcela(parcela_id="par-1", codigo_cultivo=VID_VINIFICACION, superficie=Decimal("1")),
        ),
    )
    assert avisos(t, [datos]) == []


def test_req83_cultivo_mas_general_que_el_del_uso() -> None:
    """Caso límite: elegir «Vid» con el producto autorizado solo en «Vid de mesa» avisa."""
    datos = producto(uso(codigo_cultivo=VID_MESA, cultivo="Vid de mesa"))
    [aviso] = avisos(tratamiento(), [datos])
    assert aviso.tipo == "cultivo_no_autorizado"
    assert "Vid de mesa" in aviso.mensaje


def test_req83_plaga_otra_no_se_compara() -> None:
    """Caso límite: con la plaga escrita a mano no se compara la plaga; lo demás sí."""
    t = tratamiento(
        codigo_plaga=None,
        productos=(ProductoAplicado("ES-00123", "Cobre", Decimal("3"), "kg"),),
    )
    assert tipos(avisos(t)) == [("dosis_superior", None)]


def test_req83_producto_sin_usos() -> None:
    """Caso límite: un producto sin usos se trata como no autorizado y lo dice."""
    [aviso] = avisos(productos=[replace(producto(), usos=())])
    assert aviso.tipo == "cultivo_no_autorizado"
    assert "no tiene usos" in aviso.mensaje


# --- H1-5: producto (REQ-82) ---


def test_req82_h1_5_producto_que_no_figura() -> None:
    """REQ-82 (H1-5): el número no está en el listado; ningún otro aviso del listado."""
    [aviso] = avisos(productos=[])
    assert (aviso.tipo, aviso.gravedad) == ("producto_no_figura", "posible_incumplimiento")
    assert "ES-00123" in aviso.mensaje
    assert aviso.fecha_listado == LISTADO


def test_req82_el_numero_se_compara_sin_espacios_y_en_mayusculas() -> None:
    """REQ-82 (R87): « es-00123 » es el ES-00123 del listado; no se quita «ES-»."""
    t = tratamiento(productos=(ProductoAplicado(" es-00123 ", "Cobre", Decimal("2"), "kg"),))
    assert avisos(t) == []
    t = tratamiento(productos=(ProductoAplicado("00123", "Cobre", Decimal("2"), "kg"),))
    assert tipos(avisos(t)) == [("producto_no_figura", None)]


def test_req82_h1_5_cancelado_antes_del_tratamiento() -> None:
    """REQ-82 (H1-5): cancelado el 01/03/2026, antes del tratamiento: remite a la etiqueta."""
    datos = producto(estado="Cancelado", fecha_cancelacion=date(2026, 3, 1))
    [aviso] = avisos(productos=[datos])
    assert (aviso.tipo, aviso.gravedad) == ("producto_cancelado", "posible_incumplimiento")
    assert "01/03/2026" in aviso.mensaje
    assert "etiqueta" in aviso.que_hacer and "asesor" in aviso.que_hacer


def test_req82_cancelado_el_mismo_dia_avisa() -> None:
    """REQ-82: cancelado el mismo día del tratamiento (fecha de cancelación ≤ fecha)."""
    datos = producto(estado="Cancelado", fecha_cancelacion=FECHA)
    assert tipos(avisos(productos=[datos])) == [("producto_cancelado", None)]


def test_req82_h1_5_cancelado_despues_no_avisa() -> None:
    """REQ-82 (H1-5): cancelado después del tratamiento: estaba autorizado cuando se aplicó."""
    datos = producto(estado="Cancelado", fecha_cancelacion=date(2026, 6, 1))
    assert avisos(productos=[datos]) == []


def test_req82_h1_5_fecha_de_caducidad_anterior_sin_afirmar_que_este_caducado() -> None:
    """REQ-82 (H1-5): da la fecha de caducidad del listado y no afirma que esté caducado."""
    datos = producto(fecha_caducidad=date(2026, 2, 28))
    [aviso] = avisos(productos=[datos])
    assert (aviso.tipo, aviso.gravedad) == ("producto_caducado", "posible_incumplimiento")
    assert "28/02/2026" in aviso.mensaje
    texto = (aviso.mensaje + aviso.que_hacer).lower()
    assert "está caducado" not in texto and "no se podía usar" not in texto
    assert "etiqueta" in aviso.que_hacer


def test_req82_caduca_el_mismo_dia_no_avisa() -> None:
    """REQ-82: la fecha de caducidad igual a la del tratamiento no es anterior."""
    assert avisos(productos=[producto(fecha_caducidad=FECHA)]) == []


def test_req82_la_fuente_son_los_datos_del_producto_y_el_rlg7() -> None:
    """REQ-87: la fuente del aviso del producto son su estado y sus fechas, y el RLG 7."""
    datos = producto(estado="Cancelado", fecha_cancelacion=date(2026, 3, 1))
    [aviso] = avisos(productos=[datos])
    assert aviso.fuentes == (
        FuenteListado(
            numero_registro="ES-00123",
            producto="NORDOX 75 WG",
            estado="Cancelado",
            fecha_listado=LISTADO,
            uso=None,
            fecha_cancelacion=date(2026, 3, 1),
        ),
        FuenteNorma(NORMA_RLG7),
    )


# --- H1-6 y H1-7: dosis (REQ-84) ---


def test_req84_h1_6_dosis_superior_a_la_maxima() -> None:
    """REQ-84 (H1-6): 3 kg en 1 ha con una máxima de 2 kg/ha."""
    t = tratamiento(productos=(ProductoAplicado("ES-00123", "Cobre", Decimal("3"), "kg"),))
    [aviso] = avisos(t)
    assert (aviso.tipo, aviso.gravedad, aviso.parcela_id) == (
        "dosis_superior",
        "posible_incumplimiento",
        None,
    )
    assert "3 kg/ha" in aviso.mensaje and "2 kg/ha" in aviso.mensaje
    assert aviso.fecha_listado == LISTADO


def test_req84_igual_a_la_maxima_no_avisa() -> None:
    """REQ-84: 2 kg/ha con una máxima de 2 kg/ha no la supera."""
    assert avisos() == []


def test_req84_litros_con_dosis_en_l_ha() -> None:
    """REQ-84: L se compara con l/ha (1,5 L en 0,5 ha = 3 L/ha > 2,5 l/ha)."""
    datos = producto(uso(dosis_max=Decimal("2.5"), unidad_dosis="l/ha"))
    t = tratamiento(
        parcelas=(Parcela("par-1", VID, Decimal("0.5")),),
        productos=(ProductoAplicado("ES-00123", "Cobre", Decimal("1.5"), "L"),),
    )
    [aviso] = avisos(t, [datos])
    assert aviso.tipo == "dosis_superior"
    assert "3 L/ha" in aviso.mensaje and "2,5 L/ha" in aviso.mensaje


def test_req84_h1_7_dosis_en_concentracion_no_se_compara() -> None:
    """REQ-84 (H1-7): con la dosis en % no se compara."""
    datos = producto(uso(dosis_max=Decimal("0.5"), unidad_dosis="%"))
    t = tratamiento(productos=(ProductoAplicado("ES-00123", "Cobre", Decimal("30"), "kg"),))
    assert avisos(t, [datos]) == []


def test_req84_unidad_distinta_no_se_compara_y_se_dice_por_que() -> None:
    """REQ-84 y caso límite (T-235): cantidad en L y dosis máxima en kg/ha: no se compara, y un
    aviso informativo de un tipo que ya existe dice que no se ha comprobado y por qué."""
    t = tratamiento(productos=(ProductoAplicado("ES-00123", "Cobre", Decimal("30"), "L"),))
    [aviso] = avisos(t)
    assert (aviso.tipo, aviso.gravedad, aviso.parcela_id, aviso.numero_registro) == (
        "faltan_datos_listado",
        "falta",
        None,
        "ES-00123",
    )
    assert "No se ha comprobado la dosis" in aviso.mensaje
    assert "«NORDOX 75 WG» (nº ES-00123)" in aviso.mensaje
    assert "en L" in aviso.mensaje and "«Kg/ha»" in aviso.mensaje
    assert "dosis_superior" not in {a.tipo for a in avisos(t)}
    assert aviso.fecha_listado == LISTADO
    assert [f.uso for f in aviso.fuentes if isinstance(f, FuenteListado)] == [uso()]
    assert FuenteNorma(NORMA_RLG7) in aviso.fuentes


def test_req84_unidad_distinta_tambien_en_kg_con_dosis_en_l_ha() -> None:
    """REQ-84 (T-235): cantidad en kg y dosis máxima en l/ha: tampoco se compara, y se dice."""
    datos = producto(uso(dosis_max=Decimal("2.5"), unidad_dosis="l/ha"))
    [aviso] = avisos(tratamiento(), [datos])
    assert aviso.tipo == "faltan_datos_listado"
    assert "en kg" in aviso.mensaje and "«l/ha»" in aviso.mensaje


def test_req84_si_algun_uso_es_comparable_no_hay_aviso_de_unidad() -> None:
    """REQ-84, REQ-86 (T-235): con un uso en l/ha y otro en Kg/ha, 2 L se comparan con l/ha."""
    usos = (uso(), uso(dosis_max=Decimal("2.5"), unidad_dosis="l/ha"))
    t = tratamiento(productos=(ProductoAplicado("ES-00123", "Cobre", Decimal("2"), "L"),))
    assert avisos(t, [producto(*usos)]) == []


def test_req84_otra_unidad_de_dosis_no_da_aviso_de_unidad() -> None:
    """REQ-84 (T-235): con la dosis en % no se compara nunca, sea cual sea la cantidad."""
    datos = producto(uso(dosis_max=Decimal("0.5"), unidad_dosis="%"))
    t = tratamiento(productos=(ProductoAplicado("ES-00123", "Cobre", Decimal("30"), "L"),))
    assert avisos(t, [datos]) == []


def test_req84_sin_dosis_maxima_no_se_compara() -> None:
    """REQ-84: un uso en Kg/ha sin dosis máxima no se puede comparar."""
    t = tratamiento(productos=(ProductoAplicado("ES-00123", "Cobre", Decimal("30"), "kg"),))
    assert avisos(t, [producto(uso(dosis_max=None))]) == []


def test_req86_varios_usos_el_mas_permisivo_y_la_fuente_los_muestra_todos() -> None:
    """REQ-86: con máximas de 2 y 4 kg/ha se compara con 4; la fuente lleva los dos usos."""
    usos = (uso(), uso(dosis_max=Decimal("4"), condicionamiento="Solo en espaldera"))
    t = tratamiento(productos=(ProductoAplicado("ES-00123", "Cobre", Decimal("3"), "kg"),))
    assert avisos(t, [producto(*usos)]) == []
    t = tratamiento(productos=(ProductoAplicado("ES-00123", "Cobre", Decimal("5"), "kg"),))
    [aviso] = avisos(t, [producto(*usos)])
    assert "4 kg/ha" in aviso.mensaje
    assert {f.uso for f in aviso.fuentes if isinstance(f, FuenteListado)} == set(usos)


def test_req84_varias_parcelas_una_sola_dosis() -> None:
    """Caso límite: la dosis es una para todo el tratamiento: 3 kg en 1 + 0,5 ha = 2 kg/ha."""
    t = tratamiento(
        parcelas=(Parcela("par-1", VID, Decimal("1")), Parcela("par-2", VID, Decimal("0.5"))),
        productos=(ProductoAplicado("ES-00123", "Cobre", Decimal("3"), "kg"),),
    )
    assert avisos(t) == []


# --- H1-8: intervalo (REQ-85) ---


def otro(fecha: date, parcelas: tuple[str, ...] = ("par-1",), numero: str = "ES-00123"):
    return OtroTratamiento(
        fecha=fecha, parcela_ids=frozenset(parcelas), numeros=frozenset([numero])
    )


def test_req85_h1_8_otro_tratamiento_6_dias_antes() -> None:
    """REQ-85 (H1-8): intervalo de 10 días y otro tratamiento 6 días antes en la misma parcela."""
    [aviso] = avisos(otros=[otro(date(2026, 3, 9))])
    assert (aviso.tipo, aviso.gravedad, aviso.parcela_id) == (
        "intervalo_menor",
        "posible_incumplimiento",
        "par-1",
    )
    assert "6 días" in aviso.mensaje and "10 días" in aviso.mensaje
    assert "09/03/2026" in aviso.mensaje
    assert aviso.fecha_listado == LISTADO


def test_req85_h1_8_tambien_si_el_otro_es_posterior() -> None:
    """REQ-85 (H1-8): el otro tratamiento puede ser posterior."""
    assert tipos(avisos(otros=[otro(date(2026, 3, 21))])) == [("intervalo_menor", "par-1")]


def test_req85_a_10_dias_no_avisa() -> None:
    """REQ-85: a 10 días justos no es menor que el intervalo."""
    assert avisos(otros=[otro(date(2026, 3, 5))]) == []


def test_req85_otra_parcela_u_otro_producto_no_cuentan() -> None:
    """REQ-85: solo cuentan los de la misma parcela y el mismo producto del listado."""
    assert avisos(otros=[otro(date(2026, 3, 9), parcelas=("par-9",))]) == []
    assert avisos(otros=[otro(date(2026, 3, 9), numero="ES-00456")]) == []


def test_req85_el_intervalo_se_compara_con_el_numero_normalizado() -> None:
    """REQ-85: el otro tratamiento usa el mismo producto aunque lo escribiera con espacios."""
    assert tipos(avisos(otros=[otro(date(2026, 3, 9), numero=" es-00123 ")])) == [
        ("intervalo_menor", "par-1")
    ]


def test_req85_sin_intervalo_numerico_no_se_compara() -> None:
    """Caso límite: «según etiqueta» no se compara."""
    datos = producto(uso(intervalo="Según etiqueta", intervalo_min_dias=None))
    assert avisos(productos=[datos], otros=[otro(date(2026, 3, 14))]) == []


def test_req86_el_intervalo_mas_permisivo() -> None:
    """REQ-86: con intervalos de 10 y 5 días se compara con 5."""
    datos = producto(uso(), uso(intervalo="5-7 días", intervalo_min_dias=5))
    assert avisos(productos=[datos], otros=[otro(date(2026, 3, 9))]) == []


def test_req85_varias_parcelas_el_intervalo_por_parcela() -> None:
    """Caso límite: el intervalo se comprueba en cada parcela y el aviso dice cuál."""
    t = tratamiento(
        parcelas=(Parcela("par-1", VID, Decimal("1")), Parcela("par-2", VID, Decimal("1"))),
        productos=(ProductoAplicado("ES-00123", "Cobre", Decimal("4"), "kg"),),
    )
    assert tipos(avisos(t, otros=[otro(date(2026, 3, 9), parcelas=("par-2",))])) == [
        ("intervalo_menor", "par-2")
    ]


def test_req83_varias_parcelas_el_cultivo_por_parcela() -> None:
    """Caso límite: el cultivo se comprueba en cada parcela."""
    t = tratamiento(
        parcelas=(Parcela("par-1", VID, Decimal("1")), Parcela("par-2", TRIGO, Decimal("1"))),
        productos=(ProductoAplicado("ES-00123", "Cobre", Decimal("4"), "kg"),),
    )
    assert tipos(avisos(t)) == [("cultivo_no_autorizado", "par-2")]


# --- Datos que faltan ---


def test_req87_antes_de_guardar_aconseja_corregir_y_guardado_no() -> None:
    """REQ-87: lo que puede hacer el agricultor tiene que existir: un tratamiento ya guardado no
    se puede corregir en la aplicación (solo completar la eficacia, REQ-93)."""
    dosis_alta = (ProductoAplicado("ES-00123", "Cobre", Decimal("3"), "kg"),)
    en_trigo = (Parcela(parcela_id="par-1", codigo_cultivo=TRIGO, superficie=Decimal("1")),)
    sin_cultivo = (Parcela(parcela_id="par-1", codigo_cultivo=None, superficie=Decimal("1")),)
    en_litros = (ProductoAplicado("ES-00123", "Cobre", Decimal("2"), "L"),)
    casos: list[tuple[str, Tratamiento, list[OtroTratamiento]]] = [
        ("dosis_superior", tratamiento(productos=dosis_alta), []),
        ("cultivo_no_autorizado", tratamiento(parcelas=en_trigo), []),
        ("plaga_no_autorizada", tratamiento(codigo_plaga=POLILLA), []),
        (
            "intervalo_menor",
            tratamiento(),
            [OtroTratamiento(date(2026, 3, 9), frozenset({"par-1"}), frozenset({"ES-00123"}))],
        ),
        ("faltan_datos_listado", tratamiento(parcelas=sin_cultivo), []),
        ("faltan_datos_listado", tratamiento(productos=en_litros), []),
    ]
    for tipo, t, otros in casos:
        [borrador] = avisos(t, otros=otros)
        [guardado] = avisos(t, otros=otros, guardado=True)
        assert borrador.tipo == guardado.tipo == tipo
        assert "corrige el tratamiento" in borrador.que_hacer
        assert "corrige el tratamiento" not in guardado.que_hacer
        assert "no se puede corregir en la aplicación" in guardado.que_hacer
        assert "etiqueta" in guardado.que_hacer and "asesor" in guardado.que_hacer
        # Solo cambia el consejo: el aviso es el mismo.
        assert replace(guardado, que_hacer=borrador.que_hacer) == borrador


def test_tratamiento_sin_codigos_solo_avisa_de_que_faltan_datos() -> None:
    """Caso límite: sin cultivo del listado avisa de que faltan datos y de nada más del listado."""
    t = tratamiento(
        eficacia=None,
        codigo_plaga=None,
        parcelas=(Parcela("par-1", None, Decimal("1")),),
        productos=(ProductoAplicado("ES-99999", "Otro", Decimal("30"), "kg"),),
    )
    resultado = avisos(t, productos=[])
    assert tipos(resultado) == [("falta_eficacia", None), ("faltan_datos_listado", None)]
    assert resultado[1].gravedad == "falta"


# --- Orden y determinismo (REQ-86) ---


def test_req86_mismo_resultado_y_mismo_orden() -> None:
    """REQ-86: los mismos datos dan los mismos avisos en el mismo orden, por gravedad y tipo."""
    datos = producto(estado="Cancelado", fecha_cancelacion=date(2026, 1, 1))
    t = tratamiento(
        eficacia=None,
        codigo_plaga=POLILLA,
        parcelas=(Parcela("par-2", TRIGO, Decimal("1")), Parcela("par-1", VID, Decimal("1"))),
        productos=(ProductoAplicado("ES-00123", "Cobre", Decimal("6"), "kg"),),
    )
    primero = avisos(t, [datos], otros=[otro(date(2026, 3, 9), parcelas=("par-1", "par-2"))])
    segundo = avisos(t, [datos], otros=[otro(date(2026, 3, 9), parcelas=("par-2", "par-1"))])
    assert primero == segundo
    assert tipos(primero) == [
        ("producto_cancelado", None),
        ("cultivo_no_autorizado", "par-2"),
        ("plaga_no_autorizada", "par-1"),
        ("falta_eficacia", None),
    ]
