"""Límite diario de consultas y registro del consumo (T-120; REQ-36; research R26).

20 consultas por cuenta y día natural de `Europe/Madrid`. La consulta se reserva **antes** de llamar
al modelo con un `INSERT … ON CONFLICT … DO UPDATE … WHERE consultas < 20`, que bloquea la fila y
no deja pasar de 20 aunque lleguen varias a la vez. Si la consulta falla, se devuelve. Cada función
confirma su propia transacción, para que la reserva se vea en las demás peticiones.
"""

import uuid
from datetime import date, datetime, time, timedelta

from sqlalchemy import text
from sqlmodel import Session

from cuaderno.config import ZONA_HORARIA

MAXIMO = 20

_RESERVAR = text(
    "INSERT INTO consumo_consulta (usuario_id, dia, consultas) VALUES (:usuario, :dia, 1) "
    "ON CONFLICT (usuario_id, dia) DO UPDATE SET consultas = consumo_consulta.consultas + 1 "
    "WHERE consumo_consulta.consultas < :maximo "
    "RETURNING consultas"
)
_DEVOLVER = text(
    "UPDATE consumo_consulta SET consultas = consultas - 1 "
    "WHERE usuario_id = :usuario AND dia = :dia AND consultas > 0"
)
_TOKENS = text(
    "UPDATE consumo_consulta SET tokens_entrada = tokens_entrada + :entrada, "
    "tokens_salida = tokens_salida + :salida WHERE usuario_id = :usuario AND dia = :dia"
)
_USADAS = text("SELECT consultas FROM consumo_consulta WHERE usuario_id = :usuario AND dia = :dia")


class LimiteAlcanzado(Exception):
    """Ya se han hecho las 20 consultas de hoy; `disponible_en` es cuándo vuelve a haber."""

    def __init__(self, disponible_en: datetime) -> None:
        super().__init__(f"Límite diario alcanzado hasta {disponible_en.isoformat()}")
        self.disponible_en = disponible_en


def dia_de(ahora: datetime) -> date:
    """Día natural en Europe/Madrid."""
    return ahora.astimezone(ZONA_HORARIA).date()


def disponible_en(ahora: datetime) -> datetime:
    """La próxima medianoche de Europe/Madrid, como instante con zona."""
    manana = dia_de(ahora) + timedelta(days=1)
    return datetime.combine(manana, time(0), tzinfo=ZONA_HORARIA)


def reservar(s: Session, usuario_id: uuid.UUID, ahora: datetime) -> date:
    """Cuenta una consulta de hoy y devuelve el día; si ya hay 20, `LimiteAlcanzado`."""
    dia = dia_de(ahora)
    fila = (
        s.connection()
        .execute(_RESERVAR, {"usuario": usuario_id, "dia": dia, "maximo": MAXIMO})
        .first()
    )
    s.commit()
    if fila is None:
        raise LimiteAlcanzado(disponible_en(ahora))
    return dia


def devolver(s: Session, usuario_id: uuid.UUID, dia: date) -> None:
    """Devuelve la consulta reservada que ha fallado; no baja de cero."""
    s.connection().execute(_DEVOLVER, {"usuario": usuario_id, "dia": dia})
    s.commit()


def anotar_tokens(s: Session, usuario_id: uuid.UUID, dia: date, entrada: int, salida: int) -> None:
    """Suma los tokens de una llamada al modelo al consumo del día."""
    s.connection().execute(
        _TOKENS, {"usuario": usuario_id, "dia": dia, "entrada": entrada, "salida": salida}
    )
    s.commit()


def usadas(s: Session, usuario_id: uuid.UUID, dia: date) -> int:
    """Consultas contadas ese día (0 si no hay ninguna)."""
    valor = s.connection().execute(_USADAS, {"usuario": usuario_id, "dia": dia}).scalar()
    return int(valor or 0)
