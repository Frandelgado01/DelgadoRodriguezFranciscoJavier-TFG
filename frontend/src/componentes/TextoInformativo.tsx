// Texto que acompaña a cada aviso (T-220 de la 008; REQ-87; constitución, principios IV y V): el aviso informa, no
// asesora, y manda lo oficial.
export const TEXTO_INFORMATIVO =
  "Este aviso es informativo y no es asesoramiento vinculante. Ante cualquier duda, prevalecen la etiqueta del " +
  "producto y el listado oficial.";

export function TextoInformativo() {
  return <p className="informativo">{TEXTO_INFORMATIVO}</p>;
}
