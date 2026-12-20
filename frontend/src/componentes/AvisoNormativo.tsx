// Un aviso normativo en lenguaje llano: qué ocurre, qué puede hacer el agricultor, el texto informativo y su fuente
// (T-220 y T-222 de la 008; REQ-87). La fuente es la fila del uso tal como figura en el listado del MAPA, con su
// fecha, o el fragmento literal de la norma del corpus, como en las consultas de la 002 (REQ-39). Si el aviso es de una
// parcela, dice cuál: el nombre se pone aquí y no en el mensaje del servidor, que se envía al asistente (REQ-88).
import { useState, type ReactNode } from "react";
import type { Esquemas } from "../api/cliente";
import { enEspanol } from "../dominio/validacion";
import { fechaCorta } from "../paginas/explotacion/formato";
import { FichaCita } from "./Cita";
import { TextoInformativo } from "./TextoInformativo";

type FuenteUso = Esquemas["FuenteUso"];

function Dato({ nombre, valor }: { nombre: string; valor: string | null | undefined }) {
  if (valor === null || valor === undefined || valor === "") return null;
  return (
    <>
      <dt>{nombre}</dt>
      <dd>{valor}</dd>
    </>
  );
}

/** «1,5 a 2 Kg/ha», «2 Kg/ha» o nada, con los números como en el listado. */
function dosis(fuente: FuenteUso): string | null {
  const { dosisMin: minima, dosisMax: maxima, unidadDosis: unidad } = fuente;
  if (minima == null && maxima == null) return null;
  const valores =
    minima != null && maxima != null && minima !== maxima
      ? `${enEspanol(minima)} a ${enEspanol(maxima)}`
      : enEspanol((maxima ?? minima) as number);
  return unidad ? `${valores} ${unidad}` : valores;
}

function FichaUso({ fuente }: { fuente: FuenteUso }) {
  const nombre = `Uso autorizado en el listado del MAPA del ${fechaCorta(fuente.fechaListado)}`;
  return (
    <section aria-label={nombre}>
      <h3>{nombre}</h3>
      <dl>
        <Dato nombre="Producto" valor={`${fuente.producto} (nº ${fuente.numeroRegistro})`} />
        <Dato nombre="Estado" valor={fuente.estado} />
        <Dato nombre="Cultivo" valor={fuente.cultivo} />
        <Dato nombre="Plaga" valor={fuente.plaga} />
        <Dato nombre="Dosis" valor={dosis(fuente)} />
        <Dato nombre="Aplicaciones" valor={fuente.aplicaciones} />
        <Dato nombre="Intervalo entre aplicaciones" valor={fuente.intervalo} />
        <Dato nombre="Condicionamiento" valor={fuente.condicionamiento} />
      </dl>
    </section>
  );
}

/** `children`: acciones del aviso, como preguntar al asistente desde el cuaderno (REQ-88). */
export function AvisoNormativo({
  aviso,
  parcela,
  children,
}: {
  aviso: Esquemas["Aviso"];
  parcela?: string | undefined;
  children?: ReactNode;
}) {
  const [fuenteAbierta, setFuenteAbierta] = useState(false);
  return (
    <li className={`aviso aviso-${aviso.gravedad}`}>
      {parcela && <p>{parcela}</p>}
      <p>{aviso.mensaje}</p>
      <p>{aviso.queHacer}</p>
      <TextoInformativo />
      {aviso.fuentes.length > 0 && (
        <button type="button" aria-expanded={fuenteAbierta} onClick={() => setFuenteAbierta(!fuenteAbierta)}>
          {fuenteAbierta ? "Ocultar la fuente" : "Ver la fuente"}
        </button>
      )}
      {fuenteAbierta &&
        aviso.fuentes.map((fuente, i) =>
          fuente.tipo === "uso" ? <FichaUso key={i} fuente={fuente} /> : <FichaCita key={i} cita={fuente.cita} />,
        )}
      {children}
    </li>
  );
}
