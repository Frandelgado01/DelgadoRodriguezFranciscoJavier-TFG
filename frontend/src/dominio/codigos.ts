// Jerarquía de cultivos del listado del MAPA (T-210 de la 008; REQ-91; research R82). La misma regla que
// backend/src/cuaderno/avisos/codigos.py, para ordenar en la PWA las plagas autorizadas sin conexión.
//
// 16 cifras en pares; el antepasado pone a `00` los pares finales. «Vid» es `0101020700000000` y «Vid de
// vinificación», `0101020702000000`. Un código mal formado, o todo a ceros, no cubre nada.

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

/** Número de registro comparable con el del listado: sin espacios y en mayúsculas, sin quitar «ES-» (R87). */
export function numeroComparable(numeroRegistro: string): string {
  return numeroRegistro.replace(/\s/g, "").toUpperCase();
}
