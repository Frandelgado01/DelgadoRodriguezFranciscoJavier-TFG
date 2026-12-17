"""Plazo de un mes para anotar la eficacia (T-212; REQ-81; research R89).

Regla de REQ-07 de la 001: el plazo se computa de fecha a fecha y, si en el mes siguiente no
existe ese día, vence el último día de ese mes (Código Civil, art. 5.1). Solo la usa el aviso de
la eficacia.
"""

import calendar
from datetime import date


def vencimiento_eficacia(fecha: date) -> date:
    """Último día para anotar la eficacia de un tratamiento hecho en `fecha`."""
    anio, mes = (fecha.year + 1, 1) if fecha.month == 12 else (fecha.year, fecha.month + 1)
    return date(anio, mes, min(fecha.day, calendar.monthrange(anio, mes)[1]))
