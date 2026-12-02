"""Codificador de embeddings local: `intfloat/multilingual-e5-base` con ONNX Runtime (T-106; REQ-31,
REQ-35; research R22).

- Prefijos «query: » para la pregunta y «passage: » para los fragmentos, como pide el modelo.
- Media de los estados de los tokens según la máscara de atención y vector normalizado (norma 1),
  así que el producto interno es el coseno.
- El modelo se descarga en la construcción de la imagen, de una revisión fija, y aquí se vuelve a
  comprobar su SHA-256 antes de abrirlo. No se ejecuta código del repositorio del modelo.
- Las pruebas y el CI usan `CodificadorFalso`, sin modelo.
"""

import hashlib
from abc import ABC, abstractmethod
from collections.abc import Sequence
from pathlib import Path
from typing import Any, Protocol

import numpy as np
from numpy.typing import NDArray

DIMENSION = 768
MAX_TOKENS = 512
REPOSITORIO = "intfloat/multilingual-e5-base"
REVISION = "d128750597153bb5987e10b1c3493a34e5a4502a"
HUELLAS = {
    # SHA-256 publicados por Hugging Face (LFS) para la revisión fijada, comprobados al descargar.
    "model.onnx": "84a4d426f7e87a6bf5bf195f0bae2c4a7d15f675b23ca96f42fab8326d7a77aa",
    "tokenizer.json": "62c24cdc13d4c9952d63718d6c9fa4c287974249e16b7ade6d5a85e7bbb75626",
}

Vectores = NDArray[np.float32]


class ModeloNoValido(RuntimeError):
    """El modelo falta o no es el de la revisión fijada."""


class _Codificacion(Protocol):
    @property
    def ids(self) -> list[int]: ...

    @property
    def attention_mask(self) -> list[int]: ...


class Tokenizador(Protocol):
    def encode_batch(self, textos: list[str]) -> Sequence[_Codificacion]: ...


class _Entrada(Protocol):
    @property
    def name(self) -> str: ...


class Sesion(Protocol):
    def get_inputs(self) -> Sequence[_Entrada]: ...

    def run(self, salidas: Any, entradas: dict[str, Any]) -> Sequence[Any]: ...


class Codificador(ABC):
    """Convierte preguntas y fragmentos en vectores comparables por producto interno."""

    def preguntas(self, textos: Sequence[str]) -> Vectores:
        return self._codificar([f"query: {t}" for t in textos])

    def pasajes(self, textos: Sequence[str]) -> Vectores:
        return self._codificar([f"passage: {t}" for t in textos])

    @abstractmethod
    def _codificar(self, textos: list[str]) -> Vectores: ...


def _normalizar(vectores: NDArray[Any]) -> Vectores:
    normas = np.linalg.norm(vectores, axis=1, keepdims=True)
    resultado: Vectores = (vectores / np.maximum(normas, 1e-12)).astype(np.float32)
    return resultado


class CodificadorFalso(Codificador):
    """Doble determinista para las pruebas: el vector sale del SHA-256 del texto con su prefijo."""

    def __init__(self) -> None:
        self.recibidos: list[str] = []

    def _codificar(self, textos: list[str]) -> Vectores:
        self.recibidos += textos
        if not textos:
            return np.zeros((0, DIMENSION), dtype=np.float32)
        filas = [
            np.random.default_rng(
                int.from_bytes(hashlib.sha256(t.encode("utf-8")).digest()[:8], "big")
            ).standard_normal(DIMENSION)
            for t in textos
        ]
        return _normalizar(np.array(filas))


class CodificadorE5(Codificador):
    """multilingual-e5-base con una sesión de ONNX Runtime y su tokenizador."""

    def __init__(self, sesion: Sesion, tokenizador: Tokenizador, lote: int = 16) -> None:
        self._sesion = sesion
        self._tokenizador = tokenizador
        self._lote = lote
        self._entradas = {e.name for e in sesion.get_inputs()}

    def _codificar(self, textos: list[str]) -> Vectores:
        partes = [
            self._codificar_lote(textos[i : i + self._lote])
            for i in range(0, len(textos), self._lote)
        ]
        if not partes:
            return np.zeros((0, DIMENSION), dtype=np.float32)
        return np.concatenate(partes)

    def _codificar_lote(self, textos: list[str]) -> Vectores:
        codificaciones = self._tokenizador.encode_batch(textos)
        ids = np.array([c.ids for c in codificaciones], dtype=np.int64)
        mascara = np.array([c.attention_mask for c in codificaciones], dtype=np.int64)
        entradas = {"input_ids": ids, "attention_mask": mascara}
        if "token_type_ids" in self._entradas:
            entradas["token_type_ids"] = np.zeros_like(ids)
        estados = np.asarray(self._sesion.run(None, entradas)[0], dtype=np.float32)
        peso = mascara[:, :, None].astype(np.float32)
        media = (estados * peso).sum(axis=1) / np.maximum(peso.sum(axis=1), 1.0)
        return _normalizar(media)


def comprobar_huella(fichero: Path, esperada: str) -> None:
    """Falla si el SHA-256 del fichero no es el esperado."""
    resumen = hashlib.sha256()
    with fichero.open("rb") as f:
        for bloque in iter(lambda: f.read(1 << 20), b""):
            resumen.update(bloque)
    if resumen.hexdigest() != esperada:
        raise ModeloNoValido(f"{fichero.name}: la huella no es la de la revisión {REVISION}")


def cargar_e5(directorio: Path, huellas: dict[str, str] = HUELLAS) -> CodificadorE5:
    """Comprueba las huellas y abre el modelo (`model.onnx`) y el tokenizador (`tokenizer.json`)."""
    for nombre, huella in huellas.items():
        fichero = directorio / nombre
        if not fichero.is_file():
            raise ModeloNoValido(f"Falta {nombre} en {directorio}")
        comprobar_huella(fichero, huella)
    import onnxruntime  # type: ignore[import-untyped]  # sin tipos publicados
    from tokenizers import Tokenizer

    tokenizador = Tokenizer.from_file(str(directorio / "tokenizer.json"))
    tokenizador.enable_truncation(MAX_TOKENS)
    tokenizador.enable_padding()
    sesion = onnxruntime.InferenceSession(
        str(directorio / "model.onnx"), providers=["CPUExecutionProvider"]
    )
    return CodificadorE5(sesion, tokenizador)
