// Pruebas del esquema local de la PWA en IndexedDB con Dexie (T-16; data-model, "Almacenamiento local";
// research R3). Base de REQ-06, que se prueba con la cola y la sincronización en T-24, T-37 y T-39.
import "fake-indexeddb/auto";
import { Dexie } from "dexie";
import { afterEach, describe, expect, it } from "vitest";
import { BaseLocal } from "../../src/db/esquema";

let base: BaseLocal;
let contador = 0;

function abrir(): BaseLocal {
  contador += 1;
  base = new BaseLocal(`cuaderno-prueba-${contador}`);
  return base;
}

afterEach(async () => {
  await base.delete();
});

function describir(base: BaseLocal) {
  return Object.fromEntries(
    base.tables.map((tabla) => [
      tabla.name,
      {
        clave: tabla.schema.primKey.keyPath,
        autoincremento: tabla.schema.primKey.auto ?? false,
        indices: tabla.schema.indexes
          .map((indice) => ({ nombre: indice.name, unico: !!indice.unique, multiple: !!indice.multi }))
          .sort((a, b) => a.nombre.localeCompare(b.nombre)),
      },
    ]),
  );
}

describe("esquema local (Dexie)", () => {
  it("REQ-06: tiene los almacenes, claves e índices de data-model", async () => {
    const local = abrir();
    await local.open();
    const indice = (nombre: string, unico = false, multiple = false) => ({ nombre, unico, multiple });
    const maestro = { clave: "id", autoincremento: false, indices: [indice("estado")] };

    expect(describir(local)).toEqual({
      parcelas: maestro,
      personas: maestro,
      equipos: maestro,
      productos: maestro,
      tratamientos: {
        clave: "id",
        autoincremento: false,
        indices: [
          indice("estadoSincronizacion"),
          indice("fecha"),
          indice("parcelaIds", false, true),
          indice("productoIds", false, true),
        ],
      },
      cola: {
        clave: "orden",
        autoincremento: true,
        indices: [indice("entidadId"), indice("estado"), indice("idOperacion", true)],
      },
      meta: { clave: "clave", autoincremento: false, indices: [] },
      // Catálogos del listado, de solo lectura (T-209; REQ-91; data-model de la 008).
      cultivosListado: { clave: "codigo", autoincremento: false, indices: [] },
      plagasListado: { clave: "codigo", autoincremento: false, indices: [] },
      productosListado: { clave: "numeroRegistro", autoincremento: false, indices: [] },
      usosExplotacion: {
        clave: ["numeroRegistro", "codigoCultivo", "codigoPlaga"],
        autoincremento: false,
        indices: [],
      },
      // Última respuesta de GET /avisos, por tratamiento, para verlos sin conexión (T-221; REQ-80; data-model de la 008).
      avisos: { clave: "tratamientoId", autoincremento: false, indices: [] },
    });
  });

  it("REQ-80: al pasar a la versión 3 conserva los catálogos de la versión 2", async () => {
    contador += 1;
    const nombre = `cuaderno-prueba-${contador}`;
    const anterior = new Dexie(nombre);
    anterior.version(2).stores({
      parcelas: "id, estado",
      personas: "id, estado",
      equipos: "id, estado",
      productos: "id, estado",
      tratamientos: "id, fecha, estadoSincronizacion, *parcelaIds, *productoIds",
      cola: "++orden, &idOperacion, entidadId, estado",
      meta: "clave",
      cultivosListado: "codigo",
      plagasListado: "codigo",
      productosListado: "numeroRegistro",
      usosExplotacion: "[numeroRegistro+codigoCultivo+codigoPlaga]",
    });
    await anterior.table("cultivosListado").put({ codigo: "0101020700000000", nombre: "Vid" });
    anterior.close();

    base = new BaseLocal(nombre);
    expect(await base.cultivosListado.toArray()).toEqual([{ codigo: "0101020700000000", nombre: "Vid" }]);
    expect(await base.avisos.count()).toBe(0);
  });

  it("REQ-91: al pasar a la versión 2 conserva los datos de la versión 1", async () => {
    contador += 1;
    const nombre = `cuaderno-prueba-${contador}`;
    const anterior = new Dexie(nombre);
    anterior.version(1).stores({
      parcelas: "id, estado",
      personas: "id, estado",
      equipos: "id, estado",
      productos: "id, estado",
      tratamientos: "id, fecha, estadoSincronizacion, *parcelaIds, *productoIds",
      cola: "++orden, &idOperacion, entidadId, estado",
      meta: "clave",
    });
    await anterior.table("parcelas").put({ id: "par-1", estado: "activa" });
    anterior.close();

    base = new BaseLocal(nombre);
    expect(await base.parcelas.get("par-1")).toEqual({ id: "par-1", estado: "activa" });
    expect(await base.cultivosListado.count()).toBe(0);
  });

  it("REQ-06: la cola guarda las operaciones en orden FIFO y no admite un idOperacion repetido", async () => {
    const local = abrir();
    const operacion = (idOperacion: string) => ({
      idOperacion,
      tipo: "crear_tratamiento" as const,
      entidadId: "t1",
      versionBase: null,
      cuerpo: {},
      creadaEn: "2026-03-15T10:00:00Z",
      intentos: 0,
      estado: "pendiente" as const,
      errores: [],
    });
    await local.cola.add(operacion("op-1"));
    await local.cola.add(operacion("op-2"));
    await expect(local.cola.add(operacion("op-1"))).rejects.toThrow();

    const enOrden = await local.cola.orderBy("orden").toArray();
    expect(enOrden.map((o) => o.idOperacion)).toEqual(["op-1", "op-2"]);
  });

  it("REQ-06: busca tratamientos por cualquiera de sus parcelas y productos", async () => {
    const local = abrir();
    await local.tratamientos.bulkAdd([
      {
        id: "t1",
        fecha: "2026-03-10",
        estadoSincronizacion: "pendiente",
        parcelaIds: ["p1", "p2"],
        productoIds: ["a"],
      },
      { id: "t2", fecha: "2026-03-12", estadoSincronizacion: "sincronizado", parcelaIds: ["p2"], productoIds: ["b"] },
    ]);

    const deP2 = await local.tratamientos.where("parcelaIds").equals("p2").sortBy("fecha");
    expect(deP2.map((t) => t.id)).toEqual(["t1", "t2"]);
    const conA = await local.tratamientos.where("productoIds").equals("a").toArray();
    expect(conA.map((t) => t.id)).toEqual(["t1"]);
    const pendientes = await local.tratamientos.where("estadoSincronizacion").equals("pendiente").count();
    expect(pendientes).toBe(1);
  });
});
