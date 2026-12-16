// E2E mínima de las consultas normativas (T-138; REQ-30, REQ-31, REQ-32, REQ-33, REQ-35, REQ-36, REQ-37, REQ-39).
//
// Recorre la PWA compilada en un Chrome para Android emulado: entrar, abrir las consultas desde el cuaderno,
// preguntar y abrir la cita. Todas las llamadas a /api se simulan con page.route, con las formas del contrato de
// /consultas: ninguna prueba llama a la API ni a la API de Claude (no gasta).
import { expect, test, type Page, type Route } from "@playwright/test";

const PREGUNTA = "¿Cuánto tiempo tengo que guardar los registros de los tratamientos?";
const EXTRACTO = "Los registros se conservarán al menos durante los tres años siguientes a su fecha de emisión.";
const TEXTO_16 = `3. Los titulares de las explotaciones mantendrán un registro de tratamientos.\n${EXTRACTO}`;
const AVISO =
  "Respuesta informativa: no sustituye al asesoramiento de un técnico. Los textos consolidados son meramente " +
  "informativos y no tienen valor jurídico. Fuente de los textos: Agencia Estatal Boletín Oficial del Estado " +
  "(actualizados el 19/12/2025).";
const SIN_RESPALDO = "No lo he encontrado en la normativa incluida en el servicio, así que no puedo darte una respuesta.";
const URL_OFICIAL = "https://www.boe.es/buscar/act.php?id=BOE-A-2012-11605#a16";

const RESPONDIDA = {
  estado: "respondida",
  bloques: [
    { texto: "Tienes que guardarlos ", citas: [] },
    { texto: "al menos durante los tres años siguientes a su fecha de emisión", citas: [0] },
    { texto: ".", citas: [] },
  ],
  citas: [
    {
      norma: "RD 1311/2012",
      unidad: "artículo 16",
      apartado: "3",
      extracto: EXTRACTO,
      texto: TEXTO_16,
      fechaActualizacion: "2025-12-19",
      organismo: "Agencia Estatal Boletín Oficial del Estado",
      urlOficial: URL_OFICIAL,
    },
  ],
  aviso: AVISO,
  restantes: 17,
};

const NORMAS = [
  {
    id: "rd-1311-2012",
    tituloCorto: "RD 1311/2012",
    titulo: "Real Decreto 1311/2012, de 14 de septiembre, de uso sostenible de los productos fitosanitarios",
    ambito: "estatal",
    organismo: "Agencia Estatal Boletín Oficial del Estado",
    urlOficial: "https://www.boe.es/buscar/act.php?id=BOE-A-2012-11605",
    fechaActualizacion: "2025-12-19",
    notaCobertura: null,
  },
];

type Consulta = (route: Route) => Promise<void>;

function json(route: Route, estado: number, cuerpo: unknown): Promise<void> {
  return route.fulfill({ status: estado, contentType: "application/json", body: JSON.stringify(cuerpo) });
}

/**
 * Sustituye la API: sesión y cuenta, datos vacíos de la explotación, límite, normas y lo que responda `consulta`.
 * Devuelve los cuerpos enviados a POST /api/consultas.
 */
async function simularApi(page: Page, consulta: Consulta): Promise<unknown[]> {
  const enviadas: unknown[] = [];
  await page.route("**/api/**", async (route) => {
    const peticion = route.request();
    const camino = new URL(peticion.url()).pathname;
    const metodo = peticion.method();
    if (metodo === "POST" && camino === "/api/sesion") return route.fulfill({ status: 204 });
    if (camino === "/api/cuenta/yo")
      return json(route, 200, { correo: "agricultor@example.com", explotacionId: "6f1c2d3e-4b5a-4c7d-8e9f-0a1b2c3d4e5f" });
    if (camino === "/api/consultas/limite") return json(route, 200, { usadas: 2, maximo: 20 });
    if (camino === "/api/normas") return json(route, 200, NORMAS);
    if (metodo === "POST" && camino === "/api/consultas") {
      enviadas.push(peticion.postDataJSON());
      return consulta(route);
    }
    // Parcelas, equipos, personas, productos y tratamientos: la explotación está vacía.
    if (metodo === "GET") return json(route, 200, []);
    return json(route, 404, { mensaje: `Sin simular: ${metodo} ${camino}` });
  });
  return enviadas;
}

/** Entra con la API simulada y abre las consultas desde el cuaderno (REQ-30: con la sesión iniciada). */
async function abrirConsultas(page: Page): Promise<void> {
  await page.goto("/");
  await page.getByLabel("Correo electrónico").fill("agricultor@example.com");
  await page.getByLabel("Contraseña").fill("una contraseña larga");
  await page.getByRole("button", { name: "Entrar" }).click();
  await page.getByRole("link", { name: "Consultas normativas" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Consultas normativas" })).toBeVisible();
}

async function preguntar(page: Page): Promise<void> {
  await page.getByLabel("Tu pregunta").fill(PREGUNTA);
  await page.getByRole("button", { name: "Preguntar" }).click();
}

test("REQ-30, REQ-31, REQ-33, REQ-35, REQ-39: pregunta, respuesta con cita y fragmento literal", async ({ page }) => {
  const enviadas = await simularApi(page, (route) => json(route, 200, RESPONDIDA));
  await abrirConsultas(page);
  await expect(page.getByText("Te quedan 18 consultas hoy.")).toBeVisible();
  await expect(page.getByRole("heading", { name: "Normas incluidas" })).toBeVisible();

  await preguntar(page);

  const respuesta = page.getByRole("region", { name: "Respuesta" });
  await expect(respuesta).toContainText("al menos durante los tres años siguientes a su fecha de emisión");
  await expect(respuesta.getByText(AVISO)).toBeVisible(); // REQ-33
  await expect(page.getByText("Te quedan 17 consultas hoy.")).toBeVisible();
  // REQ-35: a la API solo va la pregunta.
  expect(enviadas).toEqual([{ pregunta: PREGUNTA }]);

  // REQ-39: la cita se abre con la norma, el artículo, el fragmento con el extracto marcado, la fecha y el enlace.
  const fuente = respuesta.getByRole("button", { name: "RD 1311/2012, artículo 16, apartado 3" });
  await fuente.click();
  await expect(fuente).toHaveAttribute("aria-expanded", "true");
  const ficha = page.getByRole("region", { name: "RD 1311/2012, artículo 16, apartado 3" });
  await expect(ficha.locator("mark")).toHaveText(EXTRACTO);
  await expect(ficha).toContainText("Última actualización: 19/12/2025");
  await expect(ficha.getByRole("link", { name: "Ver el texto oficial" })).toHaveAttribute("href", URL_OFICIAL);
});

test("REQ-32: sin respaldo en el corpus dice que no lo ha encontrado y no muestra fuentes", async ({ page }) => {
  await simularApi(page, (route) =>
    json(route, 200, {
      estado: "sin_respaldo",
      bloques: [{ texto: SIN_RESPALDO, citas: [] }],
      citas: [],
      aviso: AVISO,
      restantes: 17,
    }),
  );
  await abrirConsultas(page);
  await preguntar(page);

  const respuesta = page.getByRole("region", { name: "Respuesta" });
  await expect(respuesta).toContainText(SIN_RESPALDO);
  await expect(respuesta.getByRole("heading", { name: "Fuentes" })).toHaveCount(0);
});

test("REQ-37: sin conexión se explica, se conserva la pregunta y se puede reintentar", async ({ page }) => {
  let intentos = 0;
  await simularApi(page, (route) => {
    intentos += 1;
    return intentos === 1 ? route.abort("internetdisconnected") : json(route, 200, RESPONDIDA);
  });
  await abrirConsultas(page);
  await preguntar(page);

  await expect(page.getByRole("alert")).toHaveText(/Las consultas necesitan conexión/);
  await expect(page.getByLabel("Tu pregunta")).toHaveValue(PREGUNTA);

  await page.getByRole("button", { name: "Reintentar" }).click();
  await expect(page.getByRole("region", { name: "Respuesta" })).toContainText("tres años");
  await expect(page.getByRole("alert")).toHaveCount(0);
});

test("REQ-36: al llegar al límite del día explica cuándo se puede volver a preguntar", async ({ page }) => {
  await simularApi(page, (route) =>
    json(route, 429, {
      mensaje: "Has llegado al máximo de 20 consultas de hoy.",
      disponibleEn: "2026-03-16T00:00:00+01:00",
    }),
  );
  await abrirConsultas(page);
  await preguntar(page);

  await expect(page.getByRole("alert")).toHaveText(
    "Has llegado al máximo de 20 consultas de hoy. Podrás volver a preguntar desde el 16/03/2026 a las 0:00.",
  );
  await expect(page.getByText("Hoy ya no te quedan consultas.")).toBeVisible();
});
