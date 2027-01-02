// Emparejamiento de las menciones de la frase con el cuaderno (T-309 de la 006; REQ-63 a REQ-65; R63).
//
// Función pura que se ejecuta en el móvil con las listas del formulario (`leerCatalogos`): la API nunca lee el
// cuaderno para la 006 (REQ-61). Recibe las menciones ya comprobadas por la API (R62) y devuelve los valores del
// formulario de la 001 y, por campo, su marca: `de-la-frase` o `sin-emparejar` con lo que se entendió (data-model).
// Las claves de las marcas son las de los errores del formulario («fecha», «parcelas.0.parcelaId»…).
//
// Reglas deterministas, sin búsquedas aproximadas: con cero o varios candidatos el campo queda vacío y marcado, salvo
// la plaga, que conserva el texto. Nunca se propone el elemento más parecido ni se da de alta nada (REQ-63).
import type { Esquemas } from "../api/cliente";
import type { CodigoListado } from "../db/esquema";
import { cubrePlaga } from "../dominio/codigos";
import { conComa } from "../paginas/explotacion/formato";
import {
  parcelaVacia,
  plagasOrdenadas,
  productoVacio,
  propuestaDeParcela,
  valoresVacios,
  type Catalogos,
  type LineaParcela,
  type LineaProducto,
  type Valores,
} from "../paginas/tratamiento/datos";

export type Mencion = Esquemas["Mencion"];
export type Marca = { tipo: "de-la-frase" } | { tipo: "sin-emparejar"; entendido: string };
export type Marcas = Record<string, Marca>;

export interface Borrador {
  valores: Valores;
  marcas: Marcas;
}

const DE_LA_FRASE: Marca = { tipo: "de-la-frase" };
const sinEmparejar = (entendido: string): Marca => ({ tipo: "sin-emparejar", entendido });

/** Minúsculas, sin tildes y sin signos (R63); «nº» queda como «no». */
export function normalizar(texto: string): string {
  return texto
    .normalize("NFKD")
    .replace(/\p{M}/gu, "")
    .toLowerCase()
    .replace(/[^\p{L}\p{N}]+/gu, " ")
    .trim();
}

const ARTICULOS = new Set(["el", "la", "los", "las", "un", "una", "unos", "unas"]);

/**
 * Normalizado y sin un solo artículo inicial («la mochila» → «mochila»); lo que es solo un artículo queda vacío
 * (corrección de T-309, 2027-01-02). Solo para comparar: lo que se muestra conserva el texto dicho.
 */
function sinArticulo(texto: string): string {
  const [primera, ...resto] = normalizar(texto).split(" ");
  return primera !== undefined && ARTICULOS.has(primera) ? resto.join(" ") : normalizar(texto);
}

const palabras = (texto: string) => normalizar(texto).split(" ").filter(Boolean);

function mismaPalabra(dicha: string, delNombre: string, conPlural: boolean): boolean {
  if (dicha === delNombre) return true;
  if (!conPlural) return false;
  return [dicha + "s", dicha + "es"].includes(delNombre) || [delNombre + "s", delNombre + "es"].includes(dicha);
}

/**
 * Todas las palabras dichas, sin el artículo inicial, son palabras completas del nombre («Decis» y «el Decis» → «DECIS
 * EVO»; «Dec», no).
 */
function enPalabrasCompletas(dicho: string, nombre: string, conPlural = false): boolean {
  const dichas = sinArticulo(dicho).split(" ").filter(Boolean);
  const delNombre = palabras(nombre);
  return dichas.length > 0 && dichas.every((p) => delNombre.some((n) => mismaPalabra(p, n, conPlural)));
}

/** El único elemento que cumple la regla; con cero o varios, ninguno. */
function unico<T>(lista: T[], cumple: (elemento: T) => boolean): T | undefined {
  const candidatos = lista.filter(cumple);
  return candidatos.length === 1 ? candidatos[0] : undefined;
}

const activos = <T extends { estado: unknown }>(lista: T[]) => lista.filter((e) => e.estado === "activa");
const entendido = (m: Mencion) => m.texto ?? m.fragmento;
const distintos = (lista: string[]) => [...new Set(lista)];

const NUMERO_DE_ORDEN = /^(?:(?:la|el) )?(?:parcela )?(?:(?:n|no|num|numero) )?(\d+)$/;

function parcelaDe(c: Catalogos, texto: string): string {
  const dicho = normalizar(texto);
  const parcelas = activos(c.parcelas);
  const numero = NUMERO_DE_ORDEN.exec(dicho)?.[1];
  if (numero !== undefined) return unico(parcelas, (p) => p.numeroOrden === Number(numero))?.id ?? "";
  // Nombre igual, sin el artículo inicial ni en lo dicho ni en el nombre: «el Olivar» → «Olivar», «Hoya» → «La Hoya».
  const nombre = sinArticulo(texto);
  if (!nombre) return "";
  return unico(parcelas, (p) => sinArticulo(p.nombre ?? "") === nombre)?.id ?? "";
}

function productoDe(c: Catalogos, texto: string): string {
  const productos = activos(c.productos);
  const registro = (t: string) => normalizar(t).replaceAll(" ", "");
  const porRegistro = unico(productos, (p) => registro(p.numeroRegistro) === registro(texto));
  if (porRegistro) return porRegistro.id;
  return unico(productos, (p) => enPalabrasCompletas(texto, p.nombreComercial))?.id ?? "";
}

/**
 * La fecha de la mención. Sin mención, vacía (precisión 3). Con varias fechas, o con una mención sin `fecha` (futura o
 * no reconocida, R62), vacía y marcada con los fragmentos (REQ-65; corrección de T-309).
 */
function fecha(menciones: Mencion[], marcas: Marcas): string {
  const fechas = menciones.filter((m) => m.tipo === "fecha");
  const valores = distintos(fechas.map((m) => m.fecha ?? ""));
  const [valor] = valores;
  if (valores.length === 1 && valor) {
    marcas.fecha = DE_LA_FRASE;
    return valor;
  }
  if (fechas.length > 0) marcas.fecha = sinEmparejar(fechas.map((m) => m.fragmento).join(", "));
  return "";
}

function parcelas(menciones: Mencion[], c: Catalogos, marcas: Marcas): LineaParcela[] {
  const lineas: LineaParcela[] = [];
  for (const m of menciones.filter((m) => m.tipo === "parcela")) {
    const id = parcelaDe(c, entendido(m));
    if (id && lineas.some((l) => l.parcelaId === id)) continue;
    marcas[`parcelas.${lineas.length}.parcelaId`] = id ? DE_LA_FRASE : sinEmparejar(entendido(m));
    lineas.push(id ? { ...parcelaVacia(), ...propuestaDeParcela(c, id) } : parcelaVacia());
  }
  if (lineas.length === 0) lineas.push(parcelaVacia());
  // Superficie: solo en ha y si hay una sola parcela emparejada (REQ-65, R63).
  const superficies = menciones.filter((m) => m.tipo === "superficie");
  const [superficie] = superficies;
  if (superficie === undefined) return lineas;
  const [linea] = lineas;
  const unaParcela = lineas.length === 1 && Boolean(linea?.parcelaId);
  if (linea && unaParcela && superficies.length === 1 && superficie.unidad === "ha" && superficie.cantidad) {
    linea.superficieTratada = conComa(superficie.cantidad);
    marcas["parcelas.0.superficieTratada"] = DE_LA_FRASE;
    return lineas;
  }
  const dicho = sinEmparejar(superficies.map((m) => m.fragmento).join(", "));
  lineas.forEach((_, i) => (marcas[`parcelas.${i}.superficieTratada`] = dicho));
  return lineas;
}

function productos(menciones: Mencion[], c: Catalogos, marcas: Marcas): LineaProducto[] {
  const lineas = menciones
    .filter((m) => m.tipo === "producto")
    .map((m, i) => {
      const linea = productoVacio();
      linea.productoId = productoDe(c, entendido(m));
      marcas[`productos.${i}.productoId`] = linea.productoId ? DE_LA_FRASE : sinEmparejar(entendido(m));
      if (m.cantidad == null && m.unidad == null) return linea;
      // Cantidad solo en kg o l; `l` del contrato es `L` en el formulario. Con la unidad «otra», haya o no cantidad
      // (la API la ha descartado), vacía y marcada (REQ-65).
      if (m.cantidad != null && (m.unidad === "kg" || m.unidad === "l")) {
        linea.cantidad = conComa(m.cantidad);
        linea.unidadMedida = m.unidad === "l" ? "L" : "kg";
        marcas[`productos.${i}.cantidad`] = DE_LA_FRASE;
      } else {
        marcas[`productos.${i}.cantidad`] = sinEmparejar(m.fragmento);
      }
      return linea;
    });
  return lineas.length > 0 ? lineas : [productoVacio()];
}

function equipo(menciones: Mencion[], c: Catalogos, marcas: Marcas): string {
  const dichos = distintos(menciones.filter((m) => m.tipo === "equipo").map(entendido));
  if (dichos.length === 0) return "";
  const [dicho] = dichos;
  const id =
    dichos.length === 1 && dicho
      ? unico(activos(c.equipos), (e) => enPalabrasCompletas(dicho, e.descripcion))?.id
      : undefined;
  marcas.equipoId = id ? DE_LA_FRASE : sinEmparejar(dichos.join(", "));
  return id ?? "";
}

/**
 * Plaga (precisión 1): nombre igual en el catálogo del listado; si no, palabras completas, con singular y plural,
 * solo entre las autorizadas para los productos y cultivos ya emparejados: una sola, o la que contiene a todas las
 * demás (corrección de T-309). Si no, queda el texto, sin plaga del listado.
 */
function plaga(
  menciones: Mencion[],
  c: Catalogos,
  v: Valores,
  marcas: Marcas,
): Pick<Valores, "codigoPlaga" | "problema"> {
  const dichos = distintos(menciones.filter((m) => m.tipo === "plaga").map(entendido));
  if (dichos.length === 0) return { codigoPlaga: "", problema: "" };
  const [dicho] = dichos;
  if (dichos.length > 1 || !dicho) return sinPlaga(dichos, marcas);
  const nombre = sinArticulo(dicho);
  let elegida = nombre ? unico(c.plagasListado, (p) => normalizar(p.nombre) === nombre) : undefined;
  if (!elegida) {
    const productoIds = v.productos.map((l) => l.productoId).filter(Boolean);
    const cultivos = v.parcelas.map((l) => l.codigoCultivo).filter(Boolean);
    const { autorizadas } = plagasOrdenadas(c, productoIds, cultivos);
    elegida = general(autorizadas.filter((p) => enPalabrasCompletas(dicho, p.nombre, true)));
  }
  if (!elegida) return sinPlaga(dichos, marcas);
  marcas.codigoPlaga = DE_LA_FRASE;
  return { codigoPlaga: elegida.codigo, problema: elegida.nombre };
}

/**
 * La única plaga, o la que contiene a todas las demás en la jerarquía de códigos del listado (REQ-83): «Áfidos,
 * pulgones» (6.2.2.3.3) entre ella y los «Pulgón …» que cuelgan de ella. Si ninguna las contiene, ninguna.
 */
function general(candidatas: CodigoListado[]): CodigoListado | undefined {
  return unico(candidatas, (p) => candidatas.every((otra) => cubrePlaga(p.codigo, otra.codigo)));
}

/** Queda el texto escrito, sin plaga del listado, marcado para que el agricultor la elija (precisión 1). */
function sinPlaga(dichos: string[], marcas: Marcas): Pick<Valores, "codigoPlaga" | "problema"> {
  const problema = dichos.join(", ");
  marcas.codigoPlaga = sinEmparejar(problema);
  marcas.problema = DE_LA_FRASE;
  return { codigoPlaga: "", problema };
}

/** Los valores del formulario y sus marcas a partir de las menciones comprobadas (REQ-63 a REQ-65). */
export function emparejar(menciones: Mencion[], c: Catalogos): Borrador {
  const marcas: Marcas = {};
  const valores: Valores = { ...valoresVacios(), fecha: fecha(menciones, marcas) };
  valores.parcelas = parcelas(menciones, c, marcas);
  valores.productos = productos(menciones, c, marcas);
  valores.equipoId = equipo(menciones, c, marcas);
  Object.assign(valores, plaga(menciones, c, valores, marcas));
  return { valores, marcas };
}
