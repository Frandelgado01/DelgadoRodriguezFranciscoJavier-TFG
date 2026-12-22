"""Pruebas de la API de los avisos (T-215; REQ-80, REQ-86, REQ-87; research R80, R84 y R91).

Los avisos se calculan en cada petición con las reglas de T-214 y el listado importado; no se
guardan. El listado de prueba tiene la forma del del MAPA y se importa con la importación real
(`importar`), así que un listado nuevo cambia los avisos de un tratamiento ya guardado.
"""

import json
import uuid
from datetime import date
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

from cuaderno.avisos.servicio import CITAS
from cuaderno.servicios.productos_autorizados import importar, leer_listado
from tests.conftest import (
    CULTIVO_VID,
    CULTIVO_VID_VINIFICACION,
    PLAGA_MILDIU_VID,
    PLAGA_POLILLA_RACIMO,
)
from tests.integration.test_carga_corpus import _insertar_fragmento, _insertar_norma
from tests.integration.test_parcelas import entrar, errores_de
from tests.integration.test_registrar_tratamiento import (
    Maestros,
    linea_parcela,
    linea_producto,
    preparar,
    registrar,
    tratamiento_valido,
)

pytestmark = pytest.mark.usefixtures("catalogo")

FECHA_LISTADO = date(2026, 11, 23)
FRAGMENTOS = Path(__file__).resolve().parents[3] / "corpus" / "fragmentos.jsonl"

USO_MILDIU = {
    "CodigoCultivo": CULTIVO_VID,
    "Cultivo": "Vid",
    "CodigoAgente": PLAGA_MILDIU_VID,
    "Agente": "Mildiu de la vid, Plasmopara viticola",
    "Dosis_Min": 1.0,
    "Dosis_Max": 2.0,
    "Unidad Medida dosis": "Kg/ha",
    "Plazo Seguridad": "21",
    "Aplicaciones": "1-3",
    "IntervaloAplicaciones": "10 días",
    "CondicionamientoEspecifico": "Aplicar con tiempo seco.",
    "TipoUsuario": "",
    "Ambito": "",
    "SistemaCultivo": "",
}

# Solo en la vid de vinificación, que no cubre la «Vid» de los tratamientos de prueba; además
# deja la polilla en el catálogo, que la importación sustituye por las plagas de los usos.
USO_POLILLA = USO_MILDIU | {
    "CodigoCultivo": CULTIVO_VID_VINIFICACION,
    "Cultivo": "Vid de vinificación",
    "CodigoAgente": PLAGA_POLILLA_RACIMO,
    "Agente": "Polilla del racimo, Lobesia botrana",
}


def _producto_listado(**datos: Any) -> dict[str, Any]:
    return {
        "DATOSPRODUCTO": {
            "Num_Registro": "ES-00123",
            "Nombre": "NORDOX 75 WG",
            "Titular": "TITULAR, S.A.",
            "Formulado": "OXIDO CUPROSO 75% [WG] P/P",
            "Estado": "Vigente",
            "Fecha_Caducidad": "2030/12/31",
            "Fecha_Cancelacion": "",
            "Condicionamiento": "",
        }
        | datos,
        "USOS": [USO_MILDIU, USO_POLILLA],
    }


def importar_listado(bd: Engine, tmp_path: Path, fecha: date = FECHA_LISTADO, **datos: Any) -> None:
    """Importa un listado con el ES-00123 autorizado en vid contra el mildiu (2 kg/ha, 10 días)
    y en vid de vinificación contra la polilla."""
    ruta = tmp_path / f"listado-{fecha.isoformat()}.json"
    ruta.write_text(json.dumps({"Productos": [_producto_listado(**datos)]}), encoding="utf-8")
    importar(bd, leer_listado(ruta), fecha)


@pytest.fixture
def listado(catalogo: Engine, tmp_path: Path) -> Engine:
    """El listado de prueba importado después del catálogo mínimo, que actualiza."""
    importar_listado(catalogo, tmp_path)
    return catalogo


@pytest.fixture
def corpus(bd: Engine) -> Engine:
    """Los fragmentos que citan los avisos (R80), con su texto literal del corpus."""
    _insertar_norma(bd)
    _insertar_fragmento(
        bd,
        unidad="artículo 16",
        apartado="1",
        orden=35,
        titulo="Registro de los tratamientos fitosanitarios",
        texto=(
            "1. De conformidad con lo dispuesto en el artículo 67.1 del Reglamento (CE) n.º "
            "1107/2009, cada explotación agraria mantendrá actualizado el registro de tratamientos "
            "fitosanitarios con la información especificada en la Parte I del anexo III."
        ),
        fecha_vigencia=date(2025, 11, 23),
        url="https://www.boe.es/buscar/act.php?id=BOE-A-2012-11605#a16",
    )
    # La Parte II, de los usos no agrarios, también nombra la eficacia: no es la que se cita.
    for orden, apartado, texto in (
        (
            175,
            "Parte I. Cuaderno de explotación",
            "i. Kilogramos. o litros del producto fitosanitario utilizados en el tratamiento.\n"
            "j. Valoración de la eficacia del tratamiento.\nk. Otras observaciones pertinentes.",
        ),
        (
            180,
            "Parte II. Registro de Tratamientos",
            "i. Valoración de la eficacia del tratamiento.\nC. (Sin contenido)",
        ),
    ):
        _insertar_fragmento(
            bd,
            unidad="anexo III",
            apartado=apartado,
            orden=orden,
            titulo="Registros de los tratamientos fitosanitarios y de fertilización",
            texto=texto,
            fecha_vigencia=date(2025, 11, 23),
            url="https://www.boe.es/buscar/act.php?id=BOE-A-2012-11605#aniii",
        )
    _insertar_norma(
        bd,
        id="BOE-A-2022-23049",
        titulo_corto="RD 1049/2022",
        titulo="Real Decreto 1049/2022",
        url_oficial="https://www.boe.es/buscar/act.php?id=BOE-A-2022-23049",
        fecha_actualizacion=date(2023, 1, 1),
    )
    _insertar_fragmento(
        bd,
        norma_id="BOE-A-2022-23049",
        unidad="anexo I",
        orden=74,
        titulo="Requisitos legales de gestión",
        texto=(
            "Productos fitosanitarios. | RLG 7 | Reglamento (CE) n.º 1107/2009 | Artículo 55, "
            "frases primera y segunda, relativo a la correcta utilización de productos "
            "fitosanitarios, que incluirá la aplicación de los principios de buenas prácticas "
            "fitosanitarias y el cumplimiento de las condiciones establecidas en la autorización "
            "de comercialización de productos fitosanitario y especificadas en la etiqueta."
        ),
        fecha_vigencia=date(2023, 1, 1),
        url="https://www.boe.es/buscar/act.php?id=BOE-A-2022-23049#ai",
    )
    return bd


def comprobar(cliente: TestClient, datos: dict[str, Any]) -> Any:
    return cliente.post("/api/avisos/comprobar", json=datos)


def avisos_de(cliente: TestClient, tratamiento_id: str) -> list[dict[str, Any]]:
    respuesta = cliente.get(f"/api/tratamientos/{tratamiento_id}/avisos")
    assert respuesta.status_code == 200, respuesta.text
    assert respuesta.json()["tratamientoId"] == tratamiento_id
    avisos: list[dict[str, Any]] = respuesta.json()["avisos"]
    return avisos


def tipos(avisos: list[dict[str, Any]]) -> list[str]:
    return [a["tipo"] for a in avisos]


def con_eficacia(m: Maestros, **cambios: Any) -> dict[str, Any]:
    """Escenario 1 de la 001 con la eficacia anotada: 2 kg en 3,5 ha, sin avisos."""
    return tratamiento_valido(m, eficacia="buena") | cambios


# --- Comprobar un borrador (R84) ---


@pytest.mark.usefixtures("listado")
def test_req80_comprobar_devuelve_los_avisos_sin_guardar_ni_contar(cliente: TestClient) -> None:
    """REQ-80: el borrador se comprueba sin guardarse y sin contar para el límite de la 002."""
    m = preparar(cliente)
    datos = tratamiento_valido(m, productos=[linea_producto(m.producto, 10)])
    respuesta = comprobar(cliente, datos)
    assert respuesta.status_code == 200, respuesta.text
    assert tipos(respuesta.json()["avisos"]) == ["dosis_superior", "falta_eficacia"]
    assert cliente.get("/api/tratamientos").json()["total"] == 0
    assert cliente.get("/api/consultas/limite").json()["usadas"] == 0


@pytest.mark.usefixtures("listado")
def test_req80_comprobar_sin_avisos_y_sin_id(cliente: TestClient) -> None:
    """REQ-80 (H1-1): un borrador correcto da una lista vacía; el id y registradoEn sobran."""
    m = preparar(cliente)
    datos = con_eficacia(m)
    del datos["id"], datos["registradoEn"]
    respuesta = comprobar(cliente, datos)
    assert respuesta.status_code == 200, respuesta.text
    assert respuesta.json() == {"avisos": []}


@pytest.mark.usefixtures("listado")
def test_req80_comprobar_con_datos_que_no_cumplen_la_001_da_422(cliente: TestClient) -> None:
    """REQ-80: con datos que no cumplen REQ-02 o REQ-04 responde 422 como el registro."""
    m = preparar(cliente)
    futuro = con_eficacia(m, fecha="2026-03-16")
    assert "fecha" in errores_de(comprobar(cliente, futuro))
    sin_superficie = con_eficacia(m, parcelas=[linea_parcela(m.parcela, 9)])
    assert "parcelas.0.superficieTratada" in errores_de(comprobar(cliente, sin_superficie))


def test_req80_comprobar_pide_sesion(cliente: TestClient) -> None:
    """REQ-80: sin sesión, 401."""
    assert comprobar(cliente, {}).status_code == 401


# --- Avisos de un tratamiento guardado y de la explotación ---


@pytest.mark.usefixtures("listado")
def test_req80_avisos_de_un_tratamiento_guardado(cliente: TestClient) -> None:
    """REQ-80: los del borrador y los del tratamiento guardado son los mismos, salvo el consejo:
    solo el borrador se puede corregir (REQ-87)."""
    m = preparar(cliente)
    datos = tratamiento_valido(m, codigoPlaga=PLAGA_POLILLA_RACIMO)
    esperados = comprobar(cliente, datos).json()["avisos"]
    assert registrar(cliente, datos).status_code == 201
    avisos = avisos_de(cliente, datos["id"])
    assert "corrige el tratamiento" in esperados[0]["queHacer"]
    assert "corrige el tratamiento" not in avisos[0]["queHacer"]
    assert cliente.get("/api/avisos").json()[0]["avisos"] == avisos
    assert [a | {"queHacer": ""} for a in avisos] == [a | {"queHacer": ""} for a in esperados]
    assert tipos(avisos) == ["plaga_no_autorizada", "falta_eficacia"]
    assert avisos[0]["parcelaId"] == m.parcela["id"]
    assert avisos[0]["gravedad"] == "posible_incumplimiento"
    assert avisos[0]["mensaje"] and avisos[0]["queHacer"]


@pytest.mark.usefixtures("listado")
def test_req85_el_intervalo_usa_los_tratamientos_guardados(cliente: TestClient) -> None:
    """REQ-85 (H1-8): otro tratamiento con el mismo producto en la parcela 6 días antes."""
    m = preparar(cliente)
    anterior = con_eficacia(m, fecha="2026-03-09")
    assert registrar(cliente, anterior).status_code == 201
    datos = con_eficacia(m)
    assert tipos(comprobar(cliente, datos).json()["avisos"]) == ["intervalo_menor"]
    assert registrar(cliente, datos).status_code == 201
    # También en el anterior, porque el intervalo se mira antes y después.
    assert tipos(avisos_de(cliente, anterior["id"])) == ["intervalo_menor"]


@pytest.mark.usefixtures("listado")
def test_req80_lista_de_la_explotacion_por_tratamiento(cliente: TestClient) -> None:
    """REQ-80 (H1-11): los tratamientos con avisos, cada uno con los suyos; sin avisos no salen."""
    m = preparar(cliente)
    con_avisos = tratamiento_valido(m)
    sin_avisos = con_eficacia(m, parcelas=[linea_parcela(m.otra_parcela, 1)])
    assert registrar(cliente, con_avisos).status_code == 201
    assert registrar(cliente, sin_avisos).status_code == 201
    lista = cliente.get("/api/avisos").json()
    assert [(t["tratamientoId"], tipos(t["avisos"])) for t in lista] == [
        (con_avisos["id"], ["falta_eficacia"])
    ]


@pytest.mark.usefixtures("listado")
def test_req80_otra_explotacion_no_ve_los_avisos(cliente: TestClient) -> None:
    """REQ-80: los avisos de otra explotación dan 404 y no salen en su lista."""
    m = preparar(cliente)
    datos = tratamiento_valido(m)
    assert registrar(cliente, datos).status_code == 201
    cliente.cookies.clear()
    entrar(cliente, "otra@example.com")
    assert cliente.get(f"/api/tratamientos/{datos['id']}/avisos").status_code == 404
    assert cliente.get(f"/api/tratamientos/{uuid.uuid4()}/avisos").status_code == 404
    assert cliente.get("/api/avisos").json() == []


# --- Fuentes (REQ-87; H2-1 y H2-2) ---


@pytest.mark.usefixtures("listado", "corpus")
def test_req87_h2_1_la_fuente_es_el_uso_literal_con_la_fecha_del_listado(
    cliente: TestClient,
) -> None:
    """REQ-87 (H2-1): la fila del uso tal como en el listado, con su fecha, y el RLG 7."""
    m = preparar(cliente)
    datos = con_eficacia(m, productos=[linea_producto(m.producto, 10)])
    [aviso] = comprobar(cliente, datos).json()["avisos"]
    assert aviso["tipo"] == "dosis_superior"
    assert aviso["fechaListado"] == "2026-11-23"
    uso, norma = aviso["fuentes"]
    assert uso == {
        "tipo": "uso",
        "numeroRegistro": "ES-00123",
        "producto": "NORDOX 75 WG",
        "estado": "Vigente",
        "fechaListado": "2026-11-23",
        "cultivo": "Vid",
        "plaga": "Mildiu de la vid, Plasmopara viticola",
        "dosisMin": 1.0,
        "dosisMax": 2.0,
        "unidadDosis": "Kg/ha",
        "aplicaciones": "1-3",
        "intervalo": "10 días",
        "condicionamiento": "Aplicar con tiempo seco.",
    }
    assert norma["tipo"] == "norma"
    cita = norma["cita"]
    assert (cita["norma"], cita["unidad"]) == ("RD 1049/2022", "anexo I")
    assert cita["extracto"] in cita["texto"] and "RLG 7" in cita["texto"]
    # Se resalta la parte que justifica el aviso, literal, con la errata del BOE («fitosanitario»).
    assert cita["extracto"] == (
        "el cumplimiento de las condiciones establecidas en la autorización de comercialización de "
        "productos fitosanitario y especificadas en la etiqueta"
    )
    assert cita["fechaActualizacion"] == "2023-01-01"
    assert cita["urlOficial"] == "https://www.boe.es/buscar/act.php?id=BOE-A-2022-23049#ai"


@pytest.mark.usefixtures("listado", "corpus")
@pytest.mark.parametrize(
    ("fecha", "tipo"), [("2026-03-15", "falta_eficacia"), ("2026-02-01", "eficacia_vencida")]
)
def test_req81_req87_h2_2_la_eficacia_cita_el_plazo_y_el_anexo_que_la_nombra(
    cliente: TestClient, fecha: str, tipo: str
) -> None:
    """REQ-81, REQ-87 (H2-2): el art. 16 y la Parte I del anexo III, sin listado."""
    m = preparar(cliente)
    [aviso] = comprobar(cliente, tratamiento_valido(m, fecha=fecha)).json()["avisos"]
    assert aviso["tipo"] == tipo
    assert aviso["fechaListado"] is None
    plazo, anexo = (f["cita"] for f in aviso["fuentes"])
    assert (plazo["norma"], plazo["unidad"], plazo["apartado"]) == (
        "RD 1311/2012",
        "artículo 16",
        "1",
    )
    assert plazo["extracto"] in plazo["texto"]
    assert (anexo["norma"], anexo["unidad"], anexo["apartado"]) == (
        "RD 1311/2012",
        "anexo III",
        "Parte I. Cuaderno de explotación",
    )
    assert anexo["extracto"] == "j. Valoración de la eficacia del tratamiento."
    assert anexo["extracto"] in anexo["texto"].splitlines()


@pytest.mark.parametrize("clave", sorted(CITAS))
def test_req87_lo_resaltado_esta_literal_en_el_corpus(clave: str) -> None:
    """REQ-87 (SC-803): cada extracto está, una sola vez, en el corpus versionado."""
    donde = CITAS[clave]
    lineas = FRAGMENTOS.read_text(encoding="utf-8").splitlines()
    textos = [
        f["texto"]
        for f in map(json.loads, lineas)
        if (f["norma_id"], f["unidad"]) == (donde.norma_id, donde.unidad)
    ]
    assert sum(t.count(donde.extracto) for t in textos) == 1


@pytest.mark.usefixtures("listado")
def test_req87_sin_corpus_el_aviso_sale_solo_con_la_fuente_del_listado(
    cliente: TestClient,
) -> None:
    """REQ-87 (T-216): si los fragmentos no están cargados, solo la fuente del listado."""
    m = preparar(cliente)
    datos = con_eficacia(m, productos=[linea_producto(m.producto, 10)])
    [aviso] = comprobar(cliente, datos).json()["avisos"]
    assert [f["tipo"] for f in aviso["fuentes"]] == ["uso"]


# --- Recalcular (Supuestos; R91) ---


@pytest.mark.usefixtures("listado")
def test_req80_corregir_la_causa_hace_desaparecer_el_aviso(cliente: TestClient, bd: Engine) -> None:
    """REQ-80: los avisos no se guardan: con la eficacia anotada, el aviso ya no sale."""
    m = preparar(cliente)
    datos = tratamiento_valido(m)
    assert registrar(cliente, datos).status_code == 201
    assert tipos(avisos_de(cliente, datos["id"])) == ["falta_eficacia"]
    with bd.begin() as conexion:
        conexion.execute(
            text("UPDATE tratamiento SET eficacia = 'buena' WHERE id = :id"), {"id": datos["id"]}
        )
    assert avisos_de(cliente, datos["id"]) == []


def test_req91_un_listado_nuevo_cambia_los_avisos_y_su_fecha(
    cliente: TestClient, bd: Engine, tmp_path: Path
) -> None:
    """R91: tras importar un listado que cancela el producto, el aviso sale con la fecha nueva."""
    importar_listado(bd, tmp_path)
    m = preparar(cliente)
    datos = con_eficacia(m, productos=[linea_producto(m.producto, 10)])
    assert registrar(cliente, datos).status_code == 201
    [antes] = avisos_de(cliente, datos["id"])
    assert (antes["tipo"], antes["fechaListado"]) == ("dosis_superior", "2026-11-23")

    importar_listado(
        bd, tmp_path, date(2026, 12, 21), Estado="Cancelado", Fecha_Cancelacion="2026/03/01"
    )
    despues = avisos_de(cliente, datos["id"])
    assert [(a["tipo"], a["fechaListado"]) for a in despues] == [
        ("producto_cancelado", "2026-12-21"),
        ("dosis_superior", "2026-12-21"),
    ]


def test_req80_sin_listado_importado_solo_avisa_de_la_eficacia(cliente: TestClient) -> None:
    """REQ-80: sin listado no se puede comprobar el producto; no dice que no figura."""
    m = preparar(cliente)
    assert tipos(comprobar(cliente, tratamiento_valido(m)).json()["avisos"]) == ["falta_eficacia"]


@pytest.mark.usefixtures("listado")
def test_req82_producto_que_no_figura_en_el_listado(cliente: TestClient) -> None:
    """REQ-82 (H1-5): el otro producto de la explotación (ES-00456) no está en el listado."""
    m = preparar(cliente)
    datos = con_eficacia(m, productos=[linea_producto(m.otro_producto, 1)])
    [aviso] = comprobar(cliente, datos).json()["avisos"]
    assert (aviso["tipo"], aviso["fechaListado"]) == ("producto_no_figura", "2026-11-23")
