// Registrar con una frase (T-312 de la 006; REQ-60, REQ-61, REQ-64, REQ-66, REQ-67; R64, R69).
//
// El agricultor escribe o dicta con el teclado del móvil una frase, y «Preparar borrador» la envía a la API, que
// devuelve las menciones comprobadas (R62). Se emparejan en el móvil con las listas del formulario (R63) y el borrador
// se pasa en memoria al formulario de tratamiento de la 001 (R64), donde el agricultor lo revisa y lo guarda como uno
// escrito a mano. La frase no se guarda en ningún sitio (REQ-61). Sin conexión, con el límite o con el servicio caído
// se explica, la frase sigue escrita y se puede rellenar el formulario a mano (REQ-67).
import { useState, type FormEvent } from "react";
import { llamar, type Esquemas } from "../../api/cliente";
import { AreaTexto } from "../../componentes/AreaTexto";
import { Enlace } from "../../componentes/Enlace";
import { emparejar } from "../../borrador/emparejar";
import { dejarBorrador } from "../../borrador/pendiente";
import { navegar } from "../../navegacion";
import { leerCatalogos } from "./datos";

const MAXIMO_FRASE = 500;
const SIN_CONEXION =
  "Para preparar el borrador hace falta conexión. Tu frase se conserva: inténtalo cuando tengas cobertura " +
  "o rellena el formulario a mano.";
const ERROR_GENERICO = "Ahora mismo no se puede preparar el borrador. Inténtalo de nuevo o rellena el formulario a mano.";
const SIN_TRATAMIENTO =
  "No he entendido un tratamiento en tu frase. Prueba a escribirla de otra forma o rellena el formulario a mano.";
const PREPARANDO = "Preparando el borrador…";

export function RegistroFrase() {
  const [frase, setFrase] = useState("");
  const [error, setError] = useState<string>();
  const [errorFrase, setErrorFrase] = useState<string>();
  const [reintentar, setReintentar] = useState(false);
  const [esperando, setEsperando] = useState(false);

  function fallo(mensaje: string, conReintento: boolean) {
    setError(mensaje);
    setReintentar(conReintento);
  }

  async function preparar() {
    setError(undefined);
    setErrorFrase(undefined);
    setReintentar(false);
    if (frase.trim() === "") {
      setErrorFrase("Escribe la frase.");
      return;
    }
    // Sin conexión no se llama a la API ni se gasta una consulta (REQ-66, REQ-67).
    if (!navigator.onLine) {
      fallo(SIN_CONEXION, true);
      return;
    }
    setEsperando(true);
    const r = await llamar<Esquemas["Extraccion"]>("POST", "/borradores/frase", { frase });
    if (!r.ok) {
      setEsperando(false);
      if (r.sinConexion) fallo(SIN_CONEXION, true);
      else if (r.estado === 422) setErrorFrase(r.error.errores?.[0]?.mensaje ?? "Revisa la frase.");
      else if (r.estado === 429) fallo(r.error.mensaje ?? "Has llegado al máximo de consultas de hoy.", false);
      else fallo(r.error.mensaje ?? ERROR_GENERICO, true);
      return;
    }
    if (r.datos.menciones.length === 0) {
      setEsperando(false);
      fallo(SIN_TRATAMIENTO, false);
      return;
    }
    // Se empareja con lo que hay en el dispositivo, también lo aún no enviado (R63).
    dejarBorrador(emparejar(r.datos.menciones, await leerCatalogos()));
    navegar("/tratamiento/nuevo");
  }

  function alEnviar(evento: FormEvent) {
    evento.preventDefault();
    void preparar();
  }

  return (
    <main>
      <h1>Registrar con una frase</h1>
      <nav>
        <Enlace a="/">Volver al cuaderno</Enlace>
      </nav>
      <p>
        Escribe o dicta con el micrófono del teclado lo que has hecho, por ejemplo: «ayer eché 2 litros de Decis en la
        parcela 3 contra el pulgón con el atomizador». Se preparará un borrador del formulario que podrás revisar y
        corregir antes de guardarlo.
      </p>
      <p>
        <strong>No escribas datos personales</strong> (nombres, DNI, teléfonos o direcciones). Para preparar el borrador,
        tu frase la procesa un servicio externo (la API de Claude, de Anthropic). La frase no se guarda.
      </p>
      <form onSubmit={alEnviar}>
        <AreaTexto etiqueta="Tu frase" valor={frase} alCambiar={setFrase} error={errorFrase} maximo={MAXIMO_FRASE} />
        <p>
          <small>
            {frase.length}/{MAXIMO_FRASE} caracteres
          </small>
        </p>
        <button type="submit" disabled={esperando}>
          Preparar borrador
        </button>
      </form>
      {esperando && <p role="status">{PREPARANDO}</p>}
      {error && <p role="alert">{error}</p>}
      {reintentar && !esperando && (
        <button type="button" onClick={() => void preparar()}>
          Reintentar
        </button>
      )}
      <p>
        <Enlace a="/tratamiento/nuevo">Rellenar el formulario a mano</Enlace>
      </p>
    </main>
  );
}
