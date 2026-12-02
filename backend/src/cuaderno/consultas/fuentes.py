"""Lectura de las fuentes oficiales del corpus (T-102; REQ-42; research R20).

- **BOE**: XML de la API de legislación consolidada (`/id/{id}/texto` y `/metadatos`). De cada
  bloque se toma la versión con la mayor fecha de vigencia que no sea posterior a la fecha dada; se
  descartan preámbulo, firma, notas iniciales, encabezados de capítulo y las notas editoriales
  (`blockquote`). Un bloque suprimido o derogado no da texto.
- **DOUE**: XML del BOE (`/buscar/xml.php?id=DOUE-L-…`), no consolidado. Se leen los artículos y
  los anexos; la modificación del Reglamento (UE) 2025/2203 se incorpora con
  `incorporar_modificacion`.
- **DOCM**: texto del PDF oficial, sin la línea del boletín ni el número de página de los anexos.

El XML externo se lee con `defusedxml`, que rechaza DTD y entidades (principio VI). El texto es
literal; solo se unifican los espacios (saltos de línea, espacios duros y dobles) en uno.
"""

import io
import re
from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass, field, replace
from datetime import date
from typing import Literal
from xml.etree.ElementTree import Element, ParseError

import defusedxml.ElementTree as ET
from defusedxml import DefusedXmlException

ClaseParrafo = Literal["parrafo", "fila", "seccion"]


class FuenteNoValida(ValueError):
    """La fuente no se puede leer (XML mal formado o con entidades, PDF ilegible u otro formato)."""


@dataclass(frozen=True)
class Parrafo:
    """Párrafo literal de una unidad.

    `fila` es una fila de tabla («celda | celda»); `seccion`, un epígrafe.
    """

    texto: str
    clase: ClaseParrafo = "parrafo"


@dataclass(frozen=True)
class Unidad:
    """Artículo, disposición o anexo vigente de una norma."""

    unidad: str
    """Nombre con el que se cita: «artículo 16», «anexo III», «disposición final primera»."""
    titulo: str
    fecha_vigencia: date
    parrafos: tuple[Parrafo, ...]
    url: str | None = None
    """Enlace al bloque, si la fuente lo tiene."""

    @property
    def texto(self) -> str:
        return "\n".join(p.texto for p in self.parrafos)


@dataclass(frozen=True)
class Metadatos:
    identificador: str
    titulo: str
    fecha_actualizacion: date
    url: str
    fecha_vigencia: date | None = None


@dataclass(frozen=True)
class Modificacion:
    """Párrafo que una norma europea añade a una unidad de otra."""

    unidad: str
    parrafo: str
    metadatos: Metadatos


# --- Utilidades ---


def _xml(contenido: bytes) -> Element:
    try:
        raiz: Element = ET.fromstring(contenido, forbid_dtd=True)
    except (DefusedXmlException, ParseError) as error:
        raise FuenteNoValida(f"XML no válido: {error}") from error
    return raiz


def _texto(elemento: Element) -> str:
    """Texto del elemento con los espacios unificados."""
    return " ".join("".join(elemento.itertext()).split())


def _fecha(valor: str) -> date:
    """Fecha de los formatos del BOE: «20251219», «20251219T133022Z» o «20251103115602»."""
    try:
        return date(int(valor[:4]), int(valor[4:6]), int(valor[6:8]))
    except (ValueError, IndexError) as error:
        raise FuenteNoValida(f"Fecha no válida: {valor!r}") from error


def _nombre_unidad(titulo: str) -> str:
    """«Artículo 16» → «artículo 16»; «ANEXO III» → «anexo III»; «ANEXO» → «anexo»."""
    primera, _, resto = " ".join(titulo.split()).partition(" ")
    return f"{primera.lower()} {resto}".strip()


def _filas(tabla: Element) -> Iterator[Parrafo]:
    for fila in tabla.iter("tr"):
        celdas = []
        for celda in fila:
            if celda.tag not in ("td", "th"):
                continue
            parrafos = [_texto(p) for p in celda.iter("p")]
            texto = " ".join(t for t in parrafos if t) if parrafos else _texto(celda)
            celdas.append(texto)
        if any(celdas):
            yield Parrafo(" | ".join(celdas), "fila")


_CLASES_ENCABEZADO = {"articulo", "anexo_num", "anexo_tit"}
_CLASES_SECCION = {"centro_cursiva", "centro_redonda", "centro_negrita", "seccion", "subseccion"}


def _parrafos(elementos: Iterable[Element]) -> Iterator[Parrafo]:
    """Párrafos y filas en orden, sin encabezados ni notas editoriales."""
    for elemento in elementos:
        if elemento.tag == "blockquote":
            continue
        if elemento.tag == "table":
            yield from _filas(elemento)
        elif elemento.tag == "p":
            clase = elemento.get("class", "")
            texto = _texto(elemento)
            if clase in _CLASES_ENCABEZADO or not texto:
                continue
            yield Parrafo(texto, "seccion" if clase in _CLASES_SECCION else "parrafo")
        else:
            yield from _parrafos(list(elemento))


_SUPRIMIDO = re.compile(r"^\(?\s*(suprimid[oa]s?|derogad[oa]s?|sin contenido)\s*\)?\.?$", re.I)


# --- BOE ---


def leer_metadatos_boe(contenido: bytes) -> Metadatos:
    """Metadatos de `/id/{id}/metadatos`."""
    meta = _xml(contenido).find("data/metadatos")
    if meta is None:
        raise FuenteNoValida("Faltan los metadatos")

    def campo(nombre: str) -> str:
        valor = meta.findtext(nombre)
        if not valor:
            raise FuenteNoValida(f"Falta {nombre} en los metadatos")
        return valor.strip()

    return Metadatos(
        identificador=campo("identificador"),
        titulo=campo("titulo"),
        fecha_actualizacion=_fecha(campo("fecha_actualizacion")),
        url=campo("url_html_consolidada"),
        fecha_vigencia=_fecha(campo("fecha_vigencia")),
    )


def leer_boe(contenido: bytes, fecha: date, identificador: str | None = None) -> list[Unidad]:
    """Unidades vigentes en `fecha` del texto consolidado (`/id/{id}/texto`).

    `identificador` es el de la norma, para los enlaces; si falta, se toma el de la primera versión
    del texto (la redacción original).
    """
    texto = _xml(contenido).find("data/texto")
    if texto is None:
        raise FuenteNoValida("Falta data/texto")
    if identificador is None:
        primera = texto.find("bloque/version")
        identificador = primera.get("id_norma") if primera is not None else None
    unidades: list[Unidad] = []
    for bloque in texto.findall("bloque"):
        tipo = bloque.get("tipo")
        versiones = [
            (_fecha(v.get("fecha_vigencia", "")), v)
            for v in bloque.findall("version")
            if _fecha(v.get("fecha_vigencia", "")) <= fecha
        ]
        if not versiones:
            continue
        vigencia, version = max(versiones, key=lambda par: par[0])
        clases = {p.get("class") for p in version.iter("p")}
        es_anexo = tipo == "encabezado" and "anexo_num" in clases
        if tipo != "precepto" and not es_anexo:
            continue
        parrafos = tuple(_parrafos(list(version)))
        if not parrafos or _SUPRIMIDO.match(" ".join(p.texto for p in parrafos)):
            continue
        nombre = bloque.get("titulo") or ""
        unidades.append(
            Unidad(
                unidad=_nombre_unidad(nombre),
                titulo=_titulo_boe(version, nombre, es_anexo),
                fecha_vigencia=vigencia,
                parrafos=parrafos,
                url=(
                    f"https://www.boe.es/buscar/act.php?id={identificador}#{bloque.get('id')}"
                    if identificador
                    else None
                ),
            )
        )
    return unidades


def _titulo_boe(version: Element, nombre: str, es_anexo: bool) -> str:
    clase = "anexo_tit" if es_anexo else "articulo"
    encabezado = next((p for p in version.iter("p") if p.get("class") == clase), None)
    if encabezado is None:
        return ""
    texto = _texto(encabezado)
    nombre = " ".join(nombre.split())
    if not es_anexo and texto.lower().startswith(nombre.lower()):
        texto = texto[len(nombre) :]
    return texto.strip(". ")


# --- DOUE ---


def _metadatos_doue(raiz: Element) -> Metadatos:
    meta = raiz.find("metadatos")
    if meta is None:
        raise FuenteNoValida("Faltan los metadatos")
    identificador = (meta.findtext("identificador") or "").strip()
    titulo = (meta.findtext("titulo") or "").strip()
    vigencia = (meta.findtext("fecha_vigencia") or "").strip()
    if not identificador or not titulo or not vigencia:
        raise FuenteNoValida("Metadatos incompletos")
    return Metadatos(
        identificador=identificador,
        titulo=titulo,
        fecha_actualizacion=_fecha(raiz.get("fecha_actualizacion", "")),
        url=f"https://www.boe.es/buscar/doc.php?id={identificador}",
        fecha_vigencia=_fecha(vigencia),
    )


def leer_doue(contenido: bytes) -> tuple[Metadatos, list[Unidad]]:
    """Artículos y anexos de una norma europea; sin considerandos, firma ni notas al pie."""
    raiz = _xml(contenido)
    meta = _metadatos_doue(raiz)
    texto = raiz.find("texto")
    if texto is None:
        raise FuenteNoValida("Falta el texto")
    vigencia = meta.fecha_vigencia or meta.fecha_actualizacion
    unidades: list[Unidad] = []
    for div in texto.iter("div"):
        hijos = list(div)
        if not hijos or hijos[0].tag != "p":
            continue
        clase = hijos[0].get("class")
        if clase == "articulo":
            titulo = _texto(hijos[1]) if len(hijos) > 1 and hijos[1].tag == "p" else ""
            resto = hijos[2:] if titulo else hijos[1:]
        elif clase == "anexo_num":
            tit = hijos[1] if len(hijos) > 1 and hijos[1].get("class") == "anexo_tit" else None
            titulo = _texto(tit) if tit is not None else ""
            resto = hijos[2:] if tit is not None else hijos[1:]
        else:
            continue
        unidades.append(
            Unidad(
                unidad=_nombre_unidad(_texto(hijos[0])),
                titulo=titulo,
                fecha_vigencia=vigencia,
                parrafos=tuple(_parrafos(resto)),
            )
        )
    return meta, unidades


_ANADE = re.compile(r"^En el (artículo \d+) del .+, se añade el párrafo siguiente:$")


def leer_modificacion_doue(contenido: bytes) -> Modificacion:
    """Párrafo que añade una norma europea («se añade el párrafo siguiente: «…».»)."""
    raiz = _xml(contenido)
    meta = _metadatos_doue(raiz)
    texto = raiz.find("texto")
    parrafos = [_texto(p) for p in texto.iter("p")] if texto is not None else []
    for actual, siguiente in zip(parrafos, parrafos[1:], strict=False):
        coincide = _ANADE.match(actual)
        if coincide and siguiente.startswith("«"):
            parrafo = siguiente.removeprefix("«").removesuffix(".").removesuffix("»")
            return Modificacion(unidad=coincide.group(1), parrafo=parrafo, metadatos=meta)
    raise FuenteNoValida("No se encuentra el párrafo añadido")


def incorporar_modificacion(unidades: Sequence[Unidad], modificacion: Modificacion) -> list[Unidad]:
    """Añade el párrafo al final de su unidad, con la vigencia y el enlace de la modificación."""
    if not any(u.unidad == modificacion.unidad for u in unidades):
        raise FuenteNoValida(f"No existe la unidad {modificacion.unidad}")
    vigencia = modificacion.metadatos.fecha_vigencia
    return [
        replace(
            u,
            parrafos=(*u.parrafos, Parrafo(modificacion.parrafo)),
            fecha_vigencia=vigencia or u.fecha_vigencia,
            url=modificacion.metadatos.url,
        )
        if u.unidad == modificacion.unidad
        else u
        for u in unidades
    ]


# --- DOCM (PDF) ---

_PIE = re.compile(r"^AÑO [IVXLCDM]+\s+Núm\. \d+ .*\d{4}\s+\d+\s*$")
_NUMERO_PAGINA = re.compile(r"^\s*\d*\s*$")


def limpiar_pagina(texto: str) -> str:
    """Quita la línea del boletín y, al principio, el número de página y las líneas en blanco."""
    lineas = [linea for linea in texto.splitlines() if not _PIE.match(linea.strip())]
    while lineas and _NUMERO_PAGINA.match(lineas[0]):
        lineas.pop(0)
    return "\n".join(lineas)


def paginas_pdf(contenido: bytes) -> list[str]:
    """Texto de cada página del PDF, sin cabeceras. `pypdf` solo se usa al crear la instantánea."""
    from pypdf import PdfReader
    from pypdf.errors import PdfReadError

    try:
        lector = PdfReader(io.BytesIO(contenido))
        return [limpiar_pagina(pagina.extract_text()) for pagina in lector.pages]
    except PdfReadError as error:
        raise FuenteNoValida(f"PDF no válido: {error}") from error


_ARTICULO = re.compile(r"^(Artículo \d+(?: bis)?)\.\s+(.+?)\.?$")
_DISPOSICION = re.compile(
    r"^(Disposición (?:adicional|transitoria|derogatoria|final) \w+)\.\s+(.+?)\.?$"
)
_ANEXO = re.compile(r"^Anexo ([IVX]+)$")
_ANEJO = re.compile(r"^Anejo ([IVX]+)\.\s+(.+)$")
_SECCION = re.compile(r"^\d+(?:\.\d+)*\.-\s*\S")
_ELEMENTO = re.compile(r"^(\d+\.\s|\d+º\s?|[a-z]\)\s|[a-z]\.\s|[-–]\s)")


@dataclass
class _Borrador:
    unidad: str
    titulo: list[str]
    parrafos: list[Parrafo] = field(default_factory=list)


def leer_docm(paginas: Sequence[str], fecha_vigencia: date, url: str | None = None) -> list[Unidad]:
    """Artículos, disposiciones, anexos y anejos del texto de un decreto publicado en el DOCM.

    Se omite lo anterior a «Dispongo:» (preámbulo), la firma («Dado en …») y el índice de los
    anexos. Las líneas del PDF se unen en párrafos: una línea que termina en espacio o en guion
    sigue en la siguiente, salvo que esta empiece un elemento («1. », «a) », «2º», «- ») o un
    epígrafe («4.3.1.- »).
    """
    lineas = [linea for pagina in paginas for linea in limpiar_pagina(pagina).splitlines()]
    unidades: list[_Borrador] = []
    estado = "preambulo"
    anexo = ""
    abierto: list[str] | None = None
    anterior = ""

    def cerrar() -> None:
        nonlocal abierto
        if abierto is not None and unidades:
            unidades[-1].parrafos.append(Parrafo(" ".join("".join(abierto).split())))
        abierto = None

    for bruta in lineas:
        linea = bruta.strip()
        if estado == "preambulo":
            if linea == "Dispongo:":
                estado = "cuerpo"
            continue
        if estado == "indice":
            if not _SECCION.match(linea):
                continue
            estado = "texto"
        if (coincide := _ANEXO.match(linea)) is not None:
            cerrar()
            anexo = f"anexo {coincide.group(1)}"
            unidades.append(_Borrador(anexo, []))
            estado = "titulo"
            continue
        if estado == "firma":
            continue
        if not linea:
            cerrar()
            if estado == "titulo" and unidades[-1].titulo:
                estado = "texto"
            continue
        if estado == "titulo":
            unidades[-1].titulo.append(linea)
            continue
        if linea.startswith("Dado en "):
            cerrar()
            estado = "firma"
            continue
        if linea == "Índice" and anexo:
            cerrar()
            estado = "indice"
            continue
        cabecera = _ARTICULO.match(linea) or _DISPOSICION.match(linea)
        if cabecera is not None and not anexo:
            cerrar()
            unidades.append(_Borrador(_nombre_unidad(cabecera.group(1)), [cabecera.group(2)]))
            estado = "texto"
            anterior = ""
            continue
        if (anejo := _ANEJO.match(linea)) is not None and anexo:
            cerrar()
            unidades.append(_Borrador(f"anejo {anejo.group(1)} del {anexo}", [anejo.group(2)]))
            estado = "titulo"
            continue
        if _SECCION.match(linea):
            cerrar()
            unidades[-1].parrafos.append(Parrafo(" ".join(linea.split()), "seccion"))
            anterior = ""
            continue
        sigue = anterior.endswith((" ", "-")) and not _ELEMENTO.match(linea)
        if abierto is not None and sigue:
            abierto.append(("" if anterior.rstrip().endswith("-") else " ") + linea)
        else:
            cerrar()
            abierto = [linea]
        anterior = bruta
    cerrar()
    return [
        Unidad(
            unidad=b.unidad,
            titulo=" ".join(" ".join(b.titulo).split()).rstrip(". "),
            fecha_vigencia=fecha_vigencia,
            parrafos=tuple(b.parrafos),
            url=url,
        )
        for b in unidades
        if b.parrafos
    ]
