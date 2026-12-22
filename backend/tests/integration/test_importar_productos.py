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
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import Engine, text
from sqlalchemy.exc import IntegrityError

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
        "SELECT cultivo, plaga, condicionamiento, sistema_cultivo, ambito, tipo_usuario"
        " FROM uso_autorizado WHERE numero_registro = '25269' AND codigo_cultivo = :c"
        " AND plaga = :a",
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


# --- Campos que usan los avisos de la 008 (T-201; research R81) ---


def _uso(bd: Engine, numero: str, cultivo: str, plaga: str) -> dict[str, Any]:
    with bd.connect() as conexion:
        fila = (
            conexion.execute(
                text(
                    "SELECT codigo_plaga, plaga, dosis_min, dosis_max, unidad_dosis, aplicaciones,"
                    " intervalo, intervalo_min_dias FROM uso_autorizado WHERE numero_registro = :n"
                    " AND codigo_cultivo = :c AND codigo_plaga = :p"
                ),
                {"n": numero, "c": cultivo, "p": plaga},
            )
            .mappings()
            .first()
        )
    assert fila is not None
    return dict(fila)


def test_req83_a_req85_campos_nuevos_del_uso(importada: Engine) -> None:
    """REQ-83, REQ-84, REQ-85: plaga con su código, dosis, aplicaciones e intervalo del uso."""
    uso = _uso(importada, "25269", "0101010100000000", "8.62")
    assert uso == {
        "codigo_plaga": "8.62",
        "plaga": "Royas, Pucciniaceae",
        "dosis_min": Decimal("2.0000"),
        "dosis_max": Decimal("2.5000"),
        "unidad_dosis": "Kg/ha",
        "aplicaciones": "1-3",
        "intervalo": "7-14",
        "intervalo_min_dias": 7,
    }


def test_req85_intervalo_literal_y_numero_menor(importada: Engine) -> None:
    """REQ-85: el literal se conserva siempre; el número solo si el formato es interpretable."""
    filas = _filas(
        importada, "SELECT DISTINCT intervalo, intervalo_min_dias FROM uso_autorizado ORDER BY 1"
    )
    assert dict(filas) == {
        "": None,
        "-": None,
        "18": 18,
        "7": 7,
        "7-10": 7,
        "7-14": 7,
        "8": 8,
    }


def test_req84_la_dosis_se_guarda_en_cualquier_unidad(importada: Engine) -> None:
    """REQ-84: la dosis y la unidad se guardan tal como vienen, aunque no se puedan comparar."""
    filas = _filas(
        importada,
        "SELECT DISTINCT unidad_dosis FROM uso_autorizado WHERE dosis_max IS NOT NULL ORDER BY 1",
    )
    assert [f[0] for f in filas] == ["%", "difusores/ha", "g/Hl", "Kg/ha", "l/Tm", "ml/Hl"]
    assert (Decimal("0.3330"),) in _filas(importada, "SELECT dosis_max FROM uso_autorizado")


def test_req82_fecha_de_cancelacion_del_producto(importada: Engine) -> None:
    """REQ-82: la fecha de cancelación del listado se guarda; vacía, NULL."""
    filas = _filas(
        importada,
        "SELECT numero_registro, fecha_cancelacion FROM producto_autorizado"
        " WHERE fecha_cancelacion IS NOT NULL",
    )
    assert filas == [("24826", date(2026, 6, 1))]


def _codigos_listado(clave_codigo: str, clave_nombre: str) -> dict[str, str]:
    return {
        u[clave_codigo]: u[clave_nombre]
        for p in _datos_muestra()["Productos"]
        for u in p.get("USOS", [])
    }


def test_req91_catalogos_de_cultivos_y_plagas(importada: Engine) -> None:
    """REQ-91: los catálogos tienen los códigos y nombres literales que aparecen en los usos."""
    cultivos = dict(_filas(importada, "SELECT codigo, nombre FROM cultivo_listado"))
    plagas = dict(_filas(importada, "SELECT codigo, nombre FROM plaga_listado"))
    assert cultivos == _codigos_listado("CodigoCultivo", "Cultivo")
    assert plagas == _codigos_listado("CodigoAgente", "Agente")
    assert (len(cultivos), len(plagas)) == (18, 23)


def test_req91_importar_dos_veces_no_duplica_los_catalogos(importada: Engine) -> None:
    """REQ-91: repetir la importación deja los mismos catálogos."""
    importar(importada, leer_listado(MUESTRA), FECHA_LISTADO)
    assert _numero(importada, "cultivo_listado") == 18
    assert _numero(importada, "plaga_listado") == 23


def test_req91_un_codigo_que_deja_de_aparecer_sale_del_catalogo(
    importada: Engine, tmp_path: Path
) -> None:
    """REQ-91: sin tratamientos que lo usen, un código que ya no está en los usos desaparece.

    Que se conserve si un tratamiento lo usa se prueba con las columnas de T-205.
    """
    datos = _datos_muestra()
    # ES-01124 ACTLET F tiene dos cultivos que no están en ningún otro producto de la muestra.
    quitado = next(
        p for p in datos["Productos"] if p["DATOSPRODUCTO"]["Num_Registro"] == "ES-01124"
    )
    datos["Productos"].remove(quitado)
    resto = {u["CodigoCultivo"] for p in datos["Productos"] for u in p.get("USOS", [])}
    solo_suyos = {u["CodigoCultivo"] for u in quitado["USOS"]} - resto
    assert solo_suyos
    importar(importada, leer_listado(_escribir(tmp_path / "nuevo.json", datos)), FECHA_LISTADO)
    codigos = {f[0] for f in _filas(importada, "SELECT codigo FROM cultivo_listado")}
    assert codigos == resto


def test_req85_el_intervalo_menor_no_puede_ser_cero(importada: Engine) -> None:
    """REQ-85: CHECK intervalo_min_dias > 0 en la base de datos."""
    with pytest.raises(IntegrityError), importada.begin() as conexion:
        conexion.execute(text("UPDATE uso_autorizado SET intervalo_min_dias = 0"))


def test_req83_la_plaga_del_uso_esta_en_el_catalogo(importada: Engine) -> None:
    """REQ-83: el código de plaga del uso es obligatorio y está en el catálogo de plagas."""
    with pytest.raises(IntegrityError), importada.begin() as conexion:
        conexion.execute(text("UPDATE uso_autorizado SET codigo_plaga = 'no.existe'"))
    with pytest.raises(IntegrityError), importada.begin() as conexion:
        conexion.execute(text("UPDATE uso_autorizado SET codigo_plaga = NULL"))


@pytest.mark.parametrize(
    ("clave", "valor"),
    [("CodigoAgente", ""), ("CodigoAgente", None), ("Dosis_Max", "mucha"), ("Aplicaciones", 3)],
    ids=["codigo-plaga-vacio", "sin-codigo-plaga", "dosis-no-numerica", "aplicaciones-no-texto"],
)
def test_req83_a_req85_un_uso_con_campos_no_validos_no_cambia_nada(
    importada: Engine, tmp_path: Path, clave: str, valor: object
) -> None:
    """REQ-83 a REQ-85: un uso sin código de plaga o con campos de otro tipo no se importa."""
    datos = _datos_muestra()
    uso = datos["Productos"][0]["USOS"][0]
    if valor is None:
        del uso[clave]
    else:
        uso[clave] = valor
    with pytest.raises(ErrorListado):
        listado = leer_listado(_escribir(tmp_path / "malo.json", datos))
        importar(importada, listado, date(2026, 12, 7))
    assert _filas(importada, "SELECT DISTINCT fecha_listado FROM producto_autorizado") == [
        (FECHA_LISTADO,)
    ]


def test_req91_req83_los_codigos_se_guardan_sin_espacios_a_los_lados(
    importada: Engine, tmp_path: Path
) -> None:
    """REQ-91, REQ-83 (T-234): un código con espacios a los lados se guarda sin ellos.

    El listado del 18/12/2026 trae «1.2.1.1 » (Gramíneas anuales) y otras dos plagas con un espacio
    final: guardadas así, el servidor rechazaba el tratamiento y la jerarquía no las reconocía.
    """
    datos = _datos_muestra()
    uso = datos["Productos"][0]["USOS"][0]
    cultivo, plaga = uso["CodigoCultivo"], uso["CodigoAgente"]
    uso["CodigoCultivo"], uso["CodigoAgente"] = f" {cultivo}", f"{plaga} "
    importar(importada, leer_listado(_escribir(tmp_path / "espacios.json", datos)), FECHA_LISTADO)
    for tabla in ("cultivo_listado", "plaga_listado"):
        codigos = [f[0] for f in _filas(importada, f"SELECT codigo FROM {tabla}")]  # noqa: S608
        assert codigos == [c.strip() for c in codigos], tabla
    usos = _filas(importada, "SELECT codigo_cultivo, codigo_plaga FROM uso_autorizado")
    assert all(c == c.strip() and p == p.strip() for c, p in usos)
    assert (cultivo, plaga) in usos
    assert (_numero(importada, "cultivo_listado"), _numero(importada, "plaga_listado")) == (18, 23)
