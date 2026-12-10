"""Fragmentación de las unidades del corpus (T-103; REQ-31, REQ-39; research R21)."""

import json
from datetime import date
from pathlib import Path

import pytest

from cuaderno.consultas.fragmentar import LIMITE_PALABRAS, fragmentar, texto_busqueda
from cuaderno.consultas.fuentes import (
    Parrafo,
    Unidad,
    leer_boe,
    leer_docm,
    leer_doue,
)

DATOS = Path(__file__).resolve().parents[1] / "datos" / "corpus"
HOY = date(2026, 12, 2)


def _palabras(n: int, palabra: str = "texto") -> str:
    """Párrafo de prueba con n palabras (no es texto de ninguna norma)."""
    return " ".join([palabra] * n)


def _unidad(*parrafos: Parrafo | str, unidad: str = "artículo 9") -> Unidad:
    return Unidad(
        unidad=unidad,
        titulo="Título de prueba",
        fecha_vigencia=date(2024, 1, 1),
        parrafos=tuple(p if isinstance(p, Parrafo) else Parrafo(p) for p in parrafos),
        url="https://www.boe.es/buscar/act.php?id=BOE-A-2012-11605#a9",
    )


def _reales() -> list[Unidad]:
    unidades = leer_boe((DATOS / "boe_texto.xml").read_bytes(), HOY)
    unidades += leer_doue((DATOS / "doue_2023_564.xml").read_bytes())[1]
    paginas = json.loads((DATOS / "docm_paginas.json").read_text(encoding="utf-8"))["paginas"]
    return unidades + leer_docm(paginas, date(2025, 10, 18))


def test_el_limite_es_de_220_palabras() -> None:
    """REQ-31 (R21): por encima de 220 palabras se parte."""
    assert LIMITE_PALABRAS == 220


def test_un_articulo_corto_da_un_fragmento_con_su_unidad_y_su_texto_literal() -> None:
    """REQ-31, REQ-39: el artículo 39 (unas 160 palabras) es un único fragmento literal."""
    articulo = next(u for u in _reales() if u.unidad == "artículo 39")
    [fragmento] = fragmentar(articulo)
    assert fragmento.unidad == "artículo 39"
    assert fragmento.apartado is None
    assert fragmento.titulo == "Limpieza de los equipos de tratamiento"
    assert fragmento.texto == articulo.texto
    assert fragmento.fecha_vigencia == articulo.fecha_vigencia
    assert fragmento.url == articulo.url


def test_un_articulo_largo_se_parte_por_apartados_con_su_numero() -> None:
    """REQ-31, REQ-39 (R21): el artículo 16 (más de 220 palabras) se parte por sus apartados."""
    articulo = next(u for u in _reales() if u.unidad == "artículo 16")
    assert len(articulo.texto.split()) > LIMITE_PALABRAS
    fragmentos = fragmentar(articulo)
    # El apartado 1 vigente (dos párrafos, 294 palabras) pasa del límite y se parte por párrafos.
    assert [f.apartado for f in fragmentos] == ["1", "1", "2", "3", "4", "5"]
    assert fragmentos[1].texto.startswith("No obstante lo anterior")
    for fragmento in fragmentos[:1] + fragmentos[2:]:
        assert fragmento.texto.startswith(f"{fragmento.apartado}. ")
    for fragmento in fragmentos:
        assert fragmento.unidad == "artículo 16"
        assert fragmento.titulo == articulo.titulo


def test_el_texto_previo_al_primer_apartado_va_aparte_y_sin_numero() -> None:
    """REQ-39 (R21): una introducción sin número es su propio fragmento."""
    unidad = _unidad(_palabras(100, "intro"), "1. " + _palabras(100), "2. " + _palabras(100))
    fragmentos = fragmentar(unidad)
    assert [f.apartado for f in fragmentos] == [None, "1", "2"]
    assert fragmentos[0].texto.startswith("intro")


def test_un_apartado_mayor_se_parte_por_parrafos() -> None:
    """REQ-31 (R21): un apartado de más de 220 palabras se parte por párrafos, con su número."""
    unidad = _unidad(
        "1. " + _palabras(50),
        "2. " + _palabras(150),
        "a) " + _palabras(150),
        "b) " + _palabras(30),
        "3. " + _palabras(10),
    )
    fragmentos = fragmentar(unidad)
    assert [f.apartado for f in fragmentos] == ["1", "2", "2", "3"]
    assert fragmentos[1].texto.startswith("2. ")
    assert fragmentos[2].texto.startswith("a) ")
    assert "b) " in fragmentos[2].texto
    assert all(len(f.texto.split()) <= LIMITE_PALABRAS for f in fragmentos)


def test_un_parrafo_mayor_que_el_limite_no_se_corta() -> None:
    """REQ-39: el fragmento es lo que se cita; no se corta un párrafo a mitad."""
    unidad = _unidad("1. " + _palabras(300), "2. " + _palabras(10))
    fragmentos = fragmentar(unidad)
    assert [f.apartado for f in fragmentos] == ["1", "2"]
    assert len(fragmentos[0].texto.split()) == 301


def test_un_articulo_largo_sin_apartados_se_parte_por_parrafos() -> None:
    """REQ-31 (R21): sin apartados numerados, por párrafos."""
    unidad = _unidad(*[_palabras(100) for _ in range(5)])
    fragmentos = fragmentar(unidad)
    assert [f.apartado for f in fragmentos] == [None, None, None]
    assert [len(f.texto.split()) for f in fragmentos] == [200, 200, 100]


def test_un_anexo_se_parte_por_sus_secciones() -> None:
    """REQ-31 (R21): el anexo I del Decreto 80/2025 se parte por sus epígrafes («4.3.1.- …»)."""
    anexo = next(u for u in _reales() if u.unidad == "anexo I")
    fragmentos = fragmentar(anexo)
    apartados = [f.apartado for f in fragmentos]
    assert "4.3.1" in apartados
    assert "4.4.1" in apartados
    [primero] = [f for f in fragmentos if f.apartado == "4.3.2"]
    assert primero.texto.startswith("4.3.2.- Aplicación de fertilizantes en terrenos con pendiente")


def test_un_epigrafe_sin_texto_va_con_la_seccion_siguiente() -> None:
    """REQ-39 (R21): «4.3.- Limitaciones…» seguido de «4.3.1.- …» no da un fragmento vacío."""
    anexo = next(u for u in _reales() if u.unidad == "anexo I")
    fragmentos = fragmentar(anexo)
    [seccion] = [f for f in fragmentos if f.texto.startswith("4.3.- Limitaciones")]
    assert seccion.apartado == "4.3.1"
    assert "\n4.3.1.- Periodos y condiciones" in seccion.texto


def test_un_anexo_con_tabla_conserva_las_filas() -> None:
    """REQ-39 (R21): las filas de una tabla quedan enteras en el fragmento."""
    anexo = next(u for u in _reales() if u.unidad == "anexo II" and "Tolerancias" in u.titulo)
    textos = "\n".join(f.texto for f in fragmentar(anexo))
    assert "Superior a 25 y hasta 100 | ± 10 % del contenido declarado." in textos.splitlines()


@pytest.mark.parametrize("unidad", _reales(), ids=lambda u: str(u.unidad))
def test_unir_los_fragmentos_de_una_unidad_devuelve_su_texto_completo(unidad: Unidad) -> None:
    """REQ-39: sin solapamiento ni pérdidas; los fragmentos unidos son el texto literal."""
    fragmentos = fragmentar(unidad)
    assert "\n".join(f.texto for f in fragmentos) == unidad.texto
    assert all(f.texto.strip() for f in fragmentos)


def test_texto_para_buscar_antepone_la_norma_y_el_titulo() -> None:
    """REQ-31 (R21): para buscar se antepone «norma + título»; el texto citado no cambia."""
    articulo = next(u for u in _reales() if u.unidad == "artículo 39")
    [fragmento] = fragmentar(articulo)
    texto = texto_busqueda("RD 1311/2012", fragmento)
    assert texto.startswith("RD 1311/2012, artículo 39. Limpieza de los equipos de tratamiento\n")
    assert texto.endswith(fragmento.texto)
