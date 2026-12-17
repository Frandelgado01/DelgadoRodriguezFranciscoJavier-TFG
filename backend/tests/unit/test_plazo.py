"""Pruebas del plazo de un mes del aviso de eficacia (T-211; REQ-81; research R89).

El plazo se computa de fecha a fecha y, si el día no existe en el mes siguiente, vence el último día de ese mes
(REQ-07 de la 001; Código Civil, art. 5.1).
"""

from datetime import date

import pytest

from cuaderno.avisos.plazo import vencimiento_eficacia


@pytest.mark.parametrize(
    ("fecha", "vence"),
    [
        (date(2026, 3, 15), date(2026, 4, 15)),
        (date(2026, 1, 31), date(2026, 2, 28)),
        (date(2028, 1, 31), date(2028, 2, 29)),
        (date(2026, 3, 30), date(2026, 4, 30)),
        (date(2026, 8, 31), date(2026, 9, 30)),
        (date(2026, 12, 15), date(2027, 1, 15)),
        (date(2026, 12, 31), date(2027, 1, 31)),
    ],
)
def test_req81_vence_un_mes_despues_de_fecha_a_fecha(fecha: date, vence: date) -> None:
    """REQ-81: de fecha a fecha; el último día del mes si el día no existe (también al cambiar de año)."""
    assert vencimiento_eficacia(fecha) == vence
