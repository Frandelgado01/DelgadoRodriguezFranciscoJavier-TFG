// Registrar un tratamiento y corregir uno rechazado (T-41; REQ-01 a REQ-06 y REQ-16; research R3 y R16).
//
// Elige de las copias del dispositivo, valida con las reglas compartidas antes de guardar y guarda en local: funciona
// igual con y sin conexión. La dosis por hectárea no se pide: se calcula (REQ-23). El cultivo de cada parcela y la
// plaga se eligen de los catálogos del listado guardados en el dispositivo (T-210 de la 008; REQ-91; historia 4).
// Con conexión, al guardar se comprueba el borrador con las reglas de los avisos y, si tiene alguno, se muestran
// antes con «Corregir» y «Guardar igualmente»; sin conexión, o si la comprobación falla, se guarda igual y los
// avisos llegan al enviarlo (T-220 de la 008; REQ-80 y REQ-87).
// Desde «Registrar con una frase», se abre con el borrador en memoria: sus valores y, junto a cada campo, la marca «De
// la frase» o «Has escrito: …», que desaparece al cambiarlo; guardar sigue el mismo camino (T-312 de la 006; REQ-64;
// R64).
import { useCallback, useEffect, useId, useRef, useState } from "react";
import { llamar, type Esquemas } from "../../api/cliente";
import { AreaTexto } from "../../componentes/AreaTexto";
import { AvisoNormativo } from "../../componentes/AvisoNormativo";
import type { Marcas } from "../../borrador/emparejar";
import { olvidarBorrador, verBorrador } from "../../borrador/pendiente";
import { Campo } from "../../componentes/Campo";
import { Enlace } from "../../componentes/Enlace";
import { Seleccion } from "../../componentes/Seleccion";
import { useConsulta } from "../../db/consulta";
import { dejarMensaje } from "../../mensaje";
import type { OperacionCola } from "../../db/esquema";
import { hoyEnMadrid } from "../../dominio/fechas";
import { enEspanol, validarTratamiento } from "../../dominio/validacion";
import { navegar } from "../../navegacion";
import { corregirTratamiento, guardarTratamiento, type TratamientoNuevo } from "../../sync/cola";
import { nombreParcela } from "../explotacion/parcelas";
import {
  aDatos,
  aValores,
  disponible,
  leerCatalogos,
  leerRechazada,
  momentoDelRegistro,
  parcelaVacia,
  plagasOrdenadas,
  propuestaDeParcela,
  productoVacio,
  valoresVacios,
  type Catalogos,
  type Equipo,
  type LineaParcela,
  type LineaProducto,
  type Producto,
  type Valores,
} from "./datos";
import { ProductoNuevo } from "./ProductoNuevo";

type Errores = Record<string, string>;

const CAMPOS_SIMPLES = [
  "fecha",
  "problema",
  "codigoPlaga",
  "aplicadorId",
  "asesorId",
  "equipoId",
  "eficacia",
  "observaciones",
];
const CAMPO_DE_LINEA =
  /^(parcelas|productos)\.([0-9]+)\.(parcelaId|superficieTratada|cultivoEspecie|cultivoVariedad|productoSemilla|codigoCultivo|productoId|cantidad|unidadMedida)$/;
const OTRA_PLAGA = "Otra: escríbela en «Plaga o problema a controlar»";
const AVISOS_AL_ENVIARLO = "Guardado en el dispositivo. Los avisos de este tratamiento se mostrarán cuando se envíe.";
/** Lo que se espera a la comprobación antes de guardar sin ella: guardar no puede depender de una red lenta. */
const ESPERA_MS = 8000;

/** Avisos del borrador; null si no se han podido comprobar (sin conexión, error o tiempo agotado). */
async function comprobarAvisos(tratamiento: TratamientoNuevo): Promise<Esquemas["Aviso"][] | null> {
  if (!navigator.onLine) return null;
  let reloj: ReturnType<typeof setTimeout> | undefined;
  const agotado = new Promise<null>((resolver) => {
    reloj = setTimeout(() => resolver(null), ESPERA_MS);
  });
  const resultado = await Promise.race([
    llamar<Esquemas["ListaAvisos"]>("POST", "/avisos/comprobar", tratamiento),
    agotado,
  ]).finally(() => clearTimeout(reloj));
  const avisos = resultado?.ok ? (resultado.datos as Partial<Esquemas["ListaAvisos"]> | undefined)?.avisos : null;
  return Array.isArray(avisos) ? avisos : null;
}
const FALTA_CULTIVO = "Elige el cultivo del listado.";

function nombreProducto(producto: Pick<Producto, "nombreComercial" | "numeroRegistro">): string {
  return `${producto.nombreComercial} (nº ${producto.numeroRegistro})`;
}

function nombreEquipo(equipo: Equipo): string {
  return equipo.numeroRoma ? `${equipo.descripcion} (ROMA ${equipo.numeroRoma})` : equipo.descripcion;
}

/** ¿Se muestra junto a un campo del formulario? Los demás errores salen arriba. */
function tieneCampo(campo: string, valores: Valores): boolean {
  if (CAMPOS_SIMPLES.includes(campo)) return true;
  const linea = CAMPO_DE_LINEA.exec(campo);
  return linea !== null && Number(linea[2]) < valores[linea[1] as "parcelas" | "productos"].length;
}

/** Qué hacer con un campo que la frase menciona pero no se ha podido emparejar (REQ-63, REQ-65). */
const QUE_HACER: Record<string, string> = {
  fecha: "escribe la fecha",
  parcelaId: "elígela de tu lista",
  superficieTratada: "escribe la superficie en ha",
  productoId: "elígelo de tu lista o dalo de alta",
  cantidad: "escribe la cantidad en kg o L",
  codigoPlaga: "elige la plaga del listado si está",
  equipoId: "elígelo de tu lista",
};

/** Texto de la marca de un campo del borrador: «De la frase» o «Has escrito: …» (R64). */
function textoMarca(marcas: Marcas, campo: string): string | undefined {
  const marca = marcas[campo];
  if (marca === undefined) return undefined;
  if (marca.tipo === "de-la-frase") return "De la frase";
  const ultimo = campo.split(".").at(-1) ?? campo;
  return `Has escrito: «${marca.entendido}»; ${QUE_HACER[ultimo] ?? "revísalo"}.`;
}

function porCampo(errores: { campo: string; mensaje: string }[]): Errores {
  return Object.fromEntries(errores.map(({ campo, mensaje }) => [campo, mensaje]));
}

export function Tratamiento({ id }: { id?: string | undefined }) {
  const catalogos = useConsulta<Catalogos | null>(leerCatalogos, null);
  // undefined mientras se lee; null si ya no está rechazado.
  const consulta = useCallback(async () => (id === undefined ? null : await leerRechazada(id)), [id]);
  const rechazada = useConsulta<OperacionCola | null | undefined>(consulta, undefined);

  return (
    <main>
      <h1>{id === undefined ? "Registrar un tratamiento" : "Corregir el tratamiento"}</h1>
      <p>
        <Enlace a="/">Volver al cuaderno</Enlace>
      </p>
      {id !== undefined && rechazada === null && <p>Este registro ya no está rechazado: no hay nada que corregir.</p>}
      {catalogos !== null && rechazada !== undefined && (id === undefined || rechazada !== null) && (
        <Formulario catalogos={catalogos} rechazada={rechazada} />
      )}
    </main>
  );
}

function Formulario({ catalogos, rechazada }: { catalogos: Catalogos; rechazada: OperacionCola | null }) {
  // El borrador de una frase se usa una sola vez y solo al registrar uno nuevo (R64).
  const [borrador] = useState(() => (rechazada === null ? verBorrador() : null));
  useEffect(() => {
    if (rechazada === null) olvidarBorrador();
  }, [rechazada]);
  const [valores, setValores] = useState<Valores>(() =>
    rechazada === null ? (borrador?.valores ?? valoresVacios()) : aValores(rechazada.cuerpo as TratamientoNuevo),
  );
  const [marcas, setMarcas] = useState<Marcas>(() => borrador?.marcas ?? {});
  const marca = (campo: string) => textoMarca(marcas, campo);
  /** Al cambiar un campo, su marca desaparece. */
  const quitarMarcas = (campos: string[]) =>
    setMarcas((actuales) => Object.fromEntries(Object.entries(actuales).filter(([campo]) => !campos.includes(campo))));
  const [errores, setErrores] = useState<Errores>(() => porCampo(rechazada?.errores ?? []));
  const [aviso, setAviso] = useState("");
  // Tratamiento comprobado con avisos, a la espera de «Corregir» o «Guardar igualmente» (REQ-80).
  const [revision, setRevision] = useState<{ tratamiento: TratamientoNuevo; avisos: Esquemas["Aviso"][] } | null>(null);
  const idAvisos = useId();
  // Línea de producto para la que se está dando de alta uno nuevo.
  const [altaEn, setAltaEn] = useState<string | null>(null);
  const guardando = useRef(false);

  const cambiar = (cambios: Partial<Valores>) => {
    quitarMarcas(Object.keys(cambios));
    setValores((actuales) => ({ ...actuales, ...cambios }));
  };

  /** Quita las marcas de los campos cambiados de una línea, que llevan su posición. */
  function quitarMarcasDeLinea(lista: "parcelas" | "productos", clave: string, campos: string[]) {
    const i = valores[lista].findIndex((linea) => linea.clave === clave);
    quitarMarcas(campos.map((campo) => `${lista}.${i}.${campo}`));
  }

  function cambiarParcela(clave: string, cambios: Partial<LineaParcela>) {
    quitarMarcasDeLinea("parcelas", clave, Object.keys(cambios));
    setValores((actuales) => ({
      ...actuales,
      parcelas: actuales.parcelas.map((linea) => (linea.clave === clave ? { ...linea, ...cambios } : linea)),
    }));
  }

  function cambiarProducto(clave: string, cambios: Partial<LineaProducto>) {
    quitarMarcasDeLinea("productos", clave, Object.keys(cambios));
    setValores((actuales) => ({
      ...actuales,
      productos: actuales.productos.map((linea) => (linea.clave === clave ? { ...linea, ...cambios } : linea)),
    }));
  }

  function quitar(lista: "parcelas" | "productos", clave: string) {
    setValores((actuales) => ({ ...actuales, [lista]: actuales[lista].filter((linea) => linea.clave !== clave) }));
    // Los errores y las marcas llevan la posición de la línea: al quitar una dejan de corresponder.
    const deOtraLista = ([campo]: [string, unknown]) => !campo.startsWith(`${lista}.`);
    setErrores((actuales) => Object.fromEntries(Object.entries(actuales).filter(deOtraLista)));
    setMarcas((actuales) => Object.fromEntries(Object.entries(actuales).filter(deOtraLista)));
  }

  /**
   * Propone el cultivo actual de la parcela elegida (REQ-05) y el último cultivo del listado usado en ella (REQ-91),
   * que se pueden cambiar.
   */
  function elegirParcela(clave: string, parcelaId: string) {
    cambiarParcela(clave, propuestaDeParcela(catalogos, parcelaId));
  }

  /** Con el problema vacío, lo rellena con el nombre de la plaga elegida (historia 4, escenario 2). */
  function elegirPlaga(codigoPlaga: string) {
    const plaga = catalogos.plagasListado.find((p) => p.codigo === codigoPlaga);
    quitarMarcas(["codigoPlaga"]);
    setValores((actuales) => ({
      ...actuales,
      codigoPlaga,
      problema: actuales.problema.trim() === "" && plaga ? plaga.nombre : actuales.problema,
    }));
  }

  async function guardar(evento: React.FormEvent) {
    evento.preventDefault();
    if (guardando.current) return;
    const datos = aDatos(valores, catalogos);
    const superficies = Object.fromEntries(catalogos.parcelas.map((p) => [p.id, p.superficie]));
    const encontrados = [
      ...validarTratamiento({ datos, hoy: hoyEnMadrid(), superficies }),
      // El cultivo del listado es obligatorio en cada parcela (REQ-91); la API comprueba además que esté en el listado.
      ...valores.parcelas.flatMap((linea, i) =>
        linea.codigoCultivo === "" ? [{ campo: `parcelas.${i}.codigoCultivo`, mensaje: FALTA_CULTIVO }] : [],
      ),
    ];
    setErrores(porCampo(encontrados));
    if (encontrados.length > 0) {
      setAviso("Revisa los datos marcados.");
      return;
    }
    setAviso("");
    guardando.current = true;
    // Ya validado: los números son números y no falta ningún dato obligatorio.
    const tratamiento = {
      ...datos,
      id: rechazada?.entidadId ?? crypto.randomUUID(),
      registradoEn: momentoDelRegistro(rechazada, datos.fecha),
    } as TratamientoNuevo;
    const avisos = await comprobarAvisos(tratamiento);
    if (avisos !== null && avisos.length > 0) {
      setRevision({ tratamiento, avisos });
      guardando.current = false;
      return;
    }
    await guardarEnElDispositivo(tratamiento, avisos === null ? AVISOS_AL_ENVIARLO : null);
  }

  async function guardarEnElDispositivo(tratamiento: TratamientoNuevo, mensaje: string | null) {
    guardando.current = true;
    try {
      if (rechazada === null) await guardarTratamiento(tratamiento);
      else await corregirTratamiento(rechazada.entidadId, tratamiento);
      dejarMensaje(mensaje);
      navegar("/");
      // Guardado: no se vuelve a permitir, aunque se pulse otra vez antes de cambiar de página.
    } catch {
      setRevision(null);
      setAviso("No se ha podido guardar en el dispositivo. Inténtalo de nuevo.");
      guardando.current = false;
    }
  }

  if (revision !== null) {
    const parcelaDe = (a: Esquemas["Aviso"]) => {
      const parcela = catalogos.parcelas.find((p) => p.id === a.parcelaId);
      return parcela && nombreParcela(parcela);
    };
    return (
      <section aria-labelledby={idAvisos}>
        <h2 id={idAvisos}>Antes de guardar, revisa estos avisos</h2>
        <ul>
          {revision.avisos.map((a, i) => (
            <AvisoNormativo key={`${a.tipo} ${a.parcelaId ?? ""} ${i}`} aviso={a} parcela={parcelaDe(a)} />
          ))}
        </ul>
        <button type="button" onClick={() => setRevision(null)}>
          Corregir
        </button>
        <button type="button" onClick={() => void guardarEnElDispositivo(revision.tratamiento, null)}>
          Guardar igualmente
        </button>
      </section>
    );
  }

  const generales = Object.entries(errores).filter(([campo]) => !tieneCampo(campo, valores));
  const faltanDatos =
    catalogos.parcelas.length === 0 || catalogos.aplicadores.length === 0 || catalogos.equipos.length === 0;
  const plagas = plagasOrdenadas(
    catalogos,
    valores.productos.map((linea) => linea.productoId),
    valores.parcelas.map((linea) => linea.codigoCultivo).filter((codigo) => codigo !== ""),
  );
  const comoOpciones = (lista: { codigo: string; nombre: string }[]) =>
    lista.map((elemento) => ({ valor: elemento.codigo, texto: elemento.nombre }));

  return (
    <form onSubmit={(evento) => void guardar(evento)} noValidate>
      {borrador !== null && (
        <p role="status">
          Borrador preparado a partir de tu frase. Revísalo antes de guardar: lo marcado «De la frase» sale de lo que
          escribiste, y lo marcado «Has escrito» tienes que elegirlo o escribirlo tú. Nada se guarda hasta que pulses
          «Guardar el tratamiento».
        </p>
      )}
      {faltanDatos && (
        <p>
          Antes de registrar un tratamiento tienes que dar de alta al menos una parcela, un aplicador y un equipo:{" "}
          <Enlace a="/explotacion">Datos de la explotación</Enlace>
        </p>
      )}
      {catalogos.cultivosListado.length === 0 && (
        <p>
          Aún no tienes en el dispositivo la lista de cultivos del listado del MAPA. Conéctate a internet para
          descargarla.
        </p>
      )}
      {generales.map(([campo, mensaje]) => (
        <p key={campo} role="alert">
          {mensaje}
        </p>
      ))}
      <Campo
        etiqueta="Fecha"
        tipo="date"
        obligatorio
        valor={valores.fecha}
        alCambiar={(fecha) => cambiar({ fecha })}
        error={errores["fecha"]}
        marca={marca("fecha")}
        ayuda="Si duró varios días, registra un tratamiento por día."
      />
      {valores.parcelas.map((linea, i) => {
        const parcela = catalogos.parcelas.find((p) => p.id === linea.parcelaId);
        const error = (campo: string) => errores[`parcelas.${i}.${campo}`];
        return (
          <fieldset key={linea.clave}>
            <legend>{valores.parcelas.length === 1 ? "Parcela tratada" : `Parcela tratada ${i + 1}`}</legend>
            <Seleccion
              etiqueta="Parcela"
              valor={parcela?.id ?? ""}
              opciones={[
                { valor: "", texto: "Elige una parcela" },
                ...catalogos.parcelas.map((p) => ({ valor: p.id, texto: nombreParcela(p) })),
              ]}
              alCambiar={(parcelaId) => elegirParcela(linea.clave, parcelaId)}
              error={error("parcelaId")}
              marca={marca(`parcelas.${i}.parcelaId`)}
            />
            <Campo
              etiqueta="Superficie tratada (ha)"
              teclado="decimal"
              obligatorio
              valor={linea.superficieTratada}
              alCambiar={(superficieTratada) => cambiarParcela(linea.clave, { superficieTratada })}
              error={error("superficieTratada")}
              marca={marca(`parcelas.${i}.superficieTratada`)}
              {...(parcela ? { ayuda: `La parcela tiene ${enEspanol(parcela.superficie)} ha.` } : {})}
            />
            <Campo
              etiqueta="Especie"
              obligatorio
              valor={linea.cultivoEspecie}
              alCambiar={(cultivoEspecie) => cambiarParcela(linea.clave, { cultivoEspecie })}
              error={error("cultivoEspecie")}
            />
            <Campo
              etiqueta="Variedad"
              obligatorio
              valor={linea.cultivoVariedad}
              alCambiar={(cultivoVariedad) => cambiarParcela(linea.clave, { cultivoVariedad })}
              error={error("cultivoVariedad")}
            />
            <Seleccion
              etiqueta="Cultivo del listado"
              valor={linea.codigoCultivo}
              opciones={[{ valor: "", texto: "Elige el cultivo" }, ...comoOpciones(catalogos.cultivosListado)]}
              alCambiar={(codigoCultivo) => cambiarParcela(linea.clave, { codigoCultivo })}
              error={error("codigoCultivo")}
            />
            <Campo
              etiqueta="Producto de tratamiento de la semilla (opcional)"
              valor={linea.productoSemilla}
              alCambiar={(productoSemilla) => cambiarParcela(linea.clave, { productoSemilla })}
              error={error("productoSemilla")}
            />
            {valores.parcelas.length > 1 && (
              <button type="button" onClick={() => quitar("parcelas", linea.clave)}>
                Quitar esta parcela
              </button>
            )}
          </fieldset>
        );
      })}
      <button type="button" onClick={() => cambiar({ parcelas: [...valores.parcelas, parcelaVacia()] })}>
        Añadir otra parcela
      </button>
      <Seleccion
        etiqueta="Plaga del listado (opcional)"
        valor={valores.codigoPlaga}
        opciones={[
          { valor: "", texto: OTRA_PLAGA },
          ...(plagas.autorizadas.length === 0 ? comoOpciones(plagas.resto) : []),
        ]}
        grupos={
          plagas.autorizadas.length === 0
            ? []
            : [
                { titulo: "Autorizadas para el producto y el cultivo", opciones: comoOpciones(plagas.autorizadas) },
                { titulo: "Resto del listado", opciones: comoOpciones(plagas.resto) },
              ]
        }
        alCambiar={elegirPlaga}
        error={errores["codigoPlaga"]}
        marca={marca("codigoPlaga")}
      />
      <Campo
        etiqueta="Plaga o problema a controlar"
        obligatorio
        valor={valores.problema}
        alCambiar={(problema) => cambiar({ problema })}
        error={errores["problema"]}
        marca={marca("problema")}
      />
      <Seleccion
        etiqueta="Aplicador"
        valor={disponible(catalogos.aplicadores, valores.aplicadorId)}
        opciones={[
          { valor: "", texto: "Elige quién lo aplicó" },
          ...catalogos.aplicadores.map((p) => ({ valor: p.id, texto: p.nombre })),
        ]}
        alCambiar={(aplicadorId) => cambiar({ aplicadorId })}
        error={errores["aplicadorId"]}
      />
      <Seleccion
        etiqueta="Asesor (opcional)"
        valor={disponible(catalogos.asesores, valores.asesorId)}
        opciones={[
          { valor: "", texto: "Sin asesor" },
          ...catalogos.asesores.map((p) => ({ valor: p.id, texto: p.nombre })),
        ]}
        alCambiar={(asesorId) => cambiar({ asesorId })}
        error={errores["asesorId"]}
      />
      {valores.productos.map((linea, i) => {
        const error = (campo: string) => errores[`productos.${i}.${campo}`];
        return (
          <fieldset key={linea.clave}>
            <legend>{valores.productos.length === 1 ? "Producto aplicado" : `Producto aplicado ${i + 1}`}</legend>
            <Seleccion
              etiqueta="Producto"
              valor={disponible(catalogos.productos, linea.productoId)}
              opciones={[
                { valor: "", texto: "Elige un producto" },
                ...catalogos.productos.map((p) => ({ valor: p.id, texto: nombreProducto(p) })),
              ]}
              alCambiar={(productoId) => cambiarProducto(linea.clave, { productoId })}
              error={error("productoId")}
              marca={marca(`productos.${i}.productoId`)}
            />
            {altaEn === linea.clave ? (
              <ProductoNuevo
                productos={catalogos.productos}
                listado={catalogos.productosListado}
                alElegir={(productoId) => {
                  cambiarProducto(linea.clave, { productoId });
                  setAltaEn(null);
                }}
                alCancelar={() => setAltaEn(null)}
              />
            ) : (
              <button type="button" onClick={() => setAltaEn(linea.clave)}>
                Dar de alta un producto nuevo
              </button>
            )}
            <Campo
              etiqueta="Cantidad"
              teclado="decimal"
              obligatorio
              valor={linea.cantidad}
              alCambiar={(cantidad) => cambiarProducto(linea.clave, { cantidad })}
              error={error("cantidad")}
              marca={marca(`productos.${i}.cantidad`)}
            />
            <Seleccion
              etiqueta="Unidad"
              valor={linea.unidadMedida}
              opciones={[
                { valor: "kg", texto: "kg" },
                { valor: "L", texto: "L" },
              ]}
              alCambiar={(unidadMedida) => cambiarProducto(linea.clave, { unidadMedida })}
              error={error("unidadMedida")}
            />
            {valores.productos.length > 1 && (
              <button type="button" onClick={() => quitar("productos", linea.clave)}>
                Quitar este producto
              </button>
            )}
          </fieldset>
        );
      })}
      <button type="button" onClick={() => cambiar({ productos: [...valores.productos, productoVacio()] })}>
        Añadir otro producto
      </button>
      <Seleccion
        etiqueta="Equipo de aplicación"
        valor={disponible(catalogos.equipos, valores.equipoId)}
        opciones={[
          { valor: "", texto: "Elige un equipo" },
          ...catalogos.equipos.map((e) => ({ valor: e.id, texto: nombreEquipo(e) })),
        ]}
        alCambiar={(equipoId) => cambiar({ equipoId })}
        error={errores["equipoId"]}
        marca={marca("equipoId")}
      />
      <Seleccion
        etiqueta="Eficacia (opcional)"
        valor={valores.eficacia}
        opciones={[
          { valor: "", texto: "Aún no la sé" },
          { valor: "buena", texto: "Buena" },
          { valor: "regular", texto: "Regular" },
          { valor: "mala", texto: "Mala" },
        ]}
        alCambiar={(eficacia) => cambiar({ eficacia })}
        error={errores["eficacia"]}
      />
      <AreaTexto
        etiqueta="Observaciones (opcional)"
        valor={valores.observaciones}
        alCambiar={(observaciones) => cambiar({ observaciones })}
        error={errores["observaciones"]}
      />
      {aviso && <p role="alert">{aviso}</p>}
      <button type="submit">{rechazada === null ? "Guardar el tratamiento" : "Guardar la corrección"}</button>
    </form>
  );
}
