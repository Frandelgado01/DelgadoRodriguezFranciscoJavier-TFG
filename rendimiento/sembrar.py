"""Siembra la base de la prueba de rendimiento (T-231 de la 008; R12 de la 001; constitución).

50 explotaciones, con 30 parcelas y 1 000 tratamientos (unos tres años) cada una, sobre una base ya
migrada y con el listado del MAPA y el corpus cargados. Solo escribe en una base cuyo nombre acabe
en `_k6`, para no tocar los datos de la demo. Escribe en `sesiones.json` (ignorado por git) una
sesión y un borrador por parcela para `avisos.js`. Los pasos están en `rendimiento/README.md`.
"""

import json
import os
import random
import sys
import uuid
from datetime import UTC, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path

from sqlalchemy import create_engine, insert, text
from sqlmodel import Session, SQLModel

from cuaderno import modelos
from cuaderno.config import ZONA_HORARIA
from cuaderno.servicios.sesiones import crear_sesion

EXPLOTACIONES = 50
PARCELAS = 30
TRATAMIENTOS = 1_000
DIAS = 3 * 365
PRODUCTOS = 5
SUPERFICIE = Decimal("4.20")
TRATADA = Decimal("3.50")
VID = "0101020700000000"
SALIDA = Path(__file__).with_name("sesiones.json")

# Productos vigentes con dosis máxima en kg/ha para una plaga de la vid.
USOS = text("""
    SELECT DISTINCT ON (u.numero_registro) u.numero_registro, p.nombre, u.codigo_plaga, u.dosis_max
    FROM uso_autorizado u JOIN producto_autorizado p USING (numero_registro)
    WHERE u.codigo_cultivo = :vid AND u.unidad_dosis = 'Kg/ha' AND u.dosis_max IS NOT NULL
      AND p.estado = 'Vigente' AND p.fecha_caducidad >= CURRENT_DATE
    ORDER BY u.numero_registro, u.codigo_plaga LIMIT :limite
""")


def main() -> int:
    motor = create_engine(os.environ["URL_BASE_DATOS"])
    if not (motor.url.database or "").endswith("_k6"):
        print("La base tiene que acabar en _k6: no se siembra.", file=sys.stderr)
        return 1
    azar = random.Random(231)  # noqa: S311 - datos de prueba reproducibles
    ahora = datetime.now(UTC)
    hoy = ahora.astimezone(ZONA_HORARIA).date()
    sesiones = []
    with Session(motor) as s:
        usos = s.connection().execute(USOS, {"vid": VID, "limite": PRODUCTOS}).all()
        if len(usos) < PRODUCTOS:
            print("Falta cargar el listado del MAPA en la base.", file=sys.stderr)
            return 1

        def guardar(modelo: type[SQLModel], filas: list[dict[str, object]]) -> None:
            s.connection().execute(insert(modelo), filas)

        for n in range(EXPLOTACIONES):
            usuario, explotacion, aplicador, equipo = (uuid.uuid4() for _ in range(4))
            guardar(
                modelos.Usuario,
                [
                    {
                        "id": usuario,
                        "correo": f"k6-{n}@example.com",
                        "hash_contrasena": "sin-acceso",
                        "creado_en": ahora,
                    }
                ],
            )
            guardar(
                modelos.Explotacion,
                [
                    {
                        "id": explotacion,
                        "usuario_id": usuario,
                        "ultimo_numero_parcela": PARCELAS,
                        "creada_en": ahora,
                    }
                ],
            )
            comunes = {"explotacion_id": explotacion, "estado": "activa"}
            guardar(
                modelos.Persona,
                [
                    {
                        **comunes,
                        "id": aplicador,
                        "nombre": "Aplicador",
                        "tipo": "aplicador",
                        "numero_carne": "K6",
                    }
                ],
            )
            guardar(
                modelos.Equipo,
                [
                    {
                        **comunes,
                        "id": equipo,
                        "descripcion": "Pulverizador",
                        "fecha_adquisicion_o_inspeccion": hoy,
                    }
                ],
            )
            productos = [uuid.uuid4() for _ in usos]
            guardar(
                modelos.Producto,
                [
                    {
                        **comunes,
                        "id": id_,
                        "nombre_comercial": uso.nombre[:150],
                        "numero_registro": uso.numero_registro,
                    }
                    for id_, uso in zip(productos, usos, strict=True)
                ],
            )
            parcelas = [uuid.uuid4() for _ in range(PARCELAS)]
            guardar(
                modelos.Parcela,
                [
                    {
                        **comunes,
                        "id": id_,
                        "numero_orden": i,
                        "sigpac_provincia": 13,
                        "sigpac_municipio": 1,
                        "sigpac_agregado": 0,
                        "sigpac_zona": 0,
                        "sigpac_poligono": 1,
                        "sigpac_parcela": i,
                        "sigpac_recinto": 1,
                        "superficie": SUPERFICIE,
                        "uso_sigpac": "VI",
                        "aprovechamiento": "cultivo",
                        "cultivo_lenoso": True,
                        "cultivo_especie": "Vitis vinifera",
                        "cultivo_variedad": "Airén",
                        "sistema_explotacion": "secano",
                        "protegido": False,
                    }
                    for i, id_ in enumerate(parcelas, 1)
                ],
            )
            tratamientos, lineas, aplicados = [], [], []
            for _ in range(TRATAMIENTOS):
                id_ = uuid.uuid4()
                fecha = hoy - timedelta(days=azar.randrange(DIAS))
                momento = datetime.combine(fecha, time(12), ZONA_HORARIA)
                cual = azar.randrange(PRODUCTOS)
                tratamientos.append(
                    {
                        "id": id_,
                        "explotacion_id": explotacion,
                        "fecha": fecha,
                        "problema": "Plaga de la vid",
                        "codigo_plaga": usos[cual].codigo_plaga,
                        "aplicador_id": aplicador,
                        "equipo_id": equipo,
                        "eficacia": "buena",
                        "registrado_en": momento,
                        "fecha_registro": fecha,
                        "recibido_en": momento,
                    }
                )
                lineas.append(
                    {
                        "tratamiento_id": id_,
                        "parcela_id": azar.choice(parcelas),
                        "superficie_tratada": TRATADA,
                        "cultivo_especie": "Vitis vinifera",
                        "cultivo_variedad": "Airén",
                        "codigo_cultivo": VID,
                    }
                )
                aplicados.append(
                    {
                        "tratamiento_id": id_,
                        "producto_id": productos[cual],
                        "cantidad": usos[cual].dosis_max * TRATADA,
                        "unidad_medida": "kg",
                    }
                )
            guardar(modelos.Tratamiento, tratamientos)
            guardar(modelos.TratamientoParcela, lineas)
            guardar(modelos.TratamientoProducto, aplicados)
            # Un borrador por parcela, con el doble de la dosis máxima: siempre hay un aviso.
            borradores = [
                {
                    "fecha": hoy.isoformat(),
                    "problema": "Plaga de la vid",
                    "codigoPlaga": usos[i % PRODUCTOS].codigo_plaga,
                    "aplicadorId": str(aplicador),
                    "equipoId": str(equipo),
                    "parcelas": [
                        {
                            "parcelaId": str(parcela),
                            "superficieTratada": float(TRATADA),
                            "cultivoEspecie": "Vitis vinifera",
                            "cultivoVariedad": "Airén",
                            "codigoCultivo": VID,
                        }
                    ],
                    "productos": [
                        {
                            "productoId": str(productos[i % PRODUCTOS]),
                            "cantidad": float(usos[i % PRODUCTOS].dosis_max * TRATADA * 2),
                            "unidadMedida": "kg",
                        }
                    ],
                }
                for i, parcela in enumerate(parcelas)
            ]
            token = crear_sesion(s, usuario, ahora)
            sesiones.append({"token": token, "borradores": borradores})
        s.commit()
        s.connection().execute(text("ANALYZE"))
        s.commit()
    SALIDA.write_text(json.dumps(sesiones), encoding="utf-8")
    print(
        f"Sembradas {EXPLOTACIONES} explotaciones con {PARCELAS} parcelas y "
        f"{TRATAMIENTOS} tratamientos cada una."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
