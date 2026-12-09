"""Instantánea versionada del corpus y su carga en la base de datos (T-108; REQ-42; research R20).

La instantánea (`corpus/`) tiene tres ficheros, en el mismo orden:

- `normas.json`: metadatos, fuentes, fecha, huella y cobertura de cada norma;
- `fragmentos.jsonl`: un fragmento por línea, con su texto literal;
- `vectores.npy`: el vector de cada fragmento (float32, 768).

`cargar` recorre las normas una a una, cada una en su transacción: si la huella no ha cambiado no
hace nada (H4-1); si ha cambiado, borra sus fragmentos e inserta los nuevos (H4-2); si algo falla,
deshace solo esa norma, que conserva su versión anterior, y lo informa (H4-3).
"""

import json
import uuid
from dataclasses import asdict, dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

import numpy as np
from numpy.typing import NDArray
from sqlalchemy import Engine, delete, insert, select
from sqlalchemy.dialects.postgresql import insert as insert_pg
from sqlalchemy.exc import SQLAlchemyError

from cuaderno.consultas.codificador import DIMENSION
from cuaderno.modelos.corpus import Fragmento, Norma


@dataclass(frozen=True)
class NormaInstantanea:
    id: str
    titulo_corto: str
    titulo: str
    ambito: str
    organismo: str
    url_oficial: str
    fecha_actualizacion: date
    huella: str
    nota_cobertura: str | None = None
    fuentes: tuple[str, ...] = ()
    """URL de las que se descargó (la norma y, si la hay, su modificación)."""
    fecha_descarga: date | None = None


@dataclass(frozen=True)
class FragmentoInstantanea:
    norma_id: str
    orden: int
    unidad: str
    apartado: str | None
    titulo: str
    texto: str
    fecha_vigencia: date
    url: str


@dataclass(frozen=True)
class Instantanea:
    normas: list[NormaInstantanea]
    fragmentos: list[FragmentoInstantanea]
    vectores: NDArray[np.float32]


@dataclass
class ResultadoCarga:
    cargadas: list[str] = field(default_factory=list)
    sin_cambios: list[str] = field(default_factory=list)
    fallidas: list[tuple[str, str]] = field(default_factory=list)


# --- Ficheros ---


def _a_json(valor: Any) -> Any:
    if isinstance(valor, date):
        return valor.isoformat()
    if isinstance(valor, tuple):
        return list(valor)
    return valor


def escribir_instantanea(directorio: Path, instantanea: Instantanea) -> None:
    directorio.mkdir(parents=True, exist_ok=True)
    normas = [{k: _a_json(v) for k, v in asdict(n).items()} for n in instantanea.normas]
    (directorio / "normas.json").write_text(
        json.dumps({"normas": normas}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    lineas = [
        json.dumps({k: _a_json(v) for k, v in asdict(f).items()}, ensure_ascii=False)
        for f in instantanea.fragmentos
    ]
    (directorio / "fragmentos.jsonl").write_text(
        "".join(f"{linea}\n" for linea in lineas), encoding="utf-8", newline="\n"
    )
    np.save(directorio / "vectores.npy", instantanea.vectores.astype(np.float32))


def leer_instantanea(directorio: Path) -> Instantanea:
    datos = json.loads((directorio / "normas.json").read_text(encoding="utf-8"))
    normas = [
        NormaInstantanea(
            **{
                **n,
                "fecha_actualizacion": date.fromisoformat(n["fecha_actualizacion"]),
                "fecha_descarga": (
                    date.fromisoformat(n["fecha_descarga"]) if n.get("fecha_descarga") else None
                ),
                "fuentes": tuple(n.get("fuentes", ())),
            }
        )
        for n in datos["normas"]
    ]
    fragmentos = []
    for linea in (directorio / "fragmentos.jsonl").read_text(encoding="utf-8").splitlines():
        if linea.strip():
            f = json.loads(linea)
            f["fecha_vigencia"] = date.fromisoformat(f["fecha_vigencia"])
            fragmentos.append(FragmentoInstantanea(**f))
    vectores = np.load(directorio / "vectores.npy", allow_pickle=False).astype(np.float32)
    if vectores.ndim != 2 or vectores.shape != (len(fragmentos), DIMENSION):
        raise ValueError(
            f"Hay {len(fragmentos)} fragmentos y los vectores tienen la forma {vectores.shape}"
        )
    return Instantanea(normas=normas, fragmentos=fragmentos, vectores=vectores)


# --- Carga ---


def _fila_norma(norma: NormaInstantanea, hoy: date) -> dict[str, Any]:
    return {
        "id": norma.id,
        "titulo_corto": norma.titulo_corto,
        "titulo": norma.titulo,
        "ambito": norma.ambito,
        "organismo": norma.organismo,
        "url_oficial": norma.url_oficial,
        "fecha_actualizacion": norma.fecha_actualizacion,
        "fecha_carga": hoy,
        "huella": norma.huella,
        "nota_cobertura": norma.nota_cobertura,
    }


def cargar(
    motor: Engine, instantanea: Instantanea, hoy: date, forzar: bool = False
) -> ResultadoCarga:
    """Carga la instantánea norma a norma. `forzar` recarga aunque la huella no haya cambiado."""
    resultado = ResultadoCarga()
    tabla_norma = Norma.__table__  # type: ignore[attr-defined]
    tabla_fragmento = Fragmento.__table__  # type: ignore[attr-defined]
    for norma in instantanea.normas:
        indices = [i for i, f in enumerate(instantanea.fragmentos) if f.norma_id == norma.id]
        try:
            with motor.begin() as conexion:
                actual = conexion.execute(
                    select(tabla_norma.c.huella).where(tabla_norma.c.id == norma.id)
                ).scalar_one_or_none()
                if actual == norma.huella and not forzar:
                    resultado.sin_cambios.append(norma.id)
                    continue
                fila = _fila_norma(norma, hoy)
                conexion.execute(
                    insert_pg(tabla_norma)
                    .values(fila)
                    .on_conflict_do_update(index_elements=["id"], set_=fila)
                )
                conexion.execute(
                    delete(tabla_fragmento).where(tabla_fragmento.c.norma_id == norma.id)
                )
                if indices:
                    conexion.execute(
                        insert(tabla_fragmento),
                        [_fila_fragmento(instantanea, i) for i in indices],
                    )
            resultado.cargadas.append(norma.id)
        except SQLAlchemyError as error:
            resultado.fallidas.append((norma.id, str(error).splitlines()[0]))
    return resultado


def _fila_fragmento(instantanea: Instantanea, indice: int) -> dict[str, Any]:
    f = instantanea.fragmentos[indice]
    return {
        "id": uuid.uuid4(),
        "norma_id": f.norma_id,
        "unidad": f.unidad,
        "apartado": f.apartado,
        "orden": f.orden,
        "titulo": f.titulo,
        "texto": f.texto,
        "fecha_vigencia": f.fecha_vigencia,
        "url": f.url,
        "vector": instantanea.vectores[indice],
    }
