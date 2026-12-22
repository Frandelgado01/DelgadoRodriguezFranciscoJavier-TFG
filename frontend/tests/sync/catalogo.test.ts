// @vitest-environment jsdom
// Pruebas de la descarga de los catálogos del listado a IndexedDB (T-209; REQ-91 y REQ-06; research R87).
//
// Con los datos maestros, la PWA guarda los cultivos, las plagas y los productos del listado, y los pares
// cultivo–plaga autorizados de los productos de la explotación, para registrar sin conexión (historia 4, escenario 5).
import "fake-indexeddb/auto";
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { createElement } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { BaseLocal } from "../../src/db/esquema";
import { Entrar } from "../../src/paginas/cuenta/Entrar";
import { descargarCatalogos } from "../../src/sync/catalogo";
import { prepararBase } from "../ayudas";

const CUENTA = { correo: "ana@example.com", explotacionId: "6d1f2a90-0000-4000-8000-000000000001" };

const CULTIVOS = [
  { codigo: "0101020700000000", nombre: "Vid" },
  { codigo: "0101020702000000", nombre: "Vid de vinificación" },
];
// En el orden de su clave, que es como los devuelve IndexedDB.
const PLAGAS = [
  { codigo: "6.2.4.22.14", nombre: "Polilla del racimo" },
  { codigo: "8.48.5.3", nombre: "Mildiu de la vid" },
];
const PRODUCTOS = [{ numeroRegistro: "ES-00123", nombre: "NORDOX 75 WG", estado: "Vigente" }];
const USOS = [{ numeroRegistro: "ES-00123", codigoCultivo: "0101020700000000", codigoPlaga: "8.48.5.3" }];

let base: BaseLocal;

type Respuestas = Record<string, Response | Error>;

function json(estado: number, cuerpo: unknown) {
  return new Response(JSON.stringify(cuerpo), { status: estado, headers: { "Content-Type": "application/json" } });
}

function servidor(cambios: Respuestas = {}): Respuestas {
  return {
    "GET /api/catalogo/cultivos": json(200, CULTIVOS),
    "GET /api/catalogo/plagas": json(200, PLAGAS),
    "GET /api/catalogo/productos": json(200, PRODUCTOS),
    "GET /api/catalogo/usos-explotacion": json(200, USOS),
    ...cambios,
  };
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

async function copias() {
  return {
    cultivos: await base.cultivosListado.toArray(),
    plagas: await base.plagasListado.toArray(),
    productos: await base.productosListado.toArray(),
    usos: await base.usosExplotacion.toArray(),
  };
}

const DEL_SERVIDOR = { cultivos: CULTIVOS, plagas: PLAGAS, productos: PRODUCTOS, usos: USOS };
const ANTIGUAS = {
  cultivos: [{ codigo: "0000000000000001", nombre: "Ya no está" }],
  plagas: [{ codigo: "9.9", nombre: "Ya no está" }],
  productos: [{ numeroRegistro: "ES-99999", nombre: "YA NO ESTÁ", estado: "Cancelado" }],
  usos: [{ numeroRegistro: "ES-99999", codigoCultivo: "0000000000000001", codigoPlaga: "9.9" }],
};

async function sembrarAntiguas() {
  await base.cultivosListado.bulkPut(ANTIGUAS.cultivos);
  await base.plagasListado.bulkPut(ANTIGUAS.plagas);
  await base.productosListado.bulkPut(ANTIGUAS.productos);
  await base.usosExplotacion.bulkPut(ANTIGUAS.usos);
}

beforeEach(async () => {
  base = await prepararBase(CUENTA.explotacionId);
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe("descarga de los catálogos del listado (REQ-91, REQ-06; historia 4, escenario 5)", () => {
  it("guarda los cuatro catálogos en el dispositivo y sustituye lo que había", async () => {
    await sembrarAntiguas();
    const llamadas = simularApi(servidor());

    expect(await descargarCatalogos()).toEqual({ estado: "descargados" });

    expect(await copias()).toEqual(DEL_SERVIDOR);
    expect(llamadas.sort()).toEqual([
      "GET /api/catalogo/cultivos",
      "GET /api/catalogo/plagas",
      "GET /api/catalogo/productos",
      "GET /api/catalogo/usos-explotacion",
    ]);
  });

  it.each([
    ["sin conexión", new TypeError("Failed to fetch")],
    ["sesión caducada (401)", json(401, { mensaje: "Inicia sesión para continuar." })],
    ["error del servidor (500)", json(500, { mensaje: "Error" })],
  ])("si falla alguno (%s) conserva todos los que había, para seguir registrando", async (_caso, fallo) => {
    await sembrarAntiguas();
    simularApi(servidor({ "GET /api/catalogo/plagas": fallo }));

    expect((await descargarCatalogos()).estado).toBe("error");
    expect(await copias()).toEqual(ANTIGUAS);
  });

  it("descarga aunque haya operaciones en la cola: los catálogos son de solo lectura", async () => {
    await base.cola.add({
      idOperacion: "55555555-0000-4000-8000-000000000001",
      tipo: "crear_producto",
      entidadId: "44444444-0000-4000-8000-000000000001",
      versionBase: null,
      cuerpo: {},
      creadaEn: "2026-03-15T10:00:00Z",
      intentos: 0,
      estado: "pendiente",
      errores: [],
    });
    simularApi(servidor());

    expect(await descargarCatalogos()).toEqual({ estado: "descargados" });
    expect(await copias()).toEqual(DEL_SERVIDOR);
  });

  it("se descargan con los datos maestros al entrar", async () => {
    simularApi(
      servidor({
        "POST /api/sesion": new Response(null, { status: 204 }),
        "GET /api/cuenta/yo": json(200, CUENTA),
        "GET /api/parcelas": json(200, []),
        "GET /api/personas": json(200, []),
        "GET /api/equipos": json(200, []),
        "GET /api/productos": json(200, []),
      }),
    );
    render(createElement(Entrar));
    await userEvent.type(screen.getByLabelText("Correo electrónico"), CUENTA.correo);
    await userEvent.type(screen.getByLabelText("Contraseña"), "una frase larga de ejemplo");
    await userEvent.click(screen.getByRole("button", { name: "Entrar" }));

    await waitFor(async () => expect(await copias()).toEqual(DEL_SERVIDOR));
  });
});
