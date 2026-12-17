"""Evaluación de los avisos con los tratamientos de referencia (T-224; REQ-92; SC-801; R88).

Con un fichero de muestra escrito en cada prueba, no con `evaluacion/tratamientos.yaml`: los avisos
se calculan con las reglas de T-214, sin base de datos, sin red y sin cliente de Claude. La tabla
tiene una fila por tratamiento con los avisos esperados, los obtenidos y si coinciden, y el total;
termina con código 1 si alguno no coincide o hay tratamientos sin revisar.
"""

import socket
import subprocess
import sys
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
import yaml

from cuaderno.avisos.evaluacion import ErrorReferencia, cargar, codigo_salida, evaluar, tabla

RAIZ_BACKEND = Path(__file__).resolve().parents[2]
SCRIPT = RAIZ_BACKEND / "scripts" / "evaluar_avisos.py"

VID, VINIF, OLIVO = "0101020700000000", "0101020702000000", "0101020200000000"
MILDIU, POLILLA = "8.48.5.3", "6.2.4.22.14"

# Un producto como en el listado: los literales, sin interpretar (los interpreta `cargar`).
PRODUCTO: dict[str, Any] = {
    "DATOSPRODUCTO": {
        "Num_Registro": "ES-00288",
        "Nombre": "AMPEXIO",
        "Estado": "Vigente",
        "Fecha_Caducidad": "2027/06/30",
        "Fecha_Cancelacion": "",
    },
    "USOS": [
        {
            "CodigoCultivo": VID,
            "Cultivo": "Vid",
            "CodigoAgente": MILDIU,
            "Agente": "Mildiu de la vid, Plasmopara viticola",
            "Dosis_Min": 0.5,
            "Dosis_Max": 0.5,
            "Unidad Medida dosis": "Kg/ha",
            "Plazo Seguridad": "28",
            "Aplicaciones": "1-3",
            "IntervaloAplicaciones": "8-14",
            "CondicionamientoEspecifico": "Aplicar en pulverización.",
        }
    ],
}


def _tratamiento(id_: str, esperados: list[dict[str, str]], **cambios: Any) -> dict[str, Any]:
    datos: dict[str, Any] = {
        "id": id_,
        "caso": f"Caso {id_}",
        "revisada": True,
        "fecha": "2026-06-10",
        "eficacia": "buena",
        "plaga": MILDIU,
        "parcelas": [{"id": "P1", "cultivo": VINIF, "superficie": 2}],
        "productos": [
            {"numero_registro": "ES-00288", "nombre": "AMPEXIO", "cantidad": 1, "unidad": "kg"}
        ],
        "otros": [],
        "esperados": esperados,
    }
    return {**datos, **cambios}


CORRECTO = _tratamiento("C01", [])
DOSIS = _tratamiento(
    "S01",
    [{"tipo": "dosis_superior"}],
    productos=[
        {"numero_registro": "ES-00288", "nombre": "AMPEXIO", "cantidad": 1.5, "unidad": "kg"}
    ],
)
DOS_PARCELAS = _tratamiento(
    "U01",
    [{"tipo": "cultivo_no_autorizado", "parcela": "P2"}],
    parcelas=[
        {"id": "P1", "cultivo": VINIF, "superficie": 2},
        {"id": "P2", "cultivo": OLIVO, "superficie": 3},
    ],
    productos=[
        {"numero_registro": "ES-00288", "nombre": "AMPEXIO", "cantidad": 2.5, "unidad": "kg"}
    ],
)
INTERVALO = _tratamiento(
    "I01",
    [{"tipo": "intervalo_menor", "parcela": "P1"}],
    fecha="2026-06-15",
    otros=[{"fecha": "2026-06-10", "parcelas": ["P1"], "productos": ["ES-00288"]}],
)
SIN_EFICACIA = _tratamiento("E01", [{"tipo": "falta_eficacia"}], fecha="2026-11-17", eficacia=None)


def _fichero(tmp_path: Path, tratamientos: list[dict[str, Any]], **cambios: Any) -> Path:
    documento = {
        "fecha_listado": "2026-11-23",
        "hoy": "2026-12-17",
        "tratamientos": tratamientos,
        "productos": [PRODUCTO],
        **cambios,
    }
    ruta = tmp_path / "tratamientos.yaml"
    ruta.write_text(
        yaml.safe_dump(documento, allow_unicode=True, sort_keys=False), encoding="utf-8"
    )
    return ruta


@pytest.fixture
def sin_red(monkeypatch: pytest.MonkeyPatch) -> None:
    """Cualquier intento de conexión (base de datos, Claude u otra) hace fallar la prueba."""

    def prohibido(*_: object, **__: object) -> None:
        raise AssertionError("La evaluación de los avisos no puede usar la red")

    monkeypatch.setattr(socket.socket, "connect", prohibido)
    monkeypatch.setattr(socket, "create_connection", prohibido)


# --- Lectura del fichero ---


def test_req92_lee_los_productos_con_la_misma_interpretacion_que_la_importacion(
    tmp_path: Path,
) -> None:
    referencia = cargar(_fichero(tmp_path, [CORRECTO]))

    assert referencia.fecha_listado == date(2026, 11, 23)
    assert referencia.hoy == date(2026, 12, 17)
    producto = referencia.productos["ES-00288"]
    assert (producto.nombre, producto.estado) == ("AMPEXIO", "Vigente")
    assert producto.fecha_caducidad == date(2027, 6, 30)
    assert producto.fecha_cancelacion is None
    [uso] = producto.usos
    assert (uso.codigo_cultivo, uso.codigo_plaga, uso.dosis_max) == (VID, MILDIU, Decimal("0.5"))
    assert (uso.intervalo, uso.intervalo_min_dias) == ("8-14", 8)
    assert [t.id for t in referencia.tratamientos] == ["C01"]


@pytest.mark.parametrize(
    "cambios",
    [
        {"tratamientos": None},
        {"hoy": "17/12/2026"},
        {"productos": [{"DATOSPRODUCTO": {"Nombre": "SIN NÚMERO"}}]},
    ],
    ids=["sin tratamientos", "fecha mal escrita", "producto sin número"],
)
def test_req92_un_fichero_mal_formado_se_explica(tmp_path: Path, cambios: dict[str, Any]) -> None:
    with pytest.raises(ErrorReferencia):
        cargar(_fichero(tmp_path, [CORRECTO], **cambios))


def test_req92_un_tratamiento_sin_el_campo_revisada_cuenta_como_sin_revisar(tmp_path: Path) -> None:
    sin_campo = {k: v for k, v in CORRECTO.items() if k != "revisada"}
    [caso] = cargar(_fichero(tmp_path, [sin_campo])).tratamientos
    assert caso.revisada is False


# --- Cálculo ---


def test_req92_calcula_con_las_reglas_sin_base_de_datos_ni_red(
    tmp_path: Path, sin_red: None
) -> None:
    filas = evaluar(
        cargar(_fichero(tmp_path, [CORRECTO, DOSIS, DOS_PARCELAS, INTERVALO, SIN_EFICACIA]))
    )

    assert [(f.id, f.obtenidos, f.coincide) for f in filas] == [
        ("C01", (), True),
        ("S01", (("dosis_superior", None),), True),
        ("U01", (("cultivo_no_autorizado", "P2"),), True),
        ("I01", (("intervalo_menor", "P1"),), True),
        ("E01", (("falta_eficacia", None),), True),
    ]


def test_req92_no_coincide_si_falta_sobra_o_cambia_la_parcela(tmp_path: Path) -> None:
    filas = evaluar(
        cargar(
            _fichero(
                tmp_path,
                [
                    {**DOSIS, "id": "X1", "esperados": []},
                    {**CORRECTO, "id": "X2", "esperados": [{"tipo": "dosis_superior"}]},
                    {
                        **DOS_PARCELAS,
                        "id": "X3",
                        "esperados": [{"tipo": "cultivo_no_autorizado", "parcela": "P1"}],
                    },
                    {**DOS_PARCELAS, "id": "X4", "esperados": [{"tipo": "cultivo_no_autorizado"}]},
                ],
            )
        )
    )
    assert [f.coincide for f in filas] == [False, False, False, False]


def test_req92_el_orden_de_los_esperados_no_importa(tmp_path: Path) -> None:
    los_dos = {
        **DOSIS,
        "eficacia": None,
        "fecha": "2026-12-01",
        "esperados": [{"tipo": "falta_eficacia"}, {"tipo": "dosis_superior"}],
    }
    al_reves = {**los_dos, "id": "S02", "esperados": list(reversed(los_dos["esperados"]))}
    filas = evaluar(cargar(_fichero(tmp_path, [los_dos, al_reves])))
    assert [f.coincide for f in filas] == [True, True]


# --- Tabla y código de salida ---


def test_req92_la_tabla_tiene_una_fila_por_tratamiento_y_el_total(tmp_path: Path) -> None:
    sin_revisar = {**INTERVALO, "revisada": False}
    mal = {**CORRECTO, "id": "X1", "esperados": [{"tipo": "dosis_superior"}]}
    texto = tabla(evaluar(cargar(_fichero(tmp_path, [CORRECTO, DOS_PARCELAS, sin_revisar, mal]))))

    lineas = texto.splitlines()
    assert lineas[0] == "| Tratamiento | Revisado | Esperados | Obtenidos | Coincide |"
    assert lineas[1] == "| --- | --- | --- | --- | --- |"
    assert lineas[2] == "| C01 | sí | — | — | sí |"
    assert (
        lineas[3] == "| U01 | sí | cultivo_no_autorizado (P2) | cultivo_no_autorizado (P2) | sí |"
    )
    assert lineas[4] == "| I01 | no | intervalo_menor (P1) | intervalo_menor (P1) | sí |"
    assert lineas[5] == "| X1 | sí | dosis_superior | — | no |"
    assert lineas[6] == ""
    assert lineas[7] == "Coinciden 3 de 4 (75 %). Sin revisar: 1."


def test_req92_varios_avisos_van_en_la_misma_celda_en_orden(tmp_path: Path) -> None:
    los_dos = {
        **DOSIS,
        "eficacia": None,
        "fecha": "2026-12-01",
        "esperados": [{"tipo": "falta_eficacia"}, {"tipo": "dosis_superior"}],
    }
    texto = tabla(evaluar(cargar(_fichero(tmp_path, [los_dos]))))
    assert (
        "| S01 | sí | dosis_superior, falta_eficacia | dosis_superior, falta_eficacia | sí |"
        in texto
    )


@pytest.mark.parametrize(
    ("tratamientos", "codigo"),
    [
        ([CORRECTO, DOSIS], 0),
        ([CORRECTO, {**DOSIS, "esperados": []}], 1),
        ([CORRECTO, {**DOSIS, "revisada": False}], 1),
    ],
    ids=["todo coincide y revisado", "uno no coincide", "uno sin revisar"],
)
def test_sc801_codigo_de_salida(
    tmp_path: Path, tratamientos: list[dict[str, Any]], codigo: int
) -> None:
    assert codigo_salida(evaluar(cargar(_fichero(tmp_path, tratamientos)))) == codigo


# --- Script ---


def _ejecutar(*argumentos: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603 (script del repositorio con el mismo intérprete)
        [sys.executable, str(SCRIPT), *argumentos],
        capture_output=True,
        text=True,
        encoding="utf-8",
        cwd=RAIZ_BACKEND,
        check=False,
    )


def test_sc801_el_script_escribe_la_tabla_y_termina_bien_si_todo_coincide(tmp_path: Path) -> None:
    informe = tmp_path / "informes" / "avisos.md"
    resultado = _ejecutar(str(_fichero(tmp_path, [CORRECTO, DOSIS])), "--informe", str(informe))

    assert resultado.returncode == 0, resultado.stderr
    assert "| S01 | sí | dosis_superior | dosis_superior | sí |" in resultado.stdout
    assert "Coinciden 2 de 2 (100 %). Sin revisar: 0." in resultado.stdout
    assert informe.read_text(encoding="utf-8") == resultado.stdout


def test_sc801_el_script_termina_con_1_si_hay_tratamientos_sin_revisar(tmp_path: Path) -> None:
    resultado = _ejecutar(str(_fichero(tmp_path, [{**CORRECTO, "revisada": False}])))
    assert resultado.returncode == 1
    assert "Sin revisar: 1." in resultado.stdout


def test_sc801_el_script_explica_un_fichero_mal_formado(tmp_path: Path) -> None:
    resultado = _ejecutar(str(_fichero(tmp_path, [CORRECTO], tratamientos=None)))
    assert resultado.returncode == 2
    assert "tratamientos" in resultado.stderr
