"""API de productos autorizados (T-130; REQ-40, REQ-41; historia 3, escenarios H3-1 a H3-6).

Usa la muestra del listado del MAPA de T-128 (`tests/datos/productos/muestra_listado.json`). El
plazo de seguridad se devuelve literal, sin calcular, resumir ni elegir (REQ-40);
`consultarEtiqueta` es verdadero si no es solo un número (H3-3).
"""

import json
from datetime import date
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine

from cuaderno.servicios.productos_autorizados import importar, leer_listado
from tests.conftest import RelojFijo
from tests.integration.test_importar_productos import FECHA_LISTADO, MUESTRA
from tests.integration.test_parcelas import entrar

RUTA = "/api/productos-autorizados"
MANZANO = "0101020501000000"
TOMATE = "0103010301000000"
NO_FIGURA = "no figura en el listado"


@pytest.fixture
def con_listado(cliente: TestClient, bd: Engine, reloj: RelojFijo) -> TestClient:
    """Muestra importada, sesión iniciada y hoy el 9/12/2026."""
    importar(bd, leer_listado(MUESTRA), FECHA_LISTADO)
    reloj.fijar_hoy(date(2026, 12, 9))
    entrar(cliente)
    return cliente


def _buscar(cliente: TestClient, busqueda: str) -> Any:
    return cliente.get(RUTA, params={"busqueda": busqueda})


def _numeros(respuesta: Any) -> list[str]:
    assert respuesta.status_code == 200, respuesta.text
    return [p["numeroRegistro"] for p in respuesta.json()]


def _usos(cliente: TestClient, numero: str, cultivo: str) -> Any:
    return cliente.get(f"{RUTA}/{numero}/usos", params={"codigo_cultivo": cultivo})


# --- Sesión ---


@pytest.mark.parametrize(
    ("ruta", "parametros"),
    [
        (RUTA, {"busqueda": "hidro"}),
        (f"{RUTA}/25269", {}),
        (f"{RUTA}/25269/usos", {"codigo_cultivo": TOMATE}),
    ],
)
def test_req40_sin_sesion_responde_401(
    cliente: TestClient, ruta: str, parametros: dict[str, str]
) -> None:
    assert cliente.get(ruta, params=parametros).status_code == 401


# --- Búsqueda (H3-1, H3-6) ---


def test_req40_buscar_por_numero_de_registro_devuelve_el_producto_con_la_fecha_del_listado(
    con_listado: TestClient,
) -> None:
    respuesta = _buscar(con_listado, "25269")
    assert respuesta.status_code == 200, respuesta.text
    assert respuesta.json() == [
        {
            "numeroRegistro": "25269",
            "nombre": "HIDRO 40 WG",
            "titular": "ALINTRA, S.A.",
            "formulado": "HIDROXIDO CUPRICO 40% (EXPR. EN CU) [WG] P/P",
            "estado": "Vigente",
            "fechaCaducidad": "2027-06-30",
            "caducado": False,
            "fechaListado": "2026-11-23",
        }
    ]


def test_req40_el_numero_de_registro_se_busca_exacto(con_listado: TestClient) -> None:
    assert _numeros(_buscar(con_listado, "ES-01124")) == ["ES-01124"]
    assert _numeros(_buscar(con_listado, "es-01124")) == ["ES-01124"]
    assert _numeros(_buscar(con_listado, "2526")) == []


def test_req40_buscar_por_nombre_sin_tildes_ni_mayusculas(con_listado: TestClient) -> None:
    assert _numeros(_buscar(con_listado, "hidroxido")) == ["21874"]
    assert _numeros(_buscar(con_listado, "HIDRÓXIDO vallés")) == ["21874"]
    assert _numeros(_buscar(con_listado, "valles")) == ["21874"]


def test_req40_buscar_por_parte_del_nombre_devuelve_todos_ordenados(
    con_listado: TestClient,
) -> None:
    assert _numeros(_buscar(con_listado, "hidr")) == ["25269", "21874"]


def test_req41_un_producto_que_no_figura_devuelve_una_lista_vacia(con_listado: TestClient) -> None:
    """H3-6: no figura y no se propone otro."""
    assert _numeros(_buscar(con_listado, "producto inventado")) == []


@pytest.mark.parametrize("busqueda", ["a", "x" * 101])
def test_req40_la_busqueda_tiene_entre_2_y_100_caracteres(
    con_listado: TestClient, busqueda: str
) -> None:
    assert _buscar(con_listado, busqueda).status_code == 422


def test_req40_la_busqueda_devuelve_como_mucho_20_productos(
    cliente: TestClient, bd: Engine, tmp_path: Path
) -> None:
    productos = [
        {
            "DATOSPRODUCTO": {
                "Num_Registro": f"9{n:04d}",
                "Nombre": f"COBRE {n}",
                "Estado": "Vigente",
            }
        }
        for n in range(25)
    ]
    ruta = tmp_path / "listado.json"
    ruta.write_text(json.dumps({"Productos": productos}), encoding="utf-8")
    importar(bd, leer_listado(ruta), FECHA_LISTADO)
    entrar(cliente)
    assert len(_numeros(_buscar(cliente, "cobre"))) == 20


# --- Producto y sus cultivos ---


def test_req40_el_producto_lista_sus_cultivos_sin_repetir(con_listado: TestClient) -> None:
    respuesta = con_listado.get(f"{RUTA}/24393")
    assert respuesta.status_code == 200, respuesta.text
    producto = respuesta.json()
    assert producto["nombre"] == "FRUIT FIX PLUS"
    assert producto["fechaListado"] == "2026-11-23"
    assert producto["cultivos"] == [
        {"codigo": MANZANO, "nombre": "Manzano"},
        {"codigo": "0101020502000000", "nombre": "Peral"},
    ]
    assert producto["condicionamiento"].startswith("Aplicar en pulverización con tractor")


def test_req40_un_producto_sin_usos_no_tiene_cultivos(con_listado: TestClient) -> None:
    respuesta = con_listado.get(f"{RUTA}/ES-01715")
    assert respuesta.status_code == 200, respuesta.text
    assert respuesta.json()["cultivos"] == []


def test_req41_un_producto_que_no_figura_responde_404(con_listado: TestClient) -> None:
    """H3-6: dice que no figura, sin proponer otro."""
    for ruta in (f"{RUTA}/99999", f"{RUTA}/99999/usos"):
        respuesta = con_listado.get(ruta, params={"codigo_cultivo": TOMATE})
        assert respuesta.status_code == 404
        assert respuesta.json() == {"mensaje": respuesta.json()["mensaje"]}
        assert NO_FIGURA in respuesta.json()["mensaje"]


# --- Cancelado y caducado (H3-5) ---


def test_req41_producto_cancelado(con_listado: TestClient) -> None:
    producto = con_listado.get(f"{RUTA}/24826").json()
    assert (producto["estado"], producto["fechaCaducidad"], producto["caducado"]) == (
        "Cancelado",
        None,
        False,
    )


def test_req41_producto_vigente_con_la_fecha_de_caducidad_pasada(con_listado: TestClient) -> None:
    producto = con_listado.get(f"{RUTA}/ES-00617").json()
    assert (producto["estado"], producto["fechaCaducidad"], producto["caducado"]) == (
        "Vigente",
        "2024-12-31",
        True,
    )


@pytest.mark.parametrize(
    ("hoy", "caducado"), [(date(2027, 6, 30), False), (date(2027, 7, 1), True)]
)
def test_req41_caducado_si_la_fecha_es_anterior_a_hoy(
    cliente: TestClient, bd: Engine, reloj: RelojFijo, hoy: date, caducado: bool
) -> None:
    importar(bd, leer_listado(MUESTRA), FECHA_LISTADO)
    reloj.fijar_hoy(hoy)
    entrar(cliente)  # después de fijar el día, para que la sesión no caduque
    assert cliente.get(f"{RUTA}/25269").json()["caducado"] is caducado
    assert _buscar(cliente, "25269").json()[0]["caducado"] is caducado


# --- Usos y plazos literales (H3-1 a H3-4) ---


def test_req40_uso_con_todos_sus_datos_literales(con_listado: TestClient) -> None:
    respuesta = _usos(con_listado, "ES-00288", "0101020700000000")
    assert respuesta.status_code == 200, respuesta.text
    usos = respuesta.json()
    assert len(usos) == 1
    assert set(usos[0]) == {
        "cultivo",
        "agente",
        "plazoSeguridad",
        "consultarEtiqueta",
        "condicionamiento",
        "sistemaCultivo",
        "ambito",
        "tipoUsuario",
    }
    assert (usos[0]["cultivo"], usos[0]["plazoSeguridad"], usos[0]["consultarEtiqueta"]) == (
        "Vid",
        "21",
        False,
    )


def test_req40_plazo_con_aire_libre_e_invernadero_completo(con_listado: TestClient) -> None:
    """H3-2: aparece completo, sin elegir uno de los dos, y remite a la etiqueta."""
    usos = _usos(con_listado, "25269", TOMATE).json()
    assert len(usos) == 4
    assert {(u["plazoSeguridad"], u["consultarEtiqueta"]) for u in usos} == {
        ("10 (AIRE LIBRE) 3 (INVERNADERO)", True)
    }


@pytest.mark.parametrize(
    ("numero", "plazo"),
    [
        ("25913", ""),
        ("24826", "NA"),
        ("ES-01124", "-"),
        ("11312", "NP"),
        ("ES-00617", "NO PROCEDE"),
    ],
)
def test_req40_plazo_no_numerico_literal_y_remite_a_la_etiqueta(
    con_listado: TestClient, numero: str, plazo: str
) -> None:
    """H3-3: el valor literal (también vacío) y la indicación de consultar la etiqueta."""
    producto = con_listado.get(f"{RUTA}/{numero}").json()
    usos = [
        u
        for c in producto["cultivos"]
        for u in _usos(con_listado, numero, c["codigo"]).json()
        if u["plazoSeguridad"] == plazo
    ]
    assert usos, f"{numero} no tiene ningún uso con el plazo {plazo!r}"
    assert all(u["consultarEtiqueta"] for u in usos)


def test_req40_un_plazo_numerico_se_devuelve_tal_cual(con_listado: TestClient) -> None:
    """«28 » (con un espacio en el listado) es solo un número: no remite a la etiqueta."""
    producto = con_listado.get(f"{RUTA}/ES-01124").json()
    usos = [
        u for c in producto["cultivos"] for u in _usos(con_listado, "ES-01124", c["codigo"]).json()
    ]
    assert ("28 ", False) in {(u["plazoSeguridad"], u["consultarEtiqueta"]) for u in usos}


def test_req40_todos_los_usos_de_un_cultivo_con_varios_plazos(con_listado: TestClient) -> None:
    """H3-4: plazos distintos según la plaga en el mismo cultivo; se muestran todos."""
    usos = _usos(con_listado, "24393", MANZANO).json()
    assert [(u["agente"], u["plazoSeguridad"], u["consultarEtiqueta"]) for u in usos] == [
        ("Aclareo frutos", "NP", True),
        ("Inhibición caída de frutos", "7", False),
    ]


def test_req41_un_cultivo_en_el_que_no_esta_autorizado_devuelve_una_lista_vacia(
    con_listado: TestClient,
) -> None:
    """H3-6: el cultivo no figura para ese producto."""
    respuesta = _usos(con_listado, "24393", TOMATE)
    assert respuesta.status_code == 200
    assert respuesta.json() == []


def test_req40_el_cultivo_es_obligatorio(con_listado: TestClient) -> None:
    assert con_listado.get(f"{RUTA}/24393/usos").status_code == 422
