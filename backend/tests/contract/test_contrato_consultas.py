"""Prueba de contrato de las consultas normativas (T-121; REQ-30 a REQ-39, REQ-42; research R7)."""

from tests.contract.contrato import comprobar_operaciones, openapi_generado


def test_req30_a_req39_operaciones_de_consultas_y_normas_cumplen_el_contrato() -> None:
    operaciones = [
        ("POST", "/consultas"),
        ("GET", "/consultas/limite"),
        ("GET", "/normas"),
    ]
    assert comprobar_operaciones(openapi_generado(), operaciones, funcionalidad="002") == []
