"""Pruebas del registro de tratamientos (T-35; REQ-01, REQ-02, REQ-03, REQ-04, REQ-05, REQ-17).

Desde la 008 (T-205; REQ-91), cada parcela lleva el cultivo del catálogo del listado y el
tratamiento puede llevar la plaga: las pruebas usan el catálogo mínimo del fixture `catalogo`.

Escenarios 1 a 4 de la historia 1 de la spec, con los datos de la sección B de la parte I del anexo
III del RD 1311/2012, y las comprobaciones contra la base de datos (data-model, "tratamiento").
"""

import uuid
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine

from cuaderno.servicios.productos_autorizados import importar, leer_listado
from tests.conftest import (
    CULTIVO_VID,
    CULTIVO_VID_VINIFICACION,
    PLAGA_MILDIU_VID,
    PLAGA_POLILLA_RACIMO,
    RelojFijo,
)
from tests.integration.test_bajas import dar_de_baja
from tests.integration.test_cuenta_sesion import consultar
from tests.integration.test_parcelas import (
    GENERICO,
    alta_parcela,
    entrar,
    errores_de,
    parcela_valida,
    sigpac,
)
from tests.integration.test_personas_equipos import alta_equipo, alta_persona
from tests.integration.test_productos import alta_producto, producto_valido

pytestmark = pytest.mark.usefixtures("catalogo")

HOY = date(2026, 3, 15)  # "hoy" del reloj fijo de las pruebas (conftest), a las 12:00 de Madrid
REGISTRADO_EN = "2026-03-15T10:30:00Z"


@dataclass
class Maestros:
    """Datos de la explotación del escenario 1 (historia 4) y otros para la mezcla."""

    parcela: dict[str, Any]
    otra_parcela: dict[str, Any]
    aplicador: dict[str, Any]
    asesor: dict[str, Any]
    equipo: dict[str, Any]
    producto: dict[str, Any]
    otro_producto: dict[str, Any]


def preparar(cliente: TestClient, correo: str = "ana@example.com") -> Maestros:
    entrar(cliente, correo)
    otro = producto_valido(nombreComercial="Azufre líquido", numeroRegistro="ES-00456")
    return Maestros(
        parcela=alta_parcela(cliente).json(),
        otra_parcela=alta_parcela(
            cliente, nombre="El Llano", superficie=2, sigpac=sigpac(recinto=2)
        ).json(),
        aplicador=alta_persona(cliente).json(),
        asesor=alta_persona(
            cliente, nombre="María López", tipo="asesor", numeroCarne="AS-0099"
        ).json(),
        equipo=alta_equipo(cliente).json(),
        producto=alta_producto(cliente, producto_valido()).json(),
        otro_producto=alta_producto(cliente, otro).json(),
    )


def linea_parcela(parcela: dict[str, Any], superficie: float, **cambios: Any) -> dict[str, Any]:
    linea = {
        "parcelaId": parcela["id"],
        "superficieTratada": superficie,
        "cultivoEspecie": "Vitis vinifera",
        "cultivoVariedad": "Airén",
        "productoSemilla": None,
        "codigoCultivo": CULTIVO_VID,
    }
    return linea | cambios


def linea_producto(producto: dict[str, Any], cantidad: float, unidad: str = "kg") -> dict[str, Any]:
    return {"productoId": producto["id"], "cantidad": cantidad, "unidadMedida": unidad}


def tratamiento_valido(m: Maestros, **cambios: Any) -> dict[str, Any]:
    """Escenario 1: mildiu en 3,5 de las 4,2 ha de un viñedo de Airén, con 2 kg de producto."""
    datos: dict[str, Any] = {
        "id": str(uuid.uuid4()),
        "registradoEn": REGISTRADO_EN,
        "fecha": HOY.isoformat(),
        "problema": "Mildiu",
        "codigoPlaga": PLAGA_MILDIU_VID,
        "aplicadorId": m.aplicador["id"],
        "asesorId": None,
        "equipoId": m.equipo["id"],
        "parcelas": [linea_parcela(m.parcela, 3.5)],
        "productos": [linea_producto(m.producto, 2)],
        "eficacia": None,
        "observaciones": None,
    }
    return datos | cambios


def registrar(cliente: TestClient, datos: dict[str, Any]) -> Any:
    return cliente.post("/api/tratamientos", json=datos)


def sin_dosis(tratamiento: dict[str, Any]) -> dict[str, Any]:
    """El tratamiento sin la dosis calculada, que se prueba aparte (REQ-23, T-75)."""
    productos = [
        {k: v for k, v in p.items() if k not in ("dosisPorHectarea", "unidadDosis")}
        for p in tratamiento["productos"]
    ]
    return tratamiento | {"productos": productos}


def contar(bd: Engine, tabla: str) -> int:
    # La tabla la ponen las pruebas, no datos externos.
    return int(consultar(bd, f"SELECT count(*) n FROM {tabla}")[0].n)  # noqa: S608


# --- Escenario 1: registrar y ver todos los datos ---


def test_req01_escenario_1_registra_y_devuelve_todos_los_datos(cliente: TestClient) -> None:
    m = preparar(cliente)
    datos = tratamiento_valido(
        m,
        asesorId=m.asesor["id"],
        eficacia="buena",
        observaciones="Sin viento. Caldo de 400 L.",
        parcelas=[linea_parcela(m.parcela, 3.5, productoSemilla="Tebuconazol")],
    )
    respuesta = registrar(cliente, datos)
    assert respuesta.status_code == 201, respuesta.text

    esperado = datos | {"version": 1, "enConflicto": False}
    esperado["parcelas"] = [datos["parcelas"][0] | {"numeroOrden": 1}]
    assert sin_dosis(respuesta.json()) == esperado
    leido = cliente.get(f"/api/tratamientos/{datos['id']}")
    assert leido.status_code == 200
    assert leido.json() == respuesta.json()


def test_req02_los_datos_opcionales_se_pueden_omitir(cliente: TestClient) -> None:
    m = preparar(cliente)
    datos = tratamiento_valido(m)
    for opcional in ("asesorId", "eficacia", "observaciones", "codigoPlaga"):
        del datos[opcional]
    del datos["parcelas"][0]["productoSemilla"]
    respuesta = registrar(cliente, datos)
    assert respuesta.status_code == 201, respuesta.text
    t = respuesta.json()
    assert (t["asesorId"], t["eficacia"], t["observaciones"], t["codigoPlaga"]) == (None,) * 4
    assert t["parcelas"][0]["productoSemilla"] is None


def test_req01_los_textos_se_guardan_sin_espacios_a_los_lados(cliente: TestClient) -> None:
    m = preparar(cliente)
    datos = tratamiento_valido(m, problema="  Mildiu ", observaciones="   ")
    t = registrar(cliente, datos).json()
    assert t["problema"] == "Mildiu"
    assert t["observaciones"] is None


def test_req01_un_equipo_sin_numero_roma_se_admite(cliente: TestClient) -> None:
    m = preparar(cliente)
    equipo = alta_equipo(cliente, numeroRoma=None).json()
    assert registrar(cliente, tratamiento_valido(m, equipoId=equipo["id"])).status_code == 201


# --- Escenario 2: datos que faltan ---


@pytest.mark.parametrize(
    ("campo", "valor", "senalado"),
    [
        pytest.param("productos", [], "productos", id="sin-productos"),
        pytest.param("productos", None, "productos", id="productos-null"),
        pytest.param("parcelas", [], "parcelas", id="sin-parcelas"),
        pytest.param("fecha", None, "fecha", id="sin-fecha"),
        pytest.param("problema", " ", "problema", id="problema-en-blanco"),
        pytest.param("aplicadorId", None, "aplicadorId", id="sin-aplicador"),
        pytest.param("equipoId", None, "equipoId", id="sin-equipo"),
        pytest.param("id", None, "id", id="sin-id"),
        pytest.param("registradoEn", None, "registradoEn", id="sin-registradoEn"),
        pytest.param("registradoEn", "2026-03-15T10:30:00", "registradoEn", id="sin-zona"),
    ],
)
def test_req02_escenario_2_sin_un_dato_obligatorio_responde_422_y_lo_senala(
    cliente: TestClient, bd: Engine, campo: str, valor: Any, senalado: str
) -> None:
    m = preparar(cliente)
    errores = errores_de(registrar(cliente, tratamiento_valido(m, **{campo: valor})))
    assert senalado in errores, errores
    assert errores[senalado]["mensaje"] not in ("", GENERICO)
    assert contar(bd, "tratamiento") == 0


@pytest.mark.parametrize(
    ("lista", "campo"),
    [
        ("productos", "cantidad"),
        ("productos", "unidadMedida"),
        ("productos", "productoId"),
        ("parcelas", "superficieTratada"),
        ("parcelas", "cultivoEspecie"),
        ("parcelas", "cultivoVariedad"),
        ("parcelas", "parcelaId"),
    ],
)
def test_req02_escenario_2_sin_un_dato_de_una_linea_responde_422_y_lo_senala(
    cliente: TestClient, bd: Engine, lista: str, campo: str
) -> None:
    m = preparar(cliente)
    datos = tratamiento_valido(m)
    del datos[lista][0][campo]
    errores = errores_de(registrar(cliente, datos))
    assert f"{lista}.0.{campo}" in errores, errores
    assert errores[f"{lista}.0.{campo}"]["mensaje"] not in ("", GENERICO)
    assert contar(bd, "tratamiento") == 0


# --- Escenario 3: rechazos de REQ-04 ---


def test_req04_escenario_3_superficie_mayor_que_la_parcela(cliente: TestClient) -> None:
    m = preparar(cliente)
    errores = errores_de(
        registrar(cliente, tratamiento_valido(m, parcelas=[linea_parcela(m.parcela, 5)]))
    )
    assert errores["parcelas.0.superficieTratada"] == {
        "campo": "parcelas.0.superficieTratada",
        "mensaje": "La superficie tratada (5 ha) es mayor que la de la parcela (4,2 ha).",
        "req": "REQ-04",
    }


@pytest.mark.parametrize("superficie", [0, -1, 3.505, 0.004, 1e300])
def test_req04_superficie_no_valida_responde_422(cliente: TestClient, superficie: float) -> None:
    m = preparar(cliente)
    datos = tratamiento_valido(m, parcelas=[linea_parcela(m.parcela, superficie)])
    errores = errores_de(registrar(cliente, datos))
    assert errores["parcelas.0.superficieTratada"]["mensaje"] not in ("", GENERICO)


@pytest.mark.parametrize("cantidad", [0, -2, 0.0004, 1_000_000_000, 1e300])
def test_req04_cantidad_no_valida_responde_422(cliente: TestClient, cantidad: float) -> None:
    m = preparar(cliente)
    datos = tratamiento_valido(m, productos=[linea_producto(m.producto, cantidad)])
    errores = errores_de(registrar(cliente, datos))
    assert errores["productos.0.cantidad"]["mensaje"] not in ("", GENERICO)


@pytest.mark.parametrize("unidad", ["g", "l", "ml", ""])
def test_req04_unidad_no_valida_responde_422(cliente: TestClient, unidad: str) -> None:
    m = preparar(cliente)
    datos = tratamiento_valido(m, productos=[linea_producto(m.producto, 2, unidad)])
    errores = errores_de(registrar(cliente, datos))
    assert errores["productos.0.unidadMedida"]["mensaje"] not in ("", GENERICO)


def test_req04_fecha_posterior_a_hoy_responde_422(cliente: TestClient) -> None:
    m = preparar(cliente)
    errores = errores_de(registrar(cliente, tratamiento_valido(m, fecha="2026-03-16")))
    assert errores["fecha"]["mensaje"] == "La fecha no puede ser posterior a hoy."
    assert errores["fecha"]["req"] == "REQ-04"


@pytest.mark.parametrize(
    "cambios",
    [
        pytest.param({"problema": "x" * 201}, id="problema"),
        pytest.param({"problema": "Mildiu\u0000"}, id="problema-nulo"),
        pytest.param({"observaciones": "x" * 2001}, id="observaciones"),
        pytest.param({"observaciones": "a\u0000"}, id="observaciones-nulo"),
        pytest.param({"eficacia": "excelente"}, id="eficacia"),
        pytest.param({"aplicadorId": "x"}, id="aplicadorId"),
    ],
)
def test_req04_datos_no_validos_responden_422(cliente: TestClient, cambios: dict[str, Any]) -> None:
    m = preparar(cliente)
    errores = errores_de(registrar(cliente, tratamiento_valido(m, **cambios)))
    (campo,) = cambios
    assert errores[campo]["mensaje"] not in ("", GENERICO)


def test_req04_se_senalan_a_la_vez_todos_los_datos_incorrectos(cliente: TestClient) -> None:
    m = preparar(cliente)
    datos = tratamiento_valido(
        m,
        fecha="2026-03-16",
        parcelas=[linea_parcela(m.parcela, 5)],
        productos=[linea_producto(m.producto, 0)],
    )
    errores = errores_de(registrar(cliente, datos))
    assert set(errores) == {"fecha", "parcelas.0.superficieTratada", "productos.0.cantidad"}


def test_req03_parcela_o_producto_repetidos_responden_422(cliente: TestClient) -> None:
    m = preparar(cliente)
    datos = tratamiento_valido(
        m,
        parcelas=[linea_parcela(m.parcela, 1), linea_parcela(m.parcela, 2)],
        productos=[linea_producto(m.producto, 1), linea_producto(m.producto, 2)],
    )
    errores = errores_de(registrar(cliente, datos))
    assert set(errores) == {"parcelas.1.parcelaId", "productos.1.productoId"}


# --- Escenario 4: varias parcelas y varios productos en mezcla ---


def test_req03_escenario_4_dos_productos_sobre_dos_parcelas(cliente: TestClient) -> None:
    m = preparar(cliente)
    datos = tratamiento_valido(
        m,
        # En otro orden: la respuesta ordena las parcelas por su número de orden.
        parcelas=[linea_parcela(m.otra_parcela, 2), linea_parcela(m.parcela, 1.5)],
        productos=[
            linea_producto(m.producto, 2, "kg"),
            linea_producto(m.otro_producto, 1.5, "L"),
        ],
    )
    assert registrar(cliente, datos).status_code == 201
    t = cliente.get(f"/api/tratamientos/{datos['id']}").json()
    assert [(p["numeroOrden"], p["parcelaId"], p["superficieTratada"]) for p in t["parcelas"]] == [
        (1, m.parcela["id"], 1.5),
        (2, m.otra_parcela["id"], 2),
    ]
    assert {(p["productoId"], p["cantidad"], p["unidadMedida"]) for p in t["productos"]} == {
        (m.producto["id"], 2, "kg"),
        (m.otro_producto["id"], 1.5, "L"),
    }


# --- REQ-05: copia del cultivo ---


def test_req05_el_cultivo_se_guarda_como_copia(cliente: TestClient) -> None:
    m = preparar(cliente)
    datos = tratamiento_valido(m, parcelas=[linea_parcela(m.parcela, 3.5)])
    assert registrar(cliente, datos).status_code == 201

    cambiada = parcela_valida(cultivoVariedad="Tempranillo", superficie=1)
    assert cliente.put(f"/api/parcelas/{m.parcela['id']}", json=cambiada).status_code == 200

    linea = cliente.get(f"/api/tratamientos/{datos['id']}").json()["parcelas"][0]
    assert linea["cultivoVariedad"] == "Airén"
    assert linea["superficieTratada"] == 3.5


def test_req05_el_agricultor_puede_cambiar_el_cultivo_propuesto(cliente: TestClient) -> None:
    m = preparar(cliente)
    linea = linea_parcela(m.parcela, 1, cultivoEspecie="Triticum aestivum", cultivoVariedad="Cabal")
    respuesta = registrar(cliente, tratamiento_valido(m, parcelas=[linea]))
    assert respuesta.status_code == 201
    assert respuesta.json()["parcelas"][0]["cultivoEspecie"] == "Triticum aestivum"


# --- REQ-17 y REQ-20: elementos que no se pueden usar ---


@pytest.mark.parametrize(
    ("ruta", "atributo", "campo"),
    [
        ("parcelas", "parcela", "parcelas.0.parcelaId"),
        ("personas", "aplicador", "aplicadorId"),
        ("personas", "asesor", "asesorId"),
        ("equipos", "equipo", "equipoId"),
        ("productos", "producto", "productos.0.productoId"),
    ],
)
def test_req17_un_elemento_de_baja_no_se_puede_usar(
    cliente: TestClient, bd: Engine, ruta: str, atributo: str, campo: str
) -> None:
    m = preparar(cliente)
    assert dar_de_baja(cliente, ruta, getattr(m, atributo)["id"]).status_code == 200
    errores = errores_de(registrar(cliente, tratamiento_valido(m, asesorId=m.asesor["id"])))
    assert set(errores) == {campo}
    assert "baja" in errores[campo]["mensaje"]
    assert errores[campo]["req"] == "REQ-17"
    assert contar(bd, "tratamiento") == 0


def test_req17_la_baja_no_altera_los_tratamientos_registrados(cliente: TestClient) -> None:
    m = preparar(cliente)
    datos = tratamiento_valido(m)
    respuesta = registrar(cliente, datos)
    assert respuesta.status_code == 201, respuesta.text
    registrado = respuesta.json()
    assert dar_de_baja(cliente, "parcelas", m.parcela["id"]).status_code == 200
    assert dar_de_baja(cliente, "productos", m.producto["id"]).status_code == 200
    assert cliente.get(f"/api/tratamientos/{datos['id']}").json() == registrado


def test_req01_el_aplicador_no_puede_ser_un_asesor_ni_al_reves(cliente: TestClient) -> None:
    m = preparar(cliente)
    datos = tratamiento_valido(m, aplicadorId=m.asesor["id"], asesorId=m.aplicador["id"])
    errores = errores_de(registrar(cliente, datos))
    assert set(errores) == {"aplicadorId", "asesorId"}


def test_req20_los_datos_de_otra_explotacion_no_se_pueden_usar(
    cliente: TestClient, bd: Engine
) -> None:
    ajenos = preparar(cliente, "luis@example.com")
    preparar(cliente, "ana@example.com")
    errores = errores_de(
        registrar(cliente, tratamiento_valido(ajenos, asesorId=ajenos.asesor["id"]))
    )
    assert set(errores) == {
        "parcelas.0.parcelaId",
        "aplicadorId",
        "asesorId",
        "equipoId",
        "productos.0.productoId",
    }
    # No se revela nada de la otra explotación, tampoco la superficie de la parcela.
    assert all("ha)" not in e["mensaje"] for e in errores.values())
    assert contar(bd, "tratamiento") == 0


def test_req20_un_tratamiento_de_otra_explotacion_no_se_ve(cliente: TestClient) -> None:
    m = preparar(cliente, "luis@example.com")
    datos = tratamiento_valido(m)
    assert registrar(cliente, datos).status_code == 201
    entrar(cliente, "ana@example.com")
    assert cliente.get(f"/api/tratamientos/{datos['id']}").status_code == 404
    assert cliente.get(f"/api/tratamientos/{uuid.uuid4()}").status_code == 404


def test_req20_sin_sesion_responde_401(cliente: TestClient) -> None:
    assert registrar(cliente, {}).status_code == 401
    assert cliente.get(f"/api/tratamientos/{uuid.uuid4()}").status_code == 401


# --- Historial y fecha de registro ---


def test_req01_se_guarda_un_cambio_de_creacion_con_la_instantanea(
    cliente: TestClient, bd: Engine, reloj: RelojFijo
) -> None:
    m = preparar(cliente)
    datos = tratamiento_valido(m)
    assert registrar(cliente, datos).status_code == 201
    (cambio,) = consultar(bd, "SELECT * FROM cambio")
    assert str(cambio.tratamiento_id) == datos["id"]
    assert cambio.tipo == "creacion"
    assert (cambio.version_base, cambio.version_resultante) == (0, 1)
    assert cambio.datos_anteriores is None
    for campo in ("fecha", "problema", "aplicadorId", "equipoId", "parcelas", "productos"):
        assert cambio.datos_nuevos[campo] == datos[campo], campo
    assert cambio.realizado_en == datetime(2026, 3, 15, 10, 30, tzinfo=UTC)
    assert cambio.recibido_en == reloj.ahora()


@pytest.mark.parametrize(
    ("registrado_en", "fecha_registro"),
    [
        # 23:30 UTC del día 14 son las 00:30 del 15 en Madrid (UTC+1 en marzo).
        ("2026-03-14T23:30:00Z", date(2026, 3, 15)),
        ("2026-03-14T22:30:00Z", date(2026, 3, 14)),
        ("2026-03-15T10:30:00+01:00", date(2026, 3, 15)),
    ],
)
def test_req09_la_fecha_de_registro_es_la_de_registrado_en_en_madrid(
    cliente: TestClient, bd: Engine, registrado_en: str, fecha_registro: date
) -> None:
    m = preparar(cliente)
    datos = tratamiento_valido(m, fecha="2026-03-10", registradoEn=registrado_en)
    assert registrar(cliente, datos).status_code == 201
    (t,) = consultar(bd, "SELECT fecha_registro, recibido_en FROM tratamiento")
    assert t.fecha_registro == fecha_registro


@pytest.mark.parametrize(
    "registrado_en",
    [
        pytest.param("2026-03-15T11:05:01Z", id="futuro-fuera-de-la-tolerancia"),
        pytest.param("2026-03-14T22:59:00Z", id="anterior-a-la-fecha"),
    ],
)
def test_req09_registrado_en_futuro_o_anterior_a_la_fecha_responde_422(
    cliente: TestClient, bd: Engine, registrado_en: str
) -> None:
    m = preparar(cliente)
    errores = errores_de(registrar(cliente, tratamiento_valido(m, registradoEn=registrado_en)))
    assert set(errores) == {"registradoEn"}
    assert contar(bd, "tratamiento") == 0


# --- Tolerancia del reloj del dispositivo (T-85; R14) ---


def test_req06_registrado_en_5_minutos_por_delante_se_guarda_como_llega(
    cliente: TestClient, bd: Engine
) -> None:
    m = preparar(cliente)
    datos = tratamiento_valido(m, registradoEn="2026-03-15T11:05:00Z")  # el servidor: 11:00:00
    respuesta = registrar(cliente, datos)
    assert respuesta.status_code == 201, respuesta.text
    assert respuesta.json()["registradoEn"] == "2026-03-15T11:05:00Z"
    reintento = registrar(cliente, datos)
    assert reintento.status_code == 200, reintento.text
    (t,) = consultar(bd, "SELECT registrado_en FROM tratamiento")
    assert t.registrado_en == datetime(2026, 3, 15, 11, 5, tzinfo=UTC)
    (cambio,) = consultar(bd, "SELECT realizado_en FROM cambio")
    assert cambio.realizado_en == t.registrado_en


def test_req09_registrado_en_5_minutos_y_1_segundo_por_delante_responde_422(
    cliente: TestClient, bd: Engine
) -> None:
    m = preparar(cliente)
    datos = tratamiento_valido(m, registradoEn="2026-03-15T11:05:01Z")
    errores = errores_de(registrar(cliente, datos))
    assert set(errores) == {"registradoEn"}
    assert errores["registradoEn"]["req"] == "REQ-09"
    assert contar(bd, "tratamiento") == 0


def test_req09_un_reloj_adelantado_no_cambia_la_fecha_de_registro_al_dia_siguiente(
    cliente: TestClient, bd: Engine, reloj: RelojFijo
) -> None:
    m = preparar(cliente)
    reloj.fijar(datetime(2026, 3, 15, 22, 58, tzinfo=UTC))  # las 23:58 en Madrid
    datos = tratamiento_valido(m, registradoEn="2026-03-16T00:01:00+01:00")
    respuesta = registrar(cliente, datos)
    assert respuesta.status_code == 201, respuesta.text
    (t,) = consultar(bd, "SELECT registrado_en, fecha_registro FROM tratamiento")
    assert t.fecha_registro == HOY
    assert t.registrado_en == datetime(2026, 3, 15, 23, 1, tzinfo=UTC)


def test_req04_la_fecha_del_tratamiento_no_tiene_tolerancia(
    cliente: TestClient, bd: Engine, reloj: RelojFijo
) -> None:
    m = preparar(cliente)
    reloj.fijar(datetime(2026, 3, 15, 22, 58, tzinfo=UTC))
    datos = tratamiento_valido(m, fecha="2026-03-16", registradoEn="2026-03-16T00:01:00+01:00")
    errores = errores_de(registrar(cliente, datos))
    assert set(errores) == {"fecha"}
    assert errores["fecha"]["req"] == "REQ-04"
    assert contar(bd, "tratamiento") == 0


@pytest.mark.parametrize("ya_registrado", [False, True])
@pytest.mark.parametrize(
    "registrado_en",
    [
        "0001-01-01T00:00:00+14:00",  # en UTC sería anterior al año 1
        "9999-12-31T23:59:59Z",  # en Madrid sería posterior al año 9999
        "9999-12-31T23:59:59-12:00",
    ],
)
def test_req04_registrado_en_que_no_cabe_en_otra_zona_responde_422(
    cliente: TestClient, bd: Engine, registrado_en: str, ya_registrado: bool
) -> None:
    m = preparar(cliente)
    datos = tratamiento_valido(m)
    if ya_registrado:
        assert registrar(cliente, datos).status_code == 201
    errores = errores_de(registrar(cliente, datos | {"registradoEn": registrado_en}))
    assert set(errores) == {"registradoEn"}
    assert errores["registradoEn"]["mensaje"] not in ("", GENERICO)
    assert errores["registradoEn"]["req"] == "REQ-04"
    assert contar(bd, "tratamiento") == int(ya_registrado)


def test_req01_si_algo_falla_no_se_guarda_nada(cliente: TestClient, bd: Engine) -> None:
    """Todo en una transacción: ni tratamiento, ni líneas, ni historial a medias."""
    m = preparar(cliente)
    datos = tratamiento_valido(
        m, productos=[linea_producto(m.producto, 1), linea_producto({"id": str(uuid.uuid4())}, 1)]
    )
    assert set(errores_de(registrar(cliente, datos))) == {"productos.1.productoId"}
    for tabla in ("tratamiento", "tratamiento_parcela", "tratamiento_producto", "cambio"):
        assert contar(bd, tabla) == 0


# --- Cultivo y plaga del listado (T-205 de la 008; REQ-91) ---

MUESTRA_LISTADO = Path(__file__).resolve().parents[1] / "datos/productos/muestra_listado.json"


def test_req91_cultivo_y_plaga_del_listado_se_guardan_y_se_devuelven(cliente: TestClient) -> None:
    """REQ-91 (H4-1, H4-2): el código del cultivo de cada parcela y el de la plaga."""
    m = preparar(cliente)
    datos = tratamiento_valido(
        m,
        codigoPlaga=PLAGA_POLILLA_RACIMO,
        parcelas=[
            linea_parcela(m.parcela, 3.5, codigoCultivo=CULTIVO_VID_VINIFICACION),
            linea_parcela(m.otra_parcela, 1),
        ],
    )
    t = registrar(cliente, datos).json()
    assert t["codigoPlaga"] == PLAGA_POLILLA_RACIMO
    assert [p["codigoCultivo"] for p in t["parcelas"]] == [CULTIVO_VID_VINIFICACION, CULTIVO_VID]
    assert cliente.get(f"/api/tratamientos/{datos['id']}").json() == t
    (en_lista,) = cliente.get("/api/tratamientos").json()["elementos"]
    assert en_lista == t


def test_req91_la_plaga_otra_se_guarda_sin_codigo(cliente: TestClient) -> None:
    """REQ-91 (H4-2): «otra» es una plaga sin código; queda el texto del problema."""
    m = preparar(cliente)
    respuesta = registrar(cliente, tratamiento_valido(m, codigoPlaga=None, problema="Caracoles"))
    assert respuesta.status_code == 201, respuesta.text
    assert (respuesta.json()["codigoPlaga"], respuesta.json()["problema"]) == (None, "Caracoles")


def test_req91_cada_parcela_exige_el_cultivo_del_listado(cliente: TestClient, bd: Engine) -> None:
    """REQ-91: sin el código del cultivo, el registro se rechaza y no se guarda nada."""
    m = preparar(cliente)
    linea = linea_parcela(m.parcela, 3.5)
    del linea["codigoCultivo"]
    respuesta = registrar(cliente, tratamiento_valido(m, parcelas=[linea]))
    assert errores_de(respuesta)["parcelas.0.codigoCultivo"]["mensaje"] == "Falta este dato."
    nulo = linea_parcela(m.parcela, 3.5, codigoCultivo=None)
    assert "parcelas.0.codigoCultivo" in errores_de(
        registrar(cliente, tratamiento_valido(m, parcelas=[nulo]))
    )
    assert contar(bd, "tratamiento") == 0


def test_req91_un_cultivo_o_una_plaga_que_no_estan_en_el_listado_se_rechazan(
    cliente: TestClient, bd: Engine
) -> None:
    """REQ-91: un código desconocido da 422 con un mensaje llano en su campo."""
    m = preparar(cliente)
    datos = tratamiento_valido(
        m,
        codigoPlaga="99.99",
        parcelas=[
            linea_parcela(m.parcela, 3.5),
            linea_parcela(m.otra_parcela, 1, codigoCultivo="9999999999999999"),
        ],
    )
    errores = errores_de(registrar(cliente, datos))
    assert set(errores) == {"parcelas.1.codigoCultivo", "codigoPlaga"}
    assert "cultivo" in errores["parcelas.1.codigoCultivo"]["mensaje"]
    assert "plaga" in errores["codigoPlaga"]["mensaje"]
    assert errores["codigoPlaga"]["req"] == errores["parcelas.1.codigoCultivo"]["req"] == "REQ-91"
    assert contar(bd, "tratamiento") == 0


def test_req91_los_codigos_entran_en_la_instantanea_de_la_creacion(
    cliente: TestClient, bd: Engine
) -> None:
    """REQ-91, REQ-06: un reintento con otro cultivo u otra plaga no es el mismo registro (409)."""
    m = preparar(cliente)
    datos = tratamiento_valido(m)
    assert registrar(cliente, datos).status_code == 201
    (cambio,) = consultar(bd, "SELECT datos_nuevos FROM cambio")
    assert cambio.datos_nuevos["codigoPlaga"] == PLAGA_MILDIU_VID
    assert cambio.datos_nuevos["parcelas"][0]["codigoCultivo"] == CULTIVO_VID
    assert registrar(cliente, datos).status_code == 200
    otro_cultivo = datos | {
        "parcelas": [linea_parcela(m.parcela, 3.5, codigoCultivo=CULTIVO_VID_VINIFICACION)]
    }
    assert registrar(cliente, otro_cultivo).status_code == 409
    assert registrar(cliente, datos | {"codigoPlaga": PLAGA_POLILLA_RACIMO}).status_code == 409


def test_req91_un_codigo_que_usa_un_tratamiento_se_conserva_al_importar(
    cliente: TestClient, bd: Engine
) -> None:
    """REQ-91: un código que deja de aparecer en el listado nuevo se conserva si lo usa un
    tratamiento (los que no usa ninguno se borran: test_importar_productos)."""
    m = preparar(cliente)
    datos = tratamiento_valido(
        m,
        codigoPlaga=PLAGA_POLILLA_RACIMO,
        parcelas=[linea_parcela(m.parcela, 3.5, codigoCultivo=CULTIVO_VID_VINIFICACION)],
    )
    assert registrar(cliente, datos).status_code == 201
    listado = [
        p
        for p in leer_listado(MUESTRA_LISTADO)
        if all(
            CULTIVO_VID_VINIFICACION != u.codigo_cultivo and PLAGA_POLILLA_RACIMO != u.codigo_plaga
            for u in p.usos
        )
    ]
    importar(bd, listado, date(2026, 12, 7))
    cultivos = {f.codigo for f in consultar(bd, "SELECT codigo FROM cultivo_listado")}
    plagas = {f.codigo for f in consultar(bd, "SELECT codigo FROM plaga_listado")}
    assert CULTIVO_VID_VINIFICACION in cultivos
    assert PLAGA_POLILLA_RACIMO in plagas
    assert PLAGA_MILDIU_VID not in plagas  # del fixture, sin tratamientos que lo usen
