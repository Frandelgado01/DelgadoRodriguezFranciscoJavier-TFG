// Cuaderno (T-42; REQ-01 y REQ-06): tratamientos del dispositivo, locales y sincronizados, del más reciente al más
// antiguo, con su estado de sincronización y el detalle. Los rechazados muestran su motivo y se corrigen o descartan
// (escenarios 9 y 10; R16); la eficacia completada que se rechaza solo se descarta (REQ-93 de la 008). Muestra el
// mensaje que deja el formulario al guardar sin comprobar los avisos (REQ-80). Los filtros llegan en H5 y H6.
import { useEffect, useId, useState } from "react";
import { Enlace } from "../../componentes/Enlace";
import { useConsulta } from "../../db/consulta";
import type { EstadoSincronizacion } from "../../db/esquema";
import { olvidarMensaje, verMensaje } from "../../mensaje";
import { CerrarSesion } from "../cuenta/CerrarSesion";
import { fechaCorta } from "../explotacion/formato";
import { leerCuaderno, type DatosCuaderno, type TratamientoCuaderno } from "./datos";
import { Descartar } from "./Descartar";
import { Detalle } from "./Detalle";
import { ProductosRechazados } from "./ProductosRechazados";

const ESTADOS: Record<EstadoSincronizacion, string> = {
  sincronizado: "Sincronizado",
  pendiente: "Pendiente de sincronizar",
  conflicto: "En conflicto",
  rechazado: "Rechazado",
};

const DESCARTAR_EFICACIA =
  "¿Descartar la eficacia anotada en este dispositivo? El tratamiento se queda como está en el servidor.";

function Elemento({ tratamiento: t, datos }: { tratamiento: TratamientoCuaderno; datos: DatosCuaderno }) {
  const [abierto, setAbierto] = useState(false);
  const motivos = datos.motivos.get(t.id) ?? [];
  return (
    <li>
      <h3>
        {fechaCorta(t.fecha)} · {t.problema}
      </h3>
      <p className={`estado estado-${t.estadoSincronizacion}`}>{ESTADOS[t.estadoSincronizacion]}</p>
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
      {abierto && <Detalle tratamiento={t} datos={datos} />}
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
        <Enlace a="/explotacion">Datos de la explotación</Enlace>{" "}
        <Enlace a="/productos-autorizados">Plazos de seguridad</Enlace>{" "}
        <Enlace a="/consultas">Consultas normativas</Enlace>
      </nav>
      {datos !== null && (
        <>
          <ProductosRechazados rechazados={datos.productosRechazados} />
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
