"""Interpretación de los campos del listado del MAPA que usan los avisos (T-202; research R81).

Funciones puras que se aplican una sola vez, en la importación. Solo se interpretan los formatos
probados con el listado real; cualquier otro texto no se interpreta y la regla que lo necesita no
se aplica (REQ-84, REQ-85: sin avisos falsos). El literal se guarda siempre para la fuente.
"""

import re

UNIDADES_COMPARABLES = frozenset({"Kg/ha", "l/ha"})
"""Unidades de la dosis máxima que se comparan con la dosis por hectárea (REQ-84)."""

_INTERVALO = re.compile(r"([0-9]+)(?:-([0-9]+))?(?: días)?")
"""«7», «7 días», «7-14» y «7-14 días» (R81)."""


def intervalo_min_dias(literal: str) -> int | None:
    """Número menor de días del intervalo entre aplicaciones, o None si no es interpretable."""
    encaje = _INTERVALO.fullmatch(literal.strip())
    if encaje is None:
        return None
    menor = min(int(numero) for numero in encaje.groups() if numero is not None)
    return menor if menor > 0 else None


def dosis_comparable(unidad: str) -> bool:
    """Si la dosis máxima con esta unidad se compara con la dosis por hectárea (REQ-84)."""
    return unidad in UNIDADES_COMPARABLES
