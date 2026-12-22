// Mensaje de un solo uso para la página siguiente (T-220 de la 008): por ejemplo, al guardar un tratamiento sin
// comprobar sus avisos, el cuaderno dice que llegarán al enviarlo (REQ-80). Vive en memoria: si se recarga, se pierde.
let pendiente: string | null = null;

/** Deja el mensaje para la página siguiente; null lo quita. */
export function dejarMensaje(texto: string | null): void {
  pendiente = texto;
}

/** Mensaje que espera, sin quitarlo. */
export function verMensaje(): string | null {
  return pendiente;
}

/** Quita el mensaje una vez mostrado. */
export function olvidarMensaje(): void {
  pendiente = null;
}
