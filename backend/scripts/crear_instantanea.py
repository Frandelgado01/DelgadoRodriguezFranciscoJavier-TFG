"""Crea la instantánea versionada del corpus en `corpus/` (T-109; REQ-42; research R20 a R22).

Uso, desde backend/ (descarga las fuentes oficiales y necesita el modelo de embeddings):

    CUADERNO_MODELO=/ruta/al/modelo uv run python scripts/crear_instantanea.py [--fecha AAAA-MM-DD]
        [--fuentes DIR]

- Descarga cada norma de su fuente oficial (API de legislación consolidada del BOE, XML del DOUE en
  el BOE y PDF del DOCM) y guarda su SHA-256 como huella. Con `--fuentes`, guarda ahí las descargas
  y las reutiliza si ya están.
- Toma la redacción vigente en `--fecha` (hoy por omisión), la parte en fragmentos (R21) y calcula
  sus vectores con multilingual-e5-base (R22).
- Escribe `normas.json`, `fragmentos.jsonl`, `vectores.npy` y `LEEME.md`.

Las pruebas y el CI no ejecutan este script: usan la instantánea ya creada.
"""

import argparse
import hashlib
import os
import sys
import urllib.request
from dataclasses import dataclass, replace
from datetime import date, datetime
from pathlib import Path

from cuaderno.config import ZONA_HORARIA
from cuaderno.consultas.codificador import REPOSITORIO, REVISION, cargar_e5
from cuaderno.consultas.corpus import (
    FragmentoInstantanea,
    Instantanea,
    NormaInstantanea,
    escribir_instantanea,
)
from cuaderno.consultas.fragmentar import LIMITE_PALABRAS, fragmentar, texto_busqueda
from cuaderno.consultas.fuentes import (
    Unidad,
    incorporar_modificacion,
    leer_boe,
    leer_docm,
    leer_doue,
    leer_metadatos_boe,
    leer_modificacion_doue,
    paginas_pdf,
)

RAIZ = Path(__file__).resolve().parents[2]
API_BOE = "https://www.boe.es/datosabiertos/api/legislacion-consolidada/id"
XML_DOUE = "https://www.boe.es/buscar/xml.php?id="
BOE = "Agencia Estatal Boletín Oficial del Estado"
AGENTE = "cuaderno-de-campo-instantanea/1.0"


@dataclass(frozen=True)
class NormaBoe:
    id: str
    titulo_corto: str


ESTATALES = [
    NormaBoe("BOE-A-2012-11605", "RD 1311/2012"),
    NormaBoe("BOE-A-2021-7689", "RD 285/2021"),
    NormaBoe("BOE-A-2022-23048", "RD 1048/2022"),
    NormaBoe("BOE-A-2022-23049", "RD 1049/2022"),
    NormaBoe("BOE-A-2022-23052", "RD 1051/2022"),
    NormaBoe("BOE-A-2022-23054", "RD 1054/2022"),
]
REGLAMENTO = "DOUE-L-2023-80367"
MODIFICACION = "DOUE-L-2025-81626"

# Decreto 80/2025 de Castilla-La Mancha (DOCM n.º 201, 17/10/2025). El PDF es la versión oficial.
DECRETO_ID = "DOCM-2025-7742"
DECRETO_URL = (
    "https://docm.jccm.es/docm/descargarArchivo.do?ruta=2025/10/17/pdf/2025_7742.pdf&tipo=rutaDocm"
)
DECRETO_TITULO = (
    "Decreto 80/2025, de 14 de octubre, por el que se aprueba el programa de actuación "
    "aplicable en las zonas vulnerables a la contaminación de las aguas por nitratos, "
    "provenientes de fuentes agrarias en la comunidad autónoma de Castilla-La Mancha y se "
    "establece el listado de medidas adicionales y acciones reforzadas."
)
DECRETO_PUBLICACION = date(2025, 10, 17)
# Disposición final tercera: «entrará en vigor el día siguiente al de su publicación».
DECRETO_VIGENCIA = date(2025, 10, 18)
# Tablas cuya extracción del PDF no conserva las columnas (R20: revisión a mano al crear la
# instantánea). Se excluyen y se declaran en la cobertura.
DECRETO_SIN_UNIDADES = {
    "anejo I del anexo I",
    "anejo II del anexo I",
    "anejo III del anexo I",
    "anejo V del anexo I",
}
DECRETO_SIN_PARRAFOS = ("Regadío Unidades Fertilizantes fosfatados",)
DECRETO_COBERTURA = (
    "Texto extraído del PDF oficial del DOCM. No incluye las tablas de los anejos I, II, III y "
    "V del anexo I (riqueza de los abonos orgánicos, producción de estiércol por plaza, dosis "
    "máximas de nitrógeno y libro de gestión de estiércoles) ni las tablas 1 y 2 del anexo II "
    "(dosis máximas de fósforo), porque su extracción del PDF no conserva las columnas con "
    "fiabilidad: consulte esas tablas en el PDF oficial."
)
REGLAMENTO_COBERTURA = (
    "El texto europeo no está consolidado: el artículo 3 incluye el párrafo que añade el "
    "Reglamento de Ejecución (UE) 2025/2203 (DOUE-L-2025-81626), con su fecha y su enlace."
)


def _descargar(url: str, cache: Path | None, nombre: str, xml: bool = True) -> bytes:
    if cache is not None and (cache / nombre).is_file():
        return (cache / nombre).read_bytes()
    cabeceras = {"User-Agent": AGENTE}
    if xml:
        cabeceras["Accept"] = "application/xml"
    peticion = urllib.request.Request(url, headers=cabeceras)  # noqa: S310 (URL oficial fija)
    with urllib.request.urlopen(peticion, timeout=120) as respuesta:  # noqa: S310
        contenido: bytes = respuesta.read()
    if cache is not None:
        cache.mkdir(parents=True, exist_ok=True)
        (cache / nombre).write_bytes(contenido)
    return contenido


def _huella(*contenidos: bytes) -> str:
    resumen = hashlib.sha256()
    for contenido in contenidos:
        resumen.update(contenido)
    return resumen.hexdigest()


def _fragmentos(norma_id: str, unidades: list[Unidad], url: str) -> list[FragmentoInstantanea]:
    resultado: list[FragmentoInstantanea] = []
    for unidad in unidades:
        for f in fragmentar(unidad):
            resultado.append(
                FragmentoInstantanea(
                    norma_id=norma_id,
                    orden=len(resultado) + 1,
                    unidad=f.unidad,
                    apartado=f.apartado,
                    titulo=f.titulo,
                    texto=f.texto,
                    fecha_vigencia=f.fecha_vigencia,
                    url=f.url or url,
                )
            )
    return resultado


def main() -> int:
    argumentos = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    argumentos.add_argument("--fecha", type=date.fromisoformat, default=None)
    argumentos.add_argument("--fuentes", type=Path, default=None, help="carpeta de descargas")
    argumentos.add_argument("--destino", type=Path, default=RAIZ / "corpus")
    opciones = argumentos.parse_args()
    hoy = datetime.now(ZONA_HORARIA).date()
    fecha: date = opciones.fecha or hoy
    cache: Path | None = opciones.fuentes
    normas: list[NormaInstantanea] = []
    fragmentos: list[FragmentoInstantanea] = []

    for estatal in ESTATALES:
        url_meta = f"{API_BOE}/{estatal.id}/metadatos"
        url_texto = f"{API_BOE}/{estatal.id}/texto"
        meta = leer_metadatos_boe(_descargar(url_meta, cache, f"{estatal.id}.meta.xml"))
        texto = _descargar(url_texto, cache, f"{estatal.id}.xml")
        unidades = leer_boe(texto, fecha, estatal.id)
        normas.append(
            NormaInstantanea(
                id=estatal.id,
                titulo_corto=estatal.titulo_corto,
                titulo=meta.titulo,
                ambito="estatal",
                organismo=BOE,
                url_oficial=meta.url,
                fecha_actualizacion=meta.fecha_actualizacion,
                huella=_huella(texto),
                fuentes=(url_texto,),
                fecha_descarga=hoy,
            )
        )
        fragmentos += _fragmentos(estatal.id, unidades, meta.url)

    base = _descargar(XML_DOUE + REGLAMENTO, cache, f"{REGLAMENTO}.xml")
    cambio = _descargar(XML_DOUE + MODIFICACION, cache, f"{MODIFICACION}.xml")
    meta_ue, unidades_ue = leer_doue(base)
    modificacion = leer_modificacion_doue(cambio)
    unidades_ue = [
        u if u.url else replace(u, url=meta_ue.url)
        for u in incorporar_modificacion(unidades_ue, modificacion)
    ]
    normas.append(
        NormaInstantanea(
            id=REGLAMENTO,
            titulo_corto="Reglamento (UE) 2023/564",
            titulo=meta_ue.titulo,
            ambito="europeo",
            organismo=BOE,
            url_oficial=meta_ue.url,
            fecha_actualizacion=max(
                meta_ue.fecha_actualizacion, modificacion.metadatos.fecha_actualizacion
            ),
            huella=_huella(base, cambio),
            nota_cobertura=REGLAMENTO_COBERTURA,
            fuentes=(XML_DOUE + REGLAMENTO, XML_DOUE + MODIFICACION),
            fecha_descarga=hoy,
        )
    )
    fragmentos += _fragmentos(REGLAMENTO, unidades_ue, meta_ue.url)

    pdf = _descargar(DECRETO_URL, cache, f"{DECRETO_ID}.pdf", xml=False)
    unidades_cm = [
        replace(
            u,
            parrafos=tuple(p for p in u.parrafos if not p.texto.startswith(DECRETO_SIN_PARRAFOS)),
        )
        for u in leer_docm(paginas_pdf(pdf), DECRETO_VIGENCIA, DECRETO_URL)
        if u.unidad not in DECRETO_SIN_UNIDADES
    ]
    normas.append(
        NormaInstantanea(
            id=DECRETO_ID,
            titulo_corto="Decreto 80/2025",
            titulo=DECRETO_TITULO,
            ambito="autonomico",
            organismo="Diario Oficial de Castilla-La Mancha",
            url_oficial=DECRETO_URL,
            fecha_actualizacion=DECRETO_PUBLICACION,
            huella=_huella(pdf),
            nota_cobertura=DECRETO_COBERTURA,
            fuentes=(DECRETO_URL,),
            fecha_descarga=hoy,
        )
    )
    fragmentos += _fragmentos(DECRETO_ID, unidades_cm, DECRETO_URL)

    cortos = {n.id: n.titulo_corto for n in normas}
    print(f"{len(fragmentos)} fragmentos; calculando los vectores…", file=sys.stderr)
    codificador = cargar_e5(Path(os.environ["CUADERNO_MODELO"]))
    vectores = codificador.pasajes([texto_busqueda(cortos[f.norma_id], f) for f in fragmentos])
    destino: Path = opciones.destino
    escribir_instantanea(
        destino, Instantanea(normas=normas, fragmentos=fragmentos, vectores=vectores)
    )
    (destino / "LEEME.md").write_text(
        "# Instantánea del corpus (REQ-42; research R20 a R22)\n\n"
        "Generada con `backend/scripts/crear_instantanea.py`; no se edita a mano.\n\n"
        f"- Redacción vigente a: {fecha.isoformat()}; descargada el {hoy.isoformat()}.\n"
        f"- Fragmentos: {len(fragmentos)} (hasta {LIMITE_PALABRAS} palabras, R21).\n"
        f"- Vectores: `{REPOSITORIO}`, revisión `{REVISION}`, con «passage: » delante de "
        "«norma, unidad. título» y el texto (R22).\n"
        "- Fuentes, fecha de actualización, huella (SHA-256) y cobertura de cada norma: "
        "`normas.json`.\n",
        encoding="utf-8",
        newline="\n",
    )
    for norma in normas:
        cuantos = sum(1 for f in fragmentos if f.norma_id == norma.id)
        print(f"{norma.titulo_corto}: {cuantos} fragmentos", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
