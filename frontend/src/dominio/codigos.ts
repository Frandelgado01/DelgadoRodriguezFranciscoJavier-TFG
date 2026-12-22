// Jerarquía de cultivos y plagas del listado del MAPA (T-210 y T-236 de la 008; REQ-83, REQ-91; research R82). La
// misma regla que backend/src/cuaderno/avisos/codigos.py, comprobada con los casos compartidos, para ordenar en la PWA
// las plagas autorizadas sin conexión.
//
// - Cultivos: 16 cifras en pares; el antepasado pone a `00` los pares finales. «Vid» es `0101020700000000` y «Vid de
//   vinificación», `0101020702000000`.
// - Plagas: segmentos de cifras separados por puntos; el antepasado es un prefijo por segmentos. «Oídios» es `8.30` y
//   «Oídio de la vid», `8.30.2.6`; `8.3` no cubre `8.30`.
//
// Un código mal formado, o un cultivo todo a ceros, no cubre nada.

const CULTIVO = /^(?:[0-9]{2}){8}$/;

function paresCultivo(codigo: string): string[] | null {
  if (!CULTIVO.test(codigo)) return null;
  const pares = codigo.match(/../g) ?? [];
  while (pares.length > 0 && pares[pares.length - 1] === "00") pares.pop();
  return pares.length > 0 ? pares : null;
}

/** Si el cultivo del uso es el del tratamiento o lo contiene. */
export function cubreCultivo(uso: string, tratamiento: string): boolean {
  const general = paresCultivo(uso);
  const concreto = paresCultivo(tratamiento);
  if (general === null || concreto === null || concreto.length < general.length) return false;
  return general.every((par, indice) => concreto[indice] === par);
}

const PLAGA = /^[0-9]+(?:\.[0-9]+)*$/;

/** Si la plaga del uso es la del tratamiento o la contiene. */
export function cubrePlaga(uso: string, tratamiento: string): boolean {
  if (!PLAGA.test(uso) || !PLAGA.test(tratamiento)) return false;
  const general = uso.split(".");
  const concreto = tratamiento.split(".");
  return concreto.length >= general.length && general.every((segmento, indice) => concreto[indice] === segmento);
}

/** Número de registro comparable con el del listado: sin espacios y en mayúsculas, sin quitar «ES-» (R87). */
export function numeroComparable(numeroRegistro: string): string {
  return numeroRegistro.replace(/\s/g, "").toUpperCase();
}
