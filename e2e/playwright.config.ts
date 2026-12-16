// Pruebas E2E con Playwright (T-138; plan de la 002, «E2E mínima con respuestas simuladas»).
//
// Se prueba la PWA compilada (vite build + vite preview) en un Chrome para Android emulado. La API no se levanta:
// cada prueba simula /api con page.route, así que no hace falta Compose ni se llama a la API de Claude. El service
// worker se bloquea para que todas las peticiones pasen por page.route.
import { defineConfig, devices } from "@playwright/test";

const PUERTO = 4173;
const enCi = Boolean(process.env["CI"]);

export default defineConfig({
  testDir: ".",
  testMatch: "*.spec.ts",
  forbidOnly: enCi,
  retries: 0,
  reporter: enCi ? [["list"], ["html", { open: "never" }]] : "list",
  use: {
    baseURL: `http://localhost:${PUERTO}`,
    serviceWorkers: "block",
    locale: "es-ES",
    timezoneId: "Europe/Madrid",
    trace: "retain-on-failure",
  },
  projects: [{ name: "chrome-android", use: { ...devices["Pixel 7"] } }],
  webServer: {
    command: `npm run build && npx vite preview --port ${PUERTO} --strictPort`,
    cwd: "../frontend",
    url: `http://localhost:${PUERTO}`,
    reuseExistingServer: !enCi,
    timeout: 180_000,
  },
});
