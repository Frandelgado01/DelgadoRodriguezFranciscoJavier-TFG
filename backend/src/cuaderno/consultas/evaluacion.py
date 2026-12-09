"""Evaluación de la recuperación con las preguntas de referencia (T-114; REQ-43; research R28).

- `leer_preguntas` valida `evaluacion/preguntas.yaml`.
- `comprobar_conjuntos`: ids únicos, ninguna pregunta en los dos conjuntos (H4-4) y finales
  revisadas por el alumno.
- `medir_sc101`: porcentaje de preguntas con respuesta cuyo artículo esperado está entre los
  fragmentos recuperados (SC-101: al menos el 90 %). No usa ningún modelo de lenguaje.
- `CodificadorPrecalculado`: vectores versionados de las preguntas, para medir en el CI sin el
  modelo.
"""

import re
import unicodedata
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np

from cuaderno.consultas.codificador import DIMENSION, Codificador, Vectores

UMBRAL_SC101 = 90.0
CONJUNTOS = ("ajuste", "final")


class FormatoNoValido(ValueError):
    """El fichero de preguntas no tiene el formato esperado."""


@dataclass(frozen=True)
class Esperado:
    norma: str  # título corto («RD 1311/2012»)
    unidad: str  # «artículo 39», «anexo I»
    apartado: str | None = None
    extracto: str | None = None


@dataclass(frozen=True)
class Pregunta:
    id: str
    conjunto: str
    pregunta: str
    respuesta_esperada: str
    esperado: list[Esperado]
    revisada: bool


@dataclass(frozen=True)
class Fallo:
    id: str
    pregunta: str
    esperado: list[str]
    obtenido: list[str]


@dataclass
class ResultadoSC101:
    aciertos: int = 0
    total: int = 0
    fallos: list[Fallo] = field(default_factory=list)

    @property
    def porcentaje(self) -> float:
        return round(100.0 * self.aciertos / self.total, 2) if self.total else 0.0

    @property
    def cumple(self) -> bool:
        return self.porcentaje >= UMBRAL_SC101


def _texto(valor: Any, campo: str, donde: str) -> str:
    if not isinstance(valor, str) or not valor.strip():
        raise FormatoNoValido(f"{donde}: falta «{campo}»")
    return valor


def leer_preguntas(fichero: Path) -> tuple[dict[str, str], list[Pregunta]]:
    """Normas (título corto → identificador) y preguntas del fichero, validadas."""
    import yaml  # dependencia de desarrollo: la evaluación no va en la imagen de la API

    datos = yaml.safe_load(fichero.read_text(encoding="utf-8"))
    if not isinstance(datos, dict) or not isinstance(datos.get("normas"), dict):
        raise FormatoNoValido("Falta la lista de normas")
    normas = {str(k): str(v) for k, v in datos["normas"].items()}
    if not isinstance(datos.get("preguntas"), list):
        raise FormatoNoValido("Falta la lista de preguntas")
    preguntas: list[Pregunta] = []
    for i, bruta in enumerate(datos["preguntas"], start=1):
        if not isinstance(bruta, dict):
            raise FormatoNoValido(f"Pregunta {i}: no es un objeto")
        id_ = _texto(bruta.get("id"), "id", f"Pregunta {i}")
        conjunto = _texto(bruta.get("conjunto"), "conjunto", id_)
        if conjunto not in CONJUNTOS:
            raise FormatoNoValido(f"{id_}: conjunto desconocido «{conjunto}»")
        texto = _texto(bruta.get("pregunta"), "pregunta", id_)
        esperados = bruta.get("esperado")
        if not isinstance(esperados, list):
            raise FormatoNoValido(f"{id_}: falta «esperado» (lista, vacía si no hay respuesta)")
        lista: list[Esperado] = []
        for e in esperados:
            if not isinstance(e, dict):
                raise FormatoNoValido(f"{id_}: esperado mal formado")
            norma = _texto(e.get("norma"), "norma", id_)
            if norma not in normas:
                raise FormatoNoValido(f"{id_}: norma desconocida «{norma}»")
            apartado = e.get("apartado")
            lista.append(
                Esperado(
                    norma=norma,
                    unidad=_texto(e.get("unidad"), "unidad", id_),
                    apartado=str(apartado) if apartado is not None else None,
                    extracto=e.get("extracto"),
                )
            )
        preguntas.append(
            Pregunta(
                id=id_,
                conjunto=conjunto,
                pregunta=texto,
                respuesta_esperada=str(bruta.get("respuesta_esperada") or ""),
                esperado=lista,
                revisada=bruta.get("revisada") is True,
            )
        )
    return normas, preguntas


def _normalizar(texto: str) -> str:
    sin_tildes = unicodedata.normalize("NFKD", texto.lower())
    letras = "".join(c for c in sin_tildes if not unicodedata.combining(c))
    return " ".join(re.findall(r"\w+", letras))


def comprobar_conjuntos(preguntas: Sequence[Pregunta]) -> list[str]:
    """Problemas de los conjuntos; vacío si todo está bien."""
    problemas: list[str] = []
    vistos: set[str] = set()
    ajuste: dict[str, str] = {}
    for p in preguntas:
        if p.id in vistos:
            problemas.append(f"{p.id} está repetido")
        vistos.add(p.id)
        if p.conjunto == "ajuste":
            ajuste.setdefault(_normalizar(p.pregunta), p.id)
    for p in preguntas:
        if p.conjunto != "final":
            continue
        if (original := ajuste.get(_normalizar(p.pregunta))) is not None:
            problemas.append(f"{p.id} repite la pregunta de {original}")
        if not p.revisada:
            problemas.append(f"{p.id} no está revisada por el alumno")
    return problemas


def medir_sc101(
    preguntas: Sequence[Pregunta],
    normas: Mapping[str, str],
    recuperados: Mapping[str, Sequence[tuple[str, str]]],
) -> ResultadoSC101:
    """SC-101 con las preguntas que tienen respuesta; `recuperados`: (norma_id, unidad) de cada una.

    Hay acierto si alguna de las unidades esperadas está entre las recuperadas (basta una cita).
    """
    resultado = ResultadoSC101()
    for p in preguntas:
        if not p.esperado:
            continue
        resultado.total += 1
        obtenidos = list(recuperados.get(p.id, []))
        esperados = {(normas[e.norma], e.unidad) for e in p.esperado}
        if esperados & set(obtenidos):
            resultado.aciertos += 1
        else:
            resultado.fallos.append(
                Fallo(
                    id=p.id,
                    pregunta=p.pregunta,
                    esperado=[f"{e.norma}, {e.unidad}" for e in p.esperado],
                    obtenido=[f"{n}, {u}" for n, u in obtenidos],
                )
            )
    return resultado


class CodificadorPrecalculado(Codificador):
    """Devuelve el vector guardado de cada pregunta (en el orden del fichero de preguntas)."""

    def __init__(self, preguntas: Sequence[str], vectores: Vectores) -> None:
        if vectores.shape != (len(preguntas), DIMENSION):
            raise ValueError(
                f"Hay {len(preguntas)} preguntas y los vectores tienen la forma {vectores.shape}"
            )
        self._indices = {texto: i for i, texto in enumerate(preguntas)}
        self._vectores = vectores.astype(np.float32)

    def preguntas(self, textos: Sequence[str]) -> Vectores:
        return self._vectores[[self._indices[t] for t in textos]]

    def pasajes(self, textos: Sequence[str]) -> Vectores:
        raise NotImplementedError("Solo hay vectores de las preguntas")

    def _codificar(self, textos: list[str]) -> Vectores:
        raise NotImplementedError
