// @vitest-environment jsdom
// Pruebas de la página de productos autorizados (T-132; REQ-40, REQ-41; historia 3, escenarios H3-1 a H3-6).
//
// La API se sustituye por una falsa con productos de la muestra del listado del MAPA (backend/tests/datos/productos).
// El plazo de seguridad se muestra literal: nunca se calcula, resume ni elige (REQ-40).
import { cleanup, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Esquemas } from "../../src/api/cliente";
import { resolverRuta } from "../../src/navegacion";
import { ProductosAutorizados } from "../../src/paginas/productos-autorizados/ProductosAutorizados";

type Producto = Esquemas["ProductoConCultivos"];
type Uso = Esquemas["UsoAutorizado"];

const LISTADO = "2026-11-23";
const MANZANO = "0101020501000000";
const TOMATE = "0103010301000000";

function producto(cambios: Partial<Producto>): Producto {
  return {
    numeroRegistro: "0",
    nombre: "",
    titular: null,
    formulado: null,
    estado: "Vigente",
    fechaCaducidad: "2027-06-30",
    caducado: false,
    fechaListado: LISTADO,
    condicionamiento: null,
    cultivos: [],
    ...cambios,
  };
}

function uso(cambios: Partial<Uso>): Uso {
  const plazo = cambios.plazoSeguridad ?? "7";
  return {
    cultivo: "Tomate",
    agente: "Mildiu",
    plazoSeguridad: plazo,
    consultarEtiqueta: !/^\s*\d+\s*$/.test(plazo),
    condicionamiento: null,
    sistemaCultivo: null,
    ambito: null,
    tipoUsuario: null,
    ...cambios,
  };
}

const HIDRO = producto({
  numeroRegistro: "25269",
  nombre: "HIDRO 40 WG",
  titular: "ALINTRA, S.A.",
  cultivos: [{ codigo: TOMATE, nombre: "Tomate" }],
});
const FRUIT_FIX = producto({
  numeroRegistro: "24393",
  nombre: "FRUIT FIX PLUS",
  fechaCaducidad: "2029-11-30",
  cultivos: [
    { codigo: MANZANO, nombre: "Manzano" },
    { codigo: "0101020502000000", nombre: "Peral" },
  ],
});
const TRIUMPH = producto({
  numeroRegistro: "24826",
  nombre: "TRIUMPH",
  estado: "Cancelado",
  fechaCaducidad: null,
  cultivos: [{ codigo: "0101020300000000", nombre: "Cítricos" }],
});
const BRITEX = producto({
  numeroRegistro: "ES-00617",
  nombre: "BRITEX TI",
  fechaCaducidad: "2024-12-31",
  caducado: true,
  cultivos: [{ codigo: "0101020300000000", nombre: "Cítricos" }],
});
const POTTOK = producto({ numeroRegistro: "ES-01715", nombre: "POTTOK", cultivos: [] });
const VARIOS = producto({ numeroRegistro: "90001", nombre: "PLAZOS VARIOS", cultivos: [{ codigo: TOMATE, nombre: "Tomate" }] });

const USOS: Record<string, Uso[]> = {
  [`25269|${TOMATE}`]: [
    uso({
      agente: "Mildiu de la patata y el tomate",
      plazoSeguridad: "10 (AIRE LIBRE) 3 (INVERNADERO)",
      condicionamiento: "Máximo 3 aplicaciones.",
      sistemaCultivo: "F",
      ambito: "Agrario",
      tipoUsuario: "Profesional",
    }),
  ],
  [`24393|${MANZANO}`]: [
    uso({ cultivo: "Manzano", agente: "Aclareo frutos", plazoSeguridad: "NP" }),
    uso({ cultivo: "Manzano", agente: "Inhibición caída de frutos", plazoSeguridad: "7" }),
  ],
  "24826|0101020300000000": [uso({ cultivo: "Cítricos", agente: "Regulador", plazoSeguridad: "NA" })],
  "ES-00617|0101020300000000": [uso({ cultivo: "Cítricos", agente: "Podredumbre", plazoSeguridad: "NO PROCEDE" })],
  [`90001|${TOMATE}`]: [
    uso({ agente: "Plaga vacía", plazoSeguridad: "" }),
    uso({ agente: "Plaga NA", plazoSeguridad: "NA" }),
    uso({ agente: "Plaga guion", plazoSeguridad: "-" }),
    uso({ agente: "Plaga NP", plazoSeguridad: "NP" }),
  ],
};

const PRODUCTOS = [HIDRO, FRUIT_FIX, TRIUMPH, BRITEX, POTTOK, VARIOS];

function json(estado: number, cuerpo: unknown): Response {
  return new Response(JSON.stringify(cuerpo), { status: estado, headers: { "Content-Type": "application/json" } });
}

const NO_FIGURA = { mensaje: "El producto no figura en el listado de productos autorizados del MAPA." };

/** API falsa con las reglas del contrato de /productos-autorizados. */
function atender(url: string): Response {
  const direccion = new URL(url, "https://localhost");
  const partes = direccion.pathname.replace(/^\/api\/productos-autorizados/, "").split("/").filter(Boolean);
  if (partes.length === 0) {
    const texto = (direccion.searchParams.get("busqueda") ?? "").trim().toLowerCase();
    const encontrados = PRODUCTOS.filter(
      (p) => p.numeroRegistro.toLowerCase() === texto || p.nombre.toLowerCase().includes(texto),
    ).map((p) => ({
      numeroRegistro: p.numeroRegistro,
      nombre: p.nombre,
      titular: p.titular,
      formulado: p.formulado,
      estado: p.estado,
      fechaCaducidad: p.fechaCaducidad,
      caducado: p.caducado,
      fechaListado: p.fechaListado,
    }));
    return json(200, encontrados);
  }
  const elegido = PRODUCTOS.find((p) => p.numeroRegistro === decodeURIComponent(partes[0] ?? ""));
  if (elegido === undefined) return json(404, NO_FIGURA);
  if (partes[1] === "usos") {
    return json(200, USOS[`${elegido.numeroRegistro}|${direccion.searchParams.get("codigo_cultivo") ?? ""}`] ?? []);
  }
  return json(200, elegido);
}

let llamadas: string[];

beforeEach(() => {
  llamadas = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string) => {
      llamadas.push(url);
      return atender(url);
    }),
  );
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

async function buscar(texto: string) {
  const usuario = userEvent.setup();
  render(<ProductosAutorizados />);
  await usuario.type(screen.getByLabelText("Número de registro o nombre"), texto);
  await usuario.click(screen.getByRole("button", { name: "Buscar" }));
  return usuario;
}

async function abrir(texto: string, nombre: string) {
  const usuario = await buscar(texto);
  await usuario.click(await screen.findByRole("button", { name: new RegExp(nombre) }));
  await screen.findByRole("heading", { level: 2, name: nombre });
  return usuario;
}

async function verUsos(texto: string, nombre: string, cultivo: string) {
  const usuario = await abrir(texto, nombre);
  await usuario.selectOptions(screen.getByLabelText("Cultivo"), cultivo);
  return screen.findByRole("table");
}

function filas(tabla: HTMLElement): HTMLElement[] {
  return within(tabla).getAllByRole("row").slice(1);
}

describe("REQ-40: buscar un producto y ver sus plazos literales (H3-1)", () => {
  it("REQ-40: la ruta /productos-autorizados abre la página", () => {
    expect(resolverRuta("/productos-autorizados")).toEqual({ pagina: "productos-autorizados" });
  });

  it("REQ-40: busca por número de registro y muestra el resultado", async () => {
    await buscar("25269");
    expect((await screen.findByRole("button", { name: /HIDRO 40 WG/ })).textContent).toContain("25269");
    expect(llamadas[0]).toBe("/api/productos-autorizados?busqueda=25269");
  });

  it("REQ-40: busca por nombre", async () => {
    await buscar("fruit");
    expect(await screen.findByRole("button", { name: /FRUIT FIX PLUS/ })).toBeTruthy();
  });

  it("REQ-40: al elegir el cultivo muestra plaga, plazo literal, condiciones y la fecha del listado", async () => {
    const tabla = await verUsos("25269", "HIDRO 40 WG", "Tomate");
    const [fila] = filas(tabla);
    expect(fila?.textContent).toContain("Mildiu de la patata y el tomate");
    expect(fila?.textContent).toContain("Máximo 3 aplicaciones.");
    expect(fila?.textContent).toContain("Profesional");
    expect(screen.getByText(/listado del MAPA del 23\/11\/2026/)).toBeTruthy();
  });

  it("REQ-40: solo ofrece los cultivos en que está autorizado", async () => {
    await abrir("fruit", "FRUIT FIX PLUS");
    const opciones = within(screen.getByLabelText("Cultivo"))
      .getAllByRole("option")
      .map((o) => o.textContent);
    expect(opciones).toEqual(["Elige un cultivo", "Manzano", "Peral"]);
  });

  it("REQ-40: un producto sin usos lo dice", async () => {
    await abrir("pottok", "POTTOK");
    expect(screen.getByText(/no tiene usos en el listado/)).toBeTruthy();
    expect(screen.queryByLabelText("Cultivo")).toBeNull();
  });
});

describe("REQ-40: el plazo aparece tal como figura en el listado (H3-2 a H3-4)", () => {
  it("REQ-40: «10 (AIRE LIBRE) 3 (INVERNADERO)» aparece completo y remite a la etiqueta (H3-2)", async () => {
    const [fila] = filas(await verUsos("25269", "HIDRO 40 WG", "Tomate"));
    expect(within(fila!).getByText("10 (AIRE LIBRE) 3 (INVERNADERO)")).toBeTruthy();
    expect(fila?.textContent).toMatch(/Consulta la etiqueta/);
  });

  it("REQ-40: vacío, «NA», «-» y «NP» aparecen literales con la indicación de la etiqueta (H3-3)", async () => {
    const tabla = await verUsos("plazos", "PLAZOS VARIOS", "Tomate");
    const lista = filas(tabla);
    expect(lista).toHaveLength(4);
    const [vacio, na, guion, np] = lista as [HTMLElement, HTMLElement, HTMLElement, HTMLElement];
    expect(vacio?.textContent).toMatch(/En blanco en el listado/);
    expect(within(na).getByText("NA")).toBeTruthy();
    expect(within(guion).getByText("-")).toBeTruthy();
    expect(within(np).getByText("NP")).toBeTruthy();
    for (const fila of lista) expect(fila?.textContent).toMatch(/Consulta la etiqueta/);
    expect(tabla?.textContent).not.toMatch(/sin plazo|no hay plazo|no tiene plazo/i);
  });

  it("REQ-40: un plazo numérico se muestra tal cual, sin remitir a la etiqueta ni calcular fechas", async () => {
    const lista = filas(await verUsos("fruit", "FRUIT FIX PLUS", "Manzano"));
    const numerico = lista[1]!;
    expect(within(numerico).getByText("7")).toBeTruthy();
    expect(numerico?.textContent).not.toMatch(/Consulta la etiqueta/);
    expect(numerico?.textContent).not.toMatch(/\d{2}\/\d{2}\/\d{4}/);
  });

  it("REQ-40: con varios plazos en el mismo cultivo se muestran todos (H3-4)", async () => {
    const lista = filas(await verUsos("fruit", "FRUIT FIX PLUS", "Manzano"));
    expect(lista.map((f) => within(f).getAllByRole("cell")[0]!.textContent)).toEqual([
      "Aclareo frutos",
      "Inhibición caída de frutos",
    ]);
    expect(lista[0]?.textContent).toContain("NP");
    expect(lista[1]?.textContent).toContain("7");
  });
});

describe("REQ-41: cancelado, caducado y no figura (H3-5, H3-6)", () => {
  function avisoAntesDeLosPlazos(tabla: HTMLElement): HTMLElement {
    const aviso = screen.getByRole("alert");
    // El aviso va antes que la tabla de plazos en el documento.
    expect(aviso.compareDocumentPosition(tabla) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    return aviso;
  }

  it("REQ-41: un producto cancelado se avisa antes de sus plazos (H3-5)", async () => {
    const tabla = await verUsos("triumph", "TRIUMPH", "Cítricos");
    expect(avisoAntesDeLosPlazos(tabla)?.textContent).toMatch(/cancelado/i);
  });

  it("REQ-41: un producto con la fecha de caducidad pasada se avisa antes de sus plazos (H3-5)", async () => {
    const tabla = await verUsos("britex", "BRITEX TI", "Cítricos");
    const aviso = avisoAntesDeLosPlazos(tabla).textContent;
    // Solo lo que da el listado (la fecha) y la remisión a la etiqueta: no afirma que esté caducado.
    expect(aviso).toMatch(/fecha de caducidad de este producto en el listado del MAPA \(31\/12\/2024\) ya ha pasado/);
    expect(aviso).toMatch(/Comprueba en la etiqueta o con tu asesor si aún se puede usar/);
    expect(aviso).not.toMatch(/está caducado/i);
  });

  it("REQ-41: un producto vigente no muestra aviso", async () => {
    await verUsos("25269", "HIDRO 40 WG", "Tomate");
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("REQ-41: si no figura ninguno lo dice, sin proponer otro (H3-6)", async () => {
    await buscar("producto inventado");
    expect(await screen.findByText(/«producto inventado» no figura en el listado/)).toBeTruthy();
    expect(screen.queryAllByRole("button", { name: /\d{5}/ })).toHaveLength(0);
  });

  it("REQ-41: si no hay usos en el cultivo elegido lo dice (H3-6)", async () => {
    const usuario = await abrir("fruit", "FRUIT FIX PLUS");
    await usuario.selectOptions(screen.getByLabelText("Cultivo"), "Peral");
    expect(await screen.findByText(/no figura ningún uso de este producto en Peral/i)).toBeTruthy();
    expect(screen.queryByRole("table")).toBeNull();
  });

  it("REQ-41: sin conexión lo explica y conserva lo escrito", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));
    await buscar("25269");
    await waitFor(() => expect(screen.getByText(/No hay conexión/)).toBeTruthy());
    expect((screen.getByLabelText("Número de registro o nombre") as HTMLInputElement).value).toBe("25269");
  });
});
