// Borrador de una frase a la espera del formulario (T-312 de la 006; R64, precisión 5). Como `mensaje.ts`, vive en
// memoria y no en el historial ni en el almacenamiento del navegador: si se recarga, se pierde, y la frase no queda en
// ningún sitio (REQ-61).
import type { Borrador } from "./emparejar";

let pendiente: Borrador | null = null;

/** Deja el borrador para el formulario de tratamiento; null lo quita. */
export function dejarBorrador(borrador: Borrador | null): void {
  pendiente = borrador;
}

/** Borrador que espera, sin quitarlo. */
export function verBorrador(): Borrador | null {
  return pendiente;
}

/** Quita el borrador una vez abierto el formulario: se usa una sola vez. */
export function olvidarBorrador(): void {
  pendiente = null;
}
