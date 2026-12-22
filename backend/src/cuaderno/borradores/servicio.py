"""Une los pasos del borrador desde una frase (T-307 de la 006; REQ-61, REQ-62, REQ-66 a REQ-68;
R65, R66).

1. Reserva el uso en el límite diario de la 002 (REQ-66); sin cupo, `LimiteAlcanzado`.
2. Pide las menciones al modelo con la fecha del día peninsular (R65). Sin cliente o si falla,
   devuelve el uso y lanza `NoDisponible` (REQ-67).
3. Suma los tokens al consumo y comprueba las menciones contra la frase (R62).

No guarda ni registra la frase ni las menciones (REQ-61, SC-606): de las descartadas registra solo
cuántas por regla. No lee ni escribe el cuaderno (REQ-68): solo escribe en `consumo_consulta`.
"""

import logging
import uuid
from dataclasses import dataclass
from datetime import date, datetime

from sqlmodel import Session

from cuaderno.borradores.comprobar import Mencion, comprobar
from cuaderno.borradores.extraer import extraer
from cuaderno.consultas import limite
from cuaderno.consultas.generar import ClienteClaude, NoDisponible

# El registro de uvicorn, que sale en `docker compose logs api`.
registro = logging.getLogger("uvicorn.error")


@dataclass(frozen=True)
class Borrador:
    hoy: date
    menciones: tuple[Mencion, ...]
    restantes: int


def preparar(
    s: Session, usuario_id: uuid.UUID, frase: str, ahora: datetime, cliente: ClienteClaude | None
) -> Borrador:
    dia = limite.reservar(s, usuario_id, ahora)
    try:
        if cliente is None:
            raise NoDisponible("Falta la clave de la API")
        extraccion = extraer(cliente, frase, dia)
    except NoDisponible:
        limite.devolver(s, usuario_id, dia)
        raise
    limite.anotar_tokens(s, usuario_id, dia, extraccion.tokens_entrada, extraccion.tokens_salida)
    comprobacion = comprobar(frase, extraccion.menciones, dia)
    if comprobacion.descartadas:
        cuantas = ", ".join(f"{regla}={n}" for regla, n in sorted(comprobacion.descartadas.items()))
        registro.info("Borrador: menciones descartadas por regla: %s", cuantas)
    restantes = limite.MAXIMO - limite.usadas(s, usuario_id, dia)
    return Borrador(dia, comprobacion.menciones, max(restantes, 0))
