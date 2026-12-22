// Respuesta del asistente con sus citas (T-125 de la 002; REQ-31, REQ-33, REQ-39). La usan las consultas normativas y
// las preguntas desde un aviso del cuaderno (T-229 de la 008; REQ-88).
import { useState } from "react";
import type { Esquemas } from "../api/cliente";
import { FichaCita, referencia } from "./Cita";

type Respuesta = Esquemas["Respuesta"];

export const BUSCANDO = "Buscando en la normativa y redactando la respuesta…";

const ZONA = "Europe/Madrid";
const DIA = new Intl.DateTimeFormat("es-ES", { timeZone: ZONA, day: "2-digit", month: "2-digit", year: "numeric" });
const HORA = new Intl.DateTimeFormat("es-ES", { timeZone: ZONA, hour: "numeric", minute: "2-digit", hourCycle: "h23" });

/** «16/03/2026 a las 0:00», en hora peninsular. */
export function instante(iso: string): string {
  const fecha = new Date(iso);
  return `${DIA.format(fecha)} a las ${HORA.format(fecha)}`;
}

/** `resto`: dónde no está lo que falta, si solo responde a una parte. */
export function VerRespuesta({
  respuesta,
  resto = "la normativa incluida",
}: {
  respuesta: Respuesta;
  resto?: string;
}) {
  const [abierta, setAbierta] = useState<number | null>(null);
  const citaAbierta = abierta === null ? undefined : respuesta.citas[abierta];
  return (
    <section aria-label="Respuesta">
      <h2>Respuesta</h2>
      {respuesta.estado === "parcial" && (
        <p>
          <strong>Responde solo a una parte de tu pregunta:</strong> el resto no está en {resto}.
        </p>
      )}
      <p>
        {respuesta.bloques.map((bloque, i) => (
          <span key={i}>
            {bloque.texto}
            {bloque.citas.map((c) => (
              <sup key={c}>[{c + 1}]</sup>
            ))}
          </span>
        ))}
      </p>
      {respuesta.citas.length > 0 && (
        <>
          <h3>Fuentes</h3>
          <ol>
            {respuesta.citas.map((cita, i) => (
              <li key={i}>
                <button type="button" aria-expanded={abierta === i} onClick={() => setAbierta(abierta === i ? null : i)}>
                  {referencia(cita)}
                </button>
              </li>
            ))}
          </ol>
        </>
      )}
      {citaAbierta && <FichaCita cita={citaAbierta} />}
      <p>
        <small>{respuesta.aviso}</small>
      </p>
    </section>
  );
}
