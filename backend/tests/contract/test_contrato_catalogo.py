"""Prueba de contrato de los catálogos del listado (T-207 de la 008; REQ-91; research R7)."""

from tests.contract.contrato import comprobar_operaciones, openapi_generado


def test_req91_operaciones_del_catalogo_cumplen_el_contrato() -> None:
    operaciones = [
        ("GET", "/catalogo/cultivos"),
        ("GET", "/catalogo/plagas"),
        ("GET", "/catalogo/productos"),
        ("GET", "/catalogo/usos-explotacion"),
    ]
    assert comprobar_operaciones(openapi_generado(), operaciones, funcionalidad="008") == []
