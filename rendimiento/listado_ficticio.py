"""Escribe un listado de productos FICTICIO con el tamaño del real, para medir en el CI (T-231).

El listado del MAPA (unos 50 MB) no se versiona. Este tiene su formato y sus mismas cifras (listado
del 18/12/2026): 2 120 productos, 64 974 usos, 453 cultivos y 723 plagas. Los cinco primeros
productos, que son los que usa `sembrar.py`, tienen los mismos usos que los cinco reales con los que
se midió en el portátil. Los nombres, los números y las dosis son inventados.

Uso:  python listado_ficticio.py <fichero.json>
"""

import json
import sys
from pathlib import Path

PRODUCTOS = 2_120
USOS = 64_974
CULTIVOS = 453
PLAGAS = 723
VID = "0101020700000000"
# Usos en total y en la vid de los cinco primeros productos.
PRIMEROS = ((1, 1), (18, 3), (32, 2), (15, 3), (18, 3))

CODIGOS_CULTIVO = [VID] + [f"02{i:04d}0000000000" for i in range(1, CULTIVOS)]
CODIGOS_PLAGA = [f"9.{i // 30 + 1}.{i % 30 + 1}" for i in range(PLAGAS)]


def uso(cultivo: int, plaga: int, con_condiciones: bool = True) -> dict[str, object]:
    return {
        "CodigoCultivo": CODIGOS_CULTIVO[cultivo],
        "Cultivo": "Vid" if cultivo == 0 else f"Cultivo {cultivo:04d}",
        "CodigoAgente": CODIGOS_PLAGA[plaga],
        "Agente": f"Plaga ficticia número {plaga:05d}",
        "Dosis_Min": 10.0,
        "Dosis_Max": 30.0,
        "Unidad Medida dosis": "Kg/ha",
        "Plazo Seguridad": "21",
        "Aplicaciones": "1-3",
        "IntervaloAplicaciones": "7",
        "CondicionamientoEspecifico": "Condición ficticia. " * 10 if con_condiciones else "",
        "TipoUsuario": "",
        "Ambito": "",
        "SistemaCultivo": "",
    }


def producto(numero: int, usos: list[dict[str, object]]) -> dict[str, object]:
    return {
        "DATOSPRODUCTO": {
            "Num_Registro": f"{numero:05d}",
            "Nombre": f"FICTICIO {numero}",
            "Titular": "TITULAR FICTICIO",
            "Formulado": "",
            "Estado": "Vigente",
            "Fecha_Caducidad": "2099/12/31",
            "Fecha_Cancelacion": "",
            "Condicionamiento": "",
        },
        "USOS": usos,
    }


def main() -> int:
    productos = [
        producto(n, [uso(0 if i < en_vid else i, i) for i in range(total)])
        for n, (total, en_vid) in enumerate(PRIMEROS, 1)
    ]
    quedan = USOS - sum(total for total, _ in PRIMEROS)
    resto = PRODUCTOS - len(PRIMEROS)
    for k in range(resto):
        cuantos = quedan // resto + (k < quedan % resto)
        inicio = k * 31
        productos.append(
            producto(
                k + len(PRIMEROS) + 1,
                [
                    uso((inicio + i) % CULTIVOS, (inicio + i) % PLAGAS, (inicio + i) % 11 != 0)
                    for i in range(cuantos)
                ],
            )
        )
    Path(sys.argv[1]).write_text(json.dumps({"Productos": productos}), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
