"""Validación de la respuesta del modelo (T-115; REQ-31, REQ-32, REQ-34, REQ-39; research R25).

Funciones puras, sin modelo ni base de datos. El modelo devuelve bloques de texto; los que se apoyan
en un fragmento llevan citas que señalan un rango de sus partes (una por línea del texto guardado).
La validación interpreta el marcador de estado, comprueba cada cita contra el fragmento guardado y
descarta la respuesta si algo no tiene respaldo.
"""

import uuid
from datetime import date

import pytest

from cuaderno.consultas.buscar import Resultado
from cuaderno.consultas.validar import (
    MENSAJE_FUERA_DE_AMBITO,
    MENSAJE_SIN_RESPALDO,
    BloqueModelo,
    CitaModelo,
    contiene_cifra_o_plazo,
    partes,
    validar,
)

TEXTO_16 = (
    "1. Los titulares de las explotaciones agrarias deberán mantener actualizado un registro.\n"
    "2. Se anotará cada tratamiento en el plazo de un mes.\n"
    "3. Los registros se conservarán al menos durante los tres años siguientes a su fecha de "
    "emisión."
)
TEXTO_ANEXO = "Anexo III\n\nRequisitos del almacén de productos fitosanitarios."


def _fragmento(norma: str, unidad: str, texto: str, apartado: str | None = None) -> Resultado:
    return Resultado(
        fragmento_id=uuid.uuid4(),
        norma_id="BOE-A-2012-11605",
        titulo_corto=norma,
        unidad=unidad,
        apartado=apartado,
        titulo=f"{unidad}. Título",
        texto=texto,
        fecha_vigencia=date(2025, 12, 19),
        url="https://www.boe.es/buscar/act.php?id=BOE-A-2012-11605",
    )


ART_16 = _fragmento("RD 1311/2012", "artículo 16", TEXTO_16)
ANEXO = _fragmento("RD 1311/2012", "anexo III", TEXTO_ANEXO)
FRAGMENTOS = [ART_16, ANEXO]

CITA_TRES_ANOS = CitaModelo(
    resultado=0,
    inicio=2,
    fin=3,
    texto_citado="3. Los registros se conservarán al menos durante los tres años siguientes a su "
    "fecha de emisión.",
)


def _respondida(*bloques: BloqueModelo, estado: str = "RESPONDIDA") -> list[BloqueModelo]:
    return [BloqueModelo(f"ESTADO: {estado}\n\n"), *bloques]


# --- Partes del fragmento (unidad mínima que se puede citar) ---


def test_req39_partes_son_las_lineas_con_texto_y_su_posicion_en_el_fragmento() -> None:
    lista = partes(TEXTO_ANEXO)
    assert [p.texto for p in lista] == [
        "Anexo III",
        "Requisitos del almacén de productos fitosanitarios.",
    ]
    for parte in lista:
        assert TEXTO_ANEXO[parte.inicio : parte.fin] == parte.texto


# --- Marcador de estado ---


@pytest.mark.parametrize(
    ("marcador", "estado"),
    [("RESPONDIDA", "respondida"), ("PARCIAL", "parcial")],
)
def test_req31_respondida_o_parcial_con_cita_valida_se_muestra_sin_el_marcador(
    marcador: str, estado: str
) -> None:
    respuesta = validar(
        _respondida(
            BloqueModelo("Tienes que guardarlos "),
            BloqueModelo("al menos durante los tres años siguientes", (CITA_TRES_ANOS,)),
            BloqueModelo("."),
            estado=marcador,
        ),
        FRAGMENTOS,
    )
    assert respuesta.estado == estado
    textos = [b.texto for b in respuesta.bloques]
    assert textos == ["Tienes que guardarlos ", "al menos durante los tres años siguientes", "."]
    assert not any("ESTADO" in t for t in textos)
    assert respuesta.bloques[1].citas == (0,)
    assert respuesta.bloques[0].citas == ()


def test_req31_el_marcador_y_el_texto_pueden_venir_en_el_mismo_bloque() -> None:
    respuesta = validar(
        [
            BloqueModelo("ESTADO: RESPONDIDA\nSegún la norma, "),
            BloqueModelo("se guardan al menos los tres años siguientes", (CITA_TRES_ANOS,)),
        ],
        FRAGMENTOS,
    )
    assert respuesta.estado == "respondida"
    assert [b.texto for b in respuesta.bloques][0] == "Según la norma, "


@pytest.mark.parametrize(
    "primero",
    [
        "Tienes que guardarlos ",  # sin marcador
        "ESTADO: SEGURO\n",  # marcador desconocido
        "estado respondida\n",  # mal escrito
        "Respuesta.\nESTADO: RESPONDIDA\n",  # no está al principio
    ],
)
def test_req32_sin_marcador_o_con_uno_desconocido_es_sin_respaldo(primero: str) -> None:
    respuesta = validar(
        [BloqueModelo(primero), BloqueModelo("tres años", (CITA_TRES_ANOS,))], FRAGMENTOS
    )
    assert respuesta.estado == "sin_respaldo"
    assert [b.texto for b in respuesta.bloques] == [MENSAJE_SIN_RESPALDO]
    assert respuesta.citas == ()


def test_req32_sin_respaldo_nunca_muestra_el_texto_del_modelo() -> None:
    respuesta = validar(
        _respondida(
            BloqueModelo("Cuesta 50 euros inscribirlo."),
            BloqueModelo("tres años", (CITA_TRES_ANOS,)),
            estado="SIN_RESPALDO",
        ),
        FRAGMENTOS,
    )
    assert respuesta.estado == "sin_respaldo"
    assert [b.texto for b in respuesta.bloques] == [MENSAJE_SIN_RESPALDO]
    assert all(b.citas == () for b in respuesta.bloques)
    assert respuesta.citas == ()


def test_req34_fuera_de_ambito_nunca_muestra_el_texto_del_modelo() -> None:
    respuesta = validar(
        _respondida(
            BloqueModelo("Te recomiendo el producto X a 2 l/ha."), estado="FUERA_DE_AMBITO"
        ),
        FRAGMENTOS,
    )
    assert respuesta.estado == "fuera_de_ambito"
    assert [b.texto for b in respuesta.bloques] == [MENSAJE_FUERA_DE_AMBITO]
    assert respuesta.citas == ()


def test_req34_el_mensaje_fuera_de_ambito_explica_el_ambito_y_remite_al_asesor() -> None:
    assert "Castilla-La Mancha" in MENSAJE_FUERA_DE_AMBITO
    assert "estatal" in MENSAJE_FUERA_DE_AMBITO
    assert "asesor" in MENSAJE_FUERA_DE_AMBITO
    assert not contiene_cifra_o_plazo(MENSAJE_FUERA_DE_AMBITO)


def test_req32_el_mensaje_sin_respaldo_no_da_cifras_ni_plazos() -> None:
    assert "no" in MENSAJE_SIN_RESPALDO.lower()
    assert not contiene_cifra_o_plazo(MENSAJE_SIN_RESPALDO)


# --- Sin citas ---


def test_req32_respondida_sin_ninguna_cita_es_sin_respaldo() -> None:
    respuesta = validar(
        _respondida(BloqueModelo("Tienes que llevar un registro de tratamientos.")), FRAGMENTOS
    )
    assert respuesta.estado == "sin_respaldo"
    assert [b.texto for b in respuesta.bloques] == [MENSAJE_SIN_RESPALDO]


def test_req32_respuesta_vacia_es_sin_respaldo() -> None:
    assert validar([], FRAGMENTOS).estado == "sin_respaldo"


# --- Cantidades sin cita (R25, regla 4) ---


@pytest.mark.parametrize(
    "texto",
    [
        "Tienes 30 días.",
        "Son tres años.",
        "Unos veinte litros.",
        "Durante un mes.",
        "Al cabo de una semana.",
        "Hay dos casos.",
        "Un 5 % del total.",
        # Número en cifra.
        "Tienes 5 días.",
        # Cardinal en letra.
        "Durante cinco años.",
        "Tienes treinta días.",
        "Como mucho, medio año.",
        "Son veintiséis días.",
        "Son veintinueve días.",
        "Unas doscientas horas.",
        "Hasta novecientos litros.",
        # «Un» o «una» con una unidad de tiempo.
        "Se guarda un año.",
        "Espera una semana.",
        "Espera una\nhora.",
        # Ordinal con una unidad de tiempo.
        "Durante la primera semana.",
        "En el primer mes.",
        "Antes del tercer año.",
        "En los primeros días.",
        # Palabra que ya expresa un periodo.
        "La revisión es anual.",
        "Se revisa anualmente.",
        "Las anotaciones son mensuales.",
        "Un control semestral.",
        "Los informes trimestrales.",
        "Cada trimestre.",
        "En la misma quincena.",
        "Una revisión quincenal.",
        "El parte semanal.",
        "La anotación diaria.",
        "Al final del semestre.",
        "En cada bienio.",
        "Durante un trienio.",
        "Durante una década.",
        # Frecuencia.
        "Anótalo cada mes.",
        "Revísalo cada año.",
        "Se presenta todos los años.",
        "Se revisa todas las semanas.",
        "Hazlo una vez al año.",
        "Hazlo una vez a la semana.",
        "Hazlo varias veces por semana.",
        # «Un solo», «un único» y «un par de».
        "Vale un solo año.",
        "Espera una sola semana.",
        "Tienes un único mes.",
        "Guárdalo un par de años.",
        # Plazos sin número.
        "Anótalo al día siguiente.",
        "Anótalo el mismo día.",
        # Las excepciones no tapan una cantidad de la misma frase.
        "El Diario Oficial da cinco días.",
        "Por medio de tu asesor, cada mes.",
        "El medio ambiente exige una revisión anual.",
        "Espera por medio año.",
        "Lleva un control diario.",
    ],
)
def test_req32_detecta_cantidades_en_cifra_en_letra_y_de_tiempo(texto: str) -> None:
    assert contiene_cifra_o_plazo(texto)


@pytest.mark.parametrize(
    "texto",
    [
        "Tienes que llevar un registro.",
        "Una explotación agraria.",
        "Según la norma, ",
        ".",
        # Palabras de tiempo sin cantidad: no dan ningún dato (A12, T-123).
        "Ese plazo corre desde la anotación.",
        "Se conserva con un plazo mínimo.",
        "En el plazo que marca la norma.",
        "Hay un plazo.",
        "Apunta el día y la hora.",
        "Al acabar el año.",
        # Ordinal suelto.
        "Primero, anota el tratamiento.",
        "En segundo lugar, guarda la factura.",
        "La primera anotación.",
        # «Una vez» que no es una frecuencia.
        "Una vez acabado el año, guarda el registro.",
        # Excepciones: no dan ningún dato.
        "Se publica en el Diario Oficial de Castilla-La Mancha.",
        "Protege el medio ambiente.",
        "Medio ambiente y agricultura.",
        "Hazlo por medio de tu asesor.",
    ],
)
def test_req32_no_confunde_texto_sin_cantidades(texto: str) -> None:
    assert not contiene_cifra_o_plazo(texto)


@pytest.mark.parametrize(
    "sin_cita",
    [
        "Además, tienes 30 días para comunicarlo.",
        "Y luego otros tres años.",
        "Además, espera una semana.",
        "Hazlo la primera semana.",
        "La revisión es anual.",
        "cada mes",
        "Se presenta todos los años.",
        "Hazlo una vez al año.",
        "Anótalo al día siguiente.",
        "El Diario Oficial da cinco días.",
    ],
)
def test_req32_bloque_sin_cita_con_una_cantidad_descarta_toda_la_respuesta(sin_cita: str) -> None:
    respuesta = validar(
        _respondida(
            BloqueModelo("al menos los tres años siguientes", (CITA_TRES_ANOS,)),
            BloqueModelo(sin_cita),
        ),
        FRAGMENTOS,
    )
    assert respuesta.estado == "sin_respaldo"
    assert [b.texto for b in respuesta.bloques] == [MENSAJE_SIN_RESPALDO]
    assert respuesta.citas == ()


@pytest.mark.parametrize(
    "sin_cita",
    [
        "Ese plazo corre desde la anotación",
        "con un plazo mínimo",
        "Al acabar el año",
        "Apunta el día y la hora",
        "Primero, anota el tratamiento",
        "Diario Oficial de Castilla-La Mancha",
        "medio ambiente",
        "por medio de tu asesor",
    ],
)
def test_req31_bloque_sin_cita_y_sin_cantidad_se_muestra(sin_cita: str) -> None:
    respuesta = validar(
        _respondida(
            BloqueModelo("al menos los tres años siguientes", (CITA_TRES_ANOS,)),
            BloqueModelo(sin_cita),
        ),
        FRAGMENTOS,
    )
    assert respuesta.estado == "respondida"
    assert [b.texto for b in respuesta.bloques] == ["al menos los tres años siguientes", sin_cita]
    assert len(respuesta.citas) == 1


def test_req31_una_cifra_en_un_bloque_con_cita_si_se_muestra() -> None:
    respuesta = validar(_respondida(BloqueModelo("al menos 3 años", (CITA_TRES_ANOS,))), FRAGMENTOS)
    assert respuesta.estado == "respondida"


# --- Citas: extracto, norma y unidad del fragmento guardado (H2-1, H2-2) ---


def test_req39_la_cita_lleva_el_fragmento_guardado_y_su_extracto_literal() -> None:
    respuesta = validar(_respondida(BloqueModelo("tres años", (CITA_TRES_ANOS,))), FRAGMENTOS)
    (cita,) = respuesta.citas
    assert cita.fragmento is ART_16
    assert cita.extracto == (
        "3. Los registros se conservarán al menos durante los tres años siguientes a su fecha de "
        "emisión."
    )
    assert cita.extracto in ART_16.texto


def test_req39_una_cita_de_varias_partes_da_el_extracto_seguido_tal_como_esta_en_el_fragmento() -> (
    None
):
    cita = CitaModelo(
        resultado=0,
        inicio=1,
        fin=3,
        texto_citado="2. Se anotará cada tratamiento en el plazo de un mes."
        "3. Los registros se conservarán al menos durante los tres años siguientes a su fecha "
        "de emisión.",
    )
    respuesta = validar(_respondida(BloqueModelo("un mes y tres años", (cita,))), FRAGMENTOS)
    assert respuesta.estado == "respondida"
    assert respuesta.citas[0].extracto == TEXTO_16[TEXTO_16.index("2. Se") :]
    assert respuesta.citas[0].extracto in ART_16.texto


def test_req39_la_parte_vacia_no_cuenta_al_citar_el_anexo() -> None:
    cita = CitaModelo(
        resultado=1,
        inicio=1,
        fin=2,
        texto_citado="Requisitos del almacén de productos fitosanitarios.",
    )
    respuesta = validar(_respondida(BloqueModelo("El almacén", (cita,))), FRAGMENTOS)
    assert respuesta.citas[0].fragmento is ANEXO
    assert respuesta.citas[0].extracto == "Requisitos del almacén de productos fitosanitarios."


def test_req39_la_norma_y_la_unidad_salen_del_fragmento_y_no_de_lo_que_escribe_el_modelo() -> None:
    # El modelo dice «artículo 40» en el texto, pero cita el 16: la cita es del 16.
    respuesta = validar(
        _respondida(
            BloqueModelo("El artículo 40 dice que se guardan tres años", (CITA_TRES_ANOS,))
        ),
        FRAGMENTOS,
    )
    (cita,) = respuesta.citas
    assert cita.fragmento.unidad == "artículo 16"
    assert cita.fragmento.titulo_corto == "RD 1311/2012"


def test_req39_la_misma_cita_en_dos_bloques_aparece_una_vez() -> None:
    respuesta = validar(
        _respondida(
            BloqueModelo("Tres años ", (CITA_TRES_ANOS,)),
            BloqueModelo("desde la emisión", (CITA_TRES_ANOS,)),
        ),
        FRAGMENTOS,
    )
    assert len(respuesta.citas) == 1
    assert [b.citas for b in respuesta.bloques] == [(0,), (0,)]


@pytest.mark.parametrize(
    "cita",
    [
        # El texto citado no coincide con el fragmento (H2-2).
        CitaModelo(0, 2, 3, "3. Los registros se conservarán al menos cinco años."),
        # Fuera de los fragmentos enviados.
        CitaModelo(5, 0, 1, "Anexo III"),
        CitaModelo(-1, 0, 1, "Anexo III"),
        # Rango de partes imposible.
        CitaModelo(0, 2, 2, ""),
        CitaModelo(0, 1, 9, "2. Se anotará cada tratamiento en el plazo de un mes."),
        CitaModelo(0, -1, 1, "1. Los titulares"),
    ],
)
def test_req32_extracto_que_no_esta_en_el_fragmento_es_sin_respaldo(cita: CitaModelo) -> None:
    respuesta = validar(
        _respondida(
            BloqueModelo("al menos los tres años siguientes", (CITA_TRES_ANOS,)),
            BloqueModelo("otra afirmación", (cita,)),
        ),
        FRAGMENTOS,
    )
    assert respuesta.estado == "sin_respaldo"
    assert respuesta.citas == ()


def test_req39_el_texto_citado_se_compara_sin_tener_en_cuenta_los_espacios_de_mas() -> None:
    cita = CitaModelo(0, 2, 3, "  " + CITA_TRES_ANOS.texto_citado.replace(" ", "  ") + "\n")
    respuesta = validar(_respondida(BloqueModelo("tres años", (cita,))), FRAGMENTOS)
    assert respuesta.estado == "respondida"


# --- Valores que calcula el servidor en las preguntas desde un aviso (REQ-88 de la 008) ---

ADMITIDOS = ("15/03/2026", "1,5 kg/ha", "nº ES-00288", "ES-00288", "nº 24826", "3 días", "un mes")


@pytest.mark.parametrize(
    "texto",
    [
        "Anotaste 1,5 kg/ha el 15/03/2026.",
        "Anotaste 1,5\u00a0Kg/ha.",
        "El producto ES-00288 (nº 24826), a 3 días del otro.",
        "Tienes un mes.",
    ],
)
def test_req88_los_valores_admitidos_no_cuentan_como_cantidad(texto: str) -> None:
    assert contiene_cifra_o_plazo(texto)
    assert not contiene_cifra_o_plazo(texto, ADMITIDOS)


@pytest.mark.parametrize(
    "texto",
    [
        "11,5 kg/ha",
        "0,1,5 kg/ha",
        "1,5",
        "1,5 l/ha",
        "1,5 kg",
        "1,5 kg/ha/año",
        "1,5 kg/hab",
        "0,5 kg/ha",
        "el triple de 1,5 kg/ha",
        "entre 1 y 1,5 kg/ha",
        "1-3 días",
        "13 días",
        "3 días y 2 horas",
        "un mes y medio",
        "dos meses",
        "15/03/2027",
        "24826 kg",
        "ES-002889",
        "ES-00288 kg",
    ],
)
def test_req88_cualquier_otra_cantidad_sigue_contando(texto: str) -> None:
    """Solo se admite el valor entero, con su unidad."""
    assert contiene_cifra_o_plazo(texto, ADMITIDOS)


def test_req88_sin_valores_admitidos_no_cambia_la_002() -> None:
    fragmento = _fragmento("RD", "artículo 1", "La dosis tiene un tope.")
    bloques = [
        BloqueModelo("ESTADO: RESPONDIDA\nAnotaste 1,5 kg/ha. "),
        BloqueModelo("Hay un tope", (CitaModelo(0, 0, 1, "La dosis tiene un tope."),)),
    ]
    assert validar(bloques, [fragmento]).estado == "sin_respaldo"
    assert validar(bloques, [fragmento], ADMITIDOS).estado == "respondida"


@pytest.mark.parametrize(
    ("bloques", "motivo"),
    [
        ([], "sin_estado"),
        ([BloqueModelo("Hola")], "sin_estado"),
        ([BloqueModelo("ESTADO: OTRO\nHola")], "sin_estado"),
        ([BloqueModelo("ESTADO: SIN_RESPALDO")], "abstencion_sin_respaldo"),
        ([BloqueModelo("ESTADO: FUERA_DE_AMBITO")], "abstencion_fuera_de_ambito"),
        ([BloqueModelo("ESTADO: PARCIAL\nEn 3 días")], "cantidad_sin_cita"),
        ([BloqueModelo("ESTADO: PARCIAL\nSí")], "sin_citas"),
        ([BloqueModelo("ESTADO: PARCIAL\nSí", (CitaModelo(0, 0, 1, "No"),))], "cita_no_valida"),
        ([BloqueModelo("ESTADO: PARCIAL\nSí", (CitaModelo(4, 0, 1, "Sí"),))], "cita_no_valida"),
        ([BloqueModelo("ESTADO: PARCIAL\nSí", (CitaModelo(0, 0, 1, "Sí"),))], None),
    ],
)
def test_req88_motivo_de_que_no_haya_respuesta(
    bloques: list[BloqueModelo], motivo: str | None
) -> None:
    """REQ-88 de la 008: distingue la abstención del modelo de la regla que lo descarta."""
    assert validar(bloques, [_fragmento("RD", "artículo 1", "Sí")]).motivo == motivo
