// @vitest-environment jsdom
// Pruebas de la descarga de los avisos a IndexedDB (T-221; REQ-80 y REQ-06; data-model de la 008).
//
// La PWA guarda la última respuesta de GET /avisos, por tratamiento, para ver los avisos sin conexión; se renuevan
// cada vez que se sincroniza, y si la descarga falla se conservan los que había.
import "fake-indexeddb/auto";
import type { Esquemas } from "../../src/api/cliente";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { BaseLocal } from "../../src/db/esquema";
import { guardarSesion } from "../../src/sesion";
import { descargarAvisos } from "../../src/sync/avisos";
import { descargarDatos } from "../../src/sync/vaciado";
import { prepararBase } from "../ayudas";

const CUENTA = { correo: "ana@example.com", explotacionId: "6d1f2a90-0000-4000-8000-000000000001" };
const T1 = "7b0c1d2e-0000-4000-8000-000000000001";
const T2 = "7b0c1d2e-0000-4000-8000-000000000002";

const FALTA_EFICACIA: Esquemas["Aviso"] = {
  tipo: "falta_eficacia",
  gravedad: "falta",
  parcelaId: null,
  mensaje: "Falta anotar la eficacia de este tratamiento. El plazo para hacerlo vence el 15/04/2026.",
  queHacer: "Anota si el tratamiento fue eficaz desde su detalle.",
  fechaListado: null,
  fuentes: [],
};
const DEL_SERVIDOR = [
  { tratamientoId: T1, avisos: [FALTA_EFICACIA] },
  { tratamientoId: T2, avisos: [{ ...FALTA_EFICACIA, mensaje: "Otro aviso." }] },
];

let base: BaseLocal;

type Respuestas = Record<string, Response | Error>;

function json(estado: number, cuerpo: unknown) {
  return new Response(JSON.stringify(cuerpo), { status: estado, headers: { "Content-Type": "application/json" } });
}

/** Sustituye fetch: responde según "MÉTODO /api/ruta" y guarda las llamadas; lo no previsto falla como sin conexión. */
function simularApi(respuestas: Respuestas) {
  const llamadas: string[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string, opciones: RequestInit) => {
      const clave = `${opciones.method} ${url}`;
      llamadas.push(clave);
      const respuesta = respuestas[clave];
      if (respuesta === undefined) throw new TypeError(`Llamada no prevista: ${clave}`);
      if (respuesta instanceof Error) throw respuesta;
      return respuesta.clone();
    }),
  );
  return llamadas;
}

beforeEach(async () => {
  base = await prepararBase(CUENTA.explotacionId);
  await guardarSesion(CUENTA);
  await base.avisos.put({ tratamientoId: "ya-no-tiene-avisos", avisos: [FALTA_EFICACIA] });
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("descarga de los avisos (REQ-80, REQ-06; historia 1, escenario 11)", () => {
  it("guarda los avisos de cada tratamiento y sustituye los que había", async () => {
    simularApi({ "GET /api/avisos": json(200, DEL_SERVIDOR) });
    expect(await descargarAvisos()).toEqual({ estado: "descargados" });
    expect(await base.avisos.orderBy("tratamientoId").toArray()).toEqual(DEL_SERVIDOR);
  });

  it("si falla, conserva los que había para verlos sin conexión", async () => {
    simularApi({ "GET /api/avisos": json(503, { mensaje: "No disponible" }) });
    expect(await descargarAvisos()).toMatchObject({ estado: "error" });
    expect(await base.avisos.toArray()).toEqual([{ tratamientoId: "ya-no-tiene-avisos", avisos: [FALTA_EFICACIA] }]);
  });

  it("se renuevan al sincronizar, con los demás datos del servidor", async () => {
    const llamadas = simularApi({
      "GET /api/cuenta/yo": json(200, CUENTA),
      "GET /api/parcelas": json(200, []),
      "GET /api/personas": json(200, []),
      "GET /api/equipos": json(200, []),
      "GET /api/productos": json(200, []),
      "GET /api/catalogo/cultivos": json(200, []),
      "GET /api/catalogo/plagas": json(200, []),
      "GET /api/catalogo/productos": json(200, []),
      "GET /api/catalogo/usos-explotacion": json(200, []),
      "GET /api/tratamientos?pagina=1&tamano=200": json(200, { elementos: [], total: 0, pagina: 1, tamano: 200 }),
      "GET /api/avisos": json(200, DEL_SERVIDOR),
    });
    await descargarDatos();

    expect(llamadas).toContain("GET /api/avisos");
    expect(await base.avisos.orderBy("tratamientoId").toArray()).toEqual(DEL_SERVIDOR);
  });
});
