"""Prueba de contrato de los avisos (T-215 de la 008; REQ-80, REQ-87; research R7 de la 001)."""

from tests.contract.contrato import comprobar_operaciones, openapi_generado


def test_req80_operaciones_de_los_avisos_cumplen_el_contrato() -> None:
    operaciones = [
        ("POST", "/avisos/comprobar"),
        ("GET", "/tratamientos/{id}/avisos"),
        ("GET", "/avisos"),
        ("POST", "/avisos/pregunta"),  # T-226; REQ-88
        ("PATCH", "/tratamientos/{id}"),  # completar la eficacia (T-217; REQ-93)
    ]
    assert comprobar_operaciones(openapi_generado(), operaciones, funcionalidad="008") == []
