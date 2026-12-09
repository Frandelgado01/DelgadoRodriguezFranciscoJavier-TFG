"""Importación del listado de productos autorizados del MAPA (T-128; REQ-40, REQ-41; research R27).

La muestra `tests/datos/productos/muestra_listado.json` son 10 productos copiados sin cambios del
listado del 23/11/2026 («Productos Autorizados para el Cuaderno de Explotaciones Agrarias»),
elegidos por sus casos difíciles:

- 25269 HIDRO 40 WG: «10 (AIRE LIBRE) 3 (INVERNADERO)», «14» y «NP»;
- 25913 QUANT LB PRO: plazo vacío;
- ES-01124 ACTLET F: «-» y «28 » (con un espacio al final);
- 11312 DECCOSOL-MF: «NP»;
- 24826 TRIUMPH: cancelado, con «NA»;
- ES-00617 BRITEX TI: vigente con la fecha de caducidad pasada (31/12/2024), «NO PROCEDE»;
- ES-01715 POTTOK: sin usos (no trae la clave USOS);
- 24393 FRUIT FIX PLUS: varios plazos en el mismo cultivo (manzano: «NP» y «7»);
- 21874 HIDRÓXIDO 50WP VALLÉS: nombre con tildes;
- ES-00288 AMPEXIO: sin la clave Condicionamiento.
"""

import json
from datetime import date
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import Engine, text

from cuaderno.servicios.productos_autorizados import (
    ErrorListado,
    importar,
    leer_listado,
)

MUESTRA = Path(__file__).resolve().parents[1] / "datos" / "productos" / "muestra_listado.json"
FECHA_LISTADO = date(2026, 11, 23)


def _datos_muestra() -> dict[str, Any]:
    datos: dict[str, Any] = json.loads(MUESTRA.read_text(encoding="utf-8"))
    return datos


def _escribir(ruta: Path, datos: object) -> Path:
    ruta.write_text(json.dumps(datos, ensure_ascii=False), encoding="utf-8")
    return ruta


def _filas(bd: Engine, consulta: str, **parametros: object) -> list[tuple[Any, ...]]:
    with bd.connect() as conexion:
        return [tuple(f) for f in conexion.execute(text(consulta), parametros)]


def _numero(bd: Engine, tabla: str) -> int:
    # El nombre de la tabla es fijo en cada prueba, no viene de datos externos.
    return int(_filas(bd, f"SELECT count(*) FROM {tabla}")[0][0])  # noqa: S608


def _plazos(bd: Engine, numero: str, codigo_cultivo: str | None = None) -> list[str]:
    consulta = "SELECT plazo_seguridad FROM uso_autorizado WHERE numero_registro = :n"
    if codigo_cultivo is not None:
        consulta += " AND codigo_cultivo = :c"
    return [f[0] for f in _filas(bd, consulta + " ORDER BY id", n=numero, c=codigo_cultivo)]


@pytest.fixture
def importada(bd: Engine) -> Engine:
    importar(bd, leer_listado(MUESTRA), FECHA_LISTADO)
    return bd


def test_importa_todos_los_productos_y_usos_de_la_muestra(importada: Engine) -> None:
    """REQ-40: cada producto y cada uso del listado queda en la base de datos."""
    productos = _datos_muestra()["Productos"]
    assert _numero(importada, "producto_autorizado") == len(productos) == 10
    assert _numero(importada, "uso_autorizado") == sum(len(p.get("USOS", [])) for p in productos)


def test_los_plazos_se_guardan_literales(importada: Engine) -> None:
    """REQ-40: el plazo se guarda tal como figura en el listado, sin interpretarlo ni recortarlo."""
    tomate = "0103010301000000"
    assert set(_plazos(importada, "25269", tomate)) == {"10 (AIRE LIBRE) 3 (INVERNADERO)"}
    assert _plazos(importada, "25913") == [""]
    assert sorted(_plazos(importada, "ES-01124")) == ["-", "28 "]
    assert _plazos(importada, "11312") == ["NP"]
    assert _plazos(importada, "24826") == ["NA"]
    assert _plazos(importada, "ES-00617") == ["NO PROCEDE"]


def test_los_usos_de_un_cultivo_con_varios_plazos_se_guardan_todos(importada: Engine) -> None:
    """REQ-40 (H3-4): un producto con plazos distintos según la plaga en el mismo cultivo."""
    manzano = "0101020501000000"
    assert sorted(_plazos(importada, "24393", manzano)) == ["7", "NP"]


def test_los_textos_del_uso_se_guardan_literales(importada: Engine) -> None:
    """REQ-40: cultivo, plaga, condiciones, sistema, ámbito y tipo de usuario, literales."""
    uso = next(
        u
        for p in _datos_muestra()["Productos"]
        if p["DATOSPRODUCTO"]["Num_Registro"] == "25269"
        for u in p["USOS"]
        if u["CondicionamientoEspecifico"]
    )
    filas = _filas(
        importada,
        "SELECT cultivo, agente, condicionamiento, sistema_cultivo, ambito, tipo_usuario"
        " FROM uso_autorizado WHERE numero_registro = '25269' AND codigo_cultivo = :c"
        " AND agente = :a",
        c=uso["CodigoCultivo"],
        a=uso["Agente"],
    )
    vacio_a_nulo = [v or None for v in (uso["SistemaCultivo"], uso["Ambito"], uso["TipoUsuario"])]
    assert filas[0] == (
        uso["Cultivo"],
        uso["Agente"],
        uso["CondicionamientoEspecifico"],
        *vacio_a_nulo,
    )


def test_datos_del_producto_y_textos_vacios_como_nulos(importada: Engine) -> None:
    """REQ-40, REQ-41: datos del producto literales; lo que falta o está vacío queda NULL."""
    filas = _filas(
        importada,
        "SELECT nombre, titular, formulado, estado, condicionamiento FROM producto_autorizado"
        " WHERE numero_registro = '21874'",
    )
    dp = next(
        p["DATOSPRODUCTO"]
        for p in _datos_muestra()["Productos"]
        if p["DATOSPRODUCTO"]["Num_Registro"] == "21874"
    )
    assert filas == [
        ("HIDRÓXIDO 50WP VALLÉS", dp["Titular"], dp["Formulado"], "Vigente", dp["Condicionamiento"])
    ]
    # AMPEXIO no trae la clave Condicionamiento.
    assert _filas(
        importada,
        "SELECT condicionamiento FROM producto_autorizado WHERE numero_registro = 'ES-00288'",
    ) == [(None,)]


def test_producto_sin_usos(importada: Engine) -> None:
    """REQ-40: un producto sin usos se importa igual (3 en el listado completo)."""
    assert _filas(
        importada, "SELECT nombre FROM producto_autorizado WHERE numero_registro = 'ES-01715'"
    ) == [("POTTOK",)]
    assert _plazos(importada, "ES-01715") == []


def test_cancelado_y_caducado_conservan_estado_y_fecha(importada: Engine) -> None:
    """REQ-41: el estado es el literal del listado y la fecha de caducidad se guarda como fecha."""
    filas = _filas(
        importada,
        "SELECT numero_registro, estado, fecha_caducidad FROM producto_autorizado"
        " WHERE numero_registro IN ('24826', 'ES-00617', '25269') ORDER BY numero_registro",
    )
    assert filas == [
        ("24826", "Cancelado", None),
        ("25269", "Vigente", date(2027, 6, 30)),
        ("ES-00617", "Vigente", date(2024, 12, 31)),
    ]


def test_se_guarda_la_fecha_del_listado(importada: Engine) -> None:
    """REQ-40: cada producto lleva la fecha del listado del que sale."""
    assert _filas(importada, "SELECT DISTINCT fecha_listado FROM producto_autorizado") == [
        (FECHA_LISTADO,)
    ]


def test_importar_dos_veces_no_duplica(importada: Engine) -> None:
    """REQ-40: repetir la importación deja los mismos productos y usos."""
    productos = _numero(importada, "producto_autorizado")
    usos = _numero(importada, "uso_autorizado")
    importar(importada, leer_listado(MUESTRA), FECHA_LISTADO)
    assert _numero(importada, "producto_autorizado") == productos
    assert _numero(importada, "uso_autorizado") == usos


def test_una_importacion_nueva_sustituye_a_la_anterior(importada: Engine, tmp_path: Path) -> None:
    """REQ-40, REQ-41: lo que ya no figura en el listado nuevo desaparece, y cambia la fecha."""
    datos = _datos_muestra()
    datos["Productos"] = [
        p for p in datos["Productos"] if p["DATOSPRODUCTO"]["Num_Registro"] != "11312"
    ]
    importar(importada, leer_listado(_escribir(tmp_path / "nuevo.json", datos)), date(2026, 12, 7))
    assert _numero(importada, "producto_autorizado") == 9
    assert _plazos(importada, "11312") == []
    assert _filas(importada, "SELECT DISTINCT fecha_listado FROM producto_autorizado") == [
        (date(2026, 12, 7),)
    ]


@pytest.mark.parametrize(
    "contenido",
    [
        "{no es JSON",
        json.dumps({"otra": []}),
        json.dumps({"Productos": [{"DATOSPRODUCTO": {"Nombre": "SIN NÚMERO", "Estado": "X"}}]}),
        json.dumps(
            {
                "Productos": [
                    {
                        "DATOSPRODUCTO": {
                            "Num_Registro": "1",
                            "Nombre": "FECHA RARA",
                            "Estado": "Vigente",
                            "Fecha_Caducidad": "31-12-2027",
                        }
                    }
                ]
            }
        ),
        json.dumps(
            {
                "Productos": [
                    {
                        "DATOSPRODUCTO": {"Num_Registro": "1", "Nombre": "X", "Estado": "Vigente"},
                        "USOS": [{"Cultivo": "Tomate", "Plazo Seguridad": "3"}],
                    }
                ]
            }
        ),
    ],
    ids=["no-json", "sin-productos", "sin-numero", "fecha-no-valida", "uso-sin-codigo"],
)
def test_un_fichero_mal_formado_no_cambia_nada(
    importada: Engine, tmp_path: Path, contenido: str
) -> None:
    """REQ-40: un fichero que no es un listado válido no cambia la importación anterior."""
    ruta = tmp_path / "malo.json"
    ruta.write_text(contenido, encoding="utf-8")
    with pytest.raises(ErrorListado):
        importar(importada, leer_listado(ruta), date(2026, 12, 7))
    assert _numero(importada, "producto_autorizado") == 10
    assert _filas(importada, "SELECT DISTINCT fecha_listado FROM producto_autorizado") == [
        (FECHA_LISTADO,)
    ]


def test_un_fallo_al_guardar_deshace_toda_la_importacion(importada: Engine, tmp_path: Path) -> None:
    """REQ-40: es una transacción; un número de registro repetido no deja nada a medias."""
    datos = _datos_muestra()
    datos["Productos"].append(datos["Productos"][0])
    with pytest.raises(ErrorListado):
        listado = leer_listado(_escribir(tmp_path / "repetido.json", datos))
        importar(importada, listado, date(2026, 12, 7))
    assert _numero(importada, "producto_autorizado") == 10
    assert _numero(importada, "uso_autorizado") == sum(
        len(p.get("USOS", [])) for p in _datos_muestra()["Productos"]
    )
