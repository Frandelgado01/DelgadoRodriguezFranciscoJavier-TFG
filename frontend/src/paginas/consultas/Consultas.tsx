// Consultas normativas (T-125; REQ-30, REQ-33, REQ-35, REQ-36, REQ-37, REQ-39; historias 1 y 2; research R24 a R26).
//
// El agricultor escribe una duda y recibe una respuesta con la norma y el artículo de cada afirmación. Cada cita se
// abre para ver el fragmento literal, con el extracto marcado, su fecha y el enlace al texto oficial (REQ-39). La
// pregunta y la respuesta no se guardan en ningún sitio: ni en el servidor ni en el dispositivo (REQ-35). Las
// consultas necesitan conexión; si falla, se explica, se ofrece reintentar y se conserva lo escrito (REQ-30, REQ-37).
// Al final, las normas incluidas, con su fecha y su cobertura (T-127; REQ-33, REQ-42).
import { useEffect, useId, useState, type FormEvent } from "react";
import { llamar, type Esquemas } from "../../api/cliente";
import { AreaTexto } from "../../componentes/AreaTexto";
import { Enlace } from "../../componentes/Enlace";
import { fechaCorta } from "../explotacion/formato";

type Respuesta = Esquemas["Respuesta"];
type Cita = Esquemas["Cita"];
type Limite = Esquemas["Limite"];
type Norma = Esquemas["Norma"];

const MAXIMO_PREGUNTA = 500;
const SIN_CONEXION =
  "Las consultas necesitan conexión. Lo que has escrito se conserva: inténtalo cuando tengas cobertura.";
const ERROR_GENERICO = "Ahora mismo no se puede preparar la respuesta. Inténtalo de nuevo dentro de un rato.";

const ZONA = "Europe/Madrid";
const DIA = new Intl.DateTimeFormat("es-ES", { timeZone: ZONA, day: "2-digit", month: "2-digit", year: "numeric" });
const HORA = new Intl.DateTimeFormat("es-ES", { timeZone: ZONA, hour: "numeric", minute: "2-digit", hourCycle: "h23" });

/** «16/03/2026 a las 0:00», en hora peninsular. */
function instante(iso: string): string {
  const fecha = new Date(iso);
  return `${DIA.format(fecha)} a las ${HORA.format(fecha)}`;
}

const AMBITO: Record<Norma["ambito"], string> = {
  europeo: "Norma europea",
  estatal: "Norma estatal",
  autonomico: "Norma de Castilla-La Mancha",
};

/** Normas en que se buscan las respuestas, con su fecha, organismo, enlace y cobertura (T-127; REQ-33, REQ-42). */
function NormasIncluidas() {
  const [normas, setNormas] = useState<Norma[]>([]);
  const idTitulo = useId();

  useEffect(() => {
    let vigente = true;
    void llamar<Norma[]>("GET", "/normas").then((r) => {
      if (vigente && r.ok) setNormas(r.datos);
    });
    return () => {
      vigente = false;
    };
  }, []);

  if (normas.length === 0) return null;
  return (
    <section aria-labelledby={idTitulo}>
      <h2 id={idTitulo}>Normas incluidas</h2>
      <ul>
        {normas.map((norma) => (
          <li key={norma.id}>
            <strong>{norma.tituloCorto}</strong>. {norma.titulo}. {AMBITO[norma.ambito]}. {norma.organismo}, última
            actualización: {fechaCorta(norma.fechaActualizacion)}.{" "}
            <a href={norma.urlOficial} target="_blank" rel="noopener noreferrer">
              Texto oficial
            </a>
            {norma.notaCobertura && (
              <>
                <br />
                <small>{norma.notaCobertura}</small>
              </>
            )}
          </li>
        ))}
      </ul>
    </section>
  );
}

function referencia(cita: Cita): string {
  const base = `${cita.norma}, ${cita.unidad}`;
  return cita.apartado ? `${base}, apartado ${cita.apartado}` : base;
}

function quedan(restantes: number): string {
  if (restantes <= 0) return "Hoy ya no te quedan consultas.";
  return restantes === 1 ? "Te queda 1 consulta hoy." : `Te quedan ${restantes} consultas hoy.`;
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

function FichaCita({ cita }: { cita: Cita }) {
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

function VerRespuesta({ respuesta }: { respuesta: Respuesta }) {
  const [abierta, setAbierta] = useState<number | null>(null);
  const citaAbierta = abierta === null ? undefined : respuesta.citas[abierta];
  return (
    <section aria-label="Respuesta">
      <h2>Respuesta</h2>
      {respuesta.estado === "parcial" && (
        <p>
          <strong>Responde solo a una parte de tu pregunta:</strong> el resto no está en la normativa incluida.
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

export function Consultas() {
  const [pregunta, setPregunta] = useState("");
  const [respuesta, setRespuesta] = useState<Respuesta | null>(null);
  const [error, setError] = useState<string>();
  const [errorPregunta, setErrorPregunta] = useState<string>();
  const [reintentar, setReintentar] = useState(false);
  const [esperando, setEsperando] = useState(false);
  const [restantes, setRestantes] = useState<number | null>(null);

  useEffect(() => {
    let vigente = true;
    void llamar<Limite>("GET", "/consultas/limite").then((r) => {
      if (vigente && r.ok) setRestantes(r.datos.maximo - r.datos.usadas);
    });
    return () => {
      vigente = false;
    };
  }, []);

  async function enviar() {
    setError(undefined);
    setErrorPregunta(undefined);
    setReintentar(false);
    if (pregunta.trim() === "") {
      setErrorPregunta("Escribe tu pregunta.");
      return;
    }
    setRespuesta(null);
    setEsperando(true);
    const r = await llamar<Respuesta>("POST", "/consultas", { pregunta });
    setEsperando(false);
    if (r.ok) {
      setRespuesta(r.datos);
      setRestantes(r.datos.restantes);
    } else if (r.sinConexion) {
      setError(SIN_CONEXION);
      setReintentar(true);
    } else if (r.estado === 422) {
      setErrorPregunta(r.error.errores?.[0]?.mensaje ?? "Revisa la pregunta.");
    } else if (r.estado === 429) {
      const { disponibleEn } = r.error as { disponibleEn?: string };
      const cuando = disponibleEn ? ` Podrás volver a preguntar desde el ${instante(disponibleEn)}.` : "";
      setError(`${r.error.mensaje ?? "Has llegado al máximo de consultas de hoy."}${cuando}`);
      setRestantes(0);
    } else {
      setError(r.error.mensaje ?? ERROR_GENERICO);
      setReintentar(true);
    }
  }

  function alEnviar(evento: FormEvent) {
    evento.preventDefault();
    void enviar();
  }

  return (
    <main>
      <h1>Consultas normativas</h1>
      <nav>
        <Enlace a="/">Volver al cuaderno</Enlace>
      </nav>
      <p>
        Pregunta tus dudas sobre la normativa del cuaderno de campo. La respuesta se basa solo en las normas incluidas y
        cita la norma y el artículo de cada afirmación.
      </p>
      <p>
        <strong>No escribas datos personales</strong> (nombres, DNI, teléfonos o direcciones). Para redactar la respuesta,
        tu pregunta la procesa un servicio externo (la API de Claude, de Anthropic). La pregunta y la respuesta no se
        guardan.
      </p>
      <form onSubmit={alEnviar}>
        <AreaTexto
          etiqueta="Tu pregunta"
          valor={pregunta}
          alCambiar={setPregunta}
          error={errorPregunta}
          maximo={MAXIMO_PREGUNTA}
        />
        <p>
          <small>
            {pregunta.length}/{MAXIMO_PREGUNTA} caracteres
          </small>
        </p>
        <button type="submit" disabled={esperando}>
          Preguntar
        </button>
      </form>
      {restantes !== null && <p>{quedan(restantes)}</p>}
      {esperando && <p role="status">Buscando en la normativa y redactando la respuesta…</p>}
      {error && <p role="alert">{error}</p>}
      {reintentar && !esperando && (
        <button type="button" onClick={() => void enviar()}>
          Reintentar
        </button>
      )}
      {respuesta !== null && <VerRespuesta respuesta={respuesta} />}
      <p>
        <small>
          Las respuestas son informativas y no sustituyen al asesoramiento de un técnico. Comprueba siempre la cita en el
          texto oficial.
        </small>
      </p>
      <NormasIncluidas />
    </main>
  );
}
