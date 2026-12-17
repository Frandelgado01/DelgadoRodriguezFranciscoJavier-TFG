"""Codificador de embeddings local (T-105; REQ-31; research R22).

El CI no descarga el modelo: estas pruebas usan un codificador falso y dobles de la sesión de ONNX
Runtime y del tokenizador. La prueba con el modelo real lleva la marca `modelo`, que pytest excluye
por omisión (`-m "not modelo"` en pyproject.toml); se ejecuta a mano con `pytest -m modelo`.
"""

import hashlib
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from cuaderno.consultas.codificador import (
    DIMENSION,
    HUELLAS,
    CodificadorE5,
    CodificadorFalso,
    ModeloNoValido,
    cargar_e5,
    comprobar_huella,
)

# --- Dobles del tokenizador y de la sesión ---


@dataclass
class _Codificacion:
    ids: list[int]
    attention_mask: list[int]


class _TokenizadorEspia:
    """Devuelve 3 tokens por texto, con relleno hasta 4, y guarda los textos recibidos."""

    def __init__(self) -> None:
        self.recibidos: list[str] = []

    def encode_batch(self, textos: list[str]) -> list[_Codificacion]:
        self.recibidos += textos
        return [_Codificacion([5, 6, 7, 1], [1, 1, 1, 0]) for _ in textos]


@dataclass
class _Entrada:
    name: str


class _SesionFalsa:
    """Estados ocultos conocidos: los tokens reales valen 1, 2 y 3 y el de relleno, 1000."""

    def get_inputs(self) -> list[_Entrada]:
        return [_Entrada("input_ids"), _Entrada("attention_mask")]

    def run(self, salidas: Any, entradas: dict[str, Any]) -> list[Any]:
        assert set(entradas) == {"input_ids", "attention_mask"}
        lotes = entradas["input_ids"].shape[0]
        estados = np.zeros((lotes, 4, DIMENSION), dtype=np.float32)
        estados[:, 0, :] = 1.0
        estados[:, 1, :] = 2.0
        estados[:, 2, :] = 3.0
        estados[:, 3, :] = 1000.0
        estados[:, :, 0] += 5.0
        return [estados]


def _e5() -> tuple[CodificadorE5, _TokenizadorEspia]:
    tokenizador = _TokenizadorEspia()
    return CodificadorE5(_SesionFalsa(), tokenizador), tokenizador


# --- Prefijos ---


def test_las_preguntas_llevan_el_prefijo_query() -> None:
    """REQ-31 (R22): e5 exige «query: » delante de la pregunta."""
    codificador, tokenizador = _e5()
    codificador.preguntas(["¿Puedo dejar el atomizador al raso?"])
    assert tokenizador.recibidos == ["query: ¿Puedo dejar el atomizador al raso?"]


def test_los_fragmentos_llevan_el_prefijo_passage() -> None:
    """REQ-31 (R22): y «passage: » delante de cada fragmento."""
    codificador, tokenizador = _e5()
    codificador.pasajes(["uno", "dos"])
    assert tokenizador.recibidos == ["passage: uno", "passage: dos"]


def test_el_falso_tambien_pone_los_prefijos() -> None:
    """REQ-31: el doble se comporta igual que el real ante los prefijos."""
    falso = CodificadorFalso()
    falso.preguntas(["a"])
    falso.pasajes(["b"])
    assert falso.recibidos == ["query: a", "passage: b"]


# --- Vectores ---


def test_vectores_de_768_y_norma_1() -> None:
    """REQ-31 (R22): media de los tokens y vector normalizado."""
    codificador, _ = _e5()
    vectores = codificador.pasajes(["uno", "dos", "tres"])
    assert vectores.shape == (3, DIMENSION)
    assert vectores.dtype == np.float32
    assert np.allclose(np.linalg.norm(vectores, axis=1), 1.0)


def test_la_media_no_cuenta_los_tokens_de_relleno() -> None:
    """REQ-31 (R22): la media es sobre la máscara de atención, no sobre el relleno."""
    codificador, _ = _e5()
    [vector] = codificador.preguntas(["x"])
    media = np.full(DIMENSION, 2.0, dtype=np.float32)
    media[0] += 5.0
    assert np.allclose(vector, media / np.linalg.norm(media))


def test_codifica_por_lotes() -> None:
    """REQ-31: muchos textos se codifican por lotes y en orden."""
    tokenizador = _TokenizadorEspia()
    codificador = CodificadorE5(_SesionFalsa(), tokenizador, lote=2)
    vectores = codificador.pasajes([str(i) for i in range(5)])
    assert vectores.shape == (5, DIMENSION)
    assert tokenizador.recibidos == [f"passage: {i}" for i in range(5)]


def test_sin_textos_devuelve_una_matriz_vacia() -> None:
    """REQ-31: una lista vacía no llama al modelo."""
    codificador, _ = _e5()
    assert codificador.pasajes([]).shape == (0, DIMENSION)


def test_el_falso_es_determinista_y_distingue_textos() -> None:
    """REQ-31: el mismo texto da el mismo vector en cualquier ejecución; otro texto, otro vector."""
    a = CodificadorFalso().pasajes(["artículo 39", "artículo 40"])
    b = CodificadorFalso().pasajes(["artículo 39", "artículo 40"])
    assert np.array_equal(a, b)
    assert not np.allclose(a[0], a[1])
    assert a.shape == (2, DIMENSION)
    assert np.allclose(np.linalg.norm(a, axis=1), 1.0)


def test_el_falso_no_confunde_pregunta_y_fragmento_con_el_mismo_texto() -> None:
    """REQ-31: el prefijo forma parte de lo que se codifica."""
    falso = CodificadorFalso()
    assert not np.allclose(falso.preguntas(["x"])[0], falso.pasajes(["x"])[0])


# --- Huella del modelo ---


def test_huellas_de_la_revision_fija() -> None:
    """REQ-35 (R22): se comprueban el modelo y el tokenizador de la revisión fijada."""
    assert set(HUELLAS) == {"model.onnx", "tokenizer.json"}
    assert all(len(h) == 64 for h in HUELLAS.values())


def test_un_fichero_con_otra_huella_se_rechaza(tmp_path: Path) -> None:
    """REQ-35 (R22): un modelo distinto del esperado no se carga."""
    fichero = tmp_path / "model.onnx"
    fichero.write_bytes(b"otro modelo")
    with pytest.raises(ModeloNoValido):
        comprobar_huella(fichero, "0" * 64)
    comprobar_huella(fichero, hashlib.sha256(b"otro modelo").hexdigest())


def test_cargar_rechaza_un_modelo_cambiado_antes_de_abrirlo(tmp_path: Path) -> None:
    """REQ-35 (R22): la huella se comprueba antes de crear la sesión de ONNX Runtime."""
    (tmp_path / "model.onnx").write_bytes(b"no es un modelo")
    (tmp_path / "tokenizer.json").write_bytes(b"{}")
    with pytest.raises(ModeloNoValido, match="model.onnx"):
        cargar_e5(tmp_path)


def test_cargar_sin_modelo_da_un_error_claro(tmp_path: Path) -> None:
    """REQ-35: si falta el fichero, se dice cuál."""
    with pytest.raises(ModeloNoValido, match="model.onnx"):
        cargar_e5(tmp_path)


# --- Modelo real (fuera del CI) ---

DIRECTORIO_MODELO = os.environ.get("CUADERNO_MODELO", "")


@pytest.mark.modelo
def test_modelo_real_vectores_y_parecido() -> None:
    """REQ-31 (R22): con el modelo real, una pregunta se parece más a su fragmento que a otro."""
    if not DIRECTORIO_MODELO or not Path(DIRECTORIO_MODELO).is_dir():
        pytest.skip("CUADERNO_MODELO no apunta al modelo descargado")
    codificador = cargar_e5(Path(DIRECTORIO_MODELO))
    [pregunta] = codificador.preguntas(["¿Puedo dejar el atomizador al raso?"])
    pasajes = codificador.pasajes(
        [
            "c) Los equipos de tratamiento se guardarán resguardados de la lluvia.",
            "Será aplicable a partir del 1 de enero de 2026.",
            " ".join(["palabra"] * 2000),
        ]
    )
    assert pasajes.shape == (3, DIMENSION)
    assert np.allclose(np.linalg.norm(pasajes, axis=1), 1.0, atol=1e-5)
    assert float(pasajes[0] @ pregunta) > float(pasajes[1] @ pregunta)
