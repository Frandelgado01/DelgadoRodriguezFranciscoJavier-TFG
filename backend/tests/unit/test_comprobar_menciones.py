"""Comprobación de las menciones que devuelve el modelo (T-302 de la 006; REQ-62, REQ-65; R62).

Función pura, sin red: recibe la frase, las menciones tal como llegan del modelo y la fecha del
día, y devuelve solo las que se apoyan en la frase. De las descartadas da solo cuántas por regla,
nunca su texto (R66). Normaliza como R62: minúsculas, sin tildes y con espacios simples.
"""

from datetime import date
from decimal import Decimal
from typing import Any

import pytest

from cuaderno.borradores.comprobar import Mencion, comprobar

HOY = date(2026, 12, 22)
FRASE = "Ayer eché 2 litros de Decis en la parcela 3 contra el pulgón con el atomizador"


def menciones(frase: str, *datos: dict[str, Any]) -> list[Mencion]:
    return list(comprobar(frase, list(datos), HOY).menciones)


def test_req62_conserva_las_menciones_cuyo_fragmento_esta_en_la_frase() -> None:
    """REQ-62 (escenario 1): todas las menciones de la frase se conservan con su valor."""
    resultado = comprobar(
        FRASE,
        [
            {"tipo": "fecha", "fragmento": "ayer", "fecha": "2026-12-21"},
            {"tipo": "parcela", "fragmento": "parcela 3", "texto": "3"},
            {
                "tipo": "producto",
                "fragmento": "2 litros de Decis",
                "texto": "Decis",
                "cantidad": 2,
                "unidad": "l",
            },
            {"tipo": "plaga", "fragmento": "el pulgón", "texto": "pulgón"},
            {"tipo": "equipo", "fragmento": "el atomizador", "texto": "atomizador"},
        ],
        HOY,
    )
    assert resultado.menciones == (
        Mencion("fecha", "ayer", fecha=date(2026, 12, 21)),
        Mencion("parcela", "parcela 3", texto="3"),
        Mencion("producto", "2 litros de Decis", "Decis", cantidad=Decimal(2), unidad="l"),
        Mencion("plaga", "el pulgón", texto="pulgón"),
        Mencion("equipo", "el atomizador", texto="atomizador"),
    )
    assert resultado.descartadas == {}


@pytest.mark.parametrize(
    "fragmento", ["PARCELA 3", "parcela   3", " parcela 3 ", "Parcela\t3"], ids=str
)
def test_req62_el_fragmento_se_busca_sin_mayusculas_ni_espacios_de_mas(fragmento: str) -> None:
    """REQ-62 (R62): mayúsculas y espacios no cuentan."""
    [m] = menciones(FRASE, {"tipo": "parcela", "fragmento": fragmento, "texto": "3"})
    assert m.texto == "3"


def test_req62_el_fragmento_se_busca_sin_tildes() -> None:
    """REQ-62 (R62): «pulgon» y «PULGÓN» valen para «pulgón», y al revés."""
    [m] = menciones(FRASE, {"tipo": "plaga", "fragmento": "PULGON", "texto": "Pulgón"})
    assert m.texto == "Pulgón"
    [m] = menciones("contra el pulgon", {"tipo": "plaga", "fragmento": "pulgón", "texto": "pulgón"})
    assert m.fragmento == "pulgón"


def test_req62_descarta_la_mencion_cuyo_fragmento_no_esta_en_la_frase() -> None:
    """REQ-62: un valor sin apoyo literal en la frase no llega al formulario (SC-602)."""
    resultado = comprobar(FRASE, [{"tipo": "parcela", "fragmento": "parcela 5", "texto": "5"}], HOY)
    assert resultado.menciones == ()
    assert resultado.descartadas == {"fragmento": 1}


@pytest.mark.parametrize("fragmento", ["", "   ", None, 3])
def test_req62_descarta_la_mencion_sin_fragmento(fragmento: object) -> None:
    """REQ-62: el fragmento es obligatorio y es un texto."""
    resultado = comprobar(FRASE, [{"tipo": "parcela", "fragmento": fragmento, "texto": "3"}], HOY)
    assert resultado.menciones == ()
    assert resultado.descartadas == {"fragmento": 1}


@pytest.mark.parametrize("tipo", ["aplicador", "eficacia", "", None, "PARCELA"])
def test_req62_descarta_la_mencion_de_tipo_desconocido(tipo: object) -> None:
    """REQ-62 (R61): solo fecha, parcela, plaga, producto, superficie y equipo."""
    resultado = comprobar(FRASE, [{"tipo": tipo, "fragmento": "parcela 3", "texto": "3"}], HOY)
    assert resultado.menciones == ()
    assert resultado.descartadas == {"tipo": 1}


def test_req62_descarta_lo_que_no_es_una_mencion() -> None:
    """REQ-62: un elemento que no es un objeto se descarta, sin romper el resto."""
    resultado = comprobar(FRASE, ["parcela 3", None], HOY)  # type: ignore[list-item]
    assert resultado.menciones == ()
    assert resultado.descartadas == {"formato": 2}


def test_req65_la_fecha_de_hoy_se_conserva() -> None:
    """REQ-65: hoy no es una fecha futura."""
    [m] = menciones("hoy he tratado", {"tipo": "fecha", "fragmento": "hoy", "fecha": "2026-12-22"})
    assert m.fecha == HOY


def test_req65_la_fecha_futura_se_quita_y_la_mencion_queda_con_su_fragmento() -> None:
    """REQ-65 (corrección de T-303, 2026-12-30): una fecha posterior a la del día se quita, pero la
    mención se conserva con su fragmento y sin fecha, para que la PWA la deje vacía y marcada."""
    resultado = comprobar(
        "mañana trataré", [{"tipo": "fecha", "fragmento": "mañana", "fecha": "2026-12-23"}], HOY
    )
    assert resultado.menciones == (Mencion("fecha", "mañana"),)
    assert resultado.descartadas == {"fecha": 1}


@pytest.mark.parametrize("fecha", ["2026-13-01", "ayer", "21/12/2026", "", None, 20261221])
def test_req65_la_fecha_mal_formada_o_sin_fecha_queda_con_su_fragmento(fecha: object) -> None:
    """REQ-65 (corrección de T-303): la fecha no reconocida se quita; la mención sigue sin ella."""
    resultado = comprobar(FRASE, [{"tipo": "fecha", "fragmento": "ayer", "fecha": fecha}], HOY)
    assert resultado.menciones == (Mencion("fecha", "ayer"),)
    assert resultado.descartadas == {"fecha": 1}


def test_req65_la_mencion_de_fecha_sin_fecha_falta_en_el_campo() -> None:
    """REQ-65: sin el campo fecha, también se conserva el fragmento."""
    resultado = comprobar(
        "el día de San Isidro", [{"tipo": "fecha", "fragmento": "San Isidro"}], HOY
    )
    assert resultado.menciones == (Mencion("fecha", "San Isidro"),)


def test_req62_la_fecha_futura_cuyo_fragmento_no_esta_en_la_frase_se_descarta() -> None:
    """REQ-62: la mención de fecha cuyo fragmento no está en la frase se descarta entera."""
    resultado = comprobar(
        FRASE, [{"tipo": "fecha", "fragmento": "mañana", "fecha": "2026-12-23"}], HOY
    )
    assert resultado.menciones == ()
    assert resultado.descartadas == {"fragmento": 1}


@pytest.mark.parametrize(
    ("frase", "fragmento", "cantidad"),
    [
        ("eché 2 litros de Decis", "2 litros de Decis", 2),
        ("eché dos litros de Decis", "dos litros de Decis", 2),
        ("eché Dos litros de Decis", "Dos litros de Decis", 2.0),
        ("eché 2,5 kg de Decis", "2,5 kg de Decis", 2.5),
        ("eché 2.5 kg de Decis", "2.5 kg de Decis", 2.5),
        ("eché un litro de Decis", "un litro de Decis", 1),
        ("eché medio litro de Decis", "medio litro de Decis", 0.5),
        ("eché veinte litros de Decis", "veinte litros de Decis", 20),
    ],
)
def test_req62_la_cantidad_en_cifra_o_en_letra_de_su_fragmento_se_conserva(
    frase: str, fragmento: str, cantidad: float
) -> None:
    """REQ-62 (precisión 2): «2» y «dos» valen para 2."""
    datos = {"tipo": "producto", "fragmento": fragmento, "texto": "Decis"}
    [m] = menciones(frase, {**datos, "cantidad": cantidad, "unidad": "l"})
    assert m.cantidad == Decimal(str(cantidad))


@pytest.mark.parametrize(
    ("fragmento", "cantidad"),
    [("2 litros de Decis", 20), ("2 litros de Decis", 2.5), ("dos litros de Decis", 12)],
)
def test_req62_la_cantidad_que_no_figura_en_su_fragmento_se_descarta(
    fragmento: str, cantidad: float
) -> None:
    """REQ-62 (precisión 2): «2 litros» con cantidad 20 pierde la cantidad y su unidad, no el
    producto, que sí está en la frase."""
    frase = f"eché {fragmento}"
    datos = {"tipo": "producto", "fragmento": fragmento, "texto": "Decis"}
    resultado = comprobar(frase, [{**datos, "cantidad": cantidad, "unidad": "l"}], HOY)
    assert resultado.menciones == (Mencion("producto", fragmento, "Decis", unidad="otra"),)
    assert resultado.descartadas == {"cantidad": 1}


@pytest.mark.parametrize("cantidad", [0, -2, "2", True])
def test_req62_la_cantidad_no_positiva_o_que_no_es_un_numero_se_descarta(cantidad: object) -> None:
    """REQ-62: la cantidad es un número mayor que cero (contrato)."""
    datos = {"tipo": "producto", "fragmento": "2 litros de Decis", "texto": "Decis"}
    resultado = comprobar(FRASE, [{**datos, "cantidad": cantidad, "unidad": "l"}], HOY)
    assert resultado.menciones == (
        Mencion("producto", "2 litros de Decis", "Decis", unidad="otra"),
    )
    assert resultado.descartadas == {"cantidad": 1}


def test_req62_el_texto_que_no_esta_en_su_fragmento_descarta_la_mencion() -> None:
    """REQ-62 (precisión 2): el texto de la mención tiene que salir de su fragmento."""
    resultado = comprobar(
        FRASE, [{"tipo": "producto", "fragmento": "2 litros de Decis", "texto": "Karate"}], HOY
    )
    assert resultado.menciones == ()
    assert resultado.descartadas == {"texto": 1}


@pytest.mark.parametrize("tipo", ["parcela", "plaga", "producto", "equipo"])
def test_req62_sin_texto_la_mencion_se_descarta(tipo: str) -> None:
    """REQ-62 (R61): en estos tipos el valor es el texto."""
    resultado = comprobar(FRASE, [{"tipo": tipo, "fragmento": "parcela 3"}], HOY)
    assert resultado.menciones == ()
    assert resultado.descartadas == {"texto": 1}


@pytest.mark.parametrize("unidad", ["garrafas", "otra", "L", "litros", None, "ha"])
def test_req65_una_unidad_de_producto_distinta_de_kg_o_l_es_otra(unidad: object) -> None:
    """REQ-65: la cantidad del producto solo se rellena en kg o l; lo demás es «otra»."""
    datos = {"tipo": "producto", "fragmento": "2 garrafas de Decis", "texto": "Decis"}
    [m] = menciones("eché 2 garrafas de Decis", {**datos, "cantidad": 2, "unidad": unidad})
    assert (m.cantidad, m.unidad) == (Decimal(2), "otra")


@pytest.mark.parametrize("unidad", ["kg", "l"])
def test_req65_kg_y_l_se_conservan_en_el_producto(unidad: str) -> None:
    datos = {"tipo": "producto", "fragmento": f"2 {unidad} de Decis", "texto": "Decis"}
    [m] = menciones(f"eché 2 {unidad} de Decis", {**datos, "cantidad": 2, "unidad": unidad})
    assert m.unidad == unidad


def test_req65_la_superficie_en_ha_se_conserva_y_en_otra_unidad_es_otra() -> None:
    """REQ-65 (R61): la superficie solo en ha; lo demás es «otra»."""
    frase = "traté 1,5 ha y 3 fanegas"
    [ha, fanegas] = menciones(
        frase,
        {"tipo": "superficie", "fragmento": "1,5 ha", "cantidad": 1.5, "unidad": "ha"},
        {"tipo": "superficie", "fragmento": "3 fanegas", "cantidad": 3, "unidad": "fanegas"},
    )
    assert (ha.cantidad, ha.unidad) == (Decimal("1.5"), "ha")
    assert (fanegas.cantidad, fanegas.unidad) == (Decimal(3), "otra")


def test_req65_la_superficie_sin_cantidad_de_su_fragmento_queda_con_la_unidad_otra() -> None:
    """REQ-62, REQ-65 (corrección de la unidad y los envases): la cantidad se quita, pero la
    mención no desaparece: queda con su fragmento, sin cantidad y con la unidad «otra»."""
    resultado = comprobar(
        "traté 1,5 ha",
        [{"tipo": "superficie", "fragmento": "1,5 ha", "cantidad": 15, "unidad": "ha"}],
        HOY,
    )
    assert resultado.menciones == (Mencion("superficie", "1,5 ha", unidad="otra"),)
    assert resultado.descartadas == {"cantidad": 1}


def test_req62_la_lista_vacia_es_valida() -> None:
    """REQ-62 (casos límite): una frase sin tratamiento da la lista vacía."""
    resultado = comprobar("qué tiempo hace", [], HOY)
    assert (resultado.menciones, resultado.descartadas) == ((), {})


def test_req62_las_descartadas_se_cuentan_por_regla_sin_su_texto() -> None:
    """REQ-62, REQ-61 (R66): de lo descartado solo se sabe cuánto y por qué regla."""
    resultado = comprobar(
        FRASE,
        [
            {"tipo": "parcela", "fragmento": "parcela 5", "texto": "5"},
            {"tipo": "equipo", "fragmento": "mochila", "texto": "mochila"},
            {"tipo": "aplicador", "fragmento": "Juan", "texto": "Juan"},
            {"tipo": "fecha", "fragmento": "ayer", "fecha": "2027-01-01"},
            {"tipo": "parcela", "fragmento": "parcela 3", "texto": "3"},
        ],
        HOY,
    )
    assert resultado.menciones == (Mencion("fecha", "ayer"), Mencion("parcela", "parcela 3", "3"))
    assert resultado.descartadas == {"fragmento": 2, "tipo": 1, "fecha": 1}
    assert all(isinstance(v, int) for v in resultado.descartadas.values())


# Corrección de T-303 (2026-12-30): cada número da un solo valor y el fragmento no puede empezar
# ni acabar a mitad de una palabra o de un número (REQ-62, R62).

_Y_MEDIO = [
    "dos litros y medio de Decis",
    "2 litros y medio de Decis",
    "dos y medio litros de Decis",
    "2 y medio litros de Decis",
]


def _producto(fragmento: str, cantidad: float) -> list[Mencion]:
    datos = {"tipo": "producto", "fragmento": fragmento, "texto": "Decis"}
    return menciones(f"eché {fragmento}", {**datos, "cantidad": cantidad, "unidad": "l"})


@pytest.mark.parametrize("fragmento", _Y_MEDIO)
def test_req62_y_medio_vale_su_numero_mas_medio(fragmento: str) -> None:
    """REQ-62 (R62): «dos litros y medio» y «2 y medio» valen 2,5."""
    [m] = _producto(fragmento, 2.5)
    assert m.cantidad == Decimal("2.5")


@pytest.mark.parametrize("cantidad", [2, 0.5])
@pytest.mark.parametrize("fragmento", _Y_MEDIO)
def test_req62_y_medio_no_vale_ninguna_de_sus_partes(fragmento: str, cantidad: float) -> None:
    """REQ-62 (R62): en «dos litros y medio», ni el 2 ni el 0,5 son la cantidad."""
    [m] = _producto(fragmento, cantidad)
    assert (m.cantidad, m.unidad) == (None, "otra")


@pytest.mark.parametrize(
    ("fragmento", "cantidad"),
    [
        ("treinta y cinco litros de Decis", 35),
        ("veintitrés litros de Decis", 23),
        ("ciento veinte litros de Decis", 120),
        ("un litro y medio de Decis", 1.5),
        ("una garrafa y media de Decis", 1.5),
    ],
)
def test_req62_un_numero_en_letra_se_lee_entero(fragmento: str, cantidad: float) -> None:
    """REQ-62 (R62): un número de varias palabras da su valor entero."""
    [m] = _producto(fragmento, cantidad)
    assert m.cantidad == Decimal(str(cantidad))


@pytest.mark.parametrize(
    ("fragmento", "cantidad"),
    [
        ("treinta y cinco litros de Decis", 30),
        ("treinta y cinco litros de Decis", 5),
        ("ciento veinte litros de Decis", 100),
        ("ciento veinte litros de Decis", 20),
        ("un litro y medio de Decis", 1),
        ("un litro y medio de Decis", 0.5),
        ("2,5 litros de Decis", 2),
        ("2,5 litros de Decis", 5),
    ],
)
def test_req62_las_partes_de_un_numero_no_valen(fragmento: str, cantidad: float) -> None:
    """REQ-62 (R62): cada número de la frase da un solo valor, no sus partes."""
    [m] = _producto(fragmento, cantidad)
    assert (m.cantidad, m.unidad) == (None, "otra")


@pytest.mark.parametrize(
    ("fragmento", "cantidad"),
    [
        ("dos mil litros de Decis", 2),
        ("dos mil litros de Decis", 2000),
        ("veinte mil litros de Decis", 20),
        ("veinte mil litros de Decis", 20000),
        ("dos y tres litros de Decis", 2),
        ("dos y tres litros de Decis", 3),
    ],
)
def test_req62_un_numero_en_letra_que_no_se_lee_entero_deja_la_cantidad_vacia(
    fragmento: str, cantidad: float
) -> None:
    """REQ-62 (R62): si un número en letra no se sabe leer entero, la cantidad queda vacía, nunca
    aproximada (ni la de una de sus partes)."""
    [m] = _producto(fragmento, cantidad)
    assert (m.cantidad, m.unidad) == (None, "otra")


@pytest.mark.parametrize(
    ("frase", "fragmento"),
    [
        ("eché 2,5 litros de Decis", "5 litros de Decis"),
        ("eché 2.5 litros de Decis", "5 litros de Decis"),
        ("eché 2,5 litros de Decis", "2,5 litros de Dec"),
        ("eché 25 litros de Decis", "5 litros de Decis"),
        ("eché 2,5 litros de Decis", "2, 5 litros de Decis"),
        ("en la parcela 33", "parcela 3"),
        ("en la parcela 3", "arcela 3"),
        ("eché 2,5 litros de Decis", ",5 litros de Decis"),
    ],
)
def test_req62_el_fragmento_no_empieza_ni_acaba_a_mitad_de_una_palabra_o_un_numero(
    frase: str, fragmento: str
) -> None:
    """REQ-62 (R62): «5 litros de Decis» no está en «2,5 litros de Decis»."""
    datos = {"tipo": "producto", "fragmento": fragmento, "texto": "litros", "cantidad": 5}
    resultado = comprobar(frase, [datos], HOY)
    assert resultado.menciones == ()
    assert resultado.descartadas == {"fragmento": 1}


def test_req62_el_fragmento_vale_si_aparece_entero_en_otro_sitio_de_la_frase() -> None:
    """REQ-62 (R62): basta con una aparición que empiece y acabe en el borde de una palabra."""
    [m] = menciones(
        "en la parcela 33 y en la parcela 3",
        {"tipo": "parcela", "fragmento": "parcela 3", "texto": "3"},
    )
    assert m.texto == "3"


# Segunda corrección de T-303 (2026-12-30, tras H16): miles, «litro y medio» y «cuarto» (REQ-62).


@pytest.mark.parametrize(
    ("fragmento", "cantidad"),
    [
        ("1.000 litros de Decis", 1000),
        ("12.500 litros de Decis", 12500),
        ("1.000.000 litros de Decis", 1000000),
        ("1.000,5 litros de Decis", 1000.5),
        ("1.5 litros de Decis", 1.5),
        ("1.50 litros de Decis", 1.5),
        ("litro y medio de Decis", 1.5),
        ("kilo y medio de Decis", 1.5),
    ],
)
def test_req62_miles_y_litro_y_medio_se_leen(fragmento: str, cantidad: float) -> None:
    """REQ-62 (R62): un punto con tres cifras detrás separa los miles; «litro y medio» vale 1,5."""
    [m] = _producto(fragmento, cantidad)
    assert m.cantidad == Decimal(str(cantidad))


@pytest.mark.parametrize(
    ("fragmento", "cantidad"),
    [
        ("1.000 litros de Decis", 1),
        ("12.500 litros de Decis", 12.5),
        ("1.000,5 litros de Decis", 1),
        ("litro y medio de Decis", 0.5),
        ("kilo y medio de Decis", 1),
        ("tres cuartos de litro de Decis", 3),
        ("tres cuartos de litro de Decis", 0.75),
        ("un cuarto de litro de Decis", 1),
        ("un cuarto de litro de Decis", 0.25),
        ("dos litros y cuarto de Decis", 2),
        ("dos litros y cuarto de Decis", 2.25),
    ],
)
def test_req62_ni_las_partes_ni_las_cantidades_con_cuarto_valen(
    fragmento: str, cantidad: float
) -> None:
    """REQ-62 (R62): «1.000» no vale 1, y una cantidad con «cuarto» no se lee: queda vacía."""
    [m] = _producto(fragmento, cantidad)
    assert (m.cantidad, m.unidad) == (None, "otra")


# Corrección de la unidad y los envases (2026-12-30; REQ-62, REQ-65): la encontró el alumno.


@pytest.mark.parametrize(
    ("tipo", "fragmento", "dicha", "esperada"),
    [
        ("producto", "5 kg de Decis", "kg", "kg"),
        ("producto", "5 kilo de Decis", "kg", "kg"),
        ("producto", "5 kilos de Decis", "kg", "kg"),
        ("producto", "5 kilogramo de Decis", "kg", "kg"),
        ("producto", "5 kilogramos de Decis", "kg", "kg"),
        ("producto", "5 l de Decis", "l", "l"),
        ("producto", "5 litro de Decis", "l", "l"),
        ("producto", "5 litros de Decis", "l", "l"),
        ("producto", "5 l de Decis", "kg", "otra"),
        ("producto", "5 kg de Decis", "l", "otra"),
        ("producto", "2,5 de Decis", "l", "otra"),
        ("producto", "2,5 de Decis", "kg", "otra"),
        ("superficie", "5 ha", "ha", "ha"),
        ("superficie", "5 hectárea", "ha", "ha"),
        ("superficie", "5 hectáreas", "ha", "ha"),
        ("superficie", "5 fanegas", "ha", "otra"),
        ("superficie", "5 de la Hoya", "ha", "otra"),
    ],
)
def test_req65_la_unidad_tiene_que_estar_en_el_fragmento(
    tipo: str, fragmento: str, dicha: str, esperada: str
) -> None:
    """REQ-62, REQ-65: «5 l» nunca da kilos y «2,5 de Decis» no da litros; sin la unidad en el
    fragmento, la unidad pasa a «otra» y la PWA deja la cantidad vacía y marcada."""
    datos = {"tipo": tipo, "fragmento": fragmento, "cantidad": 5 if "5 " in fragmento else 2.5}
    if tipo == "producto":
        datos["texto"] = "Decis"
    [m] = menciones(f"eché {fragmento}", {**datos, "unidad": dicha})
    assert m.unidad == esperada


@pytest.mark.parametrize("cantidad", [2, 5, 10])
def test_req62_con_mas_de_un_numero_en_el_producto_la_cantidad_queda_vacia(cantidad: int) -> None:
    """REQ-62 (decisión del alumno): «2 garrafas de 5 litros de Karate» no da 2, ni 5, ni 10;
    no se elige ninguno ni se multiplica."""
    fragmento = "2 garrafas de 5 litros de Karate"
    datos = {"tipo": "producto", "fragmento": fragmento, "texto": "Karate"}
    resultado = comprobar(
        f"ayer eché {fragmento}", [{**datos, "cantidad": cantidad, "unidad": "l"}], HOY
    )
    assert resultado.menciones == (Mencion("producto", fragmento, "Karate", unidad="otra"),)
    assert resultado.descartadas == {"cantidad": 1}


@pytest.mark.parametrize(
    "fragmento",
    [
        "2 garrafas de 2 litros de Karate",
        "una garrafa de 5 litros de Karate",
        "2 o 3 litros de Karate",
    ],
)
def test_req62_cada_numero_cuenta_aunque_se_repita_su_valor(fragmento: str) -> None:
    """REQ-62: dos números con el mismo valor siguen siendo dos números."""
    datos = {"tipo": "producto", "fragmento": fragmento, "texto": "Karate", "cantidad": 2}
    [m] = menciones(f"eché {fragmento}", {**datos, "unidad": "l"})
    assert (m.cantidad, m.unidad) == (None, "otra")


def test_req62_los_numeros_del_nombre_del_producto_no_cuentan() -> None:
    """REQ-62: «2 litros de Karate 10 CS» sigue dando 2 litros; el 10 es del nombre."""
    fragmento = "2 litros de Karate 10 CS"
    datos = {"tipo": "producto", "fragmento": fragmento, "texto": "Karate 10 CS", "unidad": "l"}
    [m] = menciones(f"eché {fragmento}", {**datos, "cantidad": 2})
    assert (m.cantidad, m.unidad) == (Decimal(2), "l")
    [m] = menciones(f"eché {fragmento}", {**datos, "cantidad": 10})
    assert (m.cantidad, m.unidad) == (None, "otra")


@pytest.mark.parametrize("cantidad", [None, "", "2", 0])
def test_req65_la_superficie_sin_cantidad_valida_queda_con_la_unidad_otra(cantidad: object) -> None:
    """REQ-65: la cantidad descartada de una superficie no desaparece sin avisar."""
    datos = {"tipo": "superficie", "fragmento": "unas hectáreas", "unidad": "ha"}
    resultado = comprobar("traté unas hectáreas", [{**datos, "cantidad": cantidad}], HOY)
    assert resultado.menciones == (Mencion("superficie", "unas hectáreas", unidad="otra"),)
    assert resultado.descartadas == {"cantidad": 1}


def test_req62_un_producto_con_cantidad_nula_es_como_si_no_la_dijera() -> None:
    """REQ-62: «cantidad: null» en un producto vale como no dicha: sin unidad y sin descartar."""
    datos = {"tipo": "producto", "fragmento": "Decis", "texto": "Decis", "cantidad": None}
    resultado = comprobar("eché Decis", [datos], HOY)
    assert resultado.menciones == (Mencion("producto", "Decis", "Decis"),)
    assert resultado.descartadas == {}


def test_req62_con_el_fragmento_fuera_de_la_frase_se_descarta_entera() -> None:
    """REQ-62: si el fragmento no está en la frase, la mención se descarta entera, como antes."""
    datos = {"tipo": "producto", "fragmento": "2 garrafas de 5 litros de Karate", "texto": "Karate"}
    resultado = comprobar("eché Karate", [{**datos, "cantidad": 10, "unidad": "l"}], HOY)
    assert resultado.menciones == ()
    assert resultado.descartadas == {"fragmento": 1}
