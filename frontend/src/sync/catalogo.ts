// Descarga de los catálogos del listado del MAPA a IndexedDB (T-210 de la 008; REQ-91 y REQ-06; research R87).
//
// Con los datos maestros, la PWA guarda los cultivos, las plagas y los productos del listado, y los pares cultivo–plaga
// autorizados de los productos de la explotación, para elegir el cultivo y la plaga sin conexión. Reglas:
// - Son de solo lectura: se descargan aunque quede algo en la cola.
// - Se sustituyen los cuatro a la vez o ninguno: si falla alguno se conservan los que había, para seguir registrando.
import { llamar, type Resultado } from "../api/cliente";
import { baseActual } from "../db/base";
import type { CodigoListado, ProductoListado, UsoExplotacion } from "../db/esquema";

export type ResultadoCatalogos = { estado: "descargados" } | { estado: "error"; resultado: Resultado<unknown> };

export async function descargarCatalogos(): Promise<ResultadoCatalogos> {
  // La misma base de principio a fin, aunque entre tanto cambie la sesión (R16 de la 001).
  const base = baseActual();
  const [cultivos, plagas, productos, usos] = await Promise.all([
    llamar<CodigoListado[]>("GET", "/catalogo/cultivos"),
    llamar<CodigoListado[]>("GET", "/catalogo/plagas"),
    llamar<ProductoListado[]>("GET", "/catalogo/productos"),
    llamar<UsoExplotacion[]>("GET", "/catalogo/usos-explotacion"),
  ]);
  if (!cultivos.ok) return { estado: "error", resultado: cultivos };
  if (!plagas.ok) return { estado: "error", resultado: plagas };
  if (!productos.ok) return { estado: "error", resultado: productos };
  if (!usos.ok) return { estado: "error", resultado: usos };

  const tablas = [base.cultivosListado, base.plagasListado, base.productosListado, base.usosExplotacion];
  await base.transaction("rw", tablas, async () => {
    await Promise.all(tablas.map((tabla) => tabla.clear()));
    await base.cultivosListado.bulkPut(cultivos.datos);
    await base.plagasListado.bulkPut(plagas.datos);
    await base.productosListado.bulkPut(productos.datos);
    await base.usosExplotacion.bulkPut(usos.datos);
  });
  return { estado: "descargados" };
}
