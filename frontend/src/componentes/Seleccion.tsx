// Lista desplegable con su etiqueta y el error en lenguaje llano junto a ella. Las opciones pueden ir además en
// grupos con título, detrás de las sueltas (por ejemplo, las plagas autorizadas primero; REQ-91).
import { useId } from "react";

interface Opcion {
  valor: string;
  texto: string;
}

interface Props {
  etiqueta: string;
  valor: string;
  opciones: Opcion[];
  grupos?: { titulo: string; opciones: Opcion[] }[];
  alCambiar: (valor: string) => void;
  error?: string | undefined;
  /** Marca del borrador de una frase: «De la frase» o «Has escrito: …» (006; R64). */
  marca?: string | undefined;
}

export function Seleccion({ etiqueta, valor, opciones, grupos = [], alCambiar, error, marca }: Props) {
  const id = useId();
  const idError = `${id}-error`;
  const idMarca = `${id}-marca`;
  const descripcion = [error ? idError : null, marca ? idMarca : null].filter(Boolean).join(" ");
  return (
    <div className="campo">
      <label htmlFor={id}>{etiqueta}</label>
      <select
        id={id}
        value={valor}
        aria-invalid={error ? true : undefined}
        aria-describedby={descripcion || undefined}
        onChange={(evento) => alCambiar(evento.target.value)}
      >
        {opciones.map((opcion) => (
          <option key={opcion.valor} value={opcion.valor}>
            {opcion.texto}
          </option>
        ))}
        {grupos
          .filter((grupo) => grupo.opciones.length > 0)
          .map((grupo) => (
            <optgroup key={grupo.titulo} label={grupo.titulo}>
              {grupo.opciones.map((opcion) => (
                <option key={opcion.valor} value={opcion.valor}>
                  {opcion.texto}
                </option>
              ))}
            </optgroup>
          ))}
      </select>
      {marca && (
        <p id={idMarca} className="marca">
          {marca}
        </p>
      )}
      {error && (
        <p id={idError} role="alert">
          {error}
        </p>
      )}
    </div>
  );
}
