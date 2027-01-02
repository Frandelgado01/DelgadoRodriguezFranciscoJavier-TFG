"""Evaluación del borrador por frase con las frases de referencia (T-313 de la 006; REQ-69; R68).

- `cargar`: lee y valida `evaluacion/frases.yaml`; `sin_revisar`: las frases que el alumno no ha
  revisado todavía (T-315).
- `exportar`: el JSON que lee la prueba de Vitest (`evaluacion/frases.json`): el cuaderno de prueba
  con la forma de los catálogos de la PWA, las frases de referencia con su borrador esperado y cada
  repetición de la respuesta del modelo ya comprobada como en la API (R62). Las frases de ajuste no
  se exportan: no cuentan en los resultados.
- `pasada_real`: una llamada por frase y repetición con `extraer`, sin pasar por el límite diario
  ni por la base de datos; graba las menciones tal como vuelven, los tokens, los segundos (SC-604) y
  el gasto (SC-605). Se niega si queda alguna frase de referencia sin revisar o si las llamadas
  pasarían del límite, y para antes de la llamada que podría pasar del tope de gasto.

Hasta la pasada real (T-316) las respuestas son simuladas, escritas a mano, y la exportación lo
dice.
"""

import time
from collections.abc import Callable, Mapping
from datetime import date
from pathlib import Path
from typing import Any, Literal

import yaml

from cuaderno.borradores.comprobar import comprobar
from cuaderno.borradores.extraer import MAX_TOKENS, extraer, peticion
from cuaderno.consultas.evaluacion import PRECIOS
from cuaderno.consultas.generar import MODELO, ClienteClaude, NoDisponible
from cuaderno.esquemas.borrador import Mencion as MencionAPI

# Límite de llamadas por omisión de la pasada real (T-316): 22 frases de referencia por 3
# repeticiones.
MAX_LLAMADAS = 66

AVISO_SIMULADAS = (
    "Respuestas SIMULADAS, escritas a mano por el agente, no devueltas por el modelo: prueban el "
    "procedimiento, no miden SC-601 ni SC-602. Las sustituye la pasada real (T-316; R68)."
)
AVISO_REAL = "Respuestas de la pasada real del modelo {modelo} del {fecha} (T-316; R68)."


class ErrorFrases(Exception):
    """El conjunto de frases o las respuestas no son válidos, o la pasada real no se puede hacer."""


def _exigir(condicion: bool, motivo: str) -> None:
    if not condicion:
        raise ErrorFrases(motivo)


def _es_fecha(valor: object) -> bool:
    try:
        date.fromisoformat(str(valor))
    except ValueError:
        return False
    return isinstance(valor, str)


def _comprobar_esperado(id_: str, esperado: object, cuaderno: Mapping[str, Any]) -> None:
    if not isinstance(esperado, dict):
        raise ErrorFrases(f"{id_}: falta el borrador esperado")
    ids = {
        clave: {e["id"] for e in cuaderno[clave]} for clave in ("parcelas", "productos", "equipos")
    }
    nombrados = [
        *(("parcelas", linea.get("parcela")) for linea in esperado.get("parcelas", [])),
        *(("productos", linea.get("producto")) for linea in esperado.get("productos", [])),
        ("equipos", esperado.get("equipo")),
    ]
    for clave, valor in nombrados:
        _exigir(valor is None or valor in ids[clave], f"{id_}: {valor} no está en {clave}")
    codigo = (esperado.get("plaga") or {}).get("codigo")
    codigos = {p["codigo"] for p in cuaderno["plagas"]}
    _exigir(codigo is None or codigo in codigos, f"{id_}: la plaga {codigo} no está en plagas")
    _exigir(isinstance(esperado.get("marcados"), list), f"{id_}: marcados tiene que ser una lista")


def cargar(ruta: Path) -> dict[str, Any]:
    """El conjunto de `frases.yaml`, validado; `ErrorFrases` si no se puede usar."""
    datos = yaml.safe_load(ruta.read_text(encoding="utf-8"))
    _exigir(isinstance(datos, dict), "el fichero no es un conjunto de frases")
    cuaderno = datos.get("cuaderno")
    _exigir(isinstance(cuaderno, dict), "falta el cuaderno de prueba")
    for clave in ("parcelas", "productos", "equipos", "usos", "plagas"):
        _exigir(isinstance(cuaderno.get(clave), list), f"el cuaderno no tiene {clave}")
    frases = datos.get("frases")
    ajuste = datos.get("ajuste", [])
    _exigir(isinstance(frases, list) and isinstance(ajuste, list), "faltan las frases")
    vistos: set[str] = set()
    for frase in [*frases, *ajuste]:
        id_ = frase.get("id")
        _exigir(isinstance(id_, str) and id_ not in vistos, f"id repetido o vacío: {id_}")
        vistos.add(id_)
        _exigir(isinstance(frase.get("frase"), str), f"{id_}: falta la frase")
        _exigir(_es_fecha(frase.get("hoy")), f"{id_}: hoy tiene que ser una fecha AAAA-MM-DD")
    for frase in frases:
        id_ = frase["id"]
        _exigir(isinstance(frase.get("revisada"), bool), f"{id_}: revisada tiene que ser sí o no")
        _comprobar_esperado(id_, frase.get("esperado"), cuaderno)
    return dict(datos)


def sin_revisar(conjunto: Mapping[str, Any]) -> list[str]:
    """Las frases de referencia con `revisada: false`; las de ajuste no se revisan."""
    return [f["id"] for f in conjunto["frases"] if not f["revisada"]]


def cuaderno_pwa(cuaderno: Mapping[str, Any]) -> dict[str, Any]:
    """El cuaderno de prueba con los nombres de `Catalogos` del formulario de la PWA."""

    def estado(e: Mapping[str, Any]) -> str:
        return "baja" if e.get("baja") else "activa"

    return {
        "parcelas": [
            {
                "id": p["id"],
                "numeroOrden": p["numero_orden"],
                "nombre": p["nombre"],
                "cultivoEspecie": p["especie"],
                "cultivoVariedad": "",
                "estado": estado(p),
            }
            for p in cuaderno["parcelas"]
        ],
        "productos": [
            {
                "id": p["id"],
                "nombreComercial": p["nombre_comercial"],
                "numeroRegistro": p["numero_registro"],
                "estado": estado(p),
            }
            for p in cuaderno["productos"]
        ],
        "equipos": [
            {"id": e["id"], "descripcion": e["descripcion"], "estado": estado(e)}
            for e in cuaderno["equipos"]
        ],
        "usos": [
            {
                "numeroRegistro": u["numero_registro"],
                "codigoCultivo": u["cultivo"],
                "codigoPlaga": u["plaga"],
            }
            for u in cuaderno["usos"]
        ],
        "plagasListado": [
            {"codigo": p["codigo"], "nombre": p["nombre"]} for p in cuaderno["plagas"]
        ],
        "ultimoCultivo": {p["id"]: p["cultivo"] for p in cuaderno["parcelas"] if p.get("cultivo")},
    }


def cargar_respuestas(ruta: Path) -> dict[str, Any]:
    """Respuestas simuladas (YAML) o grabadas en la pasada real (JSON; YAML las lee igual)."""
    datos = yaml.safe_load(ruta.read_text(encoding="utf-8"))
    _exigir(isinstance(datos, dict), f"{ruta.name}: no son respuestas")
    _exigir(isinstance(datos.get("simuladas"), bool), f"{ruta.name}: falta «simuladas»")
    _exigir(isinstance(datos.get("frases"), dict), f"{ruta.name}: faltan las frases")
    return dict(datos)


def reproducir(frase: Mapping[str, Any], repeticiones: list[Any]) -> list[list[dict[str, Any]]]:
    """Cada repetición comprobada contra la frase (R62) y con la forma que da la API. Una
    repetición con error no da menciones, como un borrador que no se ha podido preparar."""
    hoy = date.fromisoformat(frase["hoy"])
    reproducidas: list[list[dict[str, Any]]] = []
    for repeticion in repeticiones:
        menciones = repeticion.get("menciones") if isinstance(repeticion, dict) else None
        if not isinstance(menciones, list):
            reproducidas.append([])
            continue
        comprobadas = comprobar(frase["frase"], menciones, hoy).menciones
        reproducidas.append(
            [
                MencionAPI(
                    tipo=m.tipo,
                    fragmento=m.fragmento,
                    texto=m.texto,
                    fecha=m.fecha,
                    cantidad=None if m.cantidad is None else float(m.cantidad),
                    unidad=m.unidad,  # type: ignore[arg-type]  # como en la API (R62)
                ).model_dump(mode="json", by_alias=True)
                for m in comprobadas
            ]
        )
    return reproducidas


def exportar(
    conjunto: Mapping[str, Any], respuestas: Mapping[str, Any], origen: str
) -> dict[str, Any]:
    """El JSON de la prueba de Vitest; `origen` es la ruta de las respuestas desde la raíz."""
    simuladas = bool(respuestas["simuladas"])
    aviso = (
        AVISO_SIMULADAS
        if simuladas
        else AVISO_REAL.format(modelo=respuestas.get("modelo"), fecha=respuestas.get("fecha"))
    )
    frases = []
    for frase in conjunto["frases"]:
        repeticiones = respuestas["frases"].get(frase["id"])
        _exigir(bool(repeticiones), f"{frase['id']}: no hay respuestas")
        frases.append(
            {
                "id": frase["id"],
                "caso": frase.get("caso", ""),
                "revisada": frase["revisada"],
                "hoy": frase["hoy"],
                "frase": frase["frase"],
                "esperado": frase["esperado"],
                "repeticiones": reproducir(frase, repeticiones),
            }
        )
    return {
        "aviso": aviso,
        "simuladas": simuladas,
        "respuestas": origen,
        "fecha_listado": conjunto.get("fecha_listado"),
        "cuaderno": cuaderno_pwa(conjunto["cuaderno"]),
        "frases": frases,
    }


def _entrada_maxima(datos: Mapping[str, Any]) -> int:
    # Cota alta, como en la 002: en español sale más de un carácter por token; el margen cubre el
    # esquema de la salida estructurada.
    caracteres = len(datos["system"]) + len(datos["messages"][0]["content"])
    return caracteres // 2 + 500


def pasada_real(
    conjunto: Mapping[str, Any],
    cliente: ClienteClaude,
    *,
    elegidas: Literal["frases", "ajuste"],
    repeticiones: int,
    max_llamadas: int,
    tope: float,
    fecha: date,
    reloj: Callable[[], float] = time.monotonic,
) -> dict[str, Any]:
    """Llama al modelo `repeticiones` veces por frase y lo graba todo, sin elegir la mejor."""
    if elegidas == "frases":
        pendientes = sin_revisar(conjunto)
        _exigir(not pendientes, f"hay frases sin revisar: {', '.join(pendientes)}")
    frases = conjunto[elegidas]
    llamadas = len(frases) * repeticiones
    _exigir(
        llamadas <= max_llamadas,
        f"serían {llamadas} llamadas y el límite es {max_llamadas}",
    )
    precio = PRECIOS[MODELO]
    usd, entrada_total, salida_total = 0.0, 0, 0
    grabadas: dict[str, list[dict[str, Any]]] = {}
    parada: str | None = None
    for frase in frases:
        hoy = date.fromisoformat(frase["hoy"])
        peor = precio.coste(_entrada_maxima(peticion(frase["frase"], hoy)), MAX_TOKENS)
        for _ in range(repeticiones):
            if usd + peor > tope:
                parada = (
                    f"Parada por el tope de gasto ({tope} USD) en {frase['id']}, antes de la "
                    "llamada que podría superarlo."
                )
                break
            inicio = reloj()
            try:
                extraccion = extraer(cliente, frase["frase"], hoy)
            except NoDisponible as error:
                # La API no devuelve el gasto de una llamada fallida: se anota el peor caso.
                usd += peor
                segundos = round(reloj() - inicio, 3)
                grabadas.setdefault(frase["id"], []).append(
                    {"error": str(error), "segundos": segundos}
                )
                continue
            segundos = round(reloj() - inicio, 3)
            entrada_total += extraccion.tokens_entrada
            salida_total += extraccion.tokens_salida
            usd += precio.coste(extraccion.tokens_entrada, extraccion.tokens_salida)
            grabadas.setdefault(frase["id"], []).append(
                {
                    "menciones": extraccion.menciones,
                    "tokens_entrada": extraccion.tokens_entrada,
                    "tokens_salida": extraccion.tokens_salida,
                    "segundos": segundos,
                }
            )
        if parada:
            break
    return {
        "simuladas": False,
        "conjunto": elegidas,
        "modelo": MODELO,
        "fecha": fecha.isoformat(),
        "repeticiones": repeticiones,
        "gasto": {
            "usd": usd,
            "tokens_entrada": entrada_total,
            "tokens_salida": salida_total,
            "tope": tope,
        },
        "parada": parada,
        "frases": grabadas,
    }
