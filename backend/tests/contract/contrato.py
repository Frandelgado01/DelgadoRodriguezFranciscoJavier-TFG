"""Utilidad de prueba de contrato (T-08; research R7, principio I).

Compara el contrato de diseño de una funcionalidad (`specs/<carpeta>/contracts/openapi.yaml`; la 001
por omisión, la 002 desde T-100, la 008 desde T-200 y la 006 desde T-300) con el OpenAPI que genera
FastAPI. Para cada operación pedida comprueba que la API tiene la ruta, el método y todos los
códigos de estado documentados en el contrato. Cada historia la usa en su prueba de contrato con la
lista de las operaciones que implementa; T-68 la usa con todas.

Las rutas son relativas al servidor `/api` en los dos documentos (la API se monta en `/api`).
"""

from functools import cache
from pathlib import Path
from typing import Any

import yaml
from fastapi.testclient import TestClient

CARPETA_SPECS = Path(__file__).resolve().parents[3] / "specs"

CARPETAS = {
    "001": "001-registro-tratamientos",
    "002": "002-consultas-normativas",
    "008": "008-avisos-normativos",
    "006": "006-registro-lenguaje-natural",
}
"""Carpeta de la spec de cada funcionalidad con contrato."""

Operacion = tuple[str, str]
"""Método HTTP y ruta del contrato, p. ej. ("POST", "/cuenta")."""


def fichero_contrato(funcionalidad: str = "001") -> Path:
    """Ruta del contrato de diseño de la funcionalidad ("001", "002", "008" o "006")."""
    return CARPETA_SPECS / CARPETAS[funcionalidad] / "contracts" / "openapi.yaml"


@cache
def cargar_contrato(funcionalidad: str = "001") -> dict[str, Any]:
    """Contrato de diseño (contracts/openapi.yaml) de la funcionalidad."""
    texto = fichero_contrato(funcionalidad).read_text(encoding="utf-8")
    contrato: dict[str, Any] = yaml.safe_load(texto)
    return contrato


def openapi_generado() -> dict[str, Any]:
    """OpenAPI que genera FastAPI para la API montada en /api."""
    from cuaderno.main import app

    esquema: dict[str, Any] = TestClient(app).get("/api/openapi.json").json()
    return esquema


def _codigos(operacion: dict[str, Any]) -> set[str]:
    return {str(codigo) for codigo in operacion.get("responses", {})}


def comprobar_operaciones(
    generado: dict[str, Any], operaciones: list[Operacion], funcionalidad: str = "001"
) -> list[str]:
    """Diferencias entre el contrato de la funcionalidad y el OpenAPI generado para las operaciones.

    Devuelve una lista vacía si la API tiene todas las operaciones con todos los códigos de estado
    del contrato. La API puede documentar códigos de más (p. ej. el 422 que FastAPI añade solo).
    """
    contrato = cargar_contrato(funcionalidad)
    diferencias: list[str] = []
    for metodo, ruta in operaciones:
        nombre = f"{metodo.upper()} {ruta}"
        esperada = contrato["paths"].get(ruta, {}).get(metodo.lower())
        if esperada is None:
            diferencias.append(f"{nombre}: la operación no está en contracts/openapi.yaml")
            continue
        real = generado.get("paths", {}).get(ruta, {}).get(metodo.lower())
        if real is None:
            diferencias.append(f"{nombre}: la API no tiene esta operación")
            continue
        faltan = sorted(_codigos(esperada) - _codigos(real))
        if faltan:
            diferencias.append(f"{nombre}: faltan los códigos {', '.join(faltan)}")
    return diferencias
