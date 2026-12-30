// Datos que usa el formulario de registro, leídos del dispositivo (T-41; REQ-06), con los catálogos del listado de la
// 008 (T-210; REQ-91), y conversión entre los valores del formulario (texto) y el cuerpo de POST /tratamientos.
import type { Esquemas } from "../../api/cliente";
import { baseActual } from "../../db/base";
import type { CodigoListado, Maestro, OperacionCola, ProductoListado, UsoExplotacion } from "../../db/esquema";
import { cubreCultivo, cubrePlaga, numeroComparable } from "../../dominio/codigos";
import { fechaEnMadrid, hoyEnMadrid } from "../../dominio/fechas";
import type { TratamientoNuevo } from "../../sync/cola";
import { buscarCorregible } from "../../sync/pendientes";
import { conComa, numero, texto, textoOpcional } from "../explotacion/formato";

export type Parcela = Esquemas["Parcela"] & Maestro;
export type Persona = Esquemas["Persona"] & Maestro;
export type Equipo = Esquemas["Equipo"] & Maestro;
export type Producto = Esquemas["Producto"] & Maestro;

export interface Catalogos {
  parcelas: Parcela[];
  aplicadores: Persona[];
  asesores: Persona[];
  equipos: Equipo[];
  productos: Producto[];
  /** Catálogos del listado guardados en el dispositivo (REQ-91), por nombre. */
  cultivosListado: CodigoListado[];
  plagasListado: CodigoListado[];
  /** Productos del listado por su número comparable (R87). */
  productosListado: Map<string, ProductoListado>;
  usos: UsoExplotacion[];
  /** Último cultivo del listado usado en cada parcela, para proponerlo (historia 4, escenario 1). */
  ultimoCultivo: Record<string, string>;
}

interface LineaGuardada {
  parcelaId: string;
  codigoCultivo?: string | null;
}

/** Del tratamiento más reciente de cada parcela que tenga cultivo del listado. */
function ultimosCultivos(tratamientos: { fecha: string; registradoEn?: unknown; parcelas?: unknown }[]) {
  const ultimo: Record<string, string> = {};
  const orden = (t: { fecha: string; registradoEn?: unknown }) => `${t.fecha} ${String(t.registradoEn ?? "")}`;
  for (const tratamiento of [...tratamientos].sort((a, b) => orden(a).localeCompare(orden(b)))) {
    for (const linea of (tratamiento.parcelas ?? []) as LineaGuardada[]) {
      if (linea.codigoCultivo) ultimo[linea.parcelaId] = linea.codigoCultivo;
    }
  }
  return ultimo;
}

/** Elementos activos del dispositivo: los de baja no se ofrecen en tratamientos nuevos (REQ-17). */
export async function leerCatalogos(): Promise<Catalogos> {
  const base = baseActual();
  const porNombreListado = (a: CodigoListado, b: CodigoListado) => a.nombre.localeCompare(b.nombre, "es");
  const [cultivosListado, plagasListado, productosListado, usos, tratamientos] = await Promise.all([
    base.cultivosListado.toArray(),
    base.plagasListado.toArray(),
    base.productosListado.toArray(),
    base.usosExplotacion.toArray(),
    base.tratamientos.toArray(),
  ]);
  const activos = <T>(almacen: "parcelas" | "personas" | "equipos" | "productos") =>
    base[almacen].where("estado").equals("activa").toArray() as Promise<unknown> as Promise<T[]>;
  const [parcelas, personas, equipos, productos] = await Promise.all([
    activos<Parcela>("parcelas"),
    activos<Persona>("personas"),
    activos<Equipo>("equipos"),
    activos<Producto>("productos"),
  ]);
  const porNombre = (a: Persona, b: Persona) => a.nombre.localeCompare(b.nombre, "es");
  return {
    parcelas: parcelas.sort((a, b) => a.numeroOrden - b.numeroOrden),
    aplicadores: personas.filter((p) => p.tipo === "aplicador").sort(porNombre),
    asesores: personas.filter((p) => p.tipo === "asesor").sort(porNombre),
    equipos: equipos.sort((a, b) => a.descripcion.localeCompare(b.descripcion, "es")),
    productos: productos.sort((a, b) => a.nombreComercial.localeCompare(b.nombreComercial, "es")),
    cultivosListado: cultivosListado.sort(porNombreListado),
    plagasListado: plagasListado.sort(porNombreListado),
    productosListado: new Map(productosListado.map((p) => [numeroComparable(p.numeroRegistro), p])),
    usos,
    ultimoCultivo: ultimosCultivos(tratamientos),
  };
}

/**
 * Plagas del listado con las autorizadas primero: las que cubre, con la jerarquía de REQ-83, la de algún uso de un
 * producto elegido en un cultivo que cubre el de alguna parcela (historia 4, escenario 2). Sin ninguna autorizada, todas
 * van en el resto.
 */
export function plagasOrdenadas(
  c: Catalogos,
  productoIds: string[],
  codigosCultivo: string[],
): { autorizadas: CodigoListado[]; resto: CodigoListado[] } {
  const numeros = new Set(
    c.productos.filter((p) => productoIds.includes(p.id)).map((p) => numeroComparable(p.numeroRegistro)),
  );
  const plagasUsos = new Set(
    c.usos
      .filter((uso) => numeros.has(numeroComparable(uso.numeroRegistro)))
      .filter((uso) => codigosCultivo.some((codigo) => cubreCultivo(uso.codigoCultivo, codigo)))
      .map((uso) => uso.codigoPlaga),
  );
  // Una plaga está autorizada si la cubre la de algún uso: la general cubre las que contiene (REQ-83; T-236).
  const autorizada = (p: CodigoListado) => [...plagasUsos].some((general) => cubrePlaga(general, p.codigo));
  return {
    autorizadas: c.plagasListado.filter(autorizada),
    resto: c.plagasListado.filter((p) => !autorizada(p)),
  };
}

/**
 * Lo que el formulario propone al elegir una parcela: su cultivo actual (REQ-05) y el último cultivo del listado usado
 * en ella (REQ-91), que se pueden cambiar. Lo usan el formulario y el borrador de la 006 (T-309).
 */
export function propuestaDeParcela(c: Catalogos, parcelaId: string) {
  const parcela = c.parcelas.find((p) => p.id === parcelaId);
  return {
    parcelaId,
    cultivoEspecie: parcela?.cultivoEspecie ?? "",
    cultivoVariedad: parcela?.cultivoVariedad ?? "",
    codigoCultivo: c.ultimoCultivo[parcelaId] ?? "",
  };
}

/** Operación de un tratamiento rechazado o que espera a un producto rechazado; null si ya no hay que corregirlo. */
export async function leerRechazada(id: string): Promise<OperacionCola | null> {
  const operacion = await buscarCorregible(baseActual(), id);
  return operacion?.tipo === "crear_tratamiento" ? operacion : null;
}

export interface LineaParcela {
  clave: string;
  parcelaId: string;
  superficieTratada: string;
  cultivoEspecie: string;
  cultivoVariedad: string;
  productoSemilla: string;
  codigoCultivo: string;
}

export interface LineaProducto {
  clave: string;
  productoId: string;
  cantidad: string;
  unidadMedida: string;
}

export interface Valores {
  fecha: string;
  parcelas: LineaParcela[];
  problema: string;
  /** Plaga del listado; vacío si es «otra» (REQ-91). */
  codigoPlaga: string;
  aplicadorId: string;
  asesorId: string;
  productos: LineaProducto[];
  equipoId: string;
  eficacia: string;
  observaciones: string;
}

export function parcelaVacia(): LineaParcela {
  return {
    clave: crypto.randomUUID(),
    parcelaId: "",
    superficieTratada: "",
    cultivoEspecie: "",
    cultivoVariedad: "",
    productoSemilla: "",
    codigoCultivo: "",
  };
}

export function productoVacio(): LineaProducto {
  return { clave: crypto.randomUUID(), productoId: "", cantidad: "", unidadMedida: "kg" };
}

export function valoresVacios(): Valores {
  return {
    fecha: hoyEnMadrid(),
    parcelas: [parcelaVacia()],
    problema: "",
    codigoPlaga: "",
    aplicadorId: "",
    asesorId: "",
    productos: [productoVacio()],
    equipoId: "",
    eficacia: "",
    observaciones: "",
  };
}

export function aValores(t: TratamientoNuevo): Valores {
  const parcelas = t.parcelas.map((linea) => ({
    clave: crypto.randomUUID(),
    parcelaId: linea.parcelaId,
    superficieTratada: conComa(linea.superficieTratada),
    cultivoEspecie: linea.cultivoEspecie,
    cultivoVariedad: linea.cultivoVariedad,
    productoSemilla: linea.productoSemilla ?? "",
    codigoCultivo: linea.codigoCultivo ?? "",
  }));
  const productos = t.productos.map((linea) => ({
    clave: crypto.randomUUID(),
    productoId: linea.productoId,
    cantidad: conComa(linea.cantidad),
    unidadMedida: linea.unidadMedida,
  }));
  return {
    fecha: t.fecha,
    parcelas: parcelas.length > 0 ? parcelas : [parcelaVacia()],
    problema: t.problema,
    codigoPlaga: t.codigoPlaga ?? "",
    aplicadorId: t.aplicadorId,
    asesorId: t.asesorId ?? "",
    productos: productos.length > 0 ? productos : [productoVacio()],
    equipoId: t.equipoId,
    eficacia: t.eficacia ?? "",
    observaciones: t.observaciones ?? "",
  };
}

/** El id si está en la lista; si no (se dio de baja), vacío: hay que elegir otro. */
export function disponible(lista: { id: string }[], id: string): string {
  return lista.some((elemento) => elemento.id === id) ? id : "";
}

/** Datos del tratamiento con los nombres del contrato, aún sin validar. */
export function aDatos(v: Valores, c: Catalogos) {
  return {
    fecha: v.fecha,
    problema: texto(v.problema),
    aplicadorId: disponible(c.aplicadores, v.aplicadorId),
    asesorId: disponible(c.asesores, v.asesorId) || null,
    equipoId: disponible(c.equipos, v.equipoId),
    parcelas: v.parcelas.map((linea) => ({
      parcelaId: disponible(c.parcelas, linea.parcelaId),
      superficieTratada: numero(linea.superficieTratada),
      cultivoEspecie: texto(linea.cultivoEspecie),
      cultivoVariedad: texto(linea.cultivoVariedad),
      productoSemilla: textoOpcional(linea.productoSemilla),
      codigoCultivo: linea.codigoCultivo,
    })),
    productos: v.productos.map((linea) => ({
      productoId: disponible(c.productos, linea.productoId),
      cantidad: numero(linea.cantidad),
      unidadMedida: linea.unidadMedida,
    })),
    eficacia: v.eficacia || null,
    observaciones: textoOpcional(v.observaciones),
    codigoPlaga: v.codigoPlaga || null,
  };
}

/**
 * Momento en que se anotó (R14). Al corregir un rechazo se conserva el primero, porque entonces se anotó; salvo que
 * se rechazara por él o que la fecha corregida sea posterior.
 */
export function momentoDelRegistro(rechazada: OperacionCola | null, fecha: string): string {
  const ahora = new Date().toISOString();
  if (rechazada === null) return ahora;
  const { registradoEn } = rechazada.cuerpo as TratamientoNuevo;
  const rechazado = rechazada.errores.some(({ campo }) => campo === "registradoEn");
  return rechazado || fechaEnMadrid(new Date(registradoEn)) < fecha ? ahora : registradoEn;
}
