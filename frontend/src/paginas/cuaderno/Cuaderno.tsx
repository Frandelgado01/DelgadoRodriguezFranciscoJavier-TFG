// Cuaderno (T-42; REQ-01 y REQ-06): tratamientos del dispositivo, locales y sincronizados, del más reciente al más
// antiguo, con su estado de sincronización y el detalle. Los rechazados muestran su motivo y se corrigen o descartan
// (escenarios 9 y 10; R16); la eficacia completada que se rechaza solo se descarta (REQ-93 de la 008). Muestra el
// mensaje que deja el formulario al guardar sin comprobar los avisos (REQ-80). Cada tratamiento dice cuántos avisos
// tiene y hay una lista con todos los de la explotación (T-222 de la 008; REQ-80 y REQ-87; historia 1, escenario 11):
// los de la última sincronización, que se ven sin conexión. Un tratamiento pendiente no muestra los que tenía, porque
// pueden haber cambiado: llegarán al enviarlo. Desde cada aviso se puede preguntar al asistente (T-229; REQ-88). Los
// filtros llegan en H5 y H6.
import { useEffect, useId, useState } from "react";
import type { Esquemas } from "../../api/cliente";
import { AvisoNormativo } from "../../componentes/AvisoNormativo";
import { Enlace } from "../../componentes/Enlace";
import { useConsulta } from "../../db/consulta";
import type { EstadoSincronizacion } from "../../db/esquema";
import { olvidarMensaje, verMensaje } from "../../mensaje";
import { CerrarSesion } from "../cuenta/CerrarSesion";
import { fechaCorta } from "../explotacion/formato";
import { leerCuaderno, type DatosCuaderno, type TratamientoCuaderno } from "./datos";
import { Descartar } from "./Descartar";
import { Detalle, parcelaDe } from "./Detalle";
import { PreguntarAviso } from "./PreguntarAviso";
import { ProductosRechazados } from "./ProductosRechazados";

const ESTADOS: Record<EstadoSincronizacion, string> = {
  sincronizado: "Sincronizado",
  pendiente: "Pendiente de sincronizar",
  conflicto: "En conflicto",
  rechazado: "Rechazado",
};

const AL_ENVIARLO = "Los avisos de este tratamiento se mostrarán cuando se envíe.";

/** Avisos que se muestran de un tratamiento: ninguno si está pendiente, porque los guardados pueden no valer. */
function avisosDe(t: TratamientoCuaderno, datos: DatosCuaderno): Esquemas["Aviso"][] {
  return t.estadoSincronizacion === "pendiente" ? [] : (datos.avisos.get(t.id) ?? []);
}

function ListaAvisos({ tratamiento: t, datos }: { tratamiento: TratamientoCuaderno; datos: DatosCuaderno }) {
  /** Nombre de la parcela del aviso; nada si es de todo el tratamiento. */
  const parcela = (aviso: Esquemas["Aviso"]) => {
    const linea = t.parcelas.find(({ parcelaId }) => parcelaId === aviso.parcelaId);
    return linea && parcelaDe(datos, linea);
  };
  return (
    <ul>
      {avisosDe(t, datos).map((aviso, i) => (
        <AvisoNormativo key={`${aviso.tipo} ${aviso.parcelaId ?? ""} ${i}`} aviso={aviso} parcela={parcela(aviso)}>
          <PreguntarAviso tratamientoId={t.id} aviso={aviso} />
        </AvisoNormativo>
      ))}
    </ul>
  );
}

/** Todos los avisos de la explotación, con su tratamiento (historia 1, escenario 11). */
function AvisosExplotacion({ datos }: { datos: DatosCuaderno }) {
  const idTitulo = useId();
  const conAvisos = datos.tratamientos.filter((t) => avisosDe(t, datos).length > 0);
  if (conAvisos.length === 0) return null;
  return (
    <section aria-labelledby={idTitulo}>
      <h2 id={idTitulo}>Avisos de la explotación</h2>
      <ul>
        {conAvisos.map((t) => (
          <li key={t.id}>
            <p>
              Tratamiento del {fechaCorta(t.fecha)} · {t.problema}
            </p>
            <ListaAvisos tratamiento={t} datos={datos} />
          </li>
        ))}
      </ul>
    </section>
  );
}

const DESCARTAR_EFICACIA =
  "¿Descartar la eficacia anotada en este dispositivo? El tratamiento se queda como está en el servidor.";

function Elemento({ tratamiento: t, datos }: { tratamiento: TratamientoCuaderno; datos: DatosCuaderno }) {
  const [abierto, setAbierto] = useState(false);
  const motivos = datos.motivos.get(t.id) ?? [];
  const avisos = avisosDe(t, datos);
  return (
    <li>
      <h3>
        {fechaCorta(t.fecha)} · {t.problema}
      </h3>
      <p className={`estado estado-${t.estadoSincronizacion}`}>{ESTADOS[t.estadoSincronizacion]}</p>
      {t.estadoSincronizacion === "pendiente" ? (
        <p>{AL_ENVIARLO}</p>
      ) : (
        avisos.length > 0 && <p>{avisos.length === 1 ? "1 aviso" : `${avisos.length} avisos`}</p>
      )}
      {motivos.map(({ campo, mensaje }) => (
        <p key={`${campo} ${mensaje}`} role="alert">
          {mensaje}
        </p>
      ))}
      {datos.motivos.has(t.id) &&
        (datos.eficaciaRechazada.has(t.id) ? (
          <Descartar id={t.id} pregunta={DESCARTAR_EFICACIA} />
        ) : (
          <>
            <Enlace a={`/tratamiento/${t.id}/corregir`}>Corregir</Enlace>
            <Descartar id={t.id} />
          </>
        ))}
      <button type="button" aria-expanded={abierto} onClick={() => setAbierto(!abierto)}>
        {abierto ? "Ocultar el detalle" : "Ver el detalle"}
      </button>
      {abierto && (
        <>
          <Detalle tratamiento={t} datos={datos} />
          {avisos.length > 0 && <ListaAvisos tratamiento={t} datos={datos} />}
        </>
      )}
    </li>
  );
}

export function Cuaderno() {
  const datos = useConsulta<DatosCuaderno | null>(leerCuaderno, null);
  const idTitulo = useId();
  const [mensaje] = useState(verMensaje);
  useEffect(() => olvidarMensaje(), []);
  return (
    <main>
      <h1>Cuaderno</h1>
      {mensaje && <p role="status">{mensaje}</p>}
      <nav>
        <Enlace a="/tratamiento/nuevo">Registrar un tratamiento</Enlace>{" "}
        <Enlace a="/tratamiento/frase">Registrar con una frase</Enlace>{" "}
        <Enlace a="/explotacion">Datos de la explotación</Enlace>{" "}
        <Enlace a="/productos-autorizados">Plazos de seguridad</Enlace>{" "}
        <Enlace a="/consultas">Consultas normativas</Enlace>
      </nav>
      {datos !== null && (
        <>
          <ProductosRechazados rechazados={datos.productosRechazados} />
          <AvisosExplotacion datos={datos} />
          <section aria-labelledby={idTitulo}>
            <h2 id={idTitulo}>Tratamientos</h2>
            {datos.tratamientos.length === 0 ? (
              <p>Aún no has registrado ningún tratamiento.</p>
            ) : (
              <ul aria-labelledby={idTitulo}>
                {datos.tratamientos.map((t) => (
                  <Elemento key={t.id} tratamiento={t} datos={datos} />
                ))}
              </ul>
            )}
          </section>
        </>
      )}
      <CerrarSesion />
    </main>
  );
}
