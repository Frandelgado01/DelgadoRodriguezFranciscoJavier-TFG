// Preguntar al asistente por un aviso (T-229 de la 008; REQ-88; historia 2, escenarios 3 a 6; research R86).
//
// Envía solo qué aviso es (tratamiento, tipo, parcela y producto): el servidor lo vuelve a calcular y compone la
// pregunta con los datos que permite REQ-88. La respuesta se muestra como en las consultas de la 002, con sus citas,
// y no se guarda. Sin conexión, con el límite o si falla, se explica y el aviso se sigue viendo.
import { useState } from "react";
import { llamar, type Esquemas } from "../../api/cliente";
import { instante, VerRespuesta } from "../../componentes/Respuesta";

const SIN_CONEXION = "Las preguntas al asistente necesitan conexión. Inténtalo cuando tengas cobertura.";
const ERROR_GENERICO = "Ahora mismo no se puede preparar la respuesta. Inténtalo de nuevo dentro de un rato.";
const QUE_SE_ENVIA =
  "Si preguntas, se envían a un servicio externo (la API de Claude, de Anthropic) el aviso, el producto, el cultivo, " +
  "la plaga, la fecha y la dosis; nunca nombres ni tu correo. Cuenta como una de tus consultas de hoy.";

type Tipo = Esquemas["Aviso"]["tipo"];
type Preguntable = Esquemas["PreguntaAviso"]["tipo"];

/** En estos dos la única fuente es el RLG 7, que no demuestra el motivo, y el aviso ya lo explica (REQ-88). */
const sePuedePreguntar = (tipo: Tipo): tipo is Preguntable =>
  tipo !== "producto_no_figura" && tipo !== "faltan_datos_listado";

export function PreguntarAviso({ tratamientoId, aviso }: { tratamientoId: string; aviso: Esquemas["Aviso"] }) {
  if (!sePuedePreguntar(aviso.tipo)) return null;
  return <Preguntar tratamientoId={tratamientoId} aviso={aviso} tipo={aviso.tipo} />;
}

function Preguntar({
  tratamientoId,
  aviso,
  tipo,
}: {
  tratamientoId: string;
  aviso: Esquemas["Aviso"];
  tipo: Preguntable;
}) {
  const [respuesta, setRespuesta] = useState<Esquemas["Respuesta"] | null>(null);
  const [error, setError] = useState("");
  const [esperando, setEsperando] = useState(false);

  async function preguntar() {
    setError("");
    setRespuesta(null);
    setEsperando(true);
    const cuerpo: Esquemas["PreguntaAviso"] = {
      tratamientoId,
      tipo,
      parcelaId: aviso.parcelaId ?? null,
      numeroRegistro: aviso.numeroRegistro ?? null,
    };
    const r = await llamar<Esquemas["Respuesta"]>("POST", "/avisos/pregunta", cuerpo);
    setEsperando(false);
    if (r.ok) setRespuesta(r.datos);
    else if (r.sinConexion) setError(SIN_CONEXION);
    else if (r.estado === 429) {
      const { disponibleEn } = r.error as { disponibleEn?: string };
      const cuando = disponibleEn ? ` Podrás volver a preguntar desde el ${instante(disponibleEn)}.` : "";
      setError(`${r.error.mensaje ?? "Has llegado al máximo de consultas de hoy."}${cuando}`);
    } else setError(r.error.mensaje ?? ERROR_GENERICO);
  }

  return (
    <div>
      <button type="button" disabled={esperando} onClick={() => void preguntar()}>
        Preguntar al asistente
      </button>
      <p>
        <small>{QUE_SE_ENVIA}</small>
      </p>
      {esperando && <p role="status">Redactando la respuesta…</p>}
      {error && <p role="alert">{error}</p>}
      {respuesta !== null && <VerRespuesta respuesta={respuesta} resto="las fuentes de este aviso" />}
    </div>
  );
}
