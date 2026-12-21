"""Desglose del tiempo de cada petición, solo para diagnosticar (T-231 de la 008; R84).

  python desglose.py api <salida.jsonl>       arranca la API midiendo cada petición por dentro
  python desglose.py informe <salida.jsonl>   tabla en Markdown

Separa la espera de una conexión, las consultas (ida y vuelta, con la espera del intérprete), la
confirmación y el resto (cálculo en Python y esperas). La medida del umbral se hace sin esto.
"""

import contextvars
import json
import statistics
import sys
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

PARTES = ("conexion", "consultas", "confirmar")
_actual: contextvars.ContextVar[dict[str, float] | None] = contextvars.ContextVar(
    "actual", default=None
)


def _sumar(parte: str, desde: float) -> None:
    medida = _actual.get()
    if medida is not None:
        medida[parte] = medida.get(parte, 0.0) + time.perf_counter() - desde


def _cronometrar(parte: str, funcion: Callable[..., Any]) -> Callable[..., Any]:
    def medida(*args: Any) -> Any:
        desde = time.perf_counter()
        try:
            return funcion(*args)
        finally:
            _sumar(parte, desde)

    return medida


def arrancar(salida: Path) -> None:
    import uvicorn
    from sqlalchemy import event

    from cuaderno.db import motor
    from cuaderno.main import app

    m = motor()
    m.pool.connect = _cronometrar("conexion", m.pool.connect)  # type: ignore[method-assign]
    m.dialect.do_commit = _cronometrar("confirmar", m.dialect.do_commit)  # type: ignore[method-assign]

    @event.listens_for(m, "before_cursor_execute")
    def antes(_c: Any, _cur: Any, _s: Any, _p: Any, contexto: Any, _m: Any) -> None:
        contexto._desde = time.perf_counter()

    @event.listens_for(m, "after_cursor_execute")
    def despues(_c: Any, _cur: Any, _s: Any, _p: Any, contexto: Any, _m: Any) -> None:
        _sumar("consultas", contexto._desde)

    with salida.open("w", encoding="utf-8") as fichero:

        async def medida(scope: Any, receive: Any, send: Any) -> None:
            if scope["type"] != "http":
                await app(scope, receive, send)
                return
            datos: dict[str, float] = {}
            _actual.set(datos)
            desde = time.perf_counter()
            await app(scope, receive, send)
            datos["total"] = time.perf_counter() - desde
            fichero.write(json.dumps(datos) + "\n")
            fichero.flush()

        uvicorn.run(medida, host="0.0.0.0", port=8000, log_level="warning")  # noqa: S104


def informe(salida: Path) -> None:
    lineas = [json.loads(x) for x in salida.read_text(encoding="utf-8").splitlines()]
    peticiones = [x for x in lineas if "consultas" in x]
    print("| Peticiones | Número | Total | Conexión | Consultas | Confirmar | Resto |")
    print("| --- | --- | --- | --- | --- | --- | --- |")
    grupos = (
        ("Hasta 300 ms", [p for p in peticiones if p["total"] <= 0.3]),
        ("Más de 300 ms", [p for p in peticiones if p["total"] > 0.3]),
    )
    for nombre, grupo in grupos:
        if not grupo:
            print(f"| {nombre} | 0 | — | — | — | — | — |")
            continue
        total = statistics.mean(p["total"] for p in grupo)
        partes = [statistics.mean(p.get(k, 0.0) for p in grupo) for k in PARTES]
        medias = [total, *partes, total - sum(partes)]
        print(
            f"| {nombre} | {len(grupo)} | " + " | ".join(f"{x * 1e3:.0f} ms" for x in medias) + " |"
        )


if __name__ == "__main__":
    {"api": arrancar, "informe": informe}[sys.argv[1]](Path(sys.argv[2]))
