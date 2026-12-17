"""Prueba de contrato de productos autorizados (T-130; REQ-40, REQ-41; research R7)."""

from tests.contract.contrato import comprobar_operaciones, openapi_generado


def test_req40_req41_operaciones_de_productos_autorizados_cumplen_el_contrato() -> None:
    operaciones = [
        ("GET", "/productos-autorizados"),
        ("GET", "/productos-autorizados/{numeroRegistro}"),
        ("GET", "/productos-autorizados/{numeroRegistro}/usos"),
    ]
    assert comprobar_operaciones(openapi_generado(), operaciones, funcionalidad="002") == []
