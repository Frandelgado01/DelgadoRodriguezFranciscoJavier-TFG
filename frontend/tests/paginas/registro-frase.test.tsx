// @vitest-environment jsdom
// Pantalla «Registrar con una frase» (T-311 de la 006; REQ-60, REQ-61, REQ-64, REQ-67; R64, R69).
//
// La frase va a POST /borradores/frase (simulada: ninguna llamada a la API de Claude), las menciones se emparejan en el
// móvil y el borrador llega al formulario de la 001 en memoria. Sin conexión, con el límite o con el servicio caído se
// explica en lenguaje llano, la frase sigue escrita y se puede rellenar el formulario a mano.
import "fake-indexeddb/auto";
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { App } from "../../src/App";
import { abrirBase } from "../../src/db/base";
import type { BaseLocal } from "../../src/db/esquema";
import { guardarSesion } from "../../src/sesion";
import { sincronizar } from "../../src/sync/vaciado";
import { vaciarDispositivo } from "../ayudas";

const CUENTA = { correo: "ana@example.com", explotacionId: "6d1f2a90-0000-4000-8000-000000000006" };
const AHORA = new Date("2026-03-15T11:00:00Z");
const activa = { estado: "activa" as const, fechaBaja: null };
const CEBADA = "0102020200000000";

const PARCELA = {
  id: "par-3",
  numeroOrden: 3,
  nombre: "La Hoya",
  superficie: 4,
  cultivoEspecie: "Cebada",
  cultivoVariedad: "Pewter",
  ...activa,
};
const APLICADOR = { id: "per-1", nombre: "Juan Pérez", tipo: "aplicador", numeroCarne: "CM-1", ...activa };
const EQUIPO = { id: "equ-1", descripcion: "Atomizador", numeroRoma: null, ...activa };
const DECIS = { id: "pro-1", nombreComercial: "DECIS EVO", numeroRegistro: "25838", ...activa };

const FRASE = "ayer eché 2 litros de Decis en la parcela 3 con el atomizador";
const MENCIONES = [
  { tipo: "fecha", fragmento: "ayer", fecha: "2026-03-14" },
  { tipo: "producto", fragmento: "2 litros de Decis", texto: "Decis", cantidad: 2, unidad: "l" },
  { tipo: "parcela", fragmento: "la parcela 3", texto: "3" },
  { tipo: "equipo", fragmento: "el atomizador", texto: "atomizador" },
];
const AGOTADO = "Has llegado al máximo de 20 consultas de hoy.";
const CAIDO = "Ahora no se puede preparar el borrador. Puedes rellenar el formulario a mano.";

let base: BaseLocal;
let peticiones: unknown[];

const json = (estado: number, cuerpo: unknown) =>
  new Response(JSON.stringify(cuerpo), { status: estado, headers: { "Content-Type": "application/json" } });

/** API que responde a POST /borradores/frase; lo demás, sin conexión. */
function api(respuesta: () => Response) {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string, opciones: RequestInit) => {
      if (`${opciones.method} ${url}` !== "POST /api/borradores/frase") throw new TypeError("Failed to fetch");
      peticiones.push(JSON.parse(String(opciones.body)));
      return respuesta();
    }),
  );
}

const extraccion = (menciones: unknown[]) => () =>
  json(200, { hoy: "2026-03-15", menciones, consultasRestantes: 19 });

async function abrir() {
  window.history.replaceState(null, "", "/tratamiento/frase");
  render(<App />);
  await screen.findByRole("heading", { level: 1, name: "Registrar con una frase" });
}

async function preparar(frase = FRASE) {
  await userEvent.type(screen.getByLabelText("Tu frase"), frase);
  await userEvent.click(screen.getByRole("button", { name: "Preparar borrador" }));
}

/** Textos que describen un campo (su ayuda, su marca y su error). */
function descripcionDe(etiqueta: string, indice = 0): string {
  const campo = screen.getAllByLabelText(etiqueta)[indice];
  return (campo?.getAttribute("aria-describedby") ?? "")
    .split(" ")
    .map((id) => document.getElementById(id)?.textContent ?? "")
    .join(" ");
}

const valor = (etiqueta: string, indice = 0) => (screen.getAllByLabelText(etiqueta)[indice] as HTMLInputElement).value;

beforeEach(async () => {
  vi.useFakeTimers({ now: AHORA, toFake: ["Date"] });
  await vaciarDispositivo();
  peticiones = [];
  vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));
  await guardarSesion(CUENTA);
  base = abrirBase(CUENTA.explotacionId);
  await base.parcelas.put(PARCELA);
  await base.personas.put(APLICADOR);
  await base.equipos.put(EQUIPO);
  await base.productos.put(DECIS);
  await base.cultivosListado.put({ codigo: CEBADA, nombre: "Cebada" });
});

afterEach(async () => {
  cleanup();
  await sincronizar();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

describe("REQ-60: la opción y la pantalla", () => {
  it("«Registrar con una frase» está en el cuaderno junto al registro normal", async () => {
    window.history.replaceState(null, "", "/");
    render(<App />);
    const normal = await screen.findByRole("link", { name: "Registrar un tratamiento" });
    const frase = screen.getByRole("link", { name: "Registrar con una frase" });
    expect(frase.getAttribute("href")).toBe("/tratamiento/frase");
    expect(normal.parentElement).toBe(frase.parentElement);
  });

  it("tiene el campo de hasta 500 caracteres, el aviso de datos personales y el de servicio externo", async () => {
    await abrir();
    expect(screen.getByLabelText("Tu frase").getAttribute("maxlength")).toBe("500");
    expect(screen.getByText(/No escribas datos personales/)).toBeTruthy();
    expect(screen.getByText(/la procesa un servicio externo/)).toBeTruthy();
    expect(screen.getByRole("button", { name: "Preparar borrador" })).toBeTruthy();
    expect(screen.getByRole("link", { name: "Rellenar el formulario a mano" }).getAttribute("href")).toBe(
      "/tratamiento/nuevo",
    );
  });

  it("con la frase vacía lo dice y no llama a la API", async () => {
    api(extraccion(MENCIONES));
    await abrir();
    await userEvent.click(screen.getByRole("button", { name: "Preparar borrador" }));
    expect(await screen.findByText("Escribe la frase.")).toBeTruthy();
    expect(peticiones).toEqual([]);
  });
});

describe("REQ-64: el borrador en el formulario de la 001", () => {
  it("escenario 1: envía solo la frase y abre el formulario rellenado y marcado «De la frase»", async () => {
    api(extraccion(MENCIONES));
    await abrir();
    await preparar();

    await screen.findByRole("heading", { level: 1, name: "Registrar un tratamiento" });
    expect(window.location.pathname).toBe("/tratamiento/nuevo");
    expect(peticiones).toEqual([{ frase: FRASE }]);
    await waitFor(() => expect(valor("Fecha")).toBe("2026-03-14"));
    expect(valor("Parcela")).toBe("par-3");
    expect(valor("Especie")).toBe("Cebada");
    expect(valor("Producto")).toBe("pro-1");
    expect([valor("Cantidad"), valor("Unidad")]).toEqual(["2", "L"]);
    expect(valor("Equipo de aplicación")).toBe("equ-1");
    for (const campo of ["Fecha", "Parcela", "Producto", "Cantidad", "Equipo de aplicación"]) {
      expect(descripcionDe(campo)).toContain("De la frase");
    }
    // Lo que la frase no dice queda como en el formulario normal.
    expect(valor("Aplicador")).toBe("");
    expect(valor("Superficie tratada (ha)")).toBe("");
    expect(descripcionDe("Aplicador")).not.toContain("De la frase");
  });

  it("escenario 3: lo que no se empareja queda vacío con «Has escrito: …»", async () => {
    api(extraccion([{ tipo: "producto", fragmento: "cobre", texto: "cobre" }, MENCIONES[2]]));
    await abrir();
    await preparar("eché cobre en la parcela 3");

    await screen.findByRole("heading", { level: 1, name: "Registrar un tratamiento" });
    await waitFor(() => expect(valor("Parcela")).toBe("par-3"));
    expect(valor("Producto")).toBe("");
    expect(descripcionDe("Producto")).toContain("Has escrito: «cobre»");
  });

  it("sin fecha en la frase, la fecha queda vacía", async () => {
    api(extraccion([MENCIONES[2]]));
    await abrir();
    await preparar("traté la parcela 3");

    await screen.findByRole("heading", { level: 1, name: "Registrar un tratamiento" });
    await waitFor(() => expect(valor("Parcela")).toBe("par-3"));
    expect(valor("Fecha")).toBe("");
  });

  it("REQ-61, R64: nada se guarda hasta «Guardar» y el borrador no queda en el historial ni en el almacenamiento", async () => {
    api(extraccion(MENCIONES));
    await abrir();
    await preparar();

    await screen.findByRole("heading", { level: 1, name: "Registrar un tratamiento" });
    expect(await base.cola.count()).toBe(0);
    expect(await base.tratamientos.count()).toBe(0);
    expect(window.history.state).toBeNull();
    expect(window.sessionStorage.length + window.localStorage.length).toBe(0);
  });
});

describe("REQ-67: sin conexión, con el límite o con el servicio caído", () => {
  it("sin conexión no llama a la API, lo explica y conserva la frase", async () => {
    api(extraccion(MENCIONES));
    vi.spyOn(window.navigator, "onLine", "get").mockReturnValue(false);
    await abrir();
    await preparar();

    expect((await screen.findByRole("alert")).textContent).toMatch(/hace falta conexión/);
    expect(peticiones).toEqual([]);
    expect(valor("Tu frase")).toBe(FRASE);
    expect(window.location.pathname).toBe("/tratamiento/frase");
    expect(screen.getByRole("link", { name: "Rellenar el formulario a mano" })).toBeTruthy();
  });

  it("si la conexión falla al enviar, lo mismo, y se puede reintentar", async () => {
    await abrir();
    await preparar();

    expect((await screen.findByRole("alert")).textContent).toMatch(/hace falta conexión/);
    expect(valor("Tu frase")).toBe(FRASE);
    expect(screen.getByRole("button", { name: "Reintentar" })).toBeTruthy();
  });

  it("con el límite (429), el mensaje de la 002; la frase sigue escrita", async () => {
    api(() => json(429, { mensaje: AGOTADO, disponibleEn: "2026-03-15T23:00:00Z" }));
    await abrir();
    await preparar();

    expect((await screen.findByRole("alert")).textContent).toContain(AGOTADO);
    expect(valor("Tu frase")).toBe(FRASE);
    expect(screen.queryByRole("button", { name: "Reintentar" })).toBeNull();
    expect(screen.getByRole("link", { name: "Rellenar el formulario a mano" })).toBeTruthy();
  });

  it("con el servicio caído (503), su mensaje; la frase sigue escrita y se puede reintentar", async () => {
    api(() => json(503, { mensaje: CAIDO }));
    await abrir();
    await preparar();

    expect((await screen.findByRole("alert")).textContent).toContain(CAIDO);
    expect(valor("Tu frase")).toBe(FRASE);
    expect(screen.getByRole("button", { name: "Reintentar" })).toBeTruthy();
    expect(window.location.pathname).toBe("/tratamiento/frase");
  });

  it("con la lista vacía, dice que no ha entendido un tratamiento y no abre el formulario", async () => {
    api(extraccion([]));
    await abrir();
    await preparar("qué tiempo hace");

    expect((await screen.findByRole("alert")).textContent).toMatch(/No he entendido un tratamiento/);
    expect(valor("Tu frase")).toBe("qué tiempo hace");
    expect(window.location.pathname).toBe("/tratamiento/frase");
  });
});
