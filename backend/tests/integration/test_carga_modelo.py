"""Carga del modelo de búsqueda al arrancar (T-139; REQ-36, REQ-37; research R22).

Corrección tras el punto de control de H9: la API empieza a cargar el modelo en segundo plano al
arrancar; mientras carga, una pregunta recibe al momento un 503 y no cuenta. Con una carga falsa que
devuelve el codificador falso cuando la prueba lo indica: no se usa el modelo real ni la API de
Claude.
"""

import threading
import time
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine

from cuaderno.api import consultas
from cuaderno.api.consultas import obtener_cliente_claude
from cuaderno.consultas.carga import CargaCodificador, Estado
from cuaderno.consultas.codificador import Codificador, CodificadorFalso, ModeloNoValido
from cuaderno.main import api
from tests.integration.test_api_consultas import (
    CORREO,
    PREGUNTA,
    RUTA,
    ClaudeFalso,
    _cargar_corpus,
)
from tests.integration.test_parcelas import alta_parcela, entrar

MENSAJE_PREPARANDO = "El asistente se está preparando. Vuelve a intentarlo en un minuto."
MENSAJE_SIN_MODELO = (
    "Ahora mismo no se puede preparar la respuesta. Inténtalo de nuevo dentro de un rato."
)
ESPERA = 10  # segundos como mucho para cada paso de la carga falsa


@dataclass
class CargaFalsa:
    """Hace de la carga del modelo: cuenta las llamadas y espera a `terminar` para devolver
    `resultado` (o lanzarlo)."""

    resultado: Codificador | Exception = field(default_factory=CodificadorFalso)
    empezada: threading.Event = field(default_factory=threading.Event)
    terminar: threading.Event = field(default_factory=threading.Event)
    llamadas: int = 0

    def __call__(self) -> Codificador:
        self.llamadas += 1
        self.empezada.set()
        assert self.terminar.wait(ESPERA)
        if isinstance(self.resultado, Exception):
            raise self.resultado
        return self.resultado


@dataclass
class Arranque:
    cliente: TestClient
    claude: ClaudeFalso
    carga: CargaFalsa

    def preguntar(self) -> Any:
        return self.cliente.post(RUTA, json={"pregunta": PREGUNTA})

    def usadas(self) -> int:
        respuesta = self.cliente.get(f"{RUTA}/limite")
        assert respuesta.status_code == 200, respuesta.text
        return int(respuesta.json()["usadas"])

    def terminar_carga(self) -> None:
        self.carga.terminar.set()
        assert consultas.carga.esperar(ESPERA)


@pytest.fixture
def carga_falsa(monkeypatch: pytest.MonkeyPatch) -> Iterator[CargaFalsa]:
    """Carga falsa puesta antes de arrancar la aplicación (la fixture `cliente` la arranca)."""
    falsa = CargaFalsa()
    monkeypatch.setattr(consultas, "carga", CargaCodificador(falsa))
    yield falsa
    falsa.terminar.set()  # que el hilo de la carga no se quede esperando


@pytest.fixture
def arranque(carga_falsa: CargaFalsa, cliente: TestClient, bd: Engine) -> Arranque:
    """Aplicación recién arrancada con el modelo cargándose; corpus, Claude falso y sesión."""
    _cargar_corpus(bd)
    claude = ClaudeFalso()
    api.dependency_overrides[obtener_cliente_claude] = lambda: claude
    entrar(cliente, CORREO)
    assert carga_falsa.empezada.wait(ESPERA)
    return Arranque(cliente, claude, carga_falsa)


def test_req37_mientras_carga_el_modelo_responde_503_al_momento_sin_llamar_a_claude(
    arranque: Arranque,
) -> None:
    """REQ-36, REQ-37: el 503 llega enseguida, con el mensaje de R22, y la consulta no cuenta."""
    inicio = time.monotonic()
    respuesta = arranque.preguntar()
    assert time.monotonic() - inicio < 2
    assert respuesta.status_code == 503
    assert respuesta.json() == {"mensaje": MENSAJE_PREPARANDO}
    assert arranque.claude.peticiones == []
    assert arranque.usadas() == 0
    assert consultas.carga.estado == Estado.CARGANDO


def test_req37_al_terminar_la_carga_se_responde_con_normalidad(arranque: Arranque) -> None:
    """REQ-36, REQ-37: con el modelo listo la pregunta se responde y cuenta."""
    assert arranque.preguntar().status_code == 503
    arranque.terminar_carga()
    assert consultas.carga.estado == Estado.LISTO

    respuesta = arranque.preguntar()
    assert respuesta.status_code == 200, respuesta.text
    assert respuesta.json()["estado"] == "respondida"
    assert len(arranque.claude.peticiones) == 1
    assert isinstance(arranque.carga.resultado, CodificadorFalso)
    assert f"query: {PREGUNTA}" in arranque.carga.resultado.recibidos
    assert arranque.usadas() == 1


def test_req37_si_la_carga_falla_responde_como_sin_modelo_y_el_resto_funciona(
    arranque: Arranque,
) -> None:
    """REQ-37: una huella que no coincide deja la API sin modelo, como ahora; lo demás funciona."""
    arranque.carga.resultado = ModeloNoValido("model.onnx: la huella no es la de la revisión")
    arranque.terminar_carga()
    assert consultas.carga.estado == Estado.SIN_MODELO

    respuesta = arranque.preguntar()
    assert respuesta.status_code == 503
    assert respuesta.json() == {"mensaje": MENSAJE_SIN_MODELO}
    assert arranque.claude.peticiones == []
    assert arranque.usadas() == 0

    cliente = arranque.cliente
    assert cliente.get("/api/cuenta/yo").status_code == 200
    assert alta_parcela(cliente).status_code == 201
    assert len(cliente.get("/api/parcelas").json()) == 1
    assert cliente.get("/api/tratamientos").status_code == 200
    assert len(cliente.get("/api/normas").json()) == 2
    assert cliente.get("/api/productos-autorizados", params={"busqueda": "azufre"}).json() == []


def test_req37_la_carga_empieza_al_arrancar_y_no_bloquea_la_api(arranque: Arranque) -> None:
    """REQ-37: sin ninguna pregunta, la carga ya ha empezado y la API responde a las demás rutas."""
    assert arranque.carga.llamadas == 1
    assert consultas.carga.estado == Estado.CARGANDO
    cliente = arranque.cliente
    # La ruta de la comprobación de salud de compose.yaml: la API se da por sana mientras carga.
    assert cliente.get("/api/openapi.json").status_code == 200
    assert cliente.get("/api/cuenta/yo").status_code == 200
    assert cliente.get("/api/normas").status_code == 200
    assert arranque.usadas() == 0
    assert consultas.carga.estado == Estado.CARGANDO


def test_req37_solo_se_carga_una_vez_aunque_lleguen_varias_preguntas_a_la_vez(
    arranque: Arranque,
) -> None:
    """REQ-36, REQ-37: las preguntas durante la carga no la repiten ni cuentan."""
    with ThreadPoolExecutor(max_workers=5) as hilos:
        respuestas = list(hilos.map(lambda _: arranque.preguntar(), range(5)))
    assert [r.status_code for r in respuestas] == [503] * 5
    assert all(r.json() == {"mensaje": MENSAJE_PREPARANDO} for r in respuestas)
    consultas.carga.iniciar()  # un segundo arranque de la carga no la repite

    arranque.terminar_carga()
    assert arranque.preguntar().status_code == 200
    assert arranque.preguntar().status_code == 200
    assert arranque.carga.llamadas == 1
    assert arranque.usadas() == 2
