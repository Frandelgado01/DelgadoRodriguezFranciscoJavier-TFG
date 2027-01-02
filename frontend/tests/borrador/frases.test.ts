// Evaluación con las frases de referencia (T-313 de la 006; REQ-69; SC-601, SC-602; R68).
//
// Lee `evaluacion/frases.json`, que exporta `backend/scripts/evaluar_frases.py` a partir de `evaluacion/frases.yaml` y de las
// respuestas del modelo ya comprobadas como en la API (R62). Cada repetición se empareja con el cuaderno de prueba usando
// `emparejar.ts`, como en la pantalla, y se compara con el borrador esperado. SC-601 y SC-602 se calculan sobre todas las
// repeticiones, sin elegir la mejor, y se informa también de cada una. Hasta la pasada real (T-316), las respuestas son
// SIMULADAS, escritas a mano, y el resultado no mide el modelo: solo prueba el procedimiento.
import { describe, expect, it } from "vitest";
import exportacion from "../../../evaluacion/frases.json";
import { emparejar, type Mencion } from "../../src/borrador/emparejar";
import type { Catalogos } from "../../src/paginas/tratamiento/datos";
import { medir, porcentaje, sumar, type Esperado, type Medida } from "./medir";

interface FraseExportada {
  id: string;
  caso: string;
  revisada: boolean;
  hoy: string;
  frase: string;
  esperado: Esperado;
  repeticiones: Mencion[][];
}

interface Exportacion {
  aviso: string;
  simuladas: boolean;
  respuestas: string;
  cuaderno: Pick<Catalogos, "parcelas" | "productos" | "equipos" | "plagasListado" | "usos" | "ultimoCultivo">;
  frases: FraseExportada[];
}

const datos = exportacion as unknown as Exportacion;

const catalogos: Catalogos = {
  aplicadores: [],
  asesores: [],
  cultivosListado: [],
  productosListado: new Map(),
  ...datos.cuaderno,
};

const UMBRAL_SC601 = 90;
const UMBRAL_SC602 = 100;
const origen = datos.simuladas ? "respuestas SIMULADAS" : "respuestas de la pasada real";

function medidas(repeticion?: number): { id: string; medida: Medida }[] {
  return datos.frases.flatMap((f) =>
    f.repeticiones
      .map((menciones, i) => ({ menciones, i }))
      .filter(({ i }) => repeticion === undefined || i === repeticion)
      .map(({ menciones, i }) => ({
        id: `${f.id}#${i + 1}`,
        medida: medir(f.esperado, emparejar(menciones, catalogos).valores),
      })),
  );
}

function resumen(etiqueta: string, lista: { id: string; medida: Medida }[]): string {
  const total = sumar(lista.map((l) => l.medida));
  const sc601 = porcentaje(total.acertados, total.mencionados).toFixed(1);
  const sc602 = porcentaje(total.correctos, total.rellenados).toFixed(1);
  const fallos = lista.flatMap((l) => l.medida.fallos.map((c) => `${l.id} ${c}`));
  const inventados = lista.flatMap((l) => l.medida.inventados.map((c) => `${l.id} ${c}`));
  return [
    `${etiqueta}: SC-601 ${total.acertados}/${total.mencionados} (${sc601} %); SC-602 ${total.correctos}/${total.rellenados} (${sc602} %)`,
    fallos.length ? `  sin rellenar bien: ${fallos.join(", ")}` : "",
    inventados.length ? `  rellenados sin apoyo: ${inventados.join(", ")}` : "",
  ]
    .filter(Boolean)
    .join("\n");
}

describe(`REQ-69, SC-601 y SC-602 con las frases de referencia (${origen})`, () => {
  it("dice de dónde salen las respuestas; las simuladas van señaladas como tales", () => {
    expect(datos.aviso).toMatch(datos.simuladas ? /SIMULADAS/ : /pasada real/);
    if (datos.simuladas) expect(datos.respuestas).toMatch(/simuladas/);
  });

  it("cada frase de referencia tiene al menos una repetición", () => {
    expect(datos.frases.length).toBeGreaterThanOrEqual(20);
    for (const f of datos.frases) expect(f.repeticiones.length, f.id).toBeGreaterThan(0);
  });

  it("SC-601 llega al 90 % y SC-602 al 100 % sobre todas las repeticiones, sin elegir la mejor", () => {
    const todas = medidas();
    const repeticiones = Math.max(...datos.frases.map((f) => f.repeticiones.length));
    const informe = [resumen(`Todas (${origen})`, todas)];
    if (repeticiones > 1) {
      for (let r = 0; r < repeticiones; r++) informe.push(resumen(`Repetición ${r + 1}`, medidas(r)));
    }
    console.info(informe.join("\n"));
    const total = sumar(todas.map((l) => l.medida));
    expect(porcentaje(total.acertados, total.mencionados), informe[0]).toBeGreaterThanOrEqual(UMBRAL_SC601);
    expect(porcentaje(total.correctos, total.rellenados), informe[0]).toBeGreaterThanOrEqual(UMBRAL_SC602);
  });
});
