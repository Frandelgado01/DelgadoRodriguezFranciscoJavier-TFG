"""Catálogos del listado del MAPA para el registro (T-207 de la 008; REQ-91; research R87).

La PWA los descarga con los datos maestros para elegir cultivo, plaga y producto sin conexión. Se
cargan con la muestra real del listado del 23/11/2026 (`tests/datos/productos`).
"""

import unicodedata
from datetime import date
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine

from cuaderno.servicios.productos_autorizados import importar, leer_listado
from tests.integration.test_parcelas import entrar
from tests.integration.test_productos import alta_producto, producto_valido

MUESTRA = Path(__file__).resolve().parents[1] / "datos/productos/muestra_listado.json"
RUTAS = ["cultivos", "plagas", "productos", "usos-explotacion"]


@pytest.fixture
def con_listado(cliente: TestClient, bd: Engine) -> TestClient:
    importar(bd, leer_listado(MUESTRA), date(2026, 11, 23))
    entrar(cliente)
    return cliente


def _sin_tildes(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", texto) if not unicodedata.combining(c))


def _get(cliente: TestClient, ruta: str) -> list[dict[str, Any]]:
    respuesta = cliente.get(f"/api/catalogo/{ruta}")
    assert respuesta.status_code == 200, respuesta.text
    datos: list[dict[str, Any]] = respuesta.json()
    return datos


def _usos_muestra(numero: str) -> set[tuple[str, str, str]]:
    return {
        (p.numero_registro, u.codigo_cultivo, u.codigo_plaga)
        for p in leer_listado(MUESTRA)
        if p.numero_registro == numero
        for u in p.usos
    }


def test_req91_catalogo_de_cultivos(con_listado: TestClient) -> None:
    """REQ-91 (H4-1): todos los cultivos de los usos, con su código y su nombre literal."""
    cultivos = _get(con_listado, "cultivos")
    esperados = {(u.codigo_cultivo, u.cultivo) for p in leer_listado(MUESTRA) for u in p.usos}
    assert {(c["codigo"], c["nombre"]) for c in cultivos} == esperados
    assert len(cultivos) == 18
    nombres = [c["nombre"] for c in cultivos]
    assert nombres == sorted(nombres, key=_sin_tildes)  # por nombre, como en español


def test_req91_catalogo_de_plagas(con_listado: TestClient) -> None:
    """REQ-91 (H4-2): todas las plagas de los usos, con su código y su nombre literal."""
    plagas = _get(con_listado, "plagas")
    esperadas = {(u.codigo_plaga, u.plaga) for p in leer_listado(MUESTRA) for u in p.usos}
    assert {(c["codigo"], c["nombre"]) for c in plagas} == esperadas
    assert len(plagas) == 23


def test_req91_catalogo_de_productos_con_nombre_y_estado(con_listado: TestClient) -> None:
    """REQ-91 (H4-3): número, nombre oficial y estado de cada producto del listado."""
    productos = {p["numeroRegistro"]: p for p in _get(con_listado, "productos")}
    assert len(productos) == 10
    assert productos["24826"] == {
        "numeroRegistro": "24826",
        "nombre": "TRIUMPH",
        "estado": "Cancelado",
    }
    assert productos["ES-00288"]["nombre"] == "AMPEXIO"


def test_req91_usos_de_los_productos_de_la_explotacion(con_listado: TestClient) -> None:
    """REQ-91 (H4-2; R87): pares cultivo–plaga autorizados de los productos de la explotación."""
    alta_producto(
        con_listado, producto_valido(nombreComercial="Ampexio", numeroRegistro="ES-00288")
    )
    usos = {
        (u["numeroRegistro"], u["codigoCultivo"], u["codigoPlaga"])
        for u in _get(con_listado, "usos-explotacion")
    }
    assert usos == _usos_muestra("ES-00288")
    assert len(_get(con_listado, "usos-explotacion")) == len(usos)  # sin repetidos


def test_req91_el_enlace_es_exacto_tras_quitar_espacios_y_pasar_a_mayusculas(
    con_listado: TestClient,
) -> None:
    """REQ-91 (R87): « es-00288 » enlaza con ES-00288; «00288» no (sin y con ES- son distintos)."""
    alta_producto(
        con_listado, producto_valido(nombreComercial="Minúsculas", numeroRegistro=" es-00288 ")
    )
    alta_producto(
        con_listado, producto_valido(nombreComercial="Sin prefijo", numeroRegistro="00288")
    )
    numeros = {u["numeroRegistro"] for u in _get(con_listado, "usos-explotacion")}
    assert numeros == {"ES-00288"}


def test_req91_los_usos_de_otra_explotacion_no_se_ven(con_listado: TestClient) -> None:
    """REQ-91, REQ-20: cada explotación solo ve los pares de sus productos."""
    alta_producto(
        con_listado, producto_valido(nombreComercial="Ampexio", numeroRegistro="ES-00288")
    )
    entrar(con_listado, "otra@example.com")
    assert _get(con_listado, "usos-explotacion") == []


def test_req91_sin_listado_importado_los_catalogos_estan_vacios(cliente: TestClient) -> None:
    entrar(cliente)
    for ruta in RUTAS:
        assert _get(cliente, ruta) == []


@pytest.mark.parametrize("ruta", RUTAS)
def test_req91_sin_sesion_responde_401(cliente: TestClient, ruta: str) -> None:
    assert cliente.get(f"/api/catalogo/{ruta}").status_code == 401
