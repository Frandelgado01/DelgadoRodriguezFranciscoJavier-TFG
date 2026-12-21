"""Pregunta al asistente desde un aviso (T-227; REQ-88; research R86; SC-804).

Funciones puras que preparan lo que se envía al asistente de la 002:

- La pregunta, con solo los datos que permite REQ-88: el aviso, la fecha, el cultivo y la plaga del
  listado, y el producto con su dosis. Nunca nombres de la explotación, de las parcelas o de las
  personas, ni el correo, ni los textos libres del agricultor (el problema y las observaciones):
  con la plaga «otra» se dice solo eso.
- Las fuentes del aviso como resultados de búsqueda citables: cada fila de uso del listado es un
  fragmento con una línea por campo, literal, como una cita de la 002. Como mucho `MAXIMO_USOS`
  filas, porque hay productos con más de 500 usos. Sin el condicionamiento: la IA no revisa las
  condiciones de texto libre (historia 3, retirada); se ve en la fuente del aviso.
"""

import re
import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from cuaderno.avisos.reglas import FuenteListado, UsoListado, numero_en_espanol
from cuaderno.consultas.buscar import Resultado
from cuaderno.modelos.corpus import Norma

MAXIMO_USOS = 10

LISTADO_ID = "listado-mapa"
LISTADO = "Listado del MAPA"
LISTADO_TITULO = "Productos Autorizados para el Cuaderno de Explotaciones Agrarias"
LISTADO_ORGANISMO = "Ministerio de Agricultura, Pesca y Alimentación"
LISTADO_URL = "https://servicio.mapa.gob.es/regfiweb"

MENSAJE_SIN_EXPLICACION = (
    "No he podido explicarte este aviso. Consulta «Ver la fuente», en el propio aviso, para ver en "
    "qué se basa."
)

# Qué línea de la fuente demuestra cada aviso por el que se puede preguntar (REQ-88).
_PLAZO = "el plazo para registrar la información del tratamiento"
LO_DEMUESTRA = {
    "falta_eficacia": _PLAZO,
    "eficacia_vencida": _PLAZO,
    "producto_cancelado": "la fecha de cancelación",
    "producto_caducado": "la fecha de caducidad",
    "cultivo_no_autorizado": "el cultivo",
    "plaga_no_autorizada": "la plaga",
    "dosis_superior": "la dosis máxima",
    "intervalo_menor": "el intervalo entre aplicaciones",
}

PLAGA_OTRA = "otra, que no está en el listado"


def norma_listado(fecha_listado: date) -> Norma:
    """El listado como «norma» de las citas, con su fecha (no se guarda)."""
    return Norma(
        id=LISTADO_ID,
        titulo_corto=LISTADO,
        titulo=LISTADO_TITULO,
        ambito="estatal",
        organismo=LISTADO_ORGANISMO,
        url_oficial=LISTADO_URL,
        fecha_actualizacion=fecha_listado,
        fecha_carga=fecha_listado,
        huella="",
    )


def _dosis(valor: Decimal, unidad: str) -> str:
    return f"{numero_en_espanol(valor)} {unidad}".strip()


def _lineas(fuente: FuenteListado, uso: UsoListado | None) -> list[str]:
    lineas = [
        f"Producto: {fuente.producto} (nº {fuente.numero_registro})",
        f"Estado: {fuente.estado}",
    ]
    fechas = [
        ("Fecha de cancelación", fuente.fecha_cancelacion),
        ("Fecha de caducidad", fuente.fecha_caducidad),
    ]
    lineas += [f"{nombre}: {valor:%d/%m/%Y}" for nombre, valor in fechas if valor]
    if uso is None:
        return lineas
    campos = [
        ("Cultivo", uso.cultivo),
        ("Plaga", uso.plaga),
        (
            "Dosis mínima",
            None if uso.dosis_min is None else _dosis(uso.dosis_min, uso.unidad_dosis),
        ),
        (
            "Dosis máxima",
            None if uso.dosis_max is None else _dosis(uso.dosis_max, uso.unidad_dosis),
        ),
        ("Aplicaciones", uso.aplicaciones),
        ("Intervalo entre aplicaciones", uso.intervalo),
    ]
    return lineas + [f"{nombre}: {valor}" for nombre, valor in campos if valor]


def fragmentos_de_usos(fuentes: Sequence[FuenteListado]) -> list[Resultado]:
    """Las fuentes del listado como fragmentos citables, como mucho `MAXIMO_USOS`."""
    resultado = []
    for fuente in fuentes[:MAXIMO_USOS]:
        que = "uso autorizado de" if fuente.uso is not None else "producto"
        resultado.append(
            Resultado(
                fragmento_id=uuid.uuid4(),
                norma_id=LISTADO_ID,
                titulo_corto=LISTADO,
                unidad=f"{que} {fuente.producto} (nº {fuente.numero_registro})",
                apartado=None,
                titulo=LISTADO_TITULO,
                texto="\n".join(_lineas(fuente, fuente.uso)),
                fecha_vigencia=fuente.fecha_listado,
                url=LISTADO_URL,
            )
        )
    return resultado


@dataclass(frozen=True)
class ProductoPreguntado:
    nombre: str
    numero_registro: str
    dosis: str
    """Con su unidad: «2,86 kg/ha»."""


_VALOR_DEL_MENSAJE = re.compile(
    r"\d{2}/\d{2}/\d{4}|\d+(?:,\d+)? (?:kg/ha|L/ha|días)\b|\bun mes\b", re.IGNORECASE
)


def valores_admitidos(
    mensaje: str, fecha: date, productos: Sequence[ProductoPreguntado], normas: Sequence[str]
) -> list[str]:
    """Los valores que ha calculado el servidor, que la respuesta puede dar sin cita (REQ-88).

    Son los del tratamiento, los del mensaje del aviso, sin los nombres entre comillas, y el número
    de las `normas` que son su fuente («1049/2022» de «RD 1049/2022»).
    """
    valores = _VALOR_DEL_MENSAJE.findall(re.sub("«[^»]*»", "", mensaje))
    valores.append(f"{fecha:%d/%m/%Y}")
    for p in productos:
        numero = p.numero_registro
        valores += [p.dosis, f"nº {numero}", f"número {numero}", f"número de registro {numero}"]
        # Un número suelto podría pasar por cualquier otra cantidad.
        valores += [v for v in (numero, p.nombre) if any(c.isalpha() for c in v)]
    for norma in normas:
        valores += re.findall(r"\d+/\d{4}", norma)
    # La misma unidad, escrita con palabras.
    valores += [
        v[: -len("kg/ha")] + "kg por hectárea" for v in valores if v.lower().endswith(" kg/ha")
    ]
    return list(dict.fromkeys(valores))


def componer(
    tipo: str,
    mensaje: str,
    fecha: date,
    cultivos: Sequence[str],
    plaga: str | None,
    productos: Sequence[ProductoPreguntado],
    usos_totales: int,
) -> str:
    """La pregunta: el aviso y los datos permitidos del tratamiento (REQ-88).

    Pide solo por qué sale el aviso: qué hacer ya lo dice la tarjeta (REQ-87). No nombra las
    normas, para que la respuesta no repita su número sin cita.
    Dice que ya está guardado, para que la respuesta no proponga corregirlo; en
    los avisos de la eficacia, solo se puede anotar esta (REQ-93). Pide citar la línea que lo
    demuestra.
    """
    lineas = [
        "Mi cuaderno de campo me da este aviso sobre un tratamiento:",
        f"«{mensaje}»",
        "Datos del tratamiento:",
        f"- Fecha: {fecha:%d/%m/%Y}",
    ]
    lineas += [f"- Cultivo: {c}" for c in cultivos]
    lineas.append(f"- Plaga: {plaga or PLAGA_OTRA}")
    lineas += [
        f"- Producto: {p.nombre} (nº {p.numero_registro}), dosis de {p.dosis}" for p in productos
    ]
    if usos_totales > MAXIMO_USOS:
        lineas.append(
            f"Solo se incluyen {MAXIMO_USOS} de los {usos_totales} usos autorizados del listado."
        )
    salvo = (
        ", salvo para anotar la eficacia que falta"
        if tipo in ("falta_eficacia", "eficacia_vencida")
        else ""
    )
    lineas += [
        "El tratamiento ya está realizado y guardado, y no se puede modificar en el cuaderno"
        f"{salvo}.",
        "Explica solo por qué sale este aviso.",
        f"Cita la línea de la fuente que lo demuestra: {LO_DEMUESTRA[tipo]}.",
    ]
    return "\n".join(lineas)
