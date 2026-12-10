"""Límite diario de consultas y consumo (T-119; REQ-36; historia 1, escenario H1-9; research R26).

20 consultas por cuenta y día natural de `Europe/Madrid`. La consulta se reserva antes de llamar
al modelo y se devuelve si falla. `consumo_consulta` guarda el número y los tokens, nunca texto
(REQ-35).
"""

import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime, time, timedelta

import pytest
from sqlalchemy import Engine, inspect, text
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session

from cuaderno.config import ZONA_HORARIA
from cuaderno.consultas.limite import (
    MAXIMO,
    LimiteAlcanzado,
    anotar_tokens,
    devolver,
    disponible_en,
    reservar,
    usadas,
)
from cuaderno.modelos import ConsumoConsulta, Usuario

DIA = date(2026, 3, 15)
MEDIODIA = datetime.combine(DIA, time(12), tzinfo=ZONA_HORARIA)


def _usuario(bd: Engine, correo: str = "ana@example.com") -> uuid.UUID:
    with Session(bd) as s:
        usuario = Usuario(correo=correo, hash_contrasena="no-se-usa", creado_en=MEDIODIA)
        s.add(usuario)
        s.commit()
        return usuario.id


def _reservar_n(bd: Engine, usuario_id: uuid.UUID, n: int, ahora: datetime = MEDIODIA) -> None:
    with Session(bd) as s:
        for _ in range(n):
            reservar(s, usuario_id, ahora)


def _consumo(bd: Engine, usuario_id: uuid.UUID, dia: date = DIA) -> ConsumoConsulta | None:
    with Session(bd) as s:
        return s.get(ConsumoConsulta, (usuario_id, dia))


def test_req36_veinte_consultas_si_y_la_21_no(bd: Engine) -> None:
    usuario_id = _usuario(bd)
    assert MAXIMO == 20
    with Session(bd) as s:
        dias = [reservar(s, usuario_id, MEDIODIA) for _ in range(20)]
        assert dias == [DIA] * 20
        with pytest.raises(LimiteAlcanzado):
            reservar(s, usuario_id, MEDIODIA)
        assert usadas(s, usuario_id, DIA) == 20


def test_req36_al_llegar_al_limite_dice_cuando_vuelve_a_haber(bd: Engine) -> None:
    """H1-9: a medianoche de Europe/Madrid (el 16 de marzo de 2026 a las 0:00, 23:00 UTC del 15)."""
    usuario_id = _usuario(bd)
    _reservar_n(bd, usuario_id, 20)
    with Session(bd) as s, pytest.raises(LimiteAlcanzado) as error:
        reservar(s, usuario_id, MEDIODIA)
    esperado = datetime(2026, 3, 16, 0, 0, tzinfo=ZONA_HORARIA)
    assert error.value.disponible_en == esperado
    assert error.value.disponible_en == datetime(2026, 3, 15, 23, 0, tzinfo=UTC)


@pytest.mark.parametrize(
    ("ahora", "esperado"),
    [
        # Horario de invierno (UTC+1) y de verano (UTC+2); el 29/3/2026 cambia la hora.
        (datetime(2026, 3, 15, 12, 0, tzinfo=UTC), datetime(2026, 3, 15, 23, 0, tzinfo=UTC)),
        (datetime(2026, 7, 1, 21, 59, tzinfo=UTC), datetime(2026, 7, 1, 22, 0, tzinfo=UTC)),
        (datetime(2026, 7, 1, 22, 0, tzinfo=UTC), datetime(2026, 7, 2, 22, 0, tzinfo=UTC)),
        (datetime(2026, 3, 28, 23, 30, tzinfo=UTC), datetime(2026, 3, 29, 22, 0, tzinfo=UTC)),
    ],
)
def test_req36_disponible_en_es_la_proxima_medianoche_de_madrid(
    ahora: datetime, esperado: datetime
) -> None:
    assert disponible_en(ahora) == esperado


def test_req36_el_dia_cambia_a_medianoche_de_europe_madrid(bd: Engine) -> None:
    usuario_id = _usuario(bd)
    # 23:59 en Madrid del 15 son las 22:59 UTC: todavía es el día 15.
    casi_medianoche = datetime(2026, 3, 15, 22, 59, tzinfo=UTC)
    _reservar_n(bd, usuario_id, 20, casi_medianoche)
    with Session(bd) as s:
        with pytest.raises(LimiteAlcanzado):
            reservar(s, usuario_id, casi_medianoche)
        # 0:00 en Madrid del 16 son las 23:00 UTC del 15: ya es el día 16.
        medianoche = datetime(2026, 3, 15, 23, 0, tzinfo=UTC)
        assert reservar(s, usuario_id, medianoche) == date(2026, 3, 16)
        assert usadas(s, usuario_id, date(2026, 3, 16)) == 1
        assert usadas(s, usuario_id, DIA) == 20


def test_req36_varias_peticiones_simultaneas_no_pasan_de_20(bd: Engine) -> None:
    usuario_id = _usuario(bd)

    def intentar(_: int) -> bool:
        with Session(bd) as s:
            try:
                reservar(s, usuario_id, MEDIODIA)
            except LimiteAlcanzado:
                return False
            return True

    with ThreadPoolExecutor(max_workers=10) as hilos:
        resultados = list(hilos.map(intentar, range(35)))
    assert resultados.count(True) == 20
    consumo = _consumo(bd, usuario_id)
    assert consumo is not None
    assert consumo.consultas == 20


def test_req36_una_consulta_que_falla_devuelve_su_cupo(bd: Engine) -> None:
    usuario_id = _usuario(bd)
    _reservar_n(bd, usuario_id, 20)
    with Session(bd) as s:
        devolver(s, usuario_id, DIA)
        assert usadas(s, usuario_id, DIA) == 19
        assert reservar(s, usuario_id, MEDIODIA) == DIA
        with pytest.raises(LimiteAlcanzado):
            reservar(s, usuario_id, MEDIODIA)


def test_req36_devolver_sin_consultas_no_baja_de_cero(bd: Engine) -> None:
    usuario_id = _usuario(bd)
    with Session(bd) as s:
        devolver(s, usuario_id, DIA)
        assert usadas(s, usuario_id, DIA) == 0
        reservar(s, usuario_id, MEDIODIA)
        devolver(s, usuario_id, DIA)
        devolver(s, usuario_id, DIA)
        assert usadas(s, usuario_id, DIA) == 0


def test_req36_se_suman_los_tokens_de_cada_consulta(bd: Engine) -> None:
    usuario_id = _usuario(bd)
    with Session(bd) as s:
        reservar(s, usuario_id, MEDIODIA)
        anotar_tokens(s, usuario_id, DIA, 9000, 700)
        reservar(s, usuario_id, MEDIODIA)
        anotar_tokens(s, usuario_id, DIA, 8500, 650)
    consumo = _consumo(bd, usuario_id)
    assert consumo is not None
    assert (consumo.consultas, consumo.tokens_entrada, consumo.tokens_salida) == (2, 17500, 1350)


def test_req36_una_consulta_devuelta_conserva_los_tokens_gastados(bd: Engine) -> None:
    usuario_id = _usuario(bd)
    with Session(bd) as s:
        reservar(s, usuario_id, MEDIODIA)
        anotar_tokens(s, usuario_id, DIA, 9000, 0)
        devolver(s, usuario_id, DIA)
    consumo = _consumo(bd, usuario_id)
    assert consumo is not None
    assert (consumo.consultas, consumo.tokens_entrada) == (0, 9000)


def test_req36_cada_cuenta_tiene_su_cupo(bd: Engine) -> None:
    ana = _usuario(bd, "ana@example.com")
    luis = _usuario(bd, "luis@example.com")
    _reservar_n(bd, ana, 20)
    with Session(bd) as s:
        assert usadas(s, luis, DIA) == 0
        assert reservar(s, luis, MEDIODIA) == DIA
        assert usadas(s, ana, DIA) == 20
        assert usadas(s, luis, DIA) == 1


def test_req36_sin_consultas_hoy_usadas_es_cero(bd: Engine) -> None:
    usuario_id = _usuario(bd)
    with Session(bd) as s:
        assert usadas(s, usuario_id, DIA) == 0
    assert _consumo(bd, usuario_id) is None


# --- Esquema (data-model, «Límite y consumo») ---


def test_req35_req36_consumo_consulta_no_tiene_columnas_de_texto(bd: Engine) -> None:
    columnas = {c["name"]: c for c in inspect(bd).get_columns("consumo_consulta")}
    assert set(columnas) == {"usuario_id", "dia", "consultas", "tokens_entrada", "tokens_salida"}
    assert inspect(bd).get_pk_constraint("consumo_consulta")["constrained_columns"] == [
        "usuario_id",
        "dia",
    ]
    for columna in columnas.values():
        assert "CHAR" not in str(columna["type"]).upper()
        assert "TEXT" not in str(columna["type"]).upper()


@pytest.mark.parametrize(
    ("consultas", "entrada", "salida"),
    [(21, 0, 0), (-1, 0, 0), (1, -1, 0), (1, 0, -1)],
)
def test_req36_las_restricciones_de_consumo_consulta_se_cumplen(
    bd: Engine, consultas: int, entrada: int, salida: int
) -> None:
    usuario_id = _usuario(bd)
    with bd.connect() as conexion, pytest.raises(IntegrityError):
        conexion.execute(
            text(
                "INSERT INTO consumo_consulta "
                "(usuario_id, dia, consultas, tokens_entrada, tokens_salida) "
                "VALUES (:u, :d, :c, :e, :s)"
            ),
            {"u": usuario_id, "d": DIA, "c": consultas, "e": entrada, "s": salida},
        )


def test_req36_disponible_en_devuelve_un_instante_con_zona() -> None:
    instante = disponible_en(MEDIODIA)
    assert instante.tzinfo is not None
    assert instante - MEDIODIA == timedelta(hours=12)
