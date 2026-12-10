// @vitest-environment jsdom
// Pruebas de la lista de normas incluidas en la página de consultas (T-126; REQ-33, REQ-42).
//
// La API se sustituye por una falsa con las normas del contrato de GET /normas.
import { cleanup, render, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Esquemas } from "../../src/api/cliente";
import { Consultas } from "../../src/paginas/consultas/Consultas";

type Norma = Esquemas["Norma"];

const NORMAS: Norma[] = [
  {
    id: "DOUE-L-2023-80367",
    tituloCorto: "Reglamento (UE) 2023/564",
    titulo: "Reglamento de Ejecución (UE) 2023/564 de la Comisión",
    ambito: "europeo",
    organismo: "Agencia Estatal Boletín Oficial del Estado",
    urlOficial: "https://www.boe.es/buscar/doc.php?id=DOUE-L-2023-80367",
    fechaActualizacion: "2025-11-04",
    notaCobertura: "El texto europeo no está consolidado: el artículo 3 incluye el párrafo que añade el 2025/2203.",
  },
  {
    id: "BOE-A-2012-11605",
    tituloCorto: "RD 1311/2012",
    titulo: "Real Decreto 1311/2012, de 14 de septiembre",
    ambito: "estatal",
    organismo: "Agencia Estatal Boletín Oficial del Estado",
    urlOficial: "https://www.boe.es/buscar/act.php?id=BOE-A-2012-11605",
    fechaActualizacion: "2025-12-19",
    notaCobertura: null,
  },
  {
    id: "DOCM-2025-7742",
    tituloCorto: "Decreto 80/2025",
    titulo: "Decreto 80/2025, de Castilla-La Mancha",
    ambito: "autonomico",
    organismo: "Diario Oficial de Castilla-La Mancha",
    urlOficial: "https://docm.jccm.es/docm/2025_7742.pdf",
    fechaActualizacion: "2025-10-17",
    notaCobertura: "No incluye las tablas de los anejos I, II y III.",
  },
];

function json(estado: number, cuerpo: unknown): Response {
  return new Response(JSON.stringify(cuerpo), { status: estado, headers: { "Content-Type": "application/json" } });
}

let normas: () => Response | Promise<Response>;

beforeEach(() => {
  normas = () => json(200, NORMAS);
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string) => {
      if (url === "/api/normas") return normas();
      if (url === "/api/consultas/limite") return json(200, { usadas: 0, maximo: 20 });
      return json(404, { mensaje: "No existe" });
    }),
  );
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

async function lista(): Promise<HTMLElement> {
  render(<Consultas />);
  const seccion = await screen.findByRole("region", { name: "Normas incluidas" });
  await within(seccion).findAllByRole("listitem");
  return seccion;
}

function elemento(seccion: HTMLElement, titulo: string): HTMLElement {
  const item = within(seccion)
    .getAllByRole("listitem")
    .find((li) => li.textContent?.includes(titulo));
  if (item === undefined) throw new Error(`No está ${titulo}`);
  return item;
}

describe("REQ-42: normas incluidas en las consultas", () => {
  it("REQ-42: lista todas las normas en el orden de la API", async () => {
    const seccion = await lista();
    const textos = within(seccion)
      .getAllByRole("listitem")
      .map((li) => li.textContent ?? "");
    expect(textos).toHaveLength(3);
    expect(textos[0]).toContain("Reglamento (UE) 2023/564");
    expect(textos[1]).toContain("RD 1311/2012");
    expect(textos[2]).toContain("Decreto 80/2025");
  });

  it("REQ-33: cada norma muestra su título, su fecha de actualización y su organismo", async () => {
    const item = elemento(await lista(), "RD 1311/2012");
    expect(item.textContent).toContain("Real Decreto 1311/2012, de 14 de septiembre");
    expect(item.textContent).toContain("19/12/2025");
    expect(item.textContent).toContain("Agencia Estatal Boletín Oficial del Estado");
  });

  it("REQ-42: cada norma enlaza a su texto oficial", async () => {
    const item = elemento(await lista(), "Decreto 80/2025");
    const enlace = within(item).getByRole("link") as HTMLAnchorElement;
    expect(enlace.href).toBe("https://docm.jccm.es/docm/2025_7742.pdf");
    expect(enlace.rel).toContain("noopener");
  });

  it("REQ-42: muestra la nota de cobertura cuando la hay", async () => {
    const seccion = await lista();
    expect(elemento(seccion, "Decreto 80/2025").textContent).toContain(
      "No incluye las tablas de los anejos I, II y III.",
    );
    expect(elemento(seccion, "Reglamento (UE) 2023/564").textContent).toContain("no está consolidado");
    expect(elemento(seccion, "RD 1311/2012").textContent).not.toMatch(/cobertura|No incluye/);
  });

  it("REQ-42: indica el ámbito de cada norma", async () => {
    const seccion = await lista();
    expect(elemento(seccion, "Reglamento (UE) 2023/564").textContent).toMatch(/europea/i);
    expect(elemento(seccion, "RD 1311/2012").textContent).toMatch(/estatal/i);
    expect(elemento(seccion, "Decreto 80/2025").textContent).toMatch(/Castilla-La Mancha/);
  });

  it("REQ-42: si no se pueden cargar las normas, la página sigue funcionando", async () => {
    normas = () => Promise.reject(new TypeError("Failed to fetch"));
    render(<Consultas />);
    expect(await screen.findByText(/Te quedan 20 consultas hoy/)).toBeTruthy();
    expect(screen.getByLabelText("Tu pregunta")).toBeTruthy();
    expect(screen.queryAllByRole("alert")).toHaveLength(0);
  });
});
