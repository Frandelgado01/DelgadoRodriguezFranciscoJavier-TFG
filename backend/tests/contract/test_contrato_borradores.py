"""Prueba de contrato del borrador desde una frase (T-306 de la 006; REQ-60; R7 de la 001)."""

from tests.contract.contrato import comprobar_operaciones, openapi_generado


def test_req60_la_ruta_del_borrador_cumple_el_contrato() -> None:
    operaciones = [("POST", "/borradores/frase")]
    assert comprobar_operaciones(openapi_generado(), operaciones, funcionalidad="006") == []
