// E2E mínima de los avisos normativos (T-231 de la 008; REQ-80, REQ-87, REQ-88, REQ-91).
//
// Recorre la PWA compilada en un Chrome para Android emulado: registrar con una dosis superior a la máxima, ver el
// aviso con su texto informativo y su fuente antes de guardar, volver a corregir, guardar igualmente y verlo en el
// cuaderno. Todas las llamadas a /api se simulan con page.route, con las formas del contrato: ninguna prueba llama a
// la API ni a la API de Claude (no gasta).
import { expect, test, type Page, type Route } from "@playwright/test";

const VID = "0101020700000000";
const MILDIU = "8.48.5.3";
const activa = { estado: "activa", fechaBaja: null };
const PARCELA = "11111111-1111-4111-8111-111111111111";
const APLICADOR = "22222222-2222-4222-8222-222222222222";
const EQUIPO = "33333333-3333-4333-8333-333333333333";
const PRODUCTO = "44444444-4444-4444-8444-444444444444";

/** Respuestas de la API a las descargas de la PWA. */
const DATOS: Record<string, unknown> = {
  "/api/parcelas": [
    {
      id: PARCELA,
      numeroOrden: 1,
      nombre: "Viña Grande",
      superficie: 4.2,
      cultivoEspecie: "Vitis vinifera",
      cultivoVariedad: "Airén",
      ...activa,
    },
  ],
  "/api/personas": [{ id: APLICADOR, nombre: "Juan Pérez", tipo: "aplicador", numeroCarne: "CM-1", ...activa }],
  "/api/equipos": [{ id: EQUIPO, descripcion: "Pulverizador", numeroRoma: "ES13", ...activa }],
  "/api/productos": [{ id: PRODUCTO, nombreComercial: "Cobre", numeroRegistro: "ES-00123", ...activa }],
  "/api/catalogo/cultivos": [{ codigo: VID, nombre: "Vid" }],
  "/api/catalogo/plagas": [{ codigo: MILDIU, nombre: "Mildiu de la vid" }],
  "/api/catalogo/productos": [{ numeroRegistro: "ES-00123", nombre: "NORDOX 75 WG", estado: "Vigente" }],
  "/api/catalogo/usos-explotacion": [{ numeroRegistro: "ES-00123", codigoCultivo: VID, codigoPlaga: MILDIU }],
};

const MENSAJE =
  "La dosis de «NORDOX 75 WG» (nº ES-00123) es de 2,86 kg/ha, mayor que la máxima autorizada para este uso (2 kg/ha).";
const AVISO = {
  tipo: "dosis_superior",
  gravedad: "posible_incumplimiento",
  parcelaId: null,
  numeroRegistro: "ES-00123",
  mensaje: MENSAJE,
  queHacer: "Revisa la etiqueta del producto o consulta a tu asesor. Si te equivocaste al anotarlo, corrige el tratamiento.",
  fechaListado: "2026-11-23",
  fuentes: [
    {
      tipo: "uso",
      numeroRegistro: "ES-00123",
      producto: "NORDOX 75 WG",
      estado: "Vigente",
      fechaListado: "2026-11-23",
      cultivo: "Vid",
      plaga: "Mildiu de la vid",
      dosisMin: 1,
      dosisMax: 2,
      unidadDosis: "Kg/ha",
      aplicaciones: "1-3",
      intervalo: "10 días",
      condicionamiento: "Aplicar con tiempo seco.",
    },
  ],
};

type Borrador = { id: string; parcelas: object[]; productos: { cantidad: number }[] };

/** El tratamiento guardado, con lo que añade el servidor según el contrato. */
const guardado = (t: Borrador) => ({
  ...t,
  parcelas: t.parcelas.map((linea) => ({ ...linea, numeroOrden: 1 })),
  productos: t.productos.map((linea) => ({
    ...linea,
    dosisPorHectarea: Number((linea.cantidad / 3.5).toPrecision(3)),
    unidadDosis: "kg/ha",
  })),
  version: 1,
  enConflicto: false,
});

function json(route: Route, estado: number, cuerpo: unknown): Promise<void> {
  return route.fulfill({ status: estado, contentType: "application/json", body: JSON.stringify(cuerpo) });
}

/** Sustituye la API: avisa con más de 7 kg (2 kg/ha en 3,5 ha) y guarda lo que se envía. */
async function simularApi(page: Page): Promise<{ comprobados: Borrador[]; guardados: Borrador[] }> {
  const comprobados: Borrador[] = [];
  const guardados: Borrador[] = [];
  const avisos = (t: Borrador) => ((t.productos[0]?.cantidad ?? 0) > 7 ? [AVISO] : []);
  await page.route("**/api/**", async (route) => {
    const peticion = route.request();
    const camino = new URL(peticion.url()).pathname;
    const metodo = peticion.method();
    if (metodo === "POST" && camino === "/api/sesion") return route.fulfill({ status: 204 });
    if (camino === "/api/cuenta/yo")
      return json(route, 200, { correo: "agricultor@example.com", explotacionId: "6f1c2d3e-4b5a-4c7d-8e9f-0a1b2c3d4e5f" });
    if (metodo === "POST" && camino === "/api/avisos/comprobar") {
      const borrador = peticion.postDataJSON() as Borrador;
      comprobados.push(borrador);
      return json(route, 200, { avisos: avisos(borrador) });
    }
    if (metodo === "POST" && camino === "/api/tratamientos") {
      const tratamiento = peticion.postDataJSON() as Borrador;
      guardados.push(tratamiento);
      return json(route, 201, guardado(tratamiento));
    }
    if (metodo === "GET" && camino === "/api/avisos")
      return json(
        route,
        200,
        guardados.filter((t) => avisos(t).length > 0).map((t) => ({ tratamientoId: t.id, avisos: avisos(t) })),
      );
    if (metodo === "GET" && camino === "/api/tratamientos")
      return json(route, 200, { elementos: guardados.map(guardado), total: guardados.length });
    if (metodo === "GET") return json(route, 200, DATOS[camino] ?? []);
    return json(route, 404, { mensaje: `Sin simular: ${metodo} ${camino}` });
  });
  return { comprobados, guardados };
}

/** Entra y rellena el escenario 1 de la 001 con la cantidad indicada, eligiendo de las listas (REQ-91). */
async function rellenar(page: Page, cantidad: string): Promise<void> {
  await page.goto("/");
  await page.getByLabel("Correo electrónico").fill("agricultor@example.com");
  await page.getByLabel("Contraseña").fill("una contraseña larga");
  await page.getByRole("button", { name: "Entrar" }).click();
  await page.getByRole("link", { name: "Registrar un tratamiento" }).click();
  await page.getByLabel("Parcela", { exact: true }).selectOption("Parcela 1 · Viña Grande");
  await page.getByLabel("Superficie tratada (ha)").fill("3,5");
  await page.getByLabel("Cultivo del listado").selectOption("Vid");
  await page.getByLabel("Aplicador").selectOption("Juan Pérez");
  await page.getByLabel("Producto", { exact: true }).selectOption("Cobre (nº ES-00123)");
  await page.getByLabel("Plaga del listado (opcional)").selectOption("Mildiu de la vid");
  await page.getByLabel("Cantidad").fill(cantidad);
  await page.getByLabel("Equipo de aplicación").selectOption("Pulverizador (ROMA ES13)");
  await page.getByLabel("Eficacia (opcional)").selectOption("Buena");
}

const guardar = (page: Page) => page.getByRole("button", { name: "Guardar el tratamiento" }).click();

test("REQ-80, REQ-87, REQ-91: aviso de dosis con su texto y su fuente, y «Guardar igualmente»", async ({ page }) => {
  const { comprobados, guardados } = await simularApi(page);
  await rellenar(page, "10");
  await guardar(page);

  const revision = page.getByRole("region", { name: "Antes de guardar, revisa estos avisos" });
  await expect(revision.getByText(MENSAJE)).toBeVisible();
  expect(comprobados).toHaveLength(1);
  expect(guardados).toEqual([]); // avisa antes de guardar
  // REQ-87: es informativo, no es asesoramiento y prevalecen la etiqueta y el listado.
  await expect(revision).toContainText(
    "Este aviso es informativo y no es asesoramiento vinculante. Ante cualquier duda, prevalecen la etiqueta del " +
      "producto y el listado oficial.",
  );
  // REQ-88: sin guardar no se pregunta al asistente.
  await expect(revision.getByRole("button", { name: "Preguntar al asistente" })).toHaveCount(0);

  await revision.getByRole("button", { name: "Ver la fuente" }).click();
  const fuente = revision.getByRole("region", { name: "Uso autorizado en el listado del MAPA del 23/11/2026" });
  for (const dato of ["NORDOX 75 WG (nº ES-00123)", "Vid", "Mildiu de la vid", "1 a 2 Kg/ha", "10 días"])
    await expect(fuente.getByText(dato, { exact: true })).toBeVisible();

  await revision.getByRole("button", { name: "Guardar igualmente" }).click();

  // En el cuaderno, el tratamiento se ha enviado tal como se comprobó y conserva su aviso.
  await expect(page.getByRole("link", { name: "Registrar un tratamiento" })).toBeVisible();
  await expect.poll(() => guardados.length).toBe(1);
  expect(guardados[0]).toEqual(comprobados[0]);
  const lista = page.getByRole("region", { name: "Avisos de la explotación" });
  await expect(lista.getByText(MENSAJE)).toBeVisible();
});

test("REQ-80: «Corregir» vuelve al formulario con los datos y, sin avisos, se guarda", async ({ page }) => {
  const { comprobados, guardados } = await simularApi(page);
  await rellenar(page, "10");
  await guardar(page);
  await page.getByRole("button", { name: "Corregir" }).click();

  await expect(page.getByLabel("Cantidad")).toHaveValue("10");
  expect(guardados).toEqual([]);
  await page.getByLabel("Cantidad").fill("2");
  await guardar(page);

  await expect.poll(() => guardados.length).toBe(1);
  expect(guardados[0]?.productos[0]?.cantidad).toBe(2);
  expect(comprobados).toHaveLength(2);
  await expect(page.getByText(MENSAJE)).toHaveCount(0);
});
