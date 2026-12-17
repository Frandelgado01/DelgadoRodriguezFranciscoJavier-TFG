// Descarga de los avisos a IndexedDB (T-222 de la 008; REQ-80 y REQ-06; data-model).
//
// Tras los tratamientos, la PWA guarda la última respuesta de GET /avisos, por tratamiento, para ver los avisos sin
// conexión. Se sustituyen todos a la vez: un tratamiento que ya no tiene avisos deja de tenerlos aquí. Si la descarga
// falla, se conservan los que había.
import { llamar, type Resultado } from "../api/cliente";
import { baseActual } from "../db/base";
import type { AvisosLocal } from "../db/esquema";

export type ResultadoAvisos = { estado: "descargados" } | { estado: "error"; resultado: Resultado<unknown> };

export async function descargarAvisos(): Promise<ResultadoAvisos> {
  // La misma base de principio a fin, aunque entre tanto cambie la sesión (R16 de la 001).
  const base = baseActual();
  const resultado = await llamar<AvisosLocal[]>("GET", "/avisos");
  if (!resultado.ok) return { estado: "error", resultado };
  await base.transaction("rw", base.avisos, async () => {
    await base.avisos.clear();
    await base.avisos.bulkPut(resultado.datos);
  });
  return { estado: "descargados" };
}
