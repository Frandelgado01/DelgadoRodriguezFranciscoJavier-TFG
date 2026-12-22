"""Esquemas de los avisos (contrato de la 008: /avisos*; REQ-80, REQ-87; research R80, R84)."""

import uuid
from datetime import date
from typing import Annotated, Literal

from pydantic import AwareDatetime, Field

from cuaderno.avisos.reglas import Gravedad, TipoAviso
from cuaderno.esquemas.base import Esquema
from cuaderno.esquemas.consulta import Cita
from cuaderno.esquemas.tratamiento import DatosTratamiento


class Borrador(DatosTratamiento):
    """Datos de POST /tratamientos sin guardar: el id y registradoEn son opcionales (R84)."""

    id: uuid.UUID | None = None
    registrado_en: AwareDatetime | None = None


class FuenteUso(Esquema):
    """Datos del producto en el listado y, si el aviso es de un uso, la fila literal (REQ-87)."""

    tipo: Literal["uso"] = "uso"
    numero_registro: str
    producto: str
    estado: str
    fecha_listado: date
    cultivo: str | None = None
    plaga: str | None = None
    dosis_min: float | None = None
    dosis_max: float | None = None
    unidad_dosis: str | None = None
    aplicaciones: str | None = None
    intervalo: str | None = None
    condicionamiento: str | None = Field(default=None, description="Literal")


class FuenteNorma(Esquema):
    """Fragmento literal de la norma del corpus, como una cita de la 002 (REQ-87)."""

    tipo: Literal["norma"] = "norma"
    cita: Cita


FuenteAviso = Annotated[FuenteUso | FuenteNorma, Field(discriminator="tipo")]


class Aviso(Esquema):
    tipo: TipoAviso
    gravedad: Gravedad
    parcela_id: uuid.UUID | None = None
    numero_registro: str | None = Field(
        default=None, description="Producto del aviso; null en los que son de todo el tratamiento"
    )
    mensaje: str
    que_hacer: str
    fecha_listado: date | None = Field(
        default=None, description="Fecha del listado con que se calculó; null en los de la eficacia"
    )
    fuentes: list[FuenteAviso]


# Los que tienen una fuente que demuestra el motivo. En «producto que no figura» y «faltan datos del
# listado» la única es el RLG 7, y el propio aviso ya lo explica (REQ-88).
TipoPreguntable = Literal[
    "falta_eficacia",
    "eficacia_vencida",
    "producto_cancelado",
    "producto_caducado",
    "cultivo_no_autorizado",
    "plaga_no_autorizada",
    "dosis_superior",
    "intervalo_menor",
]


class PreguntaAviso(Esquema):
    """El aviso por el que se pregunta: se vuelve a calcular en el servidor (R86)."""

    tratamiento_id: uuid.UUID
    tipo: TipoPreguntable
    parcela_id: uuid.UUID | None = None
    numero_registro: str | None = Field(
        default=None,
        description="El del aviso: distingue dos avisos iguales de productos distintos",
    )


class ListaAvisos(Esquema):
    avisos: list[Aviso]


class AvisosTratamiento(Esquema):
    tratamiento_id: uuid.UUID
    avisos: list[Aviso] = Field(description="Solo de reglas (REQ-80)")
