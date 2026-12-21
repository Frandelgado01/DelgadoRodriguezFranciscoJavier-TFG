"""Preguntar al asistente desde un aviso (T-226 de la 008; REQ-88; research R86; SC-804).

Con los dobles de la 002: el codificador falso y un cliente de Claude falso que guarda la petición.
Ninguna prueba llama a la API de Claude. El listado y el corpus son los de las pruebas de avisos.
"""

import json
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any, get_args

import anthropic
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

from cuaderno.api.consultas import obtener_cliente_claude, obtener_codificador
from cuaderno.avisos.pregunta import (
    LO_DEMUESTRA,
    MAXIMO_USOS,
    MENSAJE_SIN_EXPLICACION,
    ProductoPreguntado,
    fragmentos_de_usos,
    valores_admitidos,
)
from cuaderno.avisos.reglas import FuenteListado, UsoListado
from cuaderno.consultas.codificador import CodificadorFalso
from cuaderno.consultas.generar import INSTRUCCION
from cuaderno.esquemas.aviso import TipoPreguntable
from cuaderno.main import api
from cuaderno.servicios.productos_autorizados import importar, leer_listado
from tests.conftest import PLAGA_POLILLA_RACIMO
from tests.integration.test_api_consultas import (
    ClaudeFalso,
    _cita,
    _error_http,
    _fijo,
    _mensaje,
)
from tests.integration.test_avisos import (  # noqa: F401  (fixtures)
    _producto_listado,
    corpus,
    importar_listado,
    listado,
)
from tests.integration.test_parcelas import entrar
from tests.integration.test_registrar_tratamiento import (
    Maestros,
    linea_parcela,
    linea_producto,
    preparar,
    registrar,
    tratamiento_valido,
)

pytestmark = pytest.mark.usefixtures("catalogo", "listado", "corpus")

RUTA = "/api/avisos/pregunta"
USO = "Listado del MAPA, uso autorizado de NORDOX 75 WG (nº ES-00123)"
RLG7 = "RD 1049/2022, anexo I"


def explica_la_dosis(peticion: dict[str, Any]) -> Any:
    """Respuesta que cita la fila del uso."""
    return _mensaje(
        [
            {"type": "text", "text": "ESTADO: RESPONDIDA\nEl listado fija un tope para este uso: "},
            {
                "type": "text",
                "text": "la dosis máxima es de 2 Kg/ha",
                "citations": [_cita(peticion, USO, "Dosis máxima: 2 Kg/ha")],
            },
            {"type": "text", "text": ". Consulta la etiqueta o a tu asesor."},
        ]
    )


@dataclass
class Entorno:
    cliente: TestClient
    claude: ClaudeFalso
    m: Maestros

    def guardar(self, **cambios: Any) -> str:
        datos = tratamiento_valido(self.m, eficacia="buena") | cambios
        respuesta = registrar(self.cliente, datos)
        assert respuesta.status_code == 201, respuesta.text
        return str(datos["id"])

    def con_dosis_alta(self, **cambios: Any) -> str:
        """10 kg en 3,5 ha: 2,86 kg/ha, con una máxima de 2 kg/ha."""
        return self.guardar(productos=[linea_producto(self.m.producto, 10)], **cambios)

    def preguntar(self, tratamiento_id: str, tipo: str = "dosis_superior", **cambios: Any) -> Any:
        """Pregunta por el aviso tal como lo da la API, como hace la PWA."""
        avisos = self.cliente.get(f"/api/tratamientos/{tratamiento_id}/avisos").json()["avisos"]
        aviso = next((a for a in avisos if a["tipo"] == tipo), {})
        datos = {
            "tratamientoId": tratamiento_id,
            "tipo": tipo,
            "parcelaId": aviso.get("parcelaId"),
            "numeroRegistro": aviso.get("numeroRegistro"),
        }
        return self.cliente.post(RUTA, json=datos | cambios)

    def usadas(self) -> int:
        return int(self.cliente.get("/api/consultas/limite").json()["usadas"])

    def enviado(self) -> tuple[list[dict[str, Any]], str]:
        """Los bloques citables y la pregunta de la única petición."""
        (peticion,) = self.claude.peticiones
        *resultados, pregunta = peticion["messages"][0]["content"]
        return resultados, pregunta["text"]


@pytest.fixture
def entorno(cliente: TestClient) -> Entorno:
    claude = ClaudeFalso(explica_la_dosis)
    api.dependency_overrides[obtener_codificador] = CodificadorFalso
    api.dependency_overrides[obtener_cliente_claude] = lambda: claude
    return Entorno(cliente, claude, preparar(cliente))


# --- Respuesta con sus fuentes (H2-3) ---


def test_req88_h2_3_responde_citando_la_fila_del_uso(entorno: Entorno) -> None:
    """REQ-88 (H2-3): la cita es la fila del listado, con su fecha, como una cita de la 002."""
    respuesta = entorno.preguntar(entorno.con_dosis_alta())
    assert respuesta.status_code == 200, respuesta.text
    datos = respuesta.json()
    assert datos["estado"] == "respondida"
    [cita] = datos["citas"]
    assert (cita["norma"], cita["unidad"], cita["apartado"]) == (
        "Listado del MAPA",
        "uso autorizado de NORDOX 75 WG (nº ES-00123)",
        None,
    )
    assert cita["extracto"] == "Dosis máxima: 2 Kg/ha"
    assert cita["texto"].splitlines() == [
        "Producto: NORDOX 75 WG (nº ES-00123)",
        "Estado: Vigente",
        "Cultivo: Vid",
        "Plaga: Mildiu de la vid, Plasmopara viticola",
        "Dosis mínima: 1 Kg/ha",
        "Dosis máxima: 2 Kg/ha",
        "Aplicaciones: 1-3",
        "Intervalo entre aplicaciones: 10 días",
    ]
    assert cita["fechaActualizacion"] == "2026-11-23"
    assert cita["organismo"] == "Ministerio de Agricultura, Pesca y Alimentación"
    assert cita["urlOficial"].startswith("https://servicio.mapa.gob.es/")
    assert datos["restantes"] == 19


def test_req88_la_peticion_lleva_solo_las_fuentes_del_aviso(entorno: Entorno) -> None:
    """REQ-88 (R86): el uso y el RLG 7, citables, sin nada más del corpus."""
    entorno.preguntar(entorno.con_dosis_alta())
    resultados, _ = entorno.enviado()
    assert [r["title"] for r in resultados] == [USO, RLG7]
    assert all(r["citations"] == {"enabled": True} for r in resultados)


def test_req88_no_hace_falta_el_modelo_de_busqueda(entorno: Entorno) -> None:
    """REQ-88 (R86): sin búsqueda, se puede preguntar aunque no esté cargado; la 002, no."""
    api.dependency_overrides[obtener_codificador] = lambda: None
    assert entorno.preguntar(entorno.con_dosis_alta()).status_code == 200
    assert entorno.cliente.post("/api/consultas", json={"pregunta": "¿Y?"}).status_code == 503


def cita_el_uso_y_el_rlg7(peticion: dict[str, Any]) -> Any:
    textos = {
        b["title"]: [p["text"] for p in b["content"]]
        for b in peticion["messages"][0]["content"]
        if b["type"] == "search_result"
    }
    return _mensaje(
        [
            {"type": "text", "text": "ESTADO: RESPONDIDA\n"},
            {
                "type": "text",
                "text": "El tope del listado",
                "citations": [_cita(peticion, USO, "Dosis máxima: 2 Kg/ha")],
            },
            {
                "type": "text",
                "text": " y la autorización",
                "citations": [_cita(peticion, RLG7, textos[RLG7][0])],
            },
        ]
    )


@pytest.mark.parametrize(
    "respuesta",
    [cita_el_uso_y_el_rlg7, explica_la_dosis, _fijo("ESTADO: SIN_RESPALDO")],
    ids=["las_dos", "solo_listado", "sin_citas"],
)
def test_req88_la_fecha_del_listado_va_aparte_de_la_de_la_normativa(
    entorno: Entorno, respuesta: Callable[[dict[str, Any]], Any]
) -> None:
    """REQ-88 (REQ-33 de la 002): los textos del BOE no llevan la fecha del listado."""
    entorno.claude.respuesta = respuesta
    aviso = entorno.preguntar(entorno.con_dosis_alta()).json()["aviso"]
    assert aviso.endswith(
        "Fuente de los textos: Agencia Estatal Boletín Oficial del Estado (actualizados el "
        "01/01/2023). Listado del MAPA: Ministerio de Agricultura, Pesca y Alimentación, "
        "del 23/11/2026."
    )


def test_req88_sin_el_listado_entre_las_fuentes_no_se_nombra(entorno: Entorno) -> None:
    entorno.claude.respuesta = _fijo("ESTADO: SIN_RESPALDO")
    aviso = entorno.preguntar(entorno.guardar(eficacia=None), "falta_eficacia").json()["aviso"]
    assert "Boletín Oficial del Estado" in aviso and "MAPA" not in aviso


def test_req88_la_pregunta_dice_que_esta_guardado_y_pide_solo_ese_aviso(entorno: Entorno) -> None:
    """REQ-88: sin proponer corregir un tratamiento guardado, que la aplicación no permite."""
    assert entorno.preguntar(entorno.con_dosis_alta()).status_code == 200
    _, pregunta = entorno.enviado()
    assert "ya está realizado y guardado, y no se puede modificar en el cuaderno." in pregunta
    assert "Explica solo por qué sale este aviso" in pregunta
    assert "1049/2022" not in pregunta and "Listado del MAPA" not in pregunta
    assert "qué puedo hacer" not in pregunta
    assert "eficacia" not in pregunta


def test_req88_pide_citar_la_linea_que_demuestra_el_aviso(entorno: Entorno) -> None:
    """REQ-88: la dosis máxima está en la fuente que se envía."""
    assert entorno.preguntar(entorno.con_dosis_alta()).status_code == 200
    resultados, pregunta = entorno.enviado()
    assert pregunta.count("Cita la línea de la fuente que lo demuestra: la dosis máxima.") == 1
    assert "Dosis máxima: 2 Kg/ha" in [p["text"] for p in resultados[0]["content"]]


def test_req88_cada_tipo_por_el_que_se_pregunta_tiene_su_linea() -> None:
    """REQ-88: ni falta ninguno ni sobra; la eficacia, el plazo."""
    assert set(LO_DEMUESTRA) == set(get_args(TipoPreguntable))
    assert {t: LO_DEMUESTRA[t] for t in ("cultivo_no_autorizado", "plaga_no_autorizada")} == {
        "cultivo_no_autorizado": "el cultivo",
        "plaga_no_autorizada": "la plaga",
    }
    assert LO_DEMUESTRA["intervalo_menor"] == "el intervalo entre aplicaciones"
    assert LO_DEMUESTRA["producto_cancelado"] == "la fecha de cancelación"
    assert LO_DEMUESTRA["producto_caducado"] == "la fecha de caducidad"
    assert LO_DEMUESTRA["falta_eficacia"] == LO_DEMUESTRA["eficacia_vencida"]
    assert "plazo" in LO_DEMUESTRA["falta_eficacia"]


@pytest.mark.parametrize(
    ("fecha", "tipo"), [("2026-03-15", "falta_eficacia"), ("2026-02-01", "eficacia_vencida")]
)
def test_req88_en_el_de_la_eficacia_dice_que_se_puede_anotar(
    entorno: Entorno, fecha: str, tipo: str
) -> None:
    """REQ-88 (REQ-93): la eficacia es lo único que se puede completar."""
    entorno.claude.respuesta = _fijo("ESTADO: SIN_RESPALDO")
    assert entorno.preguntar(entorno.guardar(eficacia=None, fecha=fecha), tipo).status_code == 200
    _, pregunta = entorno.enviado()
    assert "ya está realizado y guardado, y no se puede modificar en el cuaderno" in pregunta
    assert "salvo para anotar la eficacia que falta" in pregunta


def test_req88_el_condicionamiento_no_se_envia_y_se_ve_en_la_fuente(entorno: Entorno) -> None:
    """REQ-88: la IA no revisa las condiciones de texto libre (historia 3, retirada); el literal
    sigue en la fuente del aviso (REQ-87)."""
    tratamiento_id = entorno.con_dosis_alta()
    assert entorno.preguntar(tratamiento_id).status_code == 200
    (peticion,) = entorno.claude.peticiones
    enviado = json.dumps(peticion, ensure_ascii=False)
    assert "Condicionamiento" not in enviado and "Aplicar con tiempo seco" not in enviado
    [aviso] = entorno.cliente.get(f"/api/tratamientos/{tratamiento_id}/avisos").json()["avisos"]
    assert aviso["fuentes"][0]["condicionamiento"] == "Aplicar con tiempo seco."


def test_req88_el_aviso_de_la_eficacia_lleva_sus_dos_fuentes(entorno: Entorno) -> None:
    """REQ-88: sin usos del listado, las fuentes del aviso son de la norma."""
    entorno.claude.respuesta = _fijo("ESTADO: SIN_RESPALDO")
    respuesta = entorno.preguntar(entorno.guardar(eficacia=None), "falta_eficacia")
    assert respuesta.status_code == 200, respuesta.text
    resultados, pregunta = entorno.enviado()
    assert [r["title"] for r in resultados] == [
        "RD 1311/2012, artículo 16, apartado 1",
        "RD 1311/2012, anexo III, apartado Parte I. Cuaderno de explotación",
    ]
    assert "NORDOX" in pregunta or "ES-00123" in pregunta


@pytest.mark.parametrize(
    ("campo", "tipo", "linea", "otra"),
    [
        (
            "Fecha_Cancelacion",
            "producto_cancelado",
            "Fecha de cancelación: 01/03/2026",
            "caducidad",
        ),
        ("Fecha_Caducidad", "producto_caducado", "Fecha de caducidad: 01/03/2026", "cancelación"),
    ],
)
def test_req88_la_fuente_del_producto_lleva_la_fecha_que_causa_el_aviso(
    entorno: Entorno, bd: Engine, tmp_path: Path, campo: str, tipo: str, linea: str, otra: str
) -> None:
    """REQ-88 (REQ-82): la fecha del listado, como una línea citable de la fuente."""
    importar_listado(bd, tmp_path, date(2026, 11, 24), **{campo: "2026/03/01"})
    entorno.claude.respuesta = _fijo("ESTADO: SIN_RESPALDO")
    assert entorno.preguntar(entorno.guardar(), tipo).status_code == 200
    lineas = [p["text"] for p in entorno.enviado()[0][0]["content"]]
    assert linea in lineas
    assert not any(otra in x for x in lineas)


# --- Solo salen los datos permitidos (H2-4; SC-804) ---


def test_req88_sc804_solo_salen_los_datos_permitidos(entorno: Entorno) -> None:
    """REQ-88 (H2-4; SC-804): producto, cultivo, plaga, fecha, dosis y aviso; ni nombres, ni
    correo, ni identificadores, ni los textos libres del agricultor."""
    m = entorno.m
    tratamiento_id = entorno.con_dosis_alta(
        problema="Mildiu en la finca de Pedro Sánchez",
        observaciones="Avisar a ana@example.com",
        asesorId=m.asesor["id"],
    )
    assert entorno.preguntar(tratamiento_id).status_code == 200
    _, pregunta = entorno.enviado()
    for dato in (
        "NORDOX 75 WG",
        "ES-00123",
        "2,86 kg/ha",
        "Vid",
        "Mildiu de la vid, Plasmopara viticola",
        "15/03/2026",
        "mayor que la máxima autorizada",
    ):
        assert dato in pregunta

    (peticion,) = entorno.claude.peticiones
    enviado = json.dumps(peticion, ensure_ascii=False, default=str)
    prohibidos = [
        "ana@example.com",
        "Pedro Sánchez",
        tratamiento_id,
        *(p[c] for p in (m.parcela, m.otra_parcela) for c in ("id", "nombre")),
        *(p[c] for p in (m.aplicador, m.asesor) for c in ("id", "nombre", "numeroCarne")),
        m.equipo["id"],
        m.producto["id"],
    ]
    for dato in prohibidos:
        assert dato and dato not in enviado
    assert peticion["system"] == INSTRUCCION
    assert set(peticion) == {"model", "max_tokens", "system", "messages", "output_config"}


def test_req88_la_plaga_escrita_a_mano_no_sale(entorno: Entorno) -> None:
    """REQ-88 (SC-804): con «otra» se dice que no es del listado, sin el texto del agricultor."""
    tratamiento_id = entorno.con_dosis_alta(codigoPlaga=None, problema="Bicho de la Viña Grande")
    assert entorno.preguntar(tratamiento_id).status_code == 200
    (peticion,) = entorno.claude.peticiones
    assert "Viña Grande" not in json.dumps(peticion, ensure_ascii=False)
    assert "Plaga: otra, que no está en el listado" in entorno.enviado()[1]


# --- El aviso por el que se pregunta ---


def test_req88_pregunta_por_el_aviso_de_su_parcela(entorno: Entorno) -> None:
    """REQ-88: con un aviso de parcela, el que se envía es el suyo."""
    tratamiento_id = entorno.guardar(codigoPlaga=PLAGA_POLILLA_RACIMO)
    assert entorno.preguntar(tratamiento_id, "plaga_no_autorizada").status_code == 200
    assert "no figura autorizado contra esta plaga" in entorno.enviado()[1]


def test_req88_dos_avisos_del_mismo_tipo_se_distinguen_por_el_producto(
    entorno: Entorno, bd: Engine, tmp_path: Path
) -> None:
    """REQ-88: cada producto cancelado tiene su aviso; se pregunta por el elegido."""
    cancelados = [
        _producto_listado(Num_Registro=numero, Nombre=nombre, Fecha_Cancelacion="2026/03/01")
        for numero, nombre in (("ES-00123", "NORDOX 75 WG"), ("ES-00456", "SEGUNDO"))
    ]
    ruta = tmp_path / "dos.json"
    ruta.write_text(json.dumps({"Productos": cancelados}), encoding="utf-8")
    importar(bd, leer_listado(ruta), date(2026, 11, 24))
    m = entorno.m
    tratamiento_id = entorno.guardar(
        productos=[linea_producto(m.producto, 1), linea_producto(m.otro_producto, 1)]
    )
    entorno.claude.respuesta = _fijo("ESTADO: SIN_RESPALDO")
    respuesta = entorno.preguntar(tratamiento_id, "producto_cancelado", numeroRegistro="ES-00456")
    assert respuesta.status_code == 200, respuesta.text
    _, pregunta = entorno.enviado()
    assert "ES-00456" in pregunta and "ES-00123" not in pregunta


@pytest.mark.parametrize("tipo", ["producto_no_figura", "faltan_datos_listado"])
def test_req88_sin_una_fuente_que_lo_demuestre_se_rechaza_sin_contar(
    entorno: Entorno, bd: Engine, tipo: str
) -> None:
    """REQ-88: el tratamiento tiene el aviso, pero su única fuente es el RLG 7."""
    tratamiento_id = entorno.guardar(productos=[linea_producto(entorno.m.otro_producto, 1)])
    if tipo == "faltan_datos_listado":  # como los anteriores a la 008
        with bd.begin() as c:
            c.execute(text("update tratamiento_parcela set codigo_cultivo = null"))
    avisos = entorno.cliente.get(f"/api/tratamientos/{tratamiento_id}/avisos").json()["avisos"]
    assert tipo in [a["tipo"] for a in avisos]
    respuesta = entorno.preguntar(tratamiento_id, tipo)
    assert respuesta.status_code == 422
    assert respuesta.json()["errores"][0]["campo"] == "tipo"
    assert entorno.claude.peticiones == []
    assert entorno.usadas() == 0


def test_req88_un_aviso_que_ya_no_existe_da_404_sin_contar(entorno: Entorno) -> None:
    """REQ-88: el aviso se vuelve a calcular; si ya no sale, 404 y no gasta una consulta."""
    correcto = entorno.guardar(parcelas=[linea_parcela(entorno.m.otra_parcela, 2)])
    for respuesta in (
        entorno.preguntar(correcto),
        entorno.preguntar(entorno.con_dosis_alta(), parcelaId=entorno.m.parcela["id"]),
        entorno.cliente.post(
            RUTA, json={"tratamientoId": str(uuid.uuid4()), "tipo": "dosis_superior"}
        ),
    ):
        assert respuesta.status_code == 404
        assert respuesta.json()["mensaje"]
    assert entorno.claude.peticiones == []
    assert entorno.usadas() == 0


def test_req88_no_se_pregunta_por_un_aviso_de_otra_explotacion(entorno: Entorno) -> None:
    tratamiento_id = entorno.con_dosis_alta()
    entorno.cliente.cookies.clear()
    datos = {"tratamientoId": tratamiento_id, "tipo": "dosis_superior"}
    assert entorno.cliente.post(RUTA, json=datos).status_code == 401
    entrar(entorno.cliente, "otra@example.com")
    assert entorno.cliente.post(RUTA, json=datos).status_code == 404
    assert entorno.claude.peticiones == []


# --- Reglas de la 002 (H2-5, H2-6) ---


@pytest.mark.parametrize(
    ("texto", "estado"),
    [
        ("ESTADO: RESPONDIDA\nEcha menos producto.", "sin_respaldo"),
        ("ESTADO: SIN_RESPALDO", "sin_respaldo"),
        ("ESTADO: FUERA_DE_AMBITO", "fuera_de_ambito"),
    ],
)
def test_req88_h2_5_sin_respuesta_remite_a_la_fuente_del_aviso(
    entorno: Entorno, texto: str, estado: str
) -> None:
    """REQ-88 (H2-5; REQ-32): no se muestra ni se dice que no está en la normativa."""
    entorno.claude.respuesta = _fijo(texto)
    datos = entorno.preguntar(entorno.con_dosis_alta()).json()
    assert datos["estado"] == estado
    assert datos["bloques"] == [{"texto": MENSAJE_SIN_EXPLICACION, "citas": []}]
    assert "«Ver la fuente»" in MENSAJE_SIN_EXPLICACION
    assert "normativa" not in MENSAJE_SIN_EXPLICACION


def test_req88_cuenta_para_el_mismo_limite_que_las_consultas(entorno: Entorno) -> None:
    """REQ-88 (REQ-36): 20 entre las consultas y las preguntas desde un aviso."""
    tratamiento_id = entorno.con_dosis_alta()
    entorno.claude.respuesta = _fijo("ESTADO: SIN_RESPALDO")
    for _ in range(19):
        entorno.cliente.post("/api/consultas", json={"pregunta": "¿Qué registro tengo que llevar?"})
    assert entorno.preguntar(tratamiento_id).json()["restantes"] == 0
    respuesta = entorno.preguntar(tratamiento_id)
    assert respuesta.status_code == 429
    assert respuesta.json()["mensaje"] and respuesta.json()["disponibleEn"]
    assert len(entorno.claude.peticiones) == 20


@pytest.mark.parametrize(
    "cliente_claude",
    [
        lambda: None,
        lambda: ClaudeFalso(_error_http(anthropic.InternalServerError, 529)),
    ],
    ids=["sin_clave", "error"],
)
def test_req88_h2_6_sin_servicio_da_503_y_devuelve_el_cupo(
    entorno: Entorno, cliente_claude: Callable[[], ClaudeFalso | None]
) -> None:
    """REQ-88 (H2-6; REQ-37)."""
    tratamiento_id = entorno.con_dosis_alta()
    doble = cliente_claude()
    api.dependency_overrides[obtener_cliente_claude] = lambda: doble
    respuesta = entorno.preguntar(tratamiento_id)
    assert respuesta.status_code == 503
    assert "inténtalo" in respuesta.json()["mensaje"].lower()
    assert entorno.usadas() == 0


# --- Motivo cuando no hay respuesta (REQ-88; REQ-35 de la 002) ---


def _registrado(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [r.getMessage() for r in caplog.records if r.name == "uvicorn.error"]


@pytest.mark.parametrize(
    ("texto", "motivo"),
    [
        ("ESTADO: SIN_RESPALDO\nNada", "abstencion_sin_respaldo"),
        ("ESTADO: RESPONDIDA\nEcha 7 kg.", "cantidad_sin_cita"),
    ],
)
def test_req88_registra_solo_el_motivo(
    entorno: Entorno, caplog: pytest.LogCaptureFixture, texto: str, motivo: str
) -> None:
    """REQ-88 (REQ-35): la línea entera es fija, sin nada de la pregunta ni de la respuesta."""
    entorno.claude.respuesta = _fijo(texto)
    tratamiento_id = entorno.con_dosis_alta()
    with caplog.at_level("INFO"):
        respuesta = entorno.preguntar(tratamiento_id)
    assert _registrado(caplog) == [f"Pregunta desde un aviso sin respuesta: {motivo}"]
    assert motivo not in respuesta.text


def test_req88_no_registra_nada_si_responde_ni_en_las_consultas(
    entorno: Entorno, caplog: pytest.LogCaptureFixture
) -> None:
    tratamiento_id = entorno.con_dosis_alta()
    with caplog.at_level("INFO"):
        assert entorno.preguntar(tratamiento_id).json()["estado"] == "respondida"
        entorno.claude.respuesta = _fijo("ESTADO: SIN_RESPALDO")
        entorno.cliente.post("/api/consultas", json={"pregunta": "¿Qué registro llevo?"})
    assert _registrado(caplog) == []


# --- Valores del aviso sin cita (REQ-88) ---


def con_texto_sin_cita(texto: str) -> Callable[[dict[str, Any]], Any]:
    def responder(peticion: dict[str, Any]) -> Any:
        return _mensaje(
            [
                {"type": "text", "text": f"ESTADO: RESPONDIDA\n{texto} "},
                {
                    "type": "text",
                    "text": "El listado fija un tope.",
                    "citations": [_cita(peticion, USO, "Dosis máxima: 2 Kg/ha")],
                },
            ]
        )

    return responder


@pytest.mark.parametrize(
    ("texto", "estado"),
    [
        ("El 15/03/2026 anotaste 2,86 kg/ha de NORDOX 75 WG (nº ES-00123).", "respondida"),
        ("Tu dosis supera los 2 kg/ha.", "respondida"),
        ("Lo pide el RD 1049/2022.", "respondida"),
        ("Lo pide el RD 1311/2012.", "sin_respaldo"),
        ("Lo pide el Reglamento (CE) 1107/2009.", "sin_respaldo"),
        ("Lo pide el artículo 55 del RD 1049/2022.", "sin_respaldo"),
        ("Tu dosis supera los 2 kg por hectárea.", "respondida"),
        ("Tu dosis supera los 3 kg por hectárea.", "sin_respaldo"),
        ("Tu dosis supera los 2 kg por parcela.", "sin_respaldo"),
        ("El listado recoge dos cultivos.", "sin_respaldo"),
        ("Tu dosis supera los 3 kg/ha.", "sin_respaldo"),
        ("Has echado casi el doble.", "sin_respaldo"),
        ("Espera 10 días.", "sin_respaldo"),
    ],
)
def test_req88_solo_se_admiten_sin_cita_los_valores_del_aviso(
    entorno: Entorno, texto: str, estado: str
) -> None:
    """REQ-88: los que calcula el servidor; el intervalo del listado no está en este aviso."""
    entorno.claude.respuesta = con_texto_sin_cita(texto)
    assert entorno.preguntar(entorno.con_dosis_alta()).json()["estado"] == estado


def test_req88_en_una_consulta_normal_esos_valores_siguen_descartando(entorno: Entorno) -> None:
    """REQ-88: la 002 no cambia."""

    def responder(peticion: dict[str, Any]) -> Any:
        primero = next(
            b for b in peticion["messages"][0]["content"] if b["type"] == "search_result"
        )
        cita = _cita(peticion, primero["title"], primero["content"][0]["text"])
        return _mensaje(
            [
                {"type": "text", "text": "ESTADO: RESPONDIDA\nAnotaste 2,86 kg/ha. "},
                {"type": "text", "text": "Hay un registro.", "citations": [cita]},
            ]
        )

    entorno.claude.respuesta = responder
    entorno.con_dosis_alta()
    respuesta = entorno.cliente.post("/api/consultas", json={"pregunta": "¿Y 2,86 kg/ha?"})
    assert respuesta.json()["estado"] == "sin_respaldo"


def test_req88_los_valores_admitidos_salen_del_aviso_y_del_tratamiento() -> None:
    """REQ-88: con su unidad; un número de registro sin letras, solo detrás de «nº» o «número»."""
    valores = valores_admitidos(
        "En esta parcela hay otro tratamiento con «ABC 5 días» (nº 24826) el 01/03/2026, a 3 días "
        "de este. El intervalo mínimo autorizado entre aplicaciones es de 7 días.",
        date(2026, 3, 4),
        [ProductoPreguntado("ABC 5 días", "24826", "1,5 kg/ha")],
        ["RD 1049/2022", "Listado del MAPA"],
    )
    assert set(valores) == {
        "01/03/2026",
        "3 días",
        "7 días",
        "04/03/2026",
        "1,5 kg/ha",
        "1,5 kg por hectárea",
        "ABC 5 días",
        "nº 24826",
        "número 24826",
        "número de registro 24826",
        "1049/2022",
    }


# --- Filas de usos ---


def test_req88_como_mucho_diez_filas_de_usos() -> None:
    """R86: hay productos con más de 500 usos; se envían los primeros y la dosis exacta."""
    usos = [
        UsoListado(
            codigo_cultivo=f"01010{i:02}000000000",
            cultivo=f"Cultivo {i}",
            codigo_plaga="1",
            plaga=None,
            dosis_min=None,
            dosis_max=Decimal("0.5000"),
            unidad_dosis="Kg/ha",
            aplicaciones="",
            intervalo="--",
            intervalo_min_dias=None,
            condicionamiento=None,
        )
        for i in range(MAXIMO_USOS + 5)
    ]
    fuentes = [FuenteListado("ES-1", "X", "Vigente", date(2026, 11, 23), u) for u in usos]
    fragmentos = fragmentos_de_usos(fuentes)
    assert len(fragmentos) == MAXIMO_USOS == 10
    assert len({f.fragmento_id for f in fragmentos}) == MAXIMO_USOS
    assert fragmentos[0].texto.splitlines() == [
        "Producto: X (nº ES-1)",
        "Estado: Vigente",
        "Cultivo: Cultivo 0",
        "Dosis máxima: 0,5 Kg/ha",
        "Intervalo entre aplicaciones: --",
    ]
