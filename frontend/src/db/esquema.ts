// Esquema local de la PWA en IndexedDB con Dexie (T-16 y T-79; data-model, "Almacenamiento local"; research R3 y
// R16).
//
// - Base "cuaderno" (del dispositivo): solo la sesión abierta.
// - Base "cuaderno-<explotacionId>" (una por explotación, para que dos cuentas no mezclen sus datos):
//   - parcelas, personas, equipos y productos: copia de los datos maestros para elegir y validar sin conexión.
//   - tratamientos: los de la explotación, incluidos los guardados sin conexión, con su estado de sincronización.
//   - cola: operaciones sin aplicar (outbox), en orden FIFO; idOperacion único (idempotencia, R4). Las que el
//     servidor rechaza se quedan con su estado y sus errores hasta que se corrigen o se descartan (R16).
//   - meta: última sincronización.
//   - cultivosListado, plagasListado, productosListado y usosExplotacion (versión 2; T-210 de la 008): copia de solo
//     lectura de los catálogos del listado del MAPA, para elegir el cultivo y la plaga sin conexión (REQ-91, R87).
//   - avisos (versión 3; T-222 de la 008): la última respuesta de GET /avisos, por tratamiento, para ver los avisos
//     sin conexión (REQ-80).
import { Dexie, type EntityTable, type Table } from "dexie";
import type { Esquemas } from "../api/cliente";

export type EstadoMaestro = "activa" | "baja";
export type EstadoSincronizacion = "sincronizado" | "pendiente" | "conflicto" | "rechazado";
export type EstadoOperacion = "pendiente" | "rechazada";
export type TipoOperacion =
  | "crear_producto"
  | "crear_tratamiento"
  | "corregir_tratamiento"
  | "anular_tratamiento"
  | "resolver_conflicto";

export interface Maestro {
  id: string;
  estado: EstadoMaestro;
  [dato: string]: unknown;
}

export interface TratamientoLocal {
  id: string;
  fecha: string;
  estadoSincronizacion: EstadoSincronizacion;
  parcelaIds: string[];
  productoIds: string[];
  [dato: string]: unknown;
}

/** Mensaje llano de la API; `campo` vacío si no es de un campo concreto. */
export interface ErrorOperacion {
  campo: string;
  mensaje: string;
}

export interface OperacionCola {
  orden?: number;
  idOperacion: string;
  tipo: TipoOperacion;
  entidadId: string;
  versionBase: number | null;
  cuerpo: unknown;
  creadaEn: string;
  intentos: number;
  estado: EstadoOperacion;
  errores: ErrorOperacion[];
  /** Código HTTP del rechazo: con un 409 al crear hace falta un id nuevo para corregirlo (R16). */
  codigoRechazo?: number;
}

/** Cultivo o plaga del listado del MAPA. */
export interface CodigoListado {
  codigo: string;
  nombre: string;
}

/** Producto del listado: número de registro, nombre oficial y estado. */
export interface ProductoListado {
  numeroRegistro: string;
  nombre: string;
  estado: string;
}

/** Avisos de un tratamiento, tal como los devuelve GET /avisos. */
export type AvisosLocal = Esquemas["AvisosTratamiento"];

/** Par cultivo–plaga autorizado de un producto del listado que usa la explotación. */
export interface UsoExplotacion {
  numeroRegistro: string;
  codigoCultivo: string;
  codigoPlaga: string;
}

export interface Meta {
  clave: string;
  valor: unknown;
}

export const NOMBRE_BASE = "cuaderno";

/** Base del dispositivo: la sesión abierta. */
export class BaseDispositivo extends Dexie {
  meta!: EntityTable<Meta, "clave">;

  constructor() {
    super(NOMBRE_BASE);
    this.version(1).stores({
      parcelas: "id, estado",
      personas: "id, estado",
      equipos: "id, estado",
      productos: "id, estado",
      tratamientos: "id, fecha, estadoSincronizacion, *parcelaIds, *productoIds",
      cola: "++orden, &idOperacion, entidadId",
      meta: "clave",
    });
    // Los datos pasan a la base de cada explotación; los almacenes que tenía esta se eliminan (R16).
    this.version(2)
      .stores({
        parcelas: null,
        personas: null,
        equipos: null,
        productos: null,
        tratamientos: null,
        cola: null,
        meta: "clave",
      })
      .upgrade((transaccion) => transaccion.table("meta").where("clave").notEqual("sesion").delete());
  }
}

/** Base de una explotación. */
export class BaseLocal extends Dexie {
  parcelas!: EntityTable<Maestro, "id">;
  personas!: EntityTable<Maestro, "id">;
  equipos!: EntityTable<Maestro, "id">;
  productos!: EntityTable<Maestro, "id">;
  tratamientos!: EntityTable<TratamientoLocal, "id">;
  cola!: EntityTable<OperacionCola, "orden">;
  meta!: EntityTable<Meta, "clave">;
  cultivosListado!: EntityTable<CodigoListado, "codigo">;
  plagasListado!: EntityTable<CodigoListado, "codigo">;
  productosListado!: EntityTable<ProductoListado, "numeroRegistro">;
  usosExplotacion!: Table<UsoExplotacion, [string, string, string]>;
  avisos!: EntityTable<AvisosLocal, "tratamientoId">;

  constructor(nombre: string) {
    super(nombre);
    this.version(1).stores({
      parcelas: "id, estado",
      personas: "id, estado",
      equipos: "id, estado",
      productos: "id, estado",
      tratamientos: "id, fecha, estadoSincronizacion, *parcelaIds, *productoIds",
      cola: "++orden, &idOperacion, entidadId, estado",
      meta: "clave",
    });
    // Catálogos del listado (REQ-91): almacenes nuevos; los demás se conservan.
    this.version(2).stores({
      cultivosListado: "codigo",
      plagasListado: "codigo",
      productosListado: "numeroRegistro",
      usosExplotacion: "[numeroRegistro+codigoCultivo+codigoPlaga]",
    });
    // Avisos de los tratamientos (REQ-80): almacén nuevo; los demás se conservan.
    this.version(3).stores({ avisos: "tratamientoId" });
  }
}
