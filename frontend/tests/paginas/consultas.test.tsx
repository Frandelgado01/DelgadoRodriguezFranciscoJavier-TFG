// @vitest-environment jsdom
// Pruebas de la página de consultas normativas (T-124; REQ-30, REQ-33, REQ-35, REQ-36, REQ-37, REQ-39; historias 1 y 2).
//
// La API se sustituye por una falsa con las respuestas del contrato de /consultas: ninguna prueba llama a la API de Claude.
// La pregunta y la respuesta no se guardan en el dispositivo (REQ-35).
import { cleanup, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Esquemas } from "../../src/api/cliente";
import { resolverRuta } from "../../src/navegacion";
import { Consultas } from "../../src/paginas/consultas/Consultas";

type Respuesta = Esquemas["Respuesta"];

const PREGUNTA = "¿Cuánto tiempo tengo que guardar los registros de los tratamientos?";
const TEXTO_16 =
  "3. Los titulares de las explotaciones mantendrán un registro de tratamientos.\n" +
  "Los registros se conservarán al menos durante los tres años siguientes a su fecha de emisión.";
const EXTRACTO = "Los registros se conservarán al menos durante los tres años siguientes a su fecha de emisión.";
const AVISO =
  "Respuesta informativa: no sustituye al asesoramiento de un técnico. Los textos consolidados son meramente " +
  "informativos y no tienen valor jurídico. Fuente de los textos: Agencia Estatal Boletín Oficial del Estado " +
  "(actualizados el 19/12/2025).";
const SIN_RESPALDO = "No lo he encontrado en la normativa incluida en el servicio, así que no puedo darte una respuesta.";
const FUERA = "Solo respondo dudas sobre la normativa europea aplicable, la estatal y la de Castilla-La Mancha.";

const CITA = {
  norma: "RD 1311/2012",
  unidad: "artículo 16",
  apartado: "3",
  extracto: EXTRACTO,
  texto: TEXTO_16,
  fechaActualizacion: "2025-12-19",
  organismo: "Agencia Estatal Boletín Oficial del Estado",
  urlOficial: "https://www.boe.es/buscar/act.php?id=BOE-A-2012-11605#a16",
};

const RESPONDIDA: Respuesta = {
  estado: "respondida",
  bloques: [
    { texto: "Tienes que guardarlos ", citas: [] },
    { texto: "al menos durante los tres años siguientes a su fecha de emisión", citas: [0] },
    { texto: ".", citas: [] },
  ],
  citas: [CITA],
  aviso: AVISO,
  restantes: 17,
};
const PARCIAL: Respuesta = {
  ...RESPONDIDA,
  estado: "parcial",
  bloques: [
    { texto: "Los registros se guardan al menos tres años", citas: [0] },
    { texto: ". No he encontrado si se pueden llevar en papel.", citas: [] },
  ],
};
const NO_RESPALDADA: Respuesta = {
  estado: "sin_respaldo",
  bloques: [{ texto: SIN_RESPALDO, citas: [] }],
  citas: [],
  aviso: AVISO,
  restantes: 17,
};
const FUERA_DE_AMBITO: Respuesta = { ...NO_RESPALDADA, estado: "fuera_de_ambito", bloques: [{ texto: FUERA, citas: [] }] };

function json(estado: number, cuerpo: unknown): Response {
  return new Response(JSON.stringify(cuerpo), { status: estado, headers: { "Content-Type": "application/json" } });
}

interface Llamada {
  url: string;
  metodo: string;
  cuerpo: unknown;
}

let llamadas: Llamada[];
let respuestaConsulta: () => Response | Promise<Response>;
let usadas: number;

beforeEach(() => {
  llamadas = [];
  usadas = 2;
  respuestaConsulta = () => json(200, RESPONDIDA);
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string, opciones?: RequestInit) => {
      const cuerpo = typeof opciones?.body === "string" ? JSON.parse(opciones.body) : undefined;
      llamadas.push({ url, metodo: opciones?.method ?? "GET", cuerpo });
      if (url === "/api/consultas/limite") return json(200, { usadas, maximo: 20 });
      if (url === "/api/normas") return json(200, []);
      if (url === "/api/consultas") return respuestaConsulta();
      return json(404, { mensaje: "No existe" });
    }),
  );
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

function cuadro(): HTMLTextAreaElement {
  return screen.getByLabelText("Tu pregunta") as HTMLTextAreaElement;
}

async function preguntar(texto = PREGUNTA) {
  const usuario = userEvent.setup();
  render(<Consultas />);
  await usuario.type(cuadro(), texto);
  await usuario.click(screen.getByRole("button", { name: "Preguntar" }));
  return usuario;
}

async function respuesta(): Promise<HTMLElement> {
  return screen.findByRole("region", { name: "Respuesta" });
}

describe("REQ-30: preguntar y ver la respuesta con sus citas (H1-1)", () => {
  it("REQ-30: la ruta /consultas abre la página", () => {
    expect(resolverRuta("/consultas")).toEqual({ pagina: "consultas" });
  });

  it("REQ-30: envía la pregunta y solo la pregunta", async () => {
    await preguntar();
    await respuesta();
    const envio = llamadas.find((l) => l.url === "/api/consultas");
    expect(envio?.metodo).toBe("POST");
    expect(envio?.cuerpo).toEqual({ pregunta: PREGUNTA });
  });

  it("REQ-30: mientras espera lo dice y no deja enviar otra vez", async () => {
    let responder: (r: Response) => void = () => undefined;
    respuestaConsulta = () => new Promise<Response>((r) => (responder = r));
    await preguntar();
    expect((await screen.findByRole("status")).textContent).toMatch(/Buscando en la normativa/);
    expect((screen.getByRole("button", { name: "Preguntar" }) as HTMLButtonElement).disabled).toBe(true);
    responder(json(200, RESPONDIDA));
    await respuesta();
    expect((screen.getByRole("button", { name: "Preguntar" }) as HTMLButtonElement).disabled).toBe(false);
  });

  it("REQ-31: muestra el texto de la respuesta y la referencia de cada cita", async () => {
    await preguntar();
    const region = await respuesta();
    expect(region.textContent).toContain("Tienes que guardarlos al menos durante los tres años siguientes");
    expect(within(region).getByRole("button", { name: /RD 1311\/2012, artículo 16/ })).toBeTruthy();
  });

  it("REQ-30: la pregunta tiene 500 caracteres como máximo", () => {
    render(<Consultas />);
    expect(cuadro().getAttribute("maxlength")).toBe("500");
  });

  it("REQ-30: una pregunta vacía o en blanco no se envía y se explica por qué (H1-12)", async () => {
    await preguntar("   ");
    expect((await screen.findByRole("alert")).textContent).toMatch(/Escribe tu pregunta/);
    expect(llamadas.some((l) => l.url === "/api/consultas")).toBe(false);
  });

  it("REQ-30: si la API rechaza la pregunta (422) muestra su mensaje junto al campo", async () => {
    respuestaConsulta = () =>
      json(422, { errores: [{ campo: "pregunta", mensaje: "Escribe como máximo 500 caracteres.", req: "REQ-30" }] });
    await preguntar();
    expect((await screen.findByRole("alert")).textContent).toContain("Escribe como máximo 500 caracteres.");
    expect(cuadro().value).toBe(PREGUNTA);
  });
});

describe("REQ-39: abrir una cita (H2-1)", () => {
  it("REQ-39: muestra la norma, la unidad, el extracto dentro del texto, la fecha y el enlace oficial", async () => {
    const usuario = await preguntar();
    const region = await respuesta();
    await usuario.click(within(region).getByRole("button", { name: /RD 1311\/2012, artículo 16/ }));
    const cita = await screen.findByRole("region", { name: /RD 1311\/2012, artículo 16, apartado 3/ });
    expect(cita.textContent).toContain("3. Los titulares de las explotaciones mantendrán un registro de tratamientos.");
    const marca = cita.querySelector("mark");
    expect(marca?.textContent).toBe(EXTRACTO);
    expect(cita.textContent).toContain("19/12/2025");
    expect(cita.textContent).toContain("Agencia Estatal Boletín Oficial del Estado");
    const enlace = within(cita).getByRole("link", { name: /texto oficial/i }) as HTMLAnchorElement;
    expect(enlace.href).toBe(CITA.urlOficial);
    expect(enlace.rel).toContain("noopener");
  });

  it("REQ-39: el texto del fragmento se muestra literal, con sus saltos de línea", async () => {
    const usuario = await preguntar();
    await usuario.click(within(await respuesta()).getByRole("button", { name: /artículo 16/ }));
    const cita = await screen.findByRole("region", { name: /artículo 16/ });
    const literal = cita.querySelector("blockquote");
    expect(literal?.textContent).toBe(TEXTO_16);
  });
});

describe("REQ-31, REQ-32, REQ-34: cada estado", () => {
  it("REQ-31: parcial avisa de que solo responde a una parte", async () => {
    respuestaConsulta = () => json(200, PARCIAL);
    await preguntar();
    const region = await respuesta();
    expect(region.textContent).toMatch(/solo a una parte/i);
    expect(region.textContent).toContain("No he encontrado si se pueden llevar en papel.");
  });

  it("REQ-32: sin respaldo muestra el mensaje y ninguna cita (H1-4)", async () => {
    respuestaConsulta = () => json(200, NO_RESPALDADA);
    await preguntar("¿Cuánto cuesta inscribir un tractor?");
    const region = await respuesta();
    expect(region.textContent).toContain(SIN_RESPALDO);
    expect(within(region).queryAllByRole("button")).toHaveLength(0);
  });

  it("REQ-34: fuera de ámbito muestra la explicación (H1-5, H1-11)", async () => {
    respuestaConsulta = () => json(200, FUERA_DE_AMBITO);
    await preguntar("¿Qué producto me recomiendas para el pulgón?");
    expect((await respuesta()).textContent).toContain(FUERA);
  });
});

describe("REQ-33: aviso y fuente (H2-3)", () => {
  it("REQ-33: el aviso de la página se ve siempre, antes de preguntar", () => {
    render(<Consultas />);
    expect(screen.getByText(/no sustituyen al asesoramiento/i)).toBeTruthy();
  });

  it.each([
    ["respondida", RESPONDIDA],
    ["parcial", PARCIAL],
    ["sin_respaldo", NO_RESPALDADA],
    ["fuera_de_ambito", FUERA_DE_AMBITO],
  ])("REQ-33: la respuesta %s lleva el aviso con la fuente y la fecha", async (_estado, cuerpo) => {
    respuestaConsulta = () => json(200, cuerpo);
    await preguntar();
    expect((await respuesta()).textContent).toContain(AVISO);
  });
});

describe("REQ-35: datos personales y servicio externo (H1-10)", () => {
  it("REQ-35: pide no escribir datos personales e informa del servicio externo", () => {
    render(<Consultas />);
    const pagina = document.body.textContent ?? "";
    expect(pagina).toMatch(/No escribas datos personales/);
    expect(pagina).toMatch(/servicio externo/);
    expect(pagina).toMatch(/no se guarda/i);
  });

  it("REQ-35: no guarda nada en el dispositivo", async () => {
    const abrir = vi.fn();
    vi.stubGlobal("indexedDB", { open: abrir, deleteDatabase: vi.fn(), databases: vi.fn() });
    localStorage.clear();
    sessionStorage.clear();
    await preguntar();
    await respuesta();
    expect(abrir).not.toHaveBeenCalled();
    expect(localStorage.length).toBe(0);
    expect(sessionStorage.length).toBe(0);
  });
});

describe("REQ-36: consultas que quedan y límite (H1-9)", () => {
  it("REQ-36: dice cuántas consultas quedan hoy y lo actualiza tras responder", async () => {
    render(<Consultas />);
    expect(await screen.findByText(/Te quedan 18 consultas hoy/)).toBeTruthy();
    const usuario = userEvent.setup();
    await usuario.type(cuadro(), PREGUNTA);
    await usuario.click(screen.getByRole("button", { name: "Preguntar" }));
    await respuesta();
    expect(await screen.findByText(/Te quedan 17 consultas hoy/)).toBeTruthy();
  });

  it("REQ-36: al llegar al límite dice desde cuándo se puede volver a preguntar y conserva lo escrito", async () => {
    respuestaConsulta = () =>
      json(429, {
        mensaje: "Has llegado al máximo de consultas de hoy.",
        disponibleEn: "2026-03-16T00:00:00+01:00",
      });
    await preguntar();
    const alerta = await screen.findByRole("alert");
    expect(alerta.textContent).toContain("Has llegado al máximo de consultas de hoy.");
    expect(alerta.textContent).toMatch(/16\/03\/2026 a las 0:00/);
    expect(cuadro().value).toBe(PREGUNTA);
    expect(screen.queryByRole("region", { name: "Respuesta" })).toBeNull();
  });
});

describe("REQ-37: fallos (H1-6, H1-7)", () => {
  it("REQ-37: con 503 lo explica, ofrece reintentar y conserva lo escrito", async () => {
    respuestaConsulta = () => json(503, { mensaje: "Ahora mismo no se puede preparar la respuesta." });
    const usuario = await preguntar();
    expect((await screen.findByRole("alert")).textContent).toContain("Ahora mismo no se puede preparar la respuesta.");
    expect(cuadro().value).toBe(PREGUNTA);
    expect(screen.queryByRole("region", { name: "Respuesta" })).toBeNull();
    respuestaConsulta = () => json(200, RESPONDIDA);
    await usuario.click(screen.getByRole("button", { name: "Reintentar" }));
    await respuesta();
    expect(llamadas.filter((l) => l.url === "/api/consultas")).toHaveLength(2);
  });

  it("REQ-30: sin conexión explica que las consultas la necesitan y conserva lo escrito", async () => {
    respuestaConsulta = () => Promise.reject(new TypeError("Failed to fetch"));
    await preguntar();
    expect((await screen.findByRole("alert")).textContent).toMatch(/necesitan conexión/);
    expect(cuadro().value).toBe(PREGUNTA);
    expect(screen.getByRole("button", { name: "Reintentar" })).toBeTruthy();
  });

  it("REQ-37: tras un fallo no queda la respuesta anterior a la vista", async () => {
    const usuario = await preguntar();
    await respuesta();
    respuestaConsulta = () => json(503, { mensaje: "Ahora mismo no se puede preparar la respuesta." });
    await usuario.click(screen.getByRole("button", { name: "Preguntar" }));
    await screen.findByRole("alert");
    await waitFor(() => expect(screen.queryByRole("region", { name: "Respuesta" })).toBeNull());
  });
});
