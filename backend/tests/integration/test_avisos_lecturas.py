"""Las lecturas de los avisos (T-231; REQ-80, REQ-85, REQ-86, REQ-87; research R84).

Las respuestas se comparan con las que daba el código anterior al cambio de las lecturas, guardadas
en `tests/datos/avisos/antes_de_las_lecturas.json` con la versión 4f95fd0: mismos avisos, en el
mismo orden y con las mismas fuentes. Los datos son fijos y cubren lo que decide qué tratamientos
cuentan para el intervalo: el número de registro escrito de varias formas, los anulados, varias
parcelas y productos, los tratamientos sin cultivo del listado y otra explotación.
"""

import json
import random
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, event
from sqlmodel import Session, col, select

from cuaderno import modelos
from cuaderno.servicios.productos_autorizados import importar, leer_listado
from tests.conftest import (
    CULTIVO_VID,
    CULTIVO_VID_VINIFICACION,
    PLAGA_MILDIU_VID,
    PLAGA_POLILLA_RACIMO,
)
from tests.integration.test_avisos import FECHA_LISTADO, USO_MILDIU, USO_POLILLA, corpus
from tests.integration.test_parcelas import entrar

__all__ = ["corpus"]  # fixture de test_avisos

ANTES = Path(__file__).parents[1] / "datos" / "avisos" / "antes_de_las_lecturas.json"
HOY = date(2026, 3, 15)  # el del reloj fijo de las pruebas
MOMENTO = datetime(2026, 3, 15, 11, tzinfo=UTC)
CULTIVOS = (CULTIVO_VID, CULTIVO_VID, CULTIVO_VID_VINIFICACION)
PLAGAS = (PLAGA_MILDIU_VID, PLAGA_MILDIU_VID, PLAGA_POLILLA_RACIMO, None)

# Los cuatro primeros son el mismo producto (R87); el último no está en el listado.
PRODUCTOS = (
    ("ES-00123", "kg"),
    ("es-00123", "kg"),
    ("ES- 00 123", "kg"),
    ("ES-\t00123", "kg"),
    ("ES-00456", "L"),
    ("12345", "kg"),
    ("ES-00789", "kg"),
    ("99999", "kg"),
)


def _listado(ruta: Path) -> Path:
    def producto(numero: str, nombre: str, usos: list[dict[str, Any]], **datos: Any) -> object:
        comunes = {
            "Titular": "TITULAR, S.A.",
            "Formulado": "",
            "Estado": "Vigente",
            "Fecha_Caducidad": "2030/12/31",
            "Fecha_Cancelacion": "",
            "Condicionamiento": "",
        }
        datos = comunes | {"Num_Registro": numero, "Nombre": nombre} | datos
        return {"DATOSPRODUCTO": datos, "USOS": usos}

    litros = USO_MILDIU | {"Unidad Medida dosis": "l/ha", "IntervaloAplicaciones": "7-14 días"}
    seguido = USO_MILDIU | {"Dosis_Max": 4.0, "IntervaloAplicaciones": "21"}
    productos = [
        producto("ES-00123", "NORDOX 75 WG", [USO_MILDIU, USO_POLILLA]),
        producto(
            "ES-00456", "CANCELADO", [litros], Estado="Cancelado", Fecha_Cancelacion="2026/01/15"
        ),
        producto("12345", "CADUCADO", [USO_MILDIU, seguido], Fecha_Caducidad="2026/02/01"),
        producto("ES-00789", "SOLO VINIFICACIÓN", [USO_POLILLA]),
    ]
    ruta.write_text(json.dumps({"Productos": productos}), encoding="utf-8")
    return ruta


@pytest.fixture
def listado(catalogo: Engine, tmp_path: Path) -> Engine:
    importar(catalogo, leer_listado(_listado(tmp_path / "listado.json")), FECHA_LISTADO)
    return catalogo


class Cuaderno:
    """Una explotación con datos fijos, escritos en la base sin pasar por la API."""

    def __init__(self, bd: Engine, correo: str, parcelas: int = 6) -> None:
        self.bd = bd
        self.correo = correo
        self.azar = random.Random(correo)  # noqa: S311 - datos de prueba reproducibles
        self.creados = 0
        self.parcelas = [self.id(f"parcela {i}") for i in range(parcelas)]
        self.productos = [self.id(f"producto {n}") for n, _ in PRODUCTOS]
        self.aplicador, self.equipo = self.id("aplicador"), self.id("equipo")
        with Session(bd) as s:
            self.explotacion = s.exec(
                select(modelos.Explotacion.id)
                .join(modelos.Usuario)
                .where(col(modelos.Usuario.correo) == correo)
            ).one()
            comunes: dict[str, Any] = {"explotacion_id": self.explotacion}
            s.add(
                modelos.Persona(
                    **comunes, id=self.aplicador, nombre="Ana", tipo="aplicador", numero_carne="1"
                )
            )
            s.add(
                modelos.Equipo(
                    **comunes,
                    id=self.equipo,
                    descripcion="Pulverizador",
                    fecha_adquisicion_o_inspeccion=date(2025, 1, 1),
                )
            )
            for id_, (numero, _) in zip(self.productos, PRODUCTOS, strict=True):
                s.add(
                    modelos.Producto(
                        **comunes, id=id_, nombre_comercial="Anotado", numero_registro=numero
                    )
                )
            for i, id_ in enumerate(self.parcelas, 1):
                s.add(
                    modelos.Parcela(
                        **comunes,
                        id=id_,
                        numero_orden=i,
                        sigpac_provincia=13,
                        sigpac_municipio=1,
                        sigpac_agregado=0,
                        sigpac_zona=0,
                        sigpac_poligono=1,
                        sigpac_parcela=i,
                        sigpac_recinto=1,
                        superficie=Decimal("4.2"),
                        uso_sigpac="VI",
                        aprovechamiento="cultivo",
                        sistema_explotacion="secano",
                        protegido=False,
                    )
                )
            s.commit()

    def id(self, nombre: str) -> uuid.UUID:
        return uuid.uuid5(uuid.NAMESPACE_URL, f"{self.correo} {nombre}")

    def tratar(
        self,
        fecha: date,
        parcelas: list[tuple[int, str | None]],
        productos: list[tuple[int, str]],
        plaga: str | None = PLAGA_MILDIU_VID,
        eficacia: str | None = "buena",
        anulado: bool = False,
    ) -> uuid.UUID:
        """Guarda un tratamiento: parcelas (índice, cultivo) y productos (índice, cantidad)."""
        id_ = self.id(f"tratamiento {self.creados}")
        self.creados += 1
        with Session(self.bd) as s:
            s.add(
                modelos.Tratamiento(
                    id=id_,
                    explotacion_id=self.explotacion,
                    fecha=fecha,
                    problema="Mildiu",
                    codigo_plaga=plaga,
                    aplicador_id=self.aplicador,
                    equipo_id=self.equipo,
                    eficacia=eficacia,
                    registrado_en=MOMENTO,
                    fecha_registro=HOY,
                    anulado=anulado,
                    recibido_en=MOMENTO,
                )
            )
            s.flush()
            for i, cultivo in parcelas:
                s.add(
                    modelos.TratamientoParcela(
                        tratamiento_id=id_,
                        parcela_id=self.parcelas[i],
                        superficie_tratada=Decimal("3.5"),
                        cultivo_especie="Vid",
                        cultivo_variedad="Airén",
                        codigo_cultivo=cultivo,
                    )
                )
            for i, cantidad in productos:
                s.add(
                    modelos.TratamientoProducto(
                        tratamiento_id=id_,
                        producto_id=self.productos[i],
                        cantidad=Decimal(cantidad),
                        unidad_medida=PRODUCTOS[i][1],
                    )
                )
            s.commit()
        return id_

    def _lineas(self) -> tuple[list[tuple[int, str | None]], list[tuple[int, str]]]:
        parcelas = self.azar.sample(range(len(self.parcelas)), self.azar.randint(1, 3))
        productos = self.azar.sample(range(len(PRODUCTOS)), self.azar.randint(1, 2))
        return (
            [(i, self.azar.choice(CULTIVOS)) for i in parcelas],
            [(i, self.azar.choice(("5", "20", "60"))) for i in productos],
        )

    def tratar_al_azar(self) -> uuid.UUID:
        parcelas, productos = self._lineas()
        if self.azar.random() < 0.1:
            parcelas = [(i, None) for i, _ in parcelas]  # anterior a la 008
        return self.tratar(
            HOY - timedelta(days=self.azar.randrange(120)),
            parcelas,
            productos,
            plaga=self.azar.choice(PLAGAS),
            eficacia=self.azar.choice(("buena", "mala", None)),
            anulado=self.azar.random() < 0.15,
        )

    def borrador(
        self, parcelas: list[tuple[int, str | None]], productos: list[tuple[int, str]], **otros: Any
    ) -> dict[str, Any]:
        return {
            "fecha": HOY.isoformat(),
            "problema": "Mildiu",
            "codigoPlaga": PLAGA_MILDIU_VID,
            "aplicadorId": str(self.aplicador),
            "equipoId": str(self.equipo),
            "eficacia": "buena",
            "parcelas": [
                {
                    "parcelaId": str(self.parcelas[i]),
                    "superficieTratada": 3.5,
                    "cultivoEspecie": "Vid",
                    "cultivoVariedad": "Airén",
                    "codigoCultivo": cultivo,
                }
                for i, cultivo in parcelas
            ],
            "productos": [
                {
                    "productoId": str(self.productos[i]),
                    "cantidad": float(cantidad),
                    "unidadMedida": PRODUCTOS[i][1],
                }
                for i, cantidad in productos
            ],
        } | otros

    def borrador_al_azar(self, **otros: Any) -> dict[str, Any]:
        fecha = HOY - timedelta(days=self.azar.randrange(60))
        plaga = self.azar.choice(PLAGAS)
        return self.borrador(
            *self._lineas(), **({"fecha": fecha.isoformat(), "codigoPlaga": plaga} | otros)
        )


def _comprobar(cliente: TestClient, borrador: dict[str, Any]) -> list[dict[str, Any]]:
    respuesta = cliente.post("/api/avisos/comprobar", json=borrador)
    assert respuesta.status_code == 200, respuesta.text
    avisos: list[dict[str, Any]] = respuesta.json()["avisos"]
    return avisos


def _de_la_explotacion(cliente: TestClient) -> list[dict[str, Any]]:
    respuesta = cliente.get("/api/avisos")
    assert respuesta.status_code == 200, respuesta.text
    lista: list[dict[str, Any]] = respuesta.json()
    return lista


# --- Los mismos avisos que antes ---


def _con_fuentes_numeradas(datos: Any, fuentes: list[Any]) -> Any:
    """Cambia cada fuente por su posición en `fuentes`, para no repetir su texto en el fichero."""
    if isinstance(datos, list):
        return [_con_fuentes_numeradas(d, fuentes) for d in datos]
    if not isinstance(datos, dict):
        return datos
    resultado = {k: _con_fuentes_numeradas(v, fuentes) for k, v in datos.items() if k != "fuentes"}
    if "fuentes" in datos:
        for f in datos["fuentes"]:
            if f not in fuentes:
                fuentes.append(f)
        resultado["fuentes"] = [fuentes.index(f) for f in datos["fuentes"]]
    return resultado


@pytest.mark.usefixtures("listado", "corpus")
def test_req86_los_avisos_son_los_mismos_que_antes_de_cambiar_las_lecturas(
    cliente: TestClient, bd: Engine
) -> None:
    """REQ-80, REQ-85, REQ-86 y REQ-87: mismos avisos, orden y fuentes en las tres operaciones."""
    entrar(cliente, "vecino@example.com")
    vecino = Cuaderno(bd, "vecino@example.com")
    for _ in range(10):
        vecino.tratar_al_azar()
    entrar(cliente, "ana@example.com")
    ana = Cuaderno(bd, "ana@example.com")
    ids = [ana.tratar_al_azar() for _ in range(80)]
    borradores = [ana.borrador_al_azar() for _ in range(30)]
    # El de un tratamiento ya guardado no se compara consigo mismo.
    borradores += [ana.borrador_al_azar(id=str(id_)) for id_ in ids[:10]]

    fuentes: list[Any] = []
    obtenido = {
        "explotacion": _con_fuentes_numeradas(_de_la_explotacion(cliente), fuentes),
        "comprobar": [_con_fuentes_numeradas(_comprobar(cliente, b), fuentes) for b in borradores],
        "tratamiento": [
            _con_fuentes_numeradas(cliente.get(f"/api/tratamientos/{id_}/avisos").json(), fuentes)
            for id_ in ids[:10]
        ],
        "fuentes": fuentes,
    }
    esperado = json.loads(ANTES.read_text(encoding="utf-8"))
    assert obtenido == esperado
    # Los datos ejercitan todos los tipos de aviso, también el intervalo en las dos operaciones.
    for operacion in ("explotacion", "comprobar"):
        texto = json.dumps(esperado[operacion])
        assert texto.count('"intervalo_menor"') >= 5
    assert len({a["tipo"] for t in esperado["explotacion"] for a in t["avisos"]}) == 10


# --- Cuánto se lee ---


@dataclass
class Lecturas:
    consultas: int = 0
    filas: int = 0


@contextmanager
def contar(bd: Engine) -> Iterator[Lecturas]:
    """Cuenta las consultas a la base y las filas que devuelven."""
    lecturas = Lecturas()

    def anotar(_conexion: object, cursor: Any, sentencia: str, *_: object) -> None:
        lecturas.consultas += 1
        if sentencia.lstrip().upper().startswith("SELECT"):
            lecturas.filas += cursor.rowcount

    event.listen(bd, "after_cursor_execute", anotar)
    try:
        yield lecturas
    finally:
        event.remove(bd, "after_cursor_execute", anotar)


@pytest.mark.usefixtures("listado", "corpus")
def test_req85_comprobar_solo_lee_los_tratamientos_con_la_misma_parcela_y_producto(
    cliente: TestClient, bd: Engine
) -> None:
    """REQ-85: los de otras parcelas, otros productos o anulados no se leen."""
    entrar(cliente, "ana@example.com")
    ana = Cuaderno(bd, "ana@example.com")
    ana.tratar(date(2026, 3, 9), [(0, CULTIVO_VID)], [(1, "5")])
    borrador = ana.borrador([(0, CULTIVO_VID)], [(0, "5")])
    with contar(bd) as pocos:
        antes = _comprobar(cliente, borrador)
    assert [a["tipo"] for a in antes] == ["intervalo_menor"]

    for dia in range(1, 21):
        fecha = date(2026, 2, dia)
        ana.tratar(fecha, [(1, CULTIVO_VID)], [(0, "5")])  # otra parcela
        ana.tratar(fecha, [(0, CULTIVO_VID)], [(5, "5")])  # otro producto
        ana.tratar(fecha, [(0, CULTIVO_VID)], [(0, "5")], anulado=True)
    with contar(bd) as muchos:
        assert _comprobar(cliente, borrador) == antes
    assert muchos == pocos


@pytest.mark.usefixtures("listado", "corpus")
def test_req80_las_consultas_a_la_base_no_crecen_con_los_tratamientos(
    cliente: TestClient, bd: Engine
) -> None:
    """REQ-80: el listado, su fecha y las citas se leen una vez por petición, no una por
    tratamiento, en la lista de la explotación y al comprobar un borrador."""
    entrar(cliente, "ana@example.com")
    ana = Cuaderno(bd, "ana@example.com")

    def tratar(veces: int) -> None:
        for i in range(veces):
            fecha = HOY - timedelta(days=5 * i)
            ana.tratar(fecha, [(i % 6, CULTIVO_VID)], [(0, "20")], eficacia=None)
            ana.tratar(fecha, [(i % 6, CULTIVO_VID)], [(4, "60"), (7, "5")])

    borrador = ana.borrador([(0, CULTIVO_VID)], [(0, "20"), (4, "60")], eficacia=None)
    tratar(2)
    with contar(bd) as lista_corta:
        assert len(_de_la_explotacion(cliente)) == 4
    with contar(bd) as borrador_corto:
        _comprobar(cliente, borrador)

    tratar(20)
    with contar(bd) as lista_larga:
        assert len(_de_la_explotacion(cliente)) == 44
    with contar(bd) as borrador_largo:
        _comprobar(cliente, borrador)
    assert lista_larga.consultas == lista_corta.consultas
    assert borrador_largo.consultas == borrador_corto.consultas
