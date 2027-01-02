"""Evaluación del borrador por frase con las frases de referencia (T-313 de la 006; REQ-69; R68).

Sin red y sin la API de Claude: la pasada real (`--real`) se prueba como función con un cliente
falso, y nunca se ejecuta el script con esa opción. Las respuestas simuladas están escritas a mano y
señaladas como tales hasta la pasada real (T-316).
"""

import importlib.util
import json
import sys
from datetime import date
from pathlib import Path
from typing import Any

import anthropic
import httpx2
import pytest
import yaml

from cuaderno.borradores.evaluacion import (
    AVISO_SIMULADAS,
    MAX_LLAMADAS,
    ErrorFrases,
    cargar,
    cargar_respuestas,
    cuaderno_pwa,
    exportar,
    pasada_real,
    reproducir,
    sin_revisar,
)
from cuaderno.borradores.extraer import MODELO

RAIZ = Path(__file__).resolve().parents[3]
FRASES = RAIZ / "evaluacion" / "frases.yaml"
JSON_PWA = RAIZ / "evaluacion" / "frases.json"
SCRIPT = RAIZ / "backend" / "scripts" / "evaluar_frases.py"
HOY = date(2026, 5, 12)

CUADERNO: dict[str, Any] = {
    "parcelas": [
        {
            "id": "P3",
            "numero_orden": 3,
            "nombre": "La Hoya",
            "especie": "Cebada",
            "cultivo": "0102020200000000",
        },
        {
            "id": "P9",
            "numero_orden": 9,
            "nombre": "Los Llanos",
            "especie": "Cebada",
            "cultivo": "0102020200000000",
            "baja": True,
        },
    ],
    "productos": [{"id": "DECIS", "nombre_comercial": "DECIS EVO", "numero_registro": "25838"}],
    "equipos": [{"id": "MOCHILA", "descripcion": "Mochila"}],
    "usos": [{"numero_registro": "25838", "cultivo": "0102020200000000", "plaga": "6.2.2.3.3"}],
    "plagas": [{"codigo": "6.2.2.3.3", "nombre": "Áfidos, pulgones, Aphididae"}],
}
ESPERADO: dict[str, Any] = {
    "fecha": "2026-05-11",
    "parcelas": [{"parcela": "P3", "superficie": None}],
    "productos": [{"producto": "DECIS", "cantidad": 2, "unidad": "L"}],
    "plaga": {"codigo": None, "problema": ""},
    "equipo": None,
    "marcados": [],
}


def _frase(id_: str, revisada: bool = True, **cambios: Any) -> dict[str, Any]:
    return {
        "id": id_,
        "caso": "completa",
        "revisada": revisada,
        "hoy": "2026-05-12",
        "frase": "ayer eché 2 litros de Decis en la parcela 3",
        "esperado": ESPERADO,
        **cambios,
    }


def _conjunto(*frases: dict[str, Any], ajuste: list[dict[str, Any]] | None = None) -> Any:
    return {
        "fecha_listado": "2026-12-18",
        "cuaderno": CUADERNO,
        "frases": list(frases) or [_frase("F01")],
        "ajuste": ajuste
        if ajuste is not None
        else [{"id": "A01", "hoy": "2026-06-03", "frase": "x"}],
    }


def _escribir(tmp_path: Path, datos: Any) -> Path:
    fichero = tmp_path / "frases.yaml"
    fichero.write_text(yaml.safe_dump(datos, allow_unicode=True), encoding="utf-8")
    return fichero


# --- Carga y revisión (REQ-69) ---


def test_req69_carga_el_conjunto_versionado() -> None:
    """REQ-69: el conjunto versionado se carga sin errores; las de ajuste van aparte."""
    conjunto = cargar(FRASES)
    assert len(conjunto["frases"]) >= 20
    assert len(conjunto["ajuste"]) == 5
    ids = {f["id"] for f in conjunto["frases"]}
    assert not ids & {a["id"] for a in conjunto["ajuste"]}


@pytest.mark.parametrize(
    ("cambio", "motivo"),
    [
        ({"frases": [_frase("F01"), _frase("F01")]}, "F01"),
        ({"frases": [_frase("F01", revisada="sí")]}, "revisada"),
        ({"frases": [_frase("F01", hoy="12/05/2026")]}, "hoy"),
        (
            {"frases": [_frase("F01", esperado={**ESPERADO, "equipo": "NEBULIZADOR"})]},
            "NEBULIZADOR",
        ),
        (
            {
                "frases": [
                    _frase(
                        "F01",
                        esperado={**ESPERADO, "parcelas": [{"parcela": "P4", "superficie": None}]},
                    )
                ]
            },
            "P4",
        ),
        ({"cuaderno": None}, "cuaderno"),
    ],
)
def test_req69_rechaza_un_conjunto_no_valido(
    tmp_path: Path, cambio: dict[str, Any], motivo: str
) -> None:
    """REQ-69: ids repetidos, revisada que no es sí/no, fecha del día no ISO o un esperado que
    nombra un elemento que no está en el cuaderno de prueba: el conjunto no se usa."""
    with pytest.raises(ErrorFrases, match=motivo):
        cargar(_escribir(tmp_path, {**_conjunto(), **cambio}))


def test_req69_sin_revisar_da_las_frases_que_el_alumno_no_ha_revisado(tmp_path: Path) -> None:
    """REQ-69: las frases con «revisada: false»; las de ajuste no se revisan ni cuentan."""
    conjunto = cargar(_escribir(tmp_path, _conjunto(_frase("F01"), _frase("F02", False))))
    assert sin_revisar(conjunto) == ["F02"]


# --- Exportación para la PWA (REQ-69, R68) ---


def test_req69_el_cuaderno_de_prueba_sale_con_la_forma_de_los_catalogos_de_la_pwa() -> None:
    """REQ-69: el cuaderno de prueba sale con los nombres de `Catalogos` del formulario."""
    pwa = cuaderno_pwa(CUADERNO)
    assert pwa["parcelas"] == [
        {
            "id": "P3",
            "numeroOrden": 3,
            "nombre": "La Hoya",
            "cultivoEspecie": "Cebada",
            "cultivoVariedad": "",
            "estado": "activa",
        },
        {
            "id": "P9",
            "numeroOrden": 9,
            "nombre": "Los Llanos",
            "cultivoEspecie": "Cebada",
            "cultivoVariedad": "",
            "estado": "baja",
        },
    ]
    assert pwa["productos"] == [
        {
            "id": "DECIS",
            "nombreComercial": "DECIS EVO",
            "numeroRegistro": "25838",
            "estado": "activa",
        }
    ]
    assert pwa["equipos"] == [{"id": "MOCHILA", "descripcion": "Mochila", "estado": "activa"}]
    assert pwa["usos"] == [
        {"numeroRegistro": "25838", "codigoCultivo": "0102020200000000", "codigoPlaga": "6.2.2.3.3"}
    ]
    assert pwa["plagasListado"] == [
        {"codigo": "6.2.2.3.3", "nombre": "Áfidos, pulgones, Aphididae"}
    ]
    assert pwa["ultimoCultivo"] == {"P3": "0102020200000000", "P9": "0102020200000000"}


def test_r62_las_respuestas_se_reproducen_comprobadas_como_en_la_api() -> None:
    """R62, SC-602: cada repetición pasa por `comprobar` y sale como la da la API: lo que no está
    en la frase se descarta y la cantidad de «2 garrafas de 5 litros» queda sin valor y «otra»."""
    frase = _frase("F01", frase="ayer eché 2 garrafas de 5 litros de Decis en la parcela 3")
    repeticion = {
        "menciones": [
            {"tipo": "fecha", "fragmento": "ayer", "fecha": "2026-05-11"},
            {"tipo": "equipo", "fragmento": "con la mochila", "texto": "mochila"},
            {
                "tipo": "producto",
                "fragmento": "2 garrafas de 5 litros de Decis",
                "texto": "Decis",
                "cantidad": 10,
                "unidad": "l",
            },
        ]
    }
    assert reproducir(frase, [repeticion, {"error": "RateLimitError"}]) == [
        [
            {
                "tipo": "fecha",
                "fragmento": "ayer",
                "texto": None,
                "fecha": "2026-05-11",
                "cantidad": None,
                "unidad": None,
            },
            {
                "tipo": "producto",
                "fragmento": "2 garrafas de 5 litros de Decis",
                "texto": "Decis",
                "fecha": None,
                "cantidad": None,
                "unidad": "otra",
            },
        ],
        [],
    ]


def test_req69_exporta_solo_las_frases_de_referencia_con_sus_repeticiones(tmp_path: Path) -> None:
    """REQ-69, R68: la exportación lleva el cuaderno, las frases de referencia (no las de ajuste)
    y sus repeticiones comprobadas, y dice si las respuestas son simuladas."""
    conjunto = cargar(_escribir(tmp_path, _conjunto(_frase("F01"), _frase("F02", False))))
    respuestas = {
        "simuladas": True,
        "frases": {"F01": [{"menciones": []}], "F02": [{"menciones": []}, {"menciones": []}]},
    }
    datos = exportar(conjunto, respuestas, "evaluacion/respuestas-simuladas.yaml")
    assert datos["simuladas"] is True
    assert datos["aviso"] == AVISO_SIMULADAS
    assert datos["respuestas"] == "evaluacion/respuestas-simuladas.yaml"
    assert [f["id"] for f in datos["frases"]] == ["F01", "F02"]
    assert datos["frases"][1]["revisada"] is False
    assert datos["frases"][1]["repeticiones"] == [[], []]
    assert datos["frases"][0]["esperado"] == ESPERADO
    assert datos["cuaderno"] == cuaderno_pwa(CUADERNO)


def test_req69_sin_respuestas_para_una_frase_no_se_exporta(tmp_path: Path) -> None:
    """REQ-69: cada frase de referencia necesita al menos una respuesta."""
    conjunto = cargar(_escribir(tmp_path, _conjunto(_frase("F01"), _frase("F02"))))
    with pytest.raises(ErrorFrases, match="F02"):
        exportar(conjunto, {"simuladas": True, "frases": {"F01": [{"menciones": []}]}}, "x")


def test_req69_el_json_de_la_pwa_coincide_con_el_yaml_y_sus_respuestas() -> None:
    """REQ-69, R68: `evaluacion/frases.json` es la exportación de `frases.yaml` con las respuestas
    que declara; si cambia el YAML o las respuestas, hay que volver a exportar."""
    guardado = json.loads(JSON_PWA.read_text(encoding="utf-8"))
    respuestas = cargar_respuestas(RAIZ / guardado["respuestas"])
    assert exportar(cargar(FRASES), respuestas, guardado["respuestas"]) == guardado


def test_r68_las_respuestas_simuladas_van_senaladas_hasta_la_pasada_real() -> None:
    """R68: hasta T-316, las respuestas son simuladas y la exportación lo dice."""
    guardado = json.loads(JSON_PWA.read_text(encoding="utf-8"))
    respuestas = cargar_respuestas(RAIZ / guardado["respuestas"])
    assert guardado["simuladas"] is respuestas["simuladas"]
    if respuestas["simuladas"]:
        assert guardado["aviso"] == AVISO_SIMULADAS
        assert "SIMULADAS" in AVISO_SIMULADAS


# --- Pasada real, con un cliente falso (REQ-69, R68, SC-604, SC-605) ---


def _mensaje(menciones: list[dict[str, Any]], entrada: int = 900, salida: int = 150) -> Any:
    return anthropic.types.Message.model_validate(
        {
            "id": "msg_prueba",
            "type": "message",
            "role": "assistant",
            "model": MODELO,
            "stop_reason": "end_turn",
            "stop_sequence": None,
            "usage": {"input_tokens": entrada, "output_tokens": salida},
            "content": [{"type": "text", "text": json.dumps({"menciones": menciones})}],
        }
    )


class _Mensajes:
    def __init__(self, respuestas: list[Any]) -> None:
        self.respuestas = respuestas
        self.peticiones: list[dict[str, Any]] = []

    def create(self, **kwargs: Any) -> Any:
        self.peticiones.append(kwargs)
        respuesta = self.respuestas[(len(self.peticiones) - 1) % len(self.respuestas)]
        if isinstance(respuesta, Exception):
            raise respuesta
        return respuesta


class ClienteFalso:
    def __init__(self, *respuestas: Any) -> None:
        self.messages = _Mensajes(list(respuestas) or [_mensaje([])])


class Reloj:
    def __init__(self) -> None:
        self.t = 0.0

    def __call__(self) -> float:
        self.t += 1.5
        return self.t


def _pasada(conjunto: Any, cliente: ClienteFalso, **opciones: Any) -> dict[str, Any]:
    por_defecto: dict[str, Any] = {
        "elegidas": "frases",
        "repeticiones": 3,
        "max_llamadas": MAX_LLAMADAS,
        "tope": 0.10,
        "fecha": HOY,
        "reloj": Reloj(),
    }
    return pasada_real(conjunto, cliente, **{**por_defecto, **opciones})


def test_req69_la_pasada_real_se_niega_si_queda_alguna_frase_sin_revisar(tmp_path: Path) -> None:
    """REQ-69: con alguna frase sin revisar no se llama al modelo."""
    conjunto = cargar(_escribir(tmp_path, _conjunto(_frase("F01"), _frase("F02", False))))
    cliente = ClienteFalso()
    with pytest.raises(ErrorFrases, match="F02"):
        _pasada(conjunto, cliente)
    assert cliente.messages.peticiones == []


def test_req69_el_conjunto_revisado_cabe_en_el_limite_de_la_pasada_real() -> None:
    """REQ-69 (T-316): las 22 frases, revisadas por el alumno (T-315), por 3 repeticiones son
    66 llamadas, justo el límite por omisión; con un cliente falso, sin llamar a la API."""
    conjunto = cargar(FRASES)
    assert sin_revisar(conjunto) == []
    assert len(conjunto["frases"]) == 22
    assert MAX_LLAMADAS == 66
    cliente = ClienteFalso()
    resultado = _pasada(conjunto, cliente, max_llamadas=MAX_LLAMADAS)
    assert len(cliente.messages.peticiones) == 66
    assert resultado["parada"] is None
    with pytest.raises(ErrorFrases, match="66 llamadas"):
        _pasada(conjunto, ClienteFalso(), max_llamadas=MAX_LLAMADAS - 1)


def test_req69_el_script_usa_por_omision_66_llamadas_y_010_usd(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """REQ-69, SC-605: sin opciones, el script limita la pasada real a 66 llamadas y 0,10 USD.
    Solo se leen las opciones: no se ejecuta la pasada."""
    spec = importlib.util.spec_from_file_location("evaluar_frases", SCRIPT)
    assert spec is not None and spec.loader is not None
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)
    monkeypatch.setattr(sys, "argv", ["evaluar_frases.py"])
    opciones = script._argumentos()
    assert opciones.max_llamadas == MAX_LLAMADAS
    assert opciones.tope == 0.10
    assert opciones.repeticiones == 3
    assert opciones.real is False


def test_req69_la_pasada_se_niega_si_pasaria_del_limite_de_llamadas(tmp_path: Path) -> None:
    """REQ-69, R68: 2 frases por 3 repeticiones son 6 llamadas; con un límite de 5, ninguna."""
    conjunto = cargar(_escribir(tmp_path, _conjunto(_frase("F01"), _frase("F02"))))
    cliente = ClienteFalso()
    with pytest.raises(ErrorFrases, match="6 llamadas"):
        _pasada(conjunto, cliente, max_llamadas=5)
    assert cliente.messages.peticiones == []


def test_req69_graba_cada_repeticion_con_tokens_tiempo_y_gasto(tmp_path: Path) -> None:
    """REQ-69, SC-604, SC-605: cada frase se repite 3 veces y se graba todo, sin elegir la mejor:
    las menciones tal como vuelven, los tokens, los segundos y el gasto total."""
    conjunto = cargar(_escribir(tmp_path, _conjunto(_frase("F01"), _frase("F02"))))
    menciones = [{"tipo": "parcela", "fragmento": "parcela 3", "texto": "3"}]
    cliente = ClienteFalso(_mensaje(menciones))
    resultado = _pasada(conjunto, cliente)
    assert len(cliente.messages.peticiones) == 6
    assert resultado["simuladas"] is False
    assert resultado["modelo"] == MODELO
    assert resultado["conjunto"] == "frases"
    assert resultado["repeticiones"] == 3
    assert resultado["parada"] is None
    assert list(resultado["frases"]) == ["F01", "F02"]
    assert resultado["frases"]["F01"][0] == {
        "menciones": menciones,
        "tokens_entrada": 900,
        "tokens_salida": 150,
        "segundos": 1.5,
    }
    assert len(resultado["frases"]["F02"]) == 3
    assert resultado["gasto"]["tokens_entrada"] == 6 * 900
    assert resultado["gasto"]["tokens_salida"] == 6 * 150
    assert resultado["gasto"]["usd"] == pytest.approx(6 * (900 * 0.10 + 150 * 0.50) / 1_000_000)
    assert resultado["gasto"]["tope"] == 0.10
    (peticion,) = cliente.messages.peticiones[:1]
    assert "<hoy>2026-05-12</hoy>" in peticion["messages"][0]["content"]


def test_req69_para_antes_de_la_llamada_que_podria_pasar_del_tope(tmp_path: Path) -> None:
    """REQ-69, SC-605: si la siguiente llamada, en el peor caso, pasara del tope, no se hace; se
    graba lo hecho y el motivo de la parada."""
    conjunto = cargar(_escribir(tmp_path, _conjunto(_frase("F01"), _frase("F02"))))
    cliente = ClienteFalso(_mensaje([], entrada=1_000, salida=1_000))
    resultado = _pasada(conjunto, cliente, tope=0.0020)
    hechas = len(cliente.messages.peticiones)
    assert 0 < hechas < 6
    assert resultado["gasto"]["usd"] <= 0.0020
    assert "tope" in resultado["parada"]
    assert sum(len(r) for r in resultado["frases"].values()) == hechas


def test_req67_una_llamada_fallida_se_graba_como_error_con_el_peor_gasto(tmp_path: Path) -> None:
    """REQ-67, SC-605: un error de la API queda grabado como error, sin menciones, y se anota el
    gasto del peor caso porque la API no lo devuelve; la pasada sigue."""
    conjunto = cargar(_escribir(tmp_path, _conjunto(_frase("F01"))))
    peticion = httpx2.Request("POST", "https://api.anthropic.com/v1/messages")
    error = anthropic.InternalServerError(
        "error", response=httpx2.Response(500, request=peticion), body=None
    )
    resultado = _pasada(conjunto, ClienteFalso(error, _mensaje([])))
    primera, segunda, _ = resultado["frases"]["F01"]
    assert primera["error"] == "InternalServerError"
    assert "menciones" not in primera
    assert segunda["menciones"] == []
    assert resultado["gasto"]["usd"] > 2 * (900 * 0.10 + 150 * 0.50) / 1_000_000


def test_r68_la_prueba_previa_usa_las_frases_de_ajuste_sin_pedir_revision(tmp_path: Path) -> None:
    """R68 (T-314): las frases de ajuste, una vez cada una, no necesitan revisión ni cuentan."""
    conjunto = cargar(
        _escribir(
            tmp_path,
            _conjunto(
                _frase("F01", False),
                ajuste=[
                    {"id": "A01", "hoy": "2026-06-03", "frase": "hoy no he hecho nada"},
                    {"id": "A02", "hoy": "2026-06-03", "frase": "ayer eché Decis"},
                ],
            ),
        )
    )
    cliente = ClienteFalso()
    resultado = _pasada(conjunto, cliente, elegidas="ajuste", repeticiones=1, max_llamadas=5)
    assert len(cliente.messages.peticiones) == 2
    assert resultado["conjunto"] == "ajuste"
    assert list(resultado["frases"]) == ["A01", "A02"]
