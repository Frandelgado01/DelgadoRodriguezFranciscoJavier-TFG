// Plazos de seguridad de los productos autorizados (T-133; REQ-40, REQ-41; historia 3; research R27 y R29).
//
// Se busca un producto del listado del MAPA por número de registro o nombre, se elige el cultivo y se ven todos sus
// usos. El plazo se muestra tal como figura en el listado: no se calcula, resume ni elige (REQ-40). Si no es solo un
// número, se remite a la etiqueta. Un producto cancelado o con la fecha de caducidad pasada se avisa antes de los
// plazos, con lo que da el listado y sin afirmar si se puede usar (REQ-41). Nada se guarda en el dispositivo; lo
// escrito se mantiene si falla la red (R29).
import { useId, useState, type FormEvent } from "react";
import { llamar, type Esquemas } from "../../api/cliente";
import { Campo } from "../../componentes/Campo";
import { Enlace } from "../../componentes/Enlace";
import { Seleccion } from "../../componentes/Seleccion";
import { fechaCorta } from "../explotacion/formato";

type Resumen = Esquemas["ProductoAutorizado"];
type Producto = Esquemas["ProductoConCultivos"];
type Uso = Esquemas["UsoAutorizado"];

const RUTA = "/productos-autorizados";
const ERROR_GENERICO = "No se ha podido consultar el listado. Inténtalo de nuevo.";

function mensajeDeError(error: { mensaje?: string }): string {
  return error.mensaje ?? ERROR_GENERICO;
}

function Aviso({ producto }: { producto: Producto }) {
  if (producto.estado !== "Vigente") {
    return (
      <p role="alert">
        Este producto figura como «{producto.estado}» en el listado del MAPA. Comprueba en la etiqueta o con tu asesor si
        aún se puede usar; los plazos se muestran solo como referencia.
      </p>
    );
  }
  if (producto.caducado && producto.fechaCaducidad) {
    return (
      <p role="alert">
        La fecha de caducidad de este producto en el listado del MAPA ({fechaCorta(producto.fechaCaducidad)}) ya ha
        pasado. Comprueba en la etiqueta o con tu asesor si aún se puede usar; los plazos se muestran solo como
        referencia.
      </p>
    );
  }
  return null;
}

function Plazo({ uso }: { uso: Uso }) {
  return (
    <>
      {uso.plazoSeguridad === "" ? <em>En blanco en el listado</em> : <span>{uso.plazoSeguridad}</span>}
      {uso.consultarEtiqueta && (
        <>
          <br />
          <small>Consulta la etiqueta del producto.</small>
        </>
      )}
    </>
  );
}

function TablaUsos({ usos }: { usos: Uso[] }) {
  return (
    <table>
      <thead>
        <tr>
          <th scope="col">Plaga o uso</th>
          <th scope="col">Plazo de seguridad</th>
          <th scope="col">Condiciones</th>
        </tr>
      </thead>
      <tbody>
        {usos.map((uso, indice) => (
          <tr key={indice}>
            <td>{uso.agente ?? "—"}</td>
            <td>
              <Plazo uso={uso} />
            </td>
            <td>
              {[uso.condicionamiento, uso.tipoUsuario, uso.ambito, uso.sistemaCultivo && `Sistema: ${uso.sistemaCultivo}`]
                .filter(Boolean)
                .map((texto, i) => (
                  <p key={i}>{texto}</p>
                ))}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function Ficha({ producto }: { producto: Producto }) {
  const [cultivo, setCultivo] = useState("");
  const [usos, setUsos] = useState<Uso[] | null>(null);
  const [error, setError] = useState<string>();
  const nombreCultivo = producto.cultivos.find((c) => c.codigo === cultivo)?.nombre ?? "";

  async function elegir(codigo: string) {
    setCultivo(codigo);
    setUsos(null);
    setError(undefined);
    if (codigo === "") return;
    const ruta = `${RUTA}/${encodeURIComponent(producto.numeroRegistro)}/usos?codigo_cultivo=${encodeURIComponent(codigo)}`;
    const respuesta = await llamar<Uso[]>("GET", ruta);
    if (respuesta.ok) setUsos(respuesta.datos);
    else setError(mensajeDeError(respuesta.error));
  }

  return (
    <section>
      <h2>{producto.nombre}</h2>
      <p>
        Nº de registro {producto.numeroRegistro}
        {producto.titular && ` · ${producto.titular}`}
        {producto.formulado && ` · ${producto.formulado}`}
      </p>
      <Aviso producto={producto} />
      {producto.cultivos.length === 0 ? (
        <p>Este producto no tiene usos en el listado.</p>
      ) : (
        <>
          <Seleccion
            etiqueta="Cultivo"
            valor={cultivo}
            opciones={[
              { valor: "", texto: "Elige un cultivo" },
              ...producto.cultivos.map((c) => ({ valor: c.codigo, texto: c.nombre })),
            ]}
            alCambiar={(codigo) => void elegir(codigo)}
          />
          <p>Solo aparecen los cultivos en que está autorizado.</p>
        </>
      )}
      {error && <p role="alert">{error}</p>}
      {usos !== null &&
        (usos.length === 0 ? (
          <p>No figura ningún uso de este producto en {nombreCultivo}.</p>
        ) : (
          <TablaUsos usos={usos} />
        ))}
      {producto.condicionamiento && (
        <details>
          <summary>Condiciones generales del producto</summary>
          {producto.condicionamiento
            .split(/\r\n?|\n/)
            .filter((linea) => linea.trim() !== "")
            .map((linea, i) => (
              <p key={i}>{linea}</p>
            ))}
        </details>
      )}
      <p>
        <small>
          Datos del listado del MAPA del {fechaCorta(producto.fechaListado)} («Productos Autorizados para el Cuaderno de
          Explotaciones Agrarias»), tal como figuran en él. Ante cualquier duda, prevalece la etiqueta del producto.
        </small>
      </p>
    </section>
  );
}

export function ProductosAutorizados() {
  const [busqueda, setBusqueda] = useState("");
  const [buscada, setBuscada] = useState("");
  const [resultados, setResultados] = useState<Resumen[] | null>(null);
  const [producto, setProducto] = useState<Producto | null>(null);
  const [error, setError] = useState<string>();
  const [cargando, setCargando] = useState(false);
  const idResultados = useId();

  async function buscar(evento: FormEvent) {
    evento.preventDefault();
    const texto = busqueda.trim();
    if (texto.length < 2) {
      setError("Escribe al menos 2 caracteres del número de registro o del nombre.");
      return;
    }
    setCargando(true);
    setError(undefined);
    setProducto(null);
    const respuesta = await llamar<Resumen[]>("GET", `${RUTA}?busqueda=${encodeURIComponent(texto)}`);
    setCargando(false);
    if (respuesta.ok) {
      setBuscada(texto);
      setResultados(respuesta.datos);
    } else {
      setError(mensajeDeError(respuesta.error));
    }
  }

  async function abrir(numeroRegistro: string) {
    setError(undefined);
    const respuesta = await llamar<Producto>("GET", `${RUTA}/${encodeURIComponent(numeroRegistro)}`);
    if (respuesta.ok) setProducto(respuesta.datos);
    else setError(mensajeDeError(respuesta.error));
  }

  return (
    <main>
      <h1>Plazos de seguridad</h1>
      <nav>
        <Enlace a="/">Volver al cuaderno</Enlace>
      </nav>
      <p>Busca un producto del listado oficial del MAPA para ver el plazo de seguridad de cada uso.</p>
      <form onSubmit={(evento) => void buscar(evento)}>
        <Campo
          etiqueta="Número de registro o nombre"
          valor={busqueda}
          alCambiar={setBusqueda}
          ayuda="El número de registro figura en la etiqueta del producto."
        />
        <button type="submit" disabled={cargando}>
          Buscar
        </button>
      </form>
      {error && <p role="alert">{error}</p>}
      {resultados !== null &&
        (resultados.length === 0 ? (
          <p>«{buscada}» no figura en el listado de productos autorizados del MAPA.</p>
        ) : (
          <section aria-labelledby={idResultados}>
            <h2 id={idResultados}>Resultados</h2>
            <ul>
              {resultados.map((r) => (
                <li key={r.numeroRegistro}>
                  <button type="button" onClick={() => void abrir(r.numeroRegistro)}>
                    {r.nombre} · Nº {r.numeroRegistro}
                  </button>
                </li>
              ))}
            </ul>
          </section>
        ))}
      {producto !== null && <Ficha key={producto.numeroRegistro} producto={producto} />}
    </main>
  );
}
