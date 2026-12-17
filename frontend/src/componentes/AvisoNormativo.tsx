// Un aviso normativo en lenguaje llano: qué ocurre, qué puede hacer el agricultor y el texto informativo (T-220 de la
// 008; REQ-87). La fuente se muestra con el aviso en el cuaderno (T-222).
import type { Esquemas } from "../api/cliente";
import { TextoInformativo } from "./TextoInformativo";

export function AvisoNormativo({ aviso }: { aviso: Esquemas["Aviso"] }) {
  return (
    <li className={`aviso aviso-${aviso.gravedad}`}>
      <p>{aviso.mensaje}</p>
      <p>{aviso.queHacer}</p>
      <TextoInformativo />
    </li>
  );
}
