"""Lectura de las fuentes del corpus: BOE, DOUE y PDF del DOCM (T-101; REQ-42; research R20).

Las muestras de `tests/datos/corpus/` son bloques y páginas reales de las fuentes oficiales, sin
cambios.
"""

import json
from datetime import date
from pathlib import Path

import pytest

from cuaderno.consultas.fuentes import (
    FuenteNoValida,
    Unidad,
    incorporar_modificacion,
    leer_boe,
    leer_docm,
    leer_doue,
    leer_metadatos_boe,
    leer_modificacion_doue,
    paginas_pdf,
)

DATOS = Path(__file__).resolve().parents[1] / "datos" / "corpus"
HOY = date(2026, 12, 2)


def _boe(fecha: date = HOY) -> dict[str, Unidad]:
    return {u.unidad: u for u in leer_boe((DATOS / "boe_texto.xml").read_bytes(), fecha)}


def _docm() -> dict[str, Unidad]:
    paginas = json.loads((DATOS / "docm_paginas.json").read_text(encoding="utf-8"))["paginas"]
    return {u.unidad: u for u in leer_docm(paginas, date(2025, 10, 18))}


# --- BOE: vigencia ---


def test_boe_toma_la_version_con_mayor_vigencia_no_posterior_a_la_fecha() -> None:
    """REQ-42 (H2-4): de las cuatro versiones del artículo 16 se toma la vigente hoy."""
    articulo = _boe()["artículo 16"]
    assert articulo.fecha_vigencia == date(2025, 11, 23)
    assert "Cuaderno Digital de Explotación Agrícola" in articulo.texto


def test_boe_no_toma_una_version_futura() -> None:
    """REQ-42: a 1 de junio de 2022 la redacción de 2023 aún no está vigente."""
    articulo = _boe(date(2022, 6, 1))["artículo 16"]
    assert articulo.fecha_vigencia == date(2012, 9, 16)
    assert "a partir de 1 de enero de 2013" in articulo.texto
    assert "Cuaderno Digital" not in articulo.texto


def test_boe_entre_dos_versiones_toma_la_anterior() -> None:
    """REQ-42: el 1 de junio de 2025 rige la versión del 23 de enero de 2025, no la de noviembre."""
    assert _boe(date(2025, 6, 1))["artículo 16"].fecha_vigencia == date(2025, 1, 23)


# --- BOE: qué se descarta ---


def test_boe_descarta_preambulo_firma_nota_inicial_y_capitulos() -> None:
    """REQ-42: solo quedan los preceptos y los anexos."""
    assert list(_boe()) == ["artículo 16", "artículo 39", "anexo II"]
    todo = "\n".join(u.texto for u in _boe().values())
    assert "El Parlamento Europeo y el Consejo adoptaron" not in todo
    assert "JUAN CARLOS R." not in todo
    assert "corrección de errores" not in todo
    assert "Disposiciones generales" not in todo


def test_boe_descarta_las_notas_editoriales() -> None:
    """REQ-42 (R20): las notas (`blockquote`) no son texto de la norma."""
    texto = _boe()["artículo 16"].texto
    assert "Téngase en cuenta" not in texto
    assert "Se modifica el apartado 1" not in texto


def test_boe_el_articulo_40_suprimido_no_da_texto_aunque_su_nota_lleve_la_anterior() -> None:
    """REQ-42 (H1-13): el artículo 40 del RD 1311/2012, suprimido en 2021, no genera unidad."""
    unidades = _boe()
    assert "artículo 40" not in unidades
    todo = "\n".join(u.texto for u in unidades.values())
    assert "Redacción anterior" not in todo
    assert "armarios o cuartos ventilados y provistos de cerradura" not in todo


def test_boe_el_articulo_40_existia_antes_de_suprimirse() -> None:
    """REQ-42: la lectura depende de la fecha; en 2020 el artículo 40 estaba vigente."""
    articulo = _boe(date(2020, 1, 1))["artículo 40"]
    assert articulo.texto.startswith("1. Los productos fitosanitarios para uso profesional")


# --- BOE: texto literal, título, enlace y tablas ---


def test_boe_texto_literal_por_parrafos_sin_el_encabezado() -> None:
    """REQ-42 (REQ-39): el texto es el de la norma, párrafo a párrafo, sin «Artículo 39. …»."""
    articulo = _boe()["artículo 39"]
    assert articulo.titulo == "Limpieza de los equipos de tratamiento"
    assert [p.texto for p in articulo.parrafos][2:] == [
        "b) En ningún caso se podrán lavar los equipos a distancias inferiores de 50 metros de las "
        "masas de agua superficiales y de los pozos.",
        "c) Los equipos de tratamiento se guardarán resguardados de la lluvia.",
    ]
    assert not articulo.texto.startswith("Artículo 39")


def test_boe_enlace_al_bloque() -> None:
    """REQ-42 (REQ-39): cada unidad enlaza a su bloque en el texto consolidado."""
    assert _boe()["artículo 16"].url == "https://www.boe.es/buscar/act.php?id=BOE-A-2012-11605#a16"


def test_boe_lee_las_tablas_por_filas() -> None:
    """REQ-42 (R21): cada fila de una tabla es un párrafo con sus celdas separadas por « | »."""
    anexo = _boe()["anexo II"]
    assert anexo.titulo == "Tolerancias admitidas en los resultados de los análisis de formulados"
    filas = [p.texto for p in anexo.parrafos if p.clase == "fila"]
    assert filas[0] == "Contenido declarado en g/kg o g/L a 20 ± 2 ºC | Tolerancia admitida"
    assert filas[2] == "Superior a 25 y hasta 100 | ± 10 % del contenido declarado."
    assert len(filas) == 7


def test_boe_metadatos() -> None:
    """REQ-42: identificador, título, fecha de actualización y enlace de la norma."""
    meta = leer_metadatos_boe((DATOS / "boe_metadatos.xml").read_bytes())
    assert meta.identificador == "BOE-A-2012-11605"
    assert meta.titulo.startswith("Real Decreto 1311/2012, de 14 de septiembre")
    assert meta.fecha_actualizacion == date(2025, 12, 19)
    assert meta.url == "https://www.boe.es/buscar/act.php?id=BOE-A-2012-11605"


# --- Seguridad del XML ---


@pytest.mark.parametrize(
    "xml",
    [
        b'<?xml version="1.0"?><!DOCTYPE r [<!ENTITY x SYSTEM "file:///etc/passwd">]>'
        b"<response><data><texto>&x;</texto></data></response>",
        b'<?xml version="1.0"?><!DOCTYPE r [<!ENTITY a "aaaa"><!ENTITY b "&a;&a;&a;&a;">]>'
        b"<response><data><texto>&b;</texto></data></response>",
    ],
)
def test_un_xml_con_entidades_se_rechaza(xml: bytes) -> None:
    """REQ-42 (principio VI): entidades externas o expansivas → error, sin leer nada."""
    with pytest.raises(FuenteNoValida):
        leer_boe(xml, HOY)
    with pytest.raises(FuenteNoValida):
        leer_doue(xml)


def test_un_xml_mal_formado_se_rechaza() -> None:
    """REQ-42 (H4-3): una fuente rota no se lee a medias."""
    with pytest.raises(FuenteNoValida):
        leer_boe(b"<response><data><texto>", HOY)


# --- DOUE ---


def test_doue_lee_articulos_y_anexo_sin_considerandos_firma_ni_notas() -> None:
    """REQ-42: el Reglamento (UE) 2023/564 da sus cinco artículos y el anexo."""
    meta, unidades = leer_doue((DATOS / "doue_2023_564.xml").read_bytes())
    assert meta.identificador == "DOUE-L-2023-80367"
    assert meta.fecha_actualizacion == date(2025, 11, 3)
    assert [u.unidad for u in unidades] == [
        "artículo 1",
        "artículo 2",
        "artículo 3",
        "artículo 4",
        "artículo 5",
        "anexo",
    ]
    assert all(u.fecha_vigencia == date(2023, 4, 2) for u in unidades)
    todo = "\n".join(u.texto for u in unidades)
    assert "LA COMISIÓN EUROPEA" not in todo
    assert "Considerando lo siguiente" not in todo
    assert "Ursula VON DER LEYEN" not in todo
    assert "DO L 309" not in todo


def test_doue_titulo_y_texto_literal() -> None:
    """REQ-42 (REQ-39): el título va aparte y el texto es literal."""
    _, unidades = leer_doue((DATOS / "doue_2023_564.xml").read_bytes())
    articulo = unidades[4]
    assert articulo.titulo == "Entrada en vigor y aplicación"
    assert [p.texto for p in articulo.parrafos] == [
        "El presente Reglamento entrará en vigor a los veinte días de su publicación en el "
        "Diario Oficial de la Unión Europea.",
        "Será aplicable a partir del 1 de enero de 2026.",
    ]


def test_doue_anexo_por_filas() -> None:
    """REQ-42 (R21): la tabla del anexo se lee por filas."""
    _, unidades = leer_doue((DATOS / "doue_2023_564.xml").read_bytes())
    anexo = unidades[-1]
    assert anexo.titulo.startswith("Información que debe figurar en los registros")
    primera = anexo.parrafos[0]
    assert primera.clase == "fila"
    assert primera.texto.startswith(
        "Tipo de uso | Producto fitosanitario utilizado | Momento de uso"
    )


def test_doue_la_modificacion_anade_su_parrafo_al_articulo_3() -> None:
    """REQ-42 (R20): el párrafo del Reglamento (UE) 2025/2203 entra en el artículo 3, con su fecha y
    su enlace, porque el XML europeo no está consolidado."""
    _, unidades = leer_doue((DATOS / "doue_2023_564.xml").read_bytes())
    modificacion = leer_modificacion_doue((DATOS / "doue_2025_2203.xml").read_bytes())
    assert modificacion.unidad == "artículo 3"
    assert modificacion.parrafo == (
        "En cuanto a los usos de productos fitosanitarios en su territorio antes del 1 de enero "
        "de 2027, los Estados miembros podrán autorizar que los respectivos registros no se "
        "transfieran al formato electrónico prescrito."
    )
    nuevas = {u.unidad: u for u in incorporar_modificacion(unidades, modificacion)}
    articulo = nuevas["artículo 3"]
    assert articulo.parrafos[-1].texto == modificacion.parrafo
    assert len(articulo.parrafos) == 4
    assert articulo.fecha_vigencia == modificacion.metadatos.fecha_vigencia
    assert articulo.url == modificacion.metadatos.url
    assert "DOUE-L-2025-81626" in articulo.url
    assert nuevas["artículo 2"] == {u.unidad: u for u in unidades}["artículo 2"]


# --- DOCM (PDF) ---


def test_pdf_paginas_sin_cabeceras_ni_numeros_de_pagina() -> None:
    """REQ-42 (R20): se quita la línea del boletín y el número de página del anexo."""
    [pagina] = paginas_pdf((DATOS / "docm_pagina.pdf").read_bytes())
    assert "AÑO XLIV" not in pagina
    assert pagina.splitlines()[0].startswith("b) Los perímetros de protección")
    assert "4.4.- Manejo y aplicación de fertilizantes" in pagina


def test_docm_unidades_sin_preambulo_firma_ni_indice() -> None:
    """REQ-42: artículos, disposiciones y anexos del Decreto 80/2025."""
    unidades = _docm()
    assert list(unidades) == [
        "artículo 1",
        "artículo 2",
        "artículo 3",
        "artículo 4",
        "disposición derogatoria única",
        "disposición final primera",
        "disposición final segunda",
        "disposición final tercera",
        "anexo I",
        "anexo II",
    ]
    todo = "\n".join(u.texto for u in unidades.values())
    assert "Por todo ello" not in todo
    assert "EMILIANO GARCÍA-PAGE" not in todo
    assert "Dado en Toledo" not in todo
    assert "....." not in todo
    assert "AÑO XLIV" not in todo


def test_docm_titulos_y_parrafos_unidos() -> None:
    """REQ-42 (REQ-39): las líneas del PDF se unen en párrafos con el texto literal."""
    unidades = _docm()
    articulo = unidades["artículo 2"]
    assert articulo.titulo == "Aprobación del listado de medidas adicionales y acciones reforzadas"
    assert [p.texto for p in articulo.parrafos] == [
        "1. Se aprueba el listado de medidas adicionales y acciones reforzadas de posible "
        "aplicación en las zonas vulnerables a la contaminación por nitratos de origen agrario "
        "designadas en la Comunidad Autónoma de Castilla-La Mancha, que se inserta como anexo II.",
        "2. La selección de las medidas adicionales o acciones reforzadas que serán aplicables y "
        "la delimitación de las áreas en las que se aplicarán se realizarán por el procedimiento "
        "previsto en la disposición final segunda.",
    ]
    assert unidades["disposición final tercera"].titulo == "Entrada en vigor"
    assert unidades["anexo I"].titulo.startswith("Programa de actuación aplicable a las zonas")


def test_docm_secciones_del_anexo_y_apartados() -> None:
    """REQ-42 (R21): los epígrafes «4.3.1.- …» marcan las secciones del anexo."""
    anexo = _docm()["anexo I"]
    secciones = [p.texto for p in anexo.parrafos if p.clase == "seccion"]
    assert "4.3.1.- Periodos y condiciones en los que se prohíbe su aplicación" in secciones
    textos = [p.texto for p in anexo.parrafos]
    assert (
        "Se prohíbe la aplicación de fertilizantes, en cualquiera de sus formas en los siguientes "
        "casos:"
    ) in textos
    assert (
        "c) En terrenos helados o cubiertos de nieve, inundados o saturados (hidromorfos), salvo "
        "la excepción del cultivo del arroz."
    ) in textos


def test_docm_un_parrafo_sigue_en_la_pagina_siguiente() -> None:
    """REQ-42: un párrafo cortado por el salto de página se une sin la cabecera."""
    textos = [p.texto for p in _docm()["anexo I"].parrafos]
    [apilamiento] = [t for t in textos if t.startswith("a) Solamente tendrán la consideración")]
    assert "necesidades propias de los cultivos receptores" in apilamiento
    assert apilamiento.endswith("que en ningún caso superarán las 72 horas.")


def test_boe_el_nombre_de_la_unidad_sin_espacios_duros() -> None:
    """REQ-42 (REQ-39): «Artículo\xa01» (así viene en las normas de 2022) se cita «artículo 1»."""
    xml = (
        '<response><data><texto><bloque id="a1" tipo="precepto" titulo="Artículo\xa01">'
        '<version id_norma="BOE-A-2022-23052" fecha_publicacion="20221229" '
        'fecha_vigencia="20221230">'
        '<p class="articulo">Artículo\xa01. Objeto.</p><p class="parrafo">Texto.</p>'
        "</version></bloque></texto></data></response>"
    ).encode()
    [unidad] = leer_boe(xml, HOY)
    assert unidad.unidad == "artículo 1"
    assert unidad.titulo == "Objeto"
