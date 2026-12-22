"""Aplicación FastAPI.

La API se monta como subaplicación en /api: así su OpenAPI declara `servers: /api` y rutas como
`/cuenta`, igual que contracts/openapi.yaml, y la documentación interactiva queda en /api/docs.
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from cuaderno.api import (
    avisos,
    borradores,
    catalogo,
    consultas,
    cuenta,
    equipos,
    errores,
    parcelas,
    personas,
    productos,
    productos_autorizados,
    tratamientos,
)

api = FastAPI(
    title="Cuaderno de Campo",
    version="0.1.0",
    docs_url="/docs",
    redoc_url=None,
    openapi_url="/openapi.json",
)
errores.registrar(api)
api.include_router(cuenta.router)
api.include_router(parcelas.router)
api.include_router(personas.router)
api.include_router(equipos.router)
api.include_router(productos.router)
api.include_router(tratamientos.router)
api.include_router(productos_autorizados.router)
api.include_router(consultas.router)
api.include_router(catalogo.router)
api.include_router(avisos.router)
api.include_router(borradores.router)


@asynccontextmanager
async def arranque(_app: FastAPI) -> AsyncIterator[None]:
    """Empieza a cargar el modelo de búsqueda en segundo plano, sin esperar (R22, T-140)."""
    consultas.carga.iniciar()
    yield


app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None, lifespan=arranque)
app.mount("/api", api)
