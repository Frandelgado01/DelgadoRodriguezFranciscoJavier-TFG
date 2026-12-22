"""Jerarquía de cultivos y plagas del listado del MAPA (T-204; REQ-83; research R82).

Un uso cubre el cultivo o la plaga del tratamiento si su código es igual o un antepasado:

- Cultivos: 16 cifras en pares; el antepasado pone a `00` los pares finales. «Vid» es
  `0101020700000000` y «Vid de vinificación», `0101020702000000`.
- Plagas: segmentos de cifras separados por puntos; el antepasado es un prefijo por segmentos.
  «Oídios» es `8.30` y «Oídio de la vid», `8.30.2.6`; `8.3` no cubre `8.30`.

Un código mal formado no cubre nada, para no dar por autorizado lo que no se puede comprobar.
"""

import re

_CULTIVO = re.compile(r"(?:[0-9]{2}){8}")
_PLAGA = re.compile(r"[0-9]+(?:\.[0-9]+)*")


def _pares_cultivo(codigo: str) -> list[str] | None:
    """Pares del código sin los `00` finales; None si está mal formado o es todo ceros."""
    if _CULTIVO.fullmatch(codigo) is None:
        return None
    pares = [codigo[i : i + 2] for i in range(0, 16, 2)]
    while pares and pares[-1] == "00":
        pares.pop()
    return pares or None


def cubre_cultivo(uso: str, tratamiento: str) -> bool:
    """Si el cultivo del uso es el del tratamiento o lo contiene."""
    general = _pares_cultivo(uso)
    concreto = _pares_cultivo(tratamiento)
    if general is None or concreto is None:
        return False
    return concreto[: len(general)] == general


def cubre_plaga(uso: str, tratamiento: str) -> bool:
    """Si la plaga del uso es la del tratamiento o la contiene."""
    if _PLAGA.fullmatch(uso) is None or _PLAGA.fullmatch(tratamiento) is None:
        return False
    general = uso.split(".")
    return tratamiento.split(".")[: len(general)] == general
