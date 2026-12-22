// Detalle de un tratamiento con todos los datos de la sección B del anexo III (T-42; REQ-01). Cada parcela se
// identifica por su número de orden (B.b). La dosis por hectárea se calcula aquí con los datos del tratamiento, así
// que se ve igual antes de sincronizarlo (T-77; REQ-23; R15). En un tratamiento ya enviado sin la eficacia, se puede
// anotar desde aquí, con o sin conexión (T-220 de la 008; REQ-93).
import { useState } from "react";
import type { Esquemas } from "../../api/cliente";
import { Seleccion } from "../../componentes/Seleccion";
import { calcularDosis } from "../../dominio/dosis";
import { enEspanol } from "../../dominio/validacion";
import { completarEficacia, type Eficacia } from "../../sync/cola";
import { fechaCorta } from "../explotacion/formato";
import { nombreParcela } from "../explotacion/parcelas";
import type { DatosCuaderno, TratamientoCuaderno } from "./datos";

const NO_DISPONIBLE = "No disponible en este dispositivo";
const EFICACIAS = { buena: "Buena", regular: "Regular", mala: "Mala" } as const;

function Dato({ nombre, children }: { nombre: string; children: React.ReactNode }) {
  return (
    <>
      <dt>{nombre}</dt>
      <dd>{children}</dd>
    </>
  );
}

export function parcelaDe(datos: DatosCuaderno, linea: TratamientoCuaderno["parcelas"][number]): string {
  const parcela = datos.parcelas.get(linea.parcelaId);
  if (parcela) return nombreParcela(parcela);
  return linea.numeroOrden === undefined ? NO_DISPONIBLE : `Parcela ${linea.numeroOrden}`;
}

function persona(p: Esquemas["Persona"] | undefined): string {
  return p ? `${p.nombre} (carné ${p.numeroCarne})` : NO_DISPONIBLE;
}

function equipo(e: Esquemas["Equipo"] | undefined): string {
  if (!e) return NO_DISPONIBLE;
  return e.numeroRoma ? `${e.descripcion} (ROMA ${e.numeroRoma})` : e.descripcion;
}

function producto(p: Esquemas["Producto"] | undefined): string {
  return p ? `${p.nombreComercial} (nº de registro ${p.numeroRegistro})` : NO_DISPONIBLE;
}

/** Solo en los enviados (tienen versión del servidor) que aún no la tienen. */
function sePuedeCompletar(t: TratamientoCuaderno): boolean {
  const { version } = t as { version?: unknown };
  return t.estadoSincronizacion === "sincronizado" && typeof version === "number" && !t.eficacia;
}

function AnotarEficacia({ id }: { id: string }) {
  const [eficacia, setEficacia] = useState("");
  const [error, setError] = useState("");

  async function anotar() {
    if (eficacia === "") {
      setError("Elige la eficacia.");
      return;
    }
    try {
      await completarEficacia(id, eficacia as Eficacia);
    } catch {
      setError("No se ha podido anotar la eficacia en el dispositivo. Inténtalo de nuevo.");
    }
  }

  return (
    <div>
      <Seleccion
        etiqueta="Eficacia del tratamiento"
        valor={eficacia}
        opciones={[
          { valor: "", texto: "Elige una" },
          ...Object.entries(EFICACIAS).map(([valor, texto]) => ({ valor, texto })),
        ]}
        alCambiar={(valor) => {
          setEficacia(valor);
          setError("");
        }}
        error={error || undefined}
      />
      <button type="button" onClick={() => void anotar()}>
        Anotar la eficacia
      </button>
    </div>
  );
}

export function Detalle({ tratamiento: t, datos }: { tratamiento: TratamientoCuaderno; datos: DatosCuaderno }) {
  const dosis = calcularDosis({
    productos: t.productos,
    superficiesTratadas: t.parcelas.map((linea) => linea.superficieTratada),
  });
  return (
    <div>
      <dl>
        <Dato nombre="Fecha">{fechaCorta(t.fecha)}</Dato>
        <Dato nombre="Plaga o problema">{t.problema}</Dato>
        <Dato nombre="Aplicador">{persona(datos.personas.get(t.aplicadorId))}</Dato>
        {t.asesorId && <Dato nombre="Asesor">{persona(datos.personas.get(t.asesorId))}</Dato>}
        <Dato nombre="Equipo de aplicación">{equipo(datos.equipos.get(t.equipoId))}</Dato>
        <Dato nombre="Eficacia">{t.eficacia ? EFICACIAS[t.eficacia] : "Sin valorar"}</Dato>
        {t.observaciones && <Dato nombre="Observaciones">{t.observaciones}</Dato>}
      </dl>
      {sePuedeCompletar(t) && <AnotarEficacia id={t.id} />}
      {t.parcelas.map((linea) => (
        <dl key={linea.parcelaId}>
          <Dato nombre="Parcela">{parcelaDe(datos, linea)}</Dato>
          <Dato nombre="Superficie tratada">{enEspanol(linea.superficieTratada)} ha</Dato>
          <Dato nombre="Cultivo">{`${linea.cultivoEspecie}, ${linea.cultivoVariedad}`}</Dato>
          {linea.productoSemilla && <Dato nombre="Semilla tratada con">{linea.productoSemilla}</Dato>}
        </dl>
      ))}
      {t.productos.map((linea, i) => (
        <dl key={linea.productoId}>
          <Dato nombre="Producto">{producto(datos.productos.get(linea.productoId))}</Dato>
          <Dato nombre="Cantidad">{`${enEspanol(linea.cantidad)} ${linea.unidadMedida}`}</Dato>
          <Dato nombre="Dosis">{`${dosis[i]?.dosisPorHectarea} ${dosis[i]?.unidadDosis}`}</Dato>
        </dl>
      ))}
    </div>
  );
}
