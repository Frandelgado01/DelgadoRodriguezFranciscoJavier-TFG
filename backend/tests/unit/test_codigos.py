"""Jerarquía de cultivos y plagas del listado del MAPA (T-203; REQ-83; research R82).

Un uso cubre el cultivo o la plaga del tratamiento si su código es igual o un antepasado. Lo
concreto no cubre lo general (clarificación del 2026-12-01).
"""

import pytest

from cuaderno.avisos.codigos import cubre_cultivo, cubre_plaga

VID = "0101020700000000"
VID_VINIFICACION = "0101020702000000"
VID_MESA = "0101020701000000"


def test_req83_un_cultivo_general_cubre_los_que_contiene() -> None:
    """REQ-83: «Vid» cubre «Vid de vinificación» y «Vid de mesa»."""
    assert cubre_cultivo(VID, VID_VINIFICACION)
    assert cubre_cultivo(VID, VID_MESA)


def test_req83_un_cultivo_concreto_no_cubre_el_general() -> None:
    """REQ-83: un uso para «Vid de vinificación» no cubre un tratamiento en «Vid»."""
    assert not cubre_cultivo(VID_VINIFICACION, VID)


def test_req83_un_cultivo_no_cubre_a_sus_hermanos() -> None:
    """REQ-83: «Vid de mesa» no cubre «Vid de vinificación»."""
    assert not cubre_cultivo(VID_MESA, VID_VINIFICACION)


def test_req83_un_cultivo_se_cubre_a_si_mismo() -> None:
    assert cubre_cultivo(VID, VID)
    assert cubre_cultivo(VID_VINIFICACION, VID_VINIFICACION)


def test_req83_los_cultivos_se_comparan_por_pares() -> None:
    """REQ-83: «0101020700000000» no cubre «0101020070000000» aunque empiece igual por cifras."""
    assert not cubre_cultivo("0101020700000000", "0101020070000000")
    assert not cubre_cultivo("0101000000000000", "0102000000000000")


@pytest.mark.parametrize(
    ("uso", "tratamiento"),
    [
        ("", VID),
        (VID, ""),
        ("01010207", VID_VINIFICACION),
        (VID, "010102070200000"),
        ("01010207000000AB", VID_VINIFICACION),
        ("0000000000000000", VID),
    ],
    ids=["uso-vacio", "tratamiento-vacio", "uso-corto", "tratamiento-corto", "no-cifras", "raiz"],
)
def test_req83_un_codigo_de_cultivo_mal_formado_no_cubre_nada(uso: str, tratamiento: str) -> None:
    assert not cubre_cultivo(uso, tratamiento)


def test_req83_una_plaga_general_cubre_las_que_contiene() -> None:
    """REQ-83: «Oídios» (8.30) cubre «Oídio de la vid» (8.30.2.6)."""
    assert cubre_plaga("8.30", "8.30.2.6")
    assert cubre_plaga("8.30.2", "8.30.2.6")


def test_req83_una_plaga_concreta_no_cubre_la_general() -> None:
    assert not cubre_plaga("8.30.2.6", "8.30")


def test_req83_las_plagas_se_comparan_por_segmentos() -> None:
    """REQ-83: «8.3» no cubre «8.30» ni «8.30.2.6»."""
    assert not cubre_plaga("8.3", "8.30")
    assert not cubre_plaga("8.3", "8.30.2.6")


def test_req83_una_plaga_se_cubre_a_si_misma() -> None:
    assert cubre_plaga("8.62", "8.62")


@pytest.mark.parametrize(
    ("uso", "tratamiento"),
    [("", "8.30"), ("8.30", ""), ("8..30", "8.30.2"), ("8.30.", "8.30.2"), ("8.x", "8.x.1")],
    ids=["uso-vacio", "tratamiento-vacio", "segmento-vacio", "punto-final", "no-cifras"],
)
def test_req83_un_codigo_de_plaga_mal_formado_no_cubre_nada(uso: str, tratamiento: str) -> None:
    assert not cubre_plaga(uso, tratamiento)
