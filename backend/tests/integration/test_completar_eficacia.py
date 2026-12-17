"""Pruebas de completar la eficacia de un tratamiento guardado (T-217; REQ-93; research R90).

`PATCH /tratamientos/{id}` reducido: solo la eficacia, solo si el tratamiento no la tiene y con la
versión que tenía el dispositivo. Idempotente por `idOperacion` (R4 de la 001). Un 409 no
sobrescribe ni registra un conflicto: el conflicto completo de la 001 sigue en próximos pasos.
"""

import uuid
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

from tests.integration.test_parcelas import entrar, errores_de
from tests.integration.test_registrar_tratamiento import preparar, registrar, tratamiento_valido

pytestmark = pytest.mark.usefixtures("catalogo")


def completar(
    cliente: TestClient, tratamiento_id: str, eficacia: str = "buena", **cambios: Any
) -> Any:
    cuerpo = {"idOperacion": str(uuid.uuid4()), "versionBase": 1, "eficacia": eficacia} | cambios
    return cliente.patch(f"/api/tratamientos/{tratamiento_id}", json=cuerpo)


def guardado(cliente: TestClient, **cambios: Any) -> dict[str, Any]:
    """Un tratamiento sin eficacia guardado en una explotación nueva."""
    datos = tratamiento_valido(preparar(cliente), **cambios)
    assert registrar(cliente, datos).status_code == 201
    return datos


def cambios_de(bd: Engine, tratamiento_id: str) -> list[Any]:
    with bd.connect() as conexion:
        return list(
            conexion.execute(
                text(
                    "SELECT id, tipo, version_base, version_resultante, datos_anteriores, "
                    "datos_nuevos FROM cambio WHERE tratamiento_id = :t ORDER BY version_base"
                ),
                {"t": tratamiento_id},
            )
        )


def test_req93_guarda_la_eficacia_sube_la_version_y_lo_anota(
    cliente: TestClient, bd: Engine
) -> None:
    """REQ-93 (H1-12): guarda la eficacia, sube la versión y anota el cambio con su id."""
    datos = guardado(cliente)
    operacion = str(uuid.uuid4())
    respuesta = completar(cliente, datos["id"], "regular", idOperacion=operacion)
    assert respuesta.status_code == 200, respuesta.text
    assert respuesta.json()["eficacia"] == "regular"
    assert respuesta.json()["version"] == 2
    assert cliente.get(f"/api/tratamientos/{datos['id']}").json()["eficacia"] == "regular"

    creacion, correccion = cambios_de(bd, datos["id"])
    assert creacion.tipo == "creacion"
    assert (str(correccion.id), correccion.tipo) == (operacion, "correccion")
    assert (correccion.version_base, correccion.version_resultante) == (1, 2)
    assert correccion.datos_anteriores["eficacia"] is None
    assert correccion.datos_nuevos["eficacia"] == "regular"
    sin_eficacia = {k: v for k, v in correccion.datos_nuevos.items() if k != "eficacia"}
    assert sin_eficacia == {k: v for k, v in correccion.datos_anteriores.items() if k != "eficacia"}
    assert correccion.datos_anteriores == creacion.datos_nuevos


def test_req93_el_reintento_responde_200_sin_aplicarla_otra_vez(
    cliente: TestClient, bd: Engine
) -> None:
    """REQ-93 (R4): la misma operación otra vez da 200 y no crea otro cambio ni sube la versión."""
    datos = guardado(cliente)
    operacion = str(uuid.uuid4())
    assert completar(cliente, datos["id"], idOperacion=operacion).status_code == 200
    reintento = completar(cliente, datos["id"], idOperacion=operacion)
    assert reintento.status_code == 200, reintento.text
    assert reintento.json()["version"] == 2
    assert len(cambios_de(bd, datos["id"])) == 2


def test_req93_otro_campo_da_422_explicando_que_solo_se_completa_la_eficacia(
    cliente: TestClient,
) -> None:
    """REQ-93 (R90): cualquier otro campo da 422 con un mensaje llano."""
    datos = guardado(cliente)
    errores = errores_de(completar(cliente, datos["id"], fecha="2026-03-10"))
    assert "fecha" in errores
    assert "solo" in errores["fecha"]["mensaje"] and "eficacia" in errores["fecha"]["mensaje"]
    assert "eficacia" in errores_de(completar(cliente, datos["id"], "excelente"))
    assert cliente.get(f"/api/tratamientos/{datos['id']}").json()["eficacia"] is None


@pytest.mark.parametrize("falta", ["idOperacion", "versionBase", "eficacia"])
def test_req93_pide_la_operacion_la_version_y_la_eficacia(cliente: TestClient, falta: str) -> None:
    """REQ-93: los tres datos son obligatorios."""
    datos = guardado(cliente)
    cuerpo = {"idOperacion": str(uuid.uuid4()), "versionBase": 1, "eficacia": "buena"}
    del cuerpo[falta]
    assert falta in errores_de(cliente.patch(f"/api/tratamientos/{datos['id']}", json=cuerpo))


def test_req93_h1_13_si_ya_tiene_eficacia_da_409_sin_sobrescribir(
    cliente: TestClient, bd: Engine
) -> None:
    """REQ-93 (H1-13): completada desde otro dispositivo: 409, sin sobrescribir ni conflicto."""
    datos = guardado(cliente)
    assert completar(cliente, datos["id"], "buena").status_code == 200
    otra = completar(cliente, datos["id"], "mala", versionBase=2)
    assert otra.status_code == 409, otra.text
    assert otra.json()["mensaje"]
    tratamiento = cliente.get(f"/api/tratamientos/{datos['id']}").json()
    assert (tratamiento["eficacia"], tratamiento["version"]) == ("buena", 2)
    assert tratamiento["enConflicto"] is False
    assert len(cambios_de(bd, datos["id"])) == 2


def test_req93_con_otra_version_da_409_sin_sobrescribir(cliente: TestClient, bd: Engine) -> None:
    """REQ-93: si la versión ha cambiado, 409 aunque no tenga eficacia."""
    datos = guardado(cliente)
    respuesta = completar(cliente, datos["id"], versionBase=3)
    assert respuesta.status_code == 409, respuesta.text
    tratamiento = cliente.get(f"/api/tratamientos/{datos['id']}").json()
    assert (tratamiento["eficacia"], tratamiento["version"]) == (None, 1)
    assert len(cambios_de(bd, datos["id"])) == 1


def test_req93_otra_explotacion_da_404(cliente: TestClient) -> None:
    """REQ-93: un tratamiento de otra explotación, o que no existe, da 404."""
    datos = guardado(cliente)
    cliente.cookies.clear()
    entrar(cliente, "otra@example.com")
    assert completar(cliente, datos["id"]).status_code == 404
    assert completar(cliente, str(uuid.uuid4())).status_code == 404


def test_req93_sin_sesion_da_401(cliente: TestClient) -> None:
    assert completar(cliente, str(uuid.uuid4())).status_code == 401
