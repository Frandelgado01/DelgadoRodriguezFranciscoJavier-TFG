"""Carga del modelo de búsqueda en segundo plano (T-140; REQ-36, REQ-37; research R22, carga al
arrancar).

La API llama a `iniciar` al arrancar: la carga va en un hilo y no retrasa el arranque ni la
comprobación de salud. Mientras carga, la consulta responde 503 sin contar; si falla, la API queda
sin modelo, como cuando no lo hay.
"""

import logging
import threading
import time
from collections.abc import Callable
from enum import StrEnum

from cuaderno.consultas.codificador import Codificador

# El registro de uvicorn, que sale en `docker compose logs api`; no lleva datos de nadie (REQ-35).
registro = logging.getLogger("uvicorn.error")


class Estado(StrEnum):
    CARGANDO = "cargando"
    LISTO = "listo"
    SIN_MODELO = "sin_modelo"
    """También antes de iniciar la carga."""


class CargaCodificador:
    """Carga el codificador una sola vez, en un hilo, con la función `cargar`."""

    def __init__(self, cargar: Callable[[], Codificador]) -> None:
        self._cargar = cargar
        self._cerrojo = threading.Lock()
        self._terminada = threading.Event()
        self._iniciada = False
        self._estado = Estado.SIN_MODELO
        self._codificador: Codificador | None = None

    @property
    def estado(self) -> Estado:
        return self._estado

    @property
    def codificador(self) -> Codificador | None:
        """El codificador si está listo; None mientras carga o sin modelo."""
        return self._codificador

    def iniciar(self) -> None:
        """Empieza la carga en segundo plano; las llamadas siguientes no hacen nada."""
        with self._cerrojo:
            if self._iniciada:
                return
            self._iniciada = True
            self._estado = Estado.CARGANDO
        threading.Thread(target=self._ejecutar, name="carga-modelo", daemon=True).start()

    def esperar(self, segundos: float | None = None) -> bool:
        """Espera a que termine la carga; False si no ha terminado en ese tiempo."""
        return self._terminada.wait(segundos)

    def _ejecutar(self) -> None:
        inicio = time.monotonic()
        try:
            self._codificador = self._cargar()
        except Exception as error:  # sin modelo, la consulta responde 503 (REQ-37)
            registro.warning("Sin modelo de búsqueda: %s", error)
            self._estado = Estado.SIN_MODELO
        else:
            self._estado = Estado.LISTO
            segundos = time.monotonic() - inicio
            registro.info("Modelo de búsqueda cargado en %.1f s", segundos)
        finally:
            self._terminada.set()
