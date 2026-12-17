// Cita de una norma del corpus (T-125 de la 002; REQ-39): la referencia, el fragmento literal con el extracto marcado,
// su fecha, su organismo y el enlace al texto oficial. La usan las consultas y la fuente de los avisos (T-222 de la
// 008; REQ-87).
import type { Esquemas } from "../api/cliente";
import { fechaCorta } from "../paginas/explotacion/formato";

type Cita = Esquemas["Cita"];

export function referencia(cita: Cita): string {
  const base = `${cita.norma}, ${cita.unidad}`;
  return cita.apartado ? `${base}, apartado ${cita.apartado}` : base;
}

/** El fragmento literal, con el extracto citado marcado dentro de él (REQ-39). */
function Literal({ cita }: { cita: Cita }) {
  const inicio = cita.texto.indexOf(cita.extracto);
  if (inicio < 0 || cita.extracto === "") return <blockquote className="literal">{cita.texto}</blockquote>;
  const fin = inicio + cita.extracto.length;
  return (
    <blockquote className="literal">
      {cita.texto.slice(0, inicio)}
      <mark>{cita.extracto}</mark>
      {cita.texto.slice(fin)}
    </blockquote>
  );
}

export function FichaCita({ cita }: { cita: Cita }) {
  const nombre = referencia(cita);
  return (
    <section aria-label={nombre}>
      <h3>{nombre}</h3>
      <p>
        {cita.organismo} · Última actualización: {fechaCorta(cita.fechaActualizacion)}
      </p>
      <Literal cita={cita} />
      <p>
        <a href={cita.urlOficial} target="_blank" rel="noopener noreferrer">
          Ver el texto oficial
        </a>
      </p>
    </section>
  );
}
