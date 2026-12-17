"""Interpretación de los campos del listado del MAPA que usan los avisos (T-201; research R81).

Funciones puras: el intervalo entre aplicaciones se lee solo en los formatos probados y la dosis
solo se compara en kg/ha o l/ha; lo demás no se interpreta (sin avisos falsos).
"""

import pytest

from cuaderno.avisos.listado import dosis_comparable, intervalo_min_dias


@pytest.mark.parametrize(
    ("literal", "dias"),
    [
        ("7", 7),
        ("7 días", 7),
        ("7-14", 7),
        ("7-14 días", 7),
        ("18", 18),
        (" 10 ", 10),
        ("14-7", 7),
    ],
)
def test_req85_intervalo_en_dias_se_toma_el_menor(literal: str, dias: int) -> None:
    """REQ-85: «N», «N días», «N-M» y «N-M días» dan el número menor de días."""
    assert intervalo_min_dias(literal) == dias


@pytest.mark.parametrize(
    "literal",
    ["", "-", "--", "0", "0-7", "según etiqueta", "7 semanas", "Máx. 3", "7,5", "1-3 aplicaciones"],
)
def test_req85_intervalo_no_interpretable_queda_vacio(literal: str) -> None:
    """REQ-85: cualquier otro texto, o cero días, no se interpreta y la regla no se aplica."""
    assert intervalo_min_dias(literal) is None


@pytest.mark.parametrize("unidad", ["Kg/ha", "l/ha"])
def test_req84_dosis_comparable_en_kg_o_l_por_hectarea(unidad: str) -> None:
    """REQ-84: solo la dosis máxima en kg/ha o l/ha se compara con la dosis por hectárea."""
    assert dosis_comparable(unidad) is True


@pytest.mark.parametrize("unidad", ["%", "ml/Hl", "g/Hl", "l/Tm", "difusores/ha", "(ver nota)", ""])
def test_req84_dosis_en_otras_unidades_no_es_comparable(unidad: str) -> None:
    """REQ-84: en concentración, «ver nota» u otras unidades, la dosis no se compara."""
    assert dosis_comparable(unidad) is False
