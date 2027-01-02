// Medida de SC-601 y SC-602 sobre un borrador (T-313 de la 006; REQ-69; R68). Ayuda de las pruebas, no del producto.
//
// Un campo es un dato del formulario que la frase puede dar: la fecha, la parcela y la superficie de cada línea, el producto y la
// cantidad (con su unidad) de cada línea, la plaga (código del listado y texto) y el equipo. El borrador esperado sale de
// `evaluacion/frases.yaml`; los campos con valor son los datos que la frase menciona y que se pueden emparejar.
import type { Valores } from "../../src/paginas/tratamiento/datos";

export interface Esperado {
  fecha: string | null;
  parcelas: { parcela: string | null; superficie: number | null }[];
  productos: { producto: string | null; cantidad: number | null; unidad: string | null }[];
  plaga: { codigo: string | null; problema: string };
  equipo: string | null;
  marcados: string[];
}

export interface Medida {
  /** Campos con valor en el esperado (denominador de SC-601). */
  mencionados: number;
  /** De ellos, los rellenados con el valor esperado (numerador de SC-601). */
  acertados: number;
  /** Campos rellenados en el borrador (denominador de SC-602). */
  rellenados: number;
  /** De ellos, los que tienen el valor esperado (numerador de SC-602). */
  correctos: number;
  /** Campos esperados que no quedan con su valor. */
  fallos: string[];
  /** Campos rellenados sin apoyo: no esperados o con otro valor. */
  inventados: string[];
}

type Campos = Map<string, string>;

const numero = (texto: string): string => String(Number(texto.replace(",", ".")));

function esperados(e: Esperado): Campos {
  const campos: Campos = new Map();
  if (e.fecha) campos.set("fecha", e.fecha);
  e.parcelas.forEach((l, i) => {
    if (l.parcela) campos.set(`parcelas.${i}.parcelaId`, l.parcela);
    if (l.superficie != null) campos.set(`parcelas.${i}.superficieTratada`, String(l.superficie));
  });
  e.productos.forEach((l, i) => {
    if (l.producto) campos.set(`productos.${i}.productoId`, l.producto);
    if (l.cantidad != null) campos.set(`productos.${i}.cantidad`, `${l.cantidad} ${l.unidad}`);
  });
  if (e.plaga.codigo || e.plaga.problema) campos.set("plaga", `${e.plaga.codigo ?? ""}|${e.plaga.problema}`);
  if (e.equipo) campos.set("equipoId", e.equipo);
  return campos;
}

function obtenidos(v: Valores): Campos {
  const campos: Campos = new Map();
  if (v.fecha) campos.set("fecha", v.fecha);
  v.parcelas.forEach((l, i) => {
    if (l.parcelaId) campos.set(`parcelas.${i}.parcelaId`, l.parcelaId);
    if (l.superficieTratada) campos.set(`parcelas.${i}.superficieTratada`, numero(l.superficieTratada));
  });
  v.productos.forEach((l, i) => {
    if (l.productoId) campos.set(`productos.${i}.productoId`, l.productoId);
    // La unidad por omisión del formulario (kg) solo cuenta si hay cantidad.
    if (l.cantidad) campos.set(`productos.${i}.cantidad`, `${numero(l.cantidad)} ${l.unidadMedida}`);
  });
  if (v.codigoPlaga || v.problema) campos.set("plaga", `${v.codigoPlaga}|${v.problema}`);
  if (v.equipoId) campos.set("equipoId", v.equipoId);
  return campos;
}

export function medir(esperado: Esperado, valores: Valores): Medida {
  const quiero = esperados(esperado);
  const tengo = obtenidos(valores);
  const fallos = [...quiero].filter(([campo, valor]) => tengo.get(campo) !== valor).map(([campo]) => campo);
  const inventados = [...tengo].filter(([campo, valor]) => quiero.get(campo) !== valor).map(([campo]) => campo);
  return {
    mencionados: quiero.size,
    acertados: quiero.size - fallos.length,
    rellenados: tengo.size,
    correctos: tengo.size - inventados.length,
    fallos,
    inventados,
  };
}

export function sumar(medidas: Medida[]): Medida {
  return medidas.reduce(
    (total, m) => ({
      mencionados: total.mencionados + m.mencionados,
      acertados: total.acertados + m.acertados,
      rellenados: total.rellenados + m.rellenados,
      correctos: total.correctos + m.correctos,
      fallos: [...total.fallos, ...m.fallos],
      inventados: [...total.inventados, ...m.inventados],
    }),
    { mencionados: 0, acertados: 0, rellenados: 0, correctos: 0, fallos: [], inventados: [] },
  );
}

/** Porcentaje de `parte` sobre `total`; sin nada que contar, el 100 %. */
export function porcentaje(parte: number, total: number): number {
  return total === 0 ? 100 : (parte / total) * 100;
}
