// @vitest-environment jsdom
// Pruebas de componentes del cuaderno (T-42 y T-77; REQ-01, REQ-06 y REQ-23, escenarios 6, 7, 9 y 10; research R15
// y R16), completar la eficacia desde el detalle (T-219; REQ-93 de la 008) y los avisos de cada tratamiento con su
// fuente (T-221; REQ-80 y REQ-87 de la 008), y preguntar al asistente desde un aviso (T-228; REQ-88 de la 008).
import "fake-indexeddb/auto";
import { cleanup, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Esquemas } from "../../src/api/cliente";
import { App } from "../../src/App";
import { abrirBase } from "../../src/db/base";
import type { BaseLocal, EstadoSincronizacion, OperacionCola } from "../../src/db/esquema";
import { Cuaderno } from "../../src/paginas/cuaderno/Cuaderno";
import { guardarSesion } from "../../src/sesion";
import { guardarTratamiento, type TratamientoNuevo } from "../../src/sync/cola";
import { sincronizar } from "../../src/sync/vaciado";
import { vaciarDispositivo } from "../ayudas";

const CUENTA = { correo: "ana@example.com", explotacionId: "6d1f2a90-0000-4000-8000-000000000001" };
const activa = { estado: "activa" as const, fechaBaja: null };
const PARCELA = { id: "par-1", numeroOrden: 1, nombre: "Viña Grande", superficie: 4.2, ...activa };
const OTRA = { id: "par-2", numeroOrden: 2, nombre: null, superficie: 2, ...activa };
const APLICADOR = { id: "per-1", nombre: "Juan Pérez", tipo: "aplicador", numeroCarne: "CM-13-0457", ...activa };
const ASESOR = { id: "per-2", nombre: "María López", tipo: "asesor", numeroCarne: "AS-0099", ...activa };
const EQUIPO = { id: "equ-1", descripcion: "Pulverizador", numeroRoma: "ES13", ...activa };
const PRODUCTO = { id: "pro-1", nombreComercial: "Cobre Nordox", numeroRegistro: "ES-00123", ...activa };
const AZUFRE = { id: "pro-2", nombreComercial: "Azufre líquido", numeroRegistro: "ES-00456", ...activa };

let base: BaseLocal;

function tratamiento(cambios: Partial<TratamientoNuevo> = {}): TratamientoNuevo {
  return {
    id: crypto.randomUUID(),
    registradoEn: "2026-03-15T10:30:00Z",
    fecha: "2026-03-15",
    problema: "Mildiu",
    aplicadorId: "per-1",
    asesorId: null,
    equipoId: "equ-1",
    parcelas: [
      {
        parcelaId: "par-1",
        superficieTratada: 3.5,
        cultivoEspecie: "Vitis vinifera",
        cultivoVariedad: "Airén",
        productoSemilla: null,
        codigoCultivo: "0101020700000000",
      },
    ],
    productos: [{ productoId: "pro-1", cantidad: 2, unidadMedida: "kg" }],
    eficacia: null,
    observaciones: null,
    ...cambios,
  };
}

async function poner(t: TratamientoNuevo, estadoSincronizacion: EstadoSincronizacion) {
  await base.tratamientos.put({
    ...t,
    estadoSincronizacion,
    parcelaIds: t.parcelas.map((linea) => linea.parcelaId),
    productoIds: t.productos.map((linea) => linea.productoId),
  });
  return t;
}

async function encolarRechazada(
  tipo: "crear_tratamiento" | "crear_producto",
  cuerpo: { id: string },
  errores: OperacionCola["errores"],
) {
  await base.cola.add({
    idOperacion: crypto.randomUUID(),
    tipo,
    entidadId: cuerpo.id,
    versionBase: null,
    cuerpo,
    creadaEn: "2026-03-15T10:00:00Z",
    intentos: 1,
    estado: "rechazada",
    errores,
    codigoRechazo: 422,
  });
}

/** Elemento de la lista de tratamientos con ese texto. */
async function elemento(texto: string) {
  const item = (await screen.findByText(texto)).closest("li");
  if (!item) throw new Error(`No hay ningún tratamiento con ${texto}`);
  return within(item);
}

async function abrirDetalle(texto: string) {
  const item = await elemento(texto);
  await userEvent.click(item.getByRole("button", { name: "Ver el detalle" }));
  return item;
}

/** Valor de un dato del detalle. */
function dato(item: Awaited<ReturnType<typeof elemento>>, nombre: string): string[] {
  return item.getAllByText(nombre).map((termino) => termino.nextElementSibling?.textContent ?? "");
}

beforeEach(async () => {
  await vaciarDispositivo();
  vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch"))); // sin conexión
  await guardarSesion(CUENTA);
  base = abrirBase(CUENTA.explotacionId);
  await base.parcelas.bulkPut([PARCELA, OTRA]);
  await base.personas.bulkPut([APLICADOR, ASESOR]);
  await base.equipos.put(EQUIPO);
  await base.productos.bulkPut([PRODUCTO, AZUFRE]);
  window.history.replaceState(null, "", "/");
});

afterEach(async () => {
  cleanup();
  await sincronizar();
  vi.unstubAllGlobals();
});

describe("lista del cuaderno (REQ-01, REQ-06)", () => {
  it("sin tratamientos lo dice y ofrece registrar uno", async () => {
    render(<Cuaderno />);
    expect(await screen.findByText("Aún no has registrado ningún tratamiento.")).toBeTruthy();
    expect(screen.getByRole("link", { name: "Registrar un tratamiento" }).getAttribute("href")).toBe("/tratamiento/nuevo");
    expect(screen.getByRole("link", { name: "Datos de la explotación" }).getAttribute("href")).toBe("/explotacion");
    expect(screen.getByRole("button", { name: "Cerrar sesión" })).toBeTruthy();
  });

  it("muestra juntos los locales y los sincronizados, del más reciente al más antiguo, con su estado", async () => {
    await poner(tratamiento({ fecha: "2026-03-01", problema: "Oídio" }), "sincronizado");
    await poner(tratamiento({ fecha: "2026-03-15", problema: "Mildiu" }), "pendiente");
    await poner(tratamiento({ fecha: "2026-03-10", problema: "Polilla" }), "rechazado");
    await poner(tratamiento({ fecha: "2026-02-10", problema: "Araña roja" }), "conflicto");
    render(<Cuaderno />);
    await screen.findByText("15/03/2026 · Mildiu");
    const titulos = within(screen.getByRole("list", { name: "Tratamientos" }))
      .getAllByRole("listitem")
      .map((item) => within(item).getByRole("heading").textContent);
    expect(titulos).toEqual([
      "15/03/2026 · Mildiu",
      "10/03/2026 · Polilla",
      "01/03/2026 · Oídio",
      "10/02/2026 · Araña roja",
    ]);
    expect((await elemento("15/03/2026 · Mildiu")).getByText("Pendiente de sincronizar")).toBeTruthy();
    expect((await elemento("10/03/2026 · Polilla")).getByText("Rechazado")).toBeTruthy();
    expect((await elemento("01/03/2026 · Oídio")).getByText("Sincronizado")).toBeTruthy();
    expect((await elemento("10/02/2026 · Araña roja")).getByText("En conflicto")).toBeTruthy();
  });

  it("con la misma fecha va antes el que se anotó después", async () => {
    await poner(tratamiento({ problema: "Primero", registradoEn: "2026-03-15T08:00:00Z" }), "sincronizado");
    await poner(tratamiento({ problema: "Segundo", registradoEn: "2026-03-15T09:00:00Z" }), "sincronizado");
    render(<Cuaderno />);
    await screen.findByText("15/03/2026 · Primero");
    const titulos = screen.getAllByRole("heading", { level: 3 }).map((titulo) => titulo.textContent);
    expect(titulos).toEqual(["15/03/2026 · Segundo", "15/03/2026 · Primero"]);
  });

  it("un tratamiento guardado sin conexión aparece enseguida", async () => {
    render(<Cuaderno />);
    await screen.findByText("Aún no has registrado ningún tratamiento.");
    await guardarTratamiento(tratamiento());
    expect(await screen.findByText("15/03/2026 · Mildiu")).toBeTruthy();
    expect(screen.getByText("Pendiente de sincronizar")).toBeTruthy();
  });

  it("la página del cuaderno es la de inicio, con el estado del envío a la vista", async () => {
    await poner(tratamiento(), "sincronizado");
    render(<App />);
    expect(await screen.findByText("15/03/2026 · Mildiu")).toBeTruthy();
    expect(screen.getByRole("status", { name: "Envío de registros" })).toBeTruthy();
  });
});

describe("detalle con los datos de la sección B (REQ-01)", () => {
  it("escenario 1: muestra todos los datos introducidos", async () => {
    await poner(
      tratamiento({
        asesorId: "per-2",
        eficacia: "buena",
        observaciones: "Sin viento",
        parcelas: [
          {
            parcelaId: "par-1",
            superficieTratada: 3.5,
            cultivoEspecie: "Vitis vinifera",
            cultivoVariedad: "Airén",
            productoSemilla: "Tebuconazol",
            codigoCultivo: "0101020700000000",
          },
        ],
      }),
      "pendiente",
    );
    render(<Cuaderno />);
    const item = await abrirDetalle("15/03/2026 · Mildiu");
    expect(dato(item, "Fecha")).toEqual(["15/03/2026"]);
    expect(dato(item, "Parcela")).toEqual(["Parcela 1 · Viña Grande"]);
    expect(dato(item, "Superficie tratada")).toEqual(["3,5 ha"]);
    expect(dato(item, "Cultivo")).toEqual(["Vitis vinifera, Airén"]);
    expect(dato(item, "Semilla tratada con")).toEqual(["Tebuconazol"]);
    expect(dato(item, "Plaga o problema")).toEqual(["Mildiu"]);
    expect(dato(item, "Aplicador")).toEqual(["Juan Pérez (carné CM-13-0457)"]);
    expect(dato(item, "Asesor")).toEqual(["María López (carné AS-0099)"]);
    expect(dato(item, "Producto")).toEqual(["Cobre Nordox (nº de registro ES-00123)"]);
    expect(dato(item, "Cantidad")).toEqual(["2 kg"]);
    expect(dato(item, "Equipo de aplicación")).toEqual(["Pulverizador (ROMA ES13)"]);
    expect(dato(item, "Eficacia")).toEqual(["Buena"]);
    expect(dato(item, "Observaciones")).toEqual(["Sin viento"]);
  });

  it("escenario 4: cada producto con su cantidad y cada parcela, por su número de orden, con su superficie", async () => {
    const linea = tratamiento().parcelas[0] as TratamientoNuevo["parcelas"][number];
    await poner(
      tratamiento({
        parcelas: [
          { ...linea, superficieTratada: 1.5 },
          { ...linea, parcelaId: "par-2", superficieTratada: 2 },
        ],
        productos: [
          { productoId: "pro-1", cantidad: 2, unidadMedida: "kg" },
          { productoId: "pro-2", cantidad: 1.5, unidadMedida: "L" },
        ],
      }),
      "sincronizado",
    );
    render(<Cuaderno />);
    const item = await abrirDetalle("15/03/2026 · Mildiu");
    expect(dato(item, "Parcela")).toEqual(["Parcela 1 · Viña Grande", "Parcela 2"]);
    expect(dato(item, "Superficie tratada")).toEqual(["1,5 ha", "2 ha"]);
    expect(dato(item, "Producto")).toEqual([
      "Cobre Nordox (nº de registro ES-00123)",
      "Azufre líquido (nº de registro ES-00456)",
    ]);
    expect(dato(item, "Cantidad")).toEqual(["2 kg", "1,5 L"]);
  });

  it("sin los datos opcionales no los inventa", async () => {
    await poner(tratamiento(), "sincronizado");
    render(<Cuaderno />);
    const item = await abrirDetalle("15/03/2026 · Mildiu");
    expect(dato(item, "Eficacia")).toEqual(["Sin valorar"]);
    expect(item.queryByText("Asesor")).toBeNull();
    expect(item.queryByText("Observaciones")).toBeNull();
    expect(item.queryByText("Semilla tratada con")).toBeNull();
  });

  it("sigue mostrando los elementos dados de baja (REQ-17)", async () => {
    await base.parcelas.put({ ...PARCELA, estado: "baja" });
    await poner(tratamiento(), "sincronizado");
    render(<Cuaderno />);
    const item = await abrirDetalle("15/03/2026 · Mildiu");
    expect(dato(item, "Parcela")).toEqual(["Parcela 1 · Viña Grande"]);
  });

  it("si un elemento no está en el dispositivo usa el número de orden del servidor o lo dice", async () => {
    await base.parcelas.clear();
    await base.personas.clear();
    const t = tratamiento();
    const parcelas = t.parcelas.map((linea) => ({ ...linea, numeroOrden: 7 })); // como las da el servidor
    await poner({ ...t, parcelas }, "sincronizado");
    render(<Cuaderno />);
    const item = await abrirDetalle("15/03/2026 · Mildiu");
    expect(dato(item, "Parcela")).toEqual(["Parcela 7"]);
    expect(dato(item, "Aplicador")).toEqual(["No disponible en este dispositivo"]);
  });

  it("se puede volver a cerrar", async () => {
    await poner(tratamiento(), "sincronizado");
    render(<Cuaderno />);
    const item = await abrirDetalle("15/03/2026 · Mildiu");
    await userEvent.click(item.getByRole("button", { name: "Ocultar el detalle" }));
    expect(item.queryByText("Aplicador")).toBeNull();
  });
});

describe("dosis por hectárea (REQ-23; R15)", () => {
  const linea = tratamiento().parcelas[0] as TratamientoNuevo["parcelas"][number];
  const MEZCLA: Partial<TratamientoNuevo> = {
    parcelas: [
      { ...linea, superficieTratada: 1.5 },
      { ...linea, parcelaId: "par-2", superficieTratada: 2 },
    ],
    productos: [
      { productoId: "pro-1", cantidad: 2, unidadMedida: "kg" },
      { productoId: "pro-2", cantidad: 1.5, unidadMedida: "L" },
    ],
  };

  it.each(["pendiente", "sincronizado", "rechazado"] as const)(
    "escenario 6: 2 kg en 3,5 ha son 0,57 kg/ha, también sin conexión (%s)",
    async (estado) => {
      await poner(tratamiento(), estado);
      render(<Cuaderno />);
      const item = await abrirDetalle("15/03/2026 · Mildiu");
      expect(dato(item, "Cantidad")).toEqual(["2 kg"]);
      expect(dato(item, "Dosis")).toEqual(["0,57 kg/ha"]);
    },
  );

  it("escenario 7: cada producto de la mezcla con la superficie tratada total", async () => {
    await poner(tratamiento(MEZCLA), "pendiente");
    render(<Cuaderno />);
    const item = await abrirDetalle("15/03/2026 · Mildiu");
    expect(dato(item, "Dosis")).toEqual(["0,57 kg/ha", "0,43 L/ha"]);
  });

  it("se calcula a partir de los datos: no usa una dosis guardada", async () => {
    const productos = [{ productoId: "pro-1", cantidad: 3.5, unidadMedida: "kg" as const, dosisPorHectarea: 9 }];
    await poner(tratamiento({ productos }), "sincronizado");
    render(<Cuaderno />);
    const item = await abrirDetalle("15/03/2026 · Mildiu");
    expect(dato(item, "Dosis")).toEqual(["1,00 kg/ha"]);
  });
});

describe("registros rechazados (REQ-06, escenarios 9 y 10; R16)", () => {
  const MOTIVO = "Esta parcela está de baja y no se puede usar en un tratamiento nuevo.";

  async function conRechazado() {
    const t = await poner(tratamiento({ problema: "Oídio" }), "rechazado");
    await encolarRechazada("crear_tratamiento", t, [{ campo: "parcelas.0.parcelaId", mensaje: MOTIVO }]);
    render(<Cuaderno />);
    return { t, item: await elemento("15/03/2026 · Oídio") };
  }

  it("escenario 9: muestran su motivo en lenguaje llano", async () => {
    const { item } = await conRechazado();
    expect(item.getByText(MOTIVO)).toBeTruthy();
  });

  it("escenario 10: se pueden corregir en el formulario", async () => {
    const { t, item } = await conRechazado();
    await userEvent.click(item.getByRole("link", { name: "Corregir" }));
    expect(window.location.pathname).toBe(`/tratamiento/${t.id}/corregir`);
  });

  it("escenario 10: descartar pide confirmación y lo borra del dispositivo", async () => {
    const { t, item } = await conRechazado();
    await userEvent.click(item.getByRole("button", { name: "Descartar" }));
    expect(item.getByText(/¿Descartar este registro\?/)).toBeTruthy();
    await userEvent.click(item.getByRole("button", { name: "Cancelar" }));
    expect(await base.tratamientos.get(t.id)).toBeDefined();

    await userEvent.click(item.getByRole("button", { name: "Descartar" }));
    await userEvent.click(item.getByRole("button", { name: "Sí, descartar" }));
    await waitFor(() => expect(screen.queryByText("15/03/2026 · Oídio")).toBeNull());
    expect(await base.tratamientos.count()).toBe(0);
    expect(await base.cola.count()).toBe(0);
  });

  it("los demás no se pueden corregir ni descartar", async () => {
    await poner(tratamiento(), "pendiente");
    await poner(tratamiento({ problema: "Polilla" }), "sincronizado");
    render(<Cuaderno />);
    await screen.findByText("15/03/2026 · Mildiu");
    expect(screen.queryByRole("link", { name: "Corregir" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Descartar" })).toBeNull();
  });
});

describe("completar la eficacia desde el detalle (REQ-93; historia 1, escenarios 12 y 13)", () => {
  it("escenario 12: un tratamiento enviado sin eficacia la anota sin conexión y queda pendiente de enviar", async () => {
    const t = tratamiento();
    await base.tratamientos.put({
      ...t,
      estadoSincronizacion: "sincronizado",
      parcelaIds: ["par-1"],
      productoIds: ["pro-1"],
      version: 1,
    });
    render(<Cuaderno />);
    const item = await abrirDetalle("15/03/2026 · Mildiu");
    await userEvent.selectOptions(item.getByLabelText("Eficacia del tratamiento"), "Buena");
    await userEvent.click(item.getByRole("button", { name: "Anotar la eficacia" }));

    await waitFor(async () =>
      expect(await base.cola.toArray()).toMatchObject([
        { tipo: "corregir_tratamiento", entidadId: t.id, versionBase: 1 },
      ]),
    );
    expect(await base.tratamientos.get(t.id)).toMatchObject({ eficacia: "buena", estadoSincronizacion: "pendiente" });
    await waitFor(() => expect(dato(item, "Eficacia")).toEqual(["Buena"]));
  });

  it("solo se ofrece en los enviados que aún no la tienen", async () => {
    await poner(tratamiento(), "pendiente");
    await poner(tratamiento({ problema: "Oídio", eficacia: "regular" }), "sincronizado");
    render(<Cuaderno />);
    for (const texto of ["15/03/2026 · Mildiu", "15/03/2026 · Oídio"]) {
      const item = await abrirDetalle(texto);
      expect(item.queryByRole("button", { name: "Anotar la eficacia" })).toBeNull();
    }
  });

  it("escenario 13: si se rechaza, muestra el motivo y se puede descartar", async () => {
    const MOTIVO = "Este tratamiento ya tiene la eficacia anotada desde otro dispositivo: no se ha sobrescrito.";
    const t = tratamiento({ problema: "Oídio" });
    await base.tratamientos.put({
      ...t,
      eficacia: "buena",
      estadoSincronizacion: "rechazado",
      parcelaIds: ["par-1"],
      productoIds: ["pro-1"],
      version: 1,
    });
    await base.cola.add({
      idOperacion: crypto.randomUUID(),
      tipo: "corregir_tratamiento",
      entidadId: t.id,
      versionBase: 1,
      cuerpo: { idOperacion: "x", versionBase: 1, eficacia: "buena" },
      creadaEn: "2026-03-15T10:00:00Z",
      intentos: 1,
      estado: "rechazada",
      errores: [{ campo: "", mensaje: MOTIVO }],
      codigoRechazo: 409,
    });
    render(<Cuaderno />);
    const item = await elemento("15/03/2026 · Oídio");
    expect(item.getByText(MOTIVO)).toBeTruthy();
    await userEvent.click(item.getByRole("button", { name: "Descartar" }));
    await userEvent.click(item.getByRole("button", { name: "Sí, descartar" }));

    await waitFor(async () => expect(await base.cola.count()).toBe(0));
    expect(await base.tratamientos.get(t.id)).toMatchObject({ eficacia: null, estadoSincronizacion: "sincronizado" });
  });
});

describe("avisos del cuaderno (REQ-80, REQ-87; historia 1, escenario 11; historia 2, escenarios 1, 2 y 7)", () => {
  const INFORMATIVO =
    "Este aviso es informativo y no es asesoramiento vinculante. Ante cualquier duda, prevalecen la etiqueta del " +
    "producto y el listado oficial.";
  const TEXTO_16 =
    "3. Cada explotación agraria mantendrá actualizado el registro de tratamientos fitosanitarios.\nSe conservará tres años.";
  const CITA = {
    norma: "RD 1311/2012",
    unidad: "artículo 16",
    apartado: "3",
    extracto: "Cada explotación agraria mantendrá actualizado el registro de tratamientos fitosanitarios",
    texto: TEXTO_16,
    fechaActualizacion: "2025-12-19",
    organismo: "Agencia Estatal Boletín Oficial del Estado",
    urlOficial: "https://www.boe.es/buscar/act.php?id=BOE-A-2012-11605",
  };
  const DOSIS: Esquemas["Aviso"] = {
    tipo: "dosis_superior",
    gravedad: "posible_incumplimiento",
    parcelaId: null,
    mensaje: "La dosis de «NORDOX 75 WG» (nº ES-00123) es de 3 kg/ha, mayor que la máxima autorizada (2 kg/ha).",
    queHacer: "Revisa la etiqueta del producto o consulta a tu asesor.",
    fechaListado: "2026-11-23",
    fuentes: [
      {
        tipo: "uso",
        numeroRegistro: "ES-00123",
        producto: "NORDOX 75 WG",
        estado: "Vigente",
        fechaListado: "2026-11-23",
        cultivo: "Vid",
        plaga: "Mildiu",
        dosisMin: 1.5,
        dosisMax: 2,
        unidadDosis: "Kg/ha",
        aplicaciones: "3",
        intervalo: "10 días",
        condicionamiento: "No aplicar con temperaturas superiores a 30 ºC.",
      },
    ],
  };
  const EFICACIA: Esquemas["Aviso"] = {
    tipo: "falta_eficacia",
    gravedad: "falta",
    parcelaId: null,
    mensaje: "Falta anotar la eficacia de este tratamiento. El plazo para hacerlo vence el 15/04/2026.",
    queHacer: "Anota si el tratamiento fue eficaz desde su detalle.",
    fechaListado: null,
    fuentes: [{ tipo: "norma", cita: CITA }],
  };
  const INTERVALO: Esquemas["Aviso"] = {
    ...DOSIS,
    tipo: "intervalo_menor",
    mensaje:
      "Entre dos aplicaciones de «NORDOX 75 WG» (nº ES-00123) en la parcela 1 han pasado 4 días; el mínimo es 10.",
    queHacer: "Espera el intervalo indicado en la etiqueta antes de volver a aplicarlo.",
  };
  const AL_ENVIARLO = "Los avisos de este tratamiento se mostrarán cuando se envíe.";

  /** Tres tratamientos enviados: con dos avisos, con uno y sin ninguno. */
  async function conAvisos() {
    const mildiu = await poner(tratamiento(), "sincronizado");
    const oidio = await poner(tratamiento({ problema: "Oídio", fecha: "2026-03-14" }), "sincronizado");
    await poner(tratamiento({ problema: "Polilla", fecha: "2026-03-13" }), "sincronizado");
    await base.avisos.bulkPut([
      { tratamientoId: mildiu.id, avisos: [DOSIS, EFICACIA] },
      { tratamientoId: oidio.id, avisos: [INTERVALO] },
    ]);
    render(<Cuaderno />);
    await screen.findByText("15/03/2026 · Mildiu");
    return within(screen.getByRole("region", { name: "Avisos de la explotación" }));
  }

  it("escenario 11: cada tratamiento dice cuántos avisos tiene, también sin conexión", async () => {
    await conAvisos();
    expect((await elemento("15/03/2026 · Mildiu")).getByText("2 avisos")).toBeTruthy();
    expect((await elemento("14/03/2026 · Oídio")).getByText("1 aviso")).toBeTruthy();
    expect((await elemento("13/03/2026 · Polilla")).queryByText(/aviso/)).toBeNull();
  });

  it("escenario 11: hay una lista con todos los avisos de la explotación, con su tratamiento", async () => {
    const lista = await conAvisos();
    expect(lista.getAllByRole("listitem").filter((li) => li.classList.contains("aviso"))).toHaveLength(3);
    for (const aviso of [DOSIS, EFICACIA, INTERVALO]) expect(lista.getByText(aviso.mensaje)).toBeTruthy();
    expect(lista.getByText("Tratamiento del 15/03/2026 · Mildiu")).toBeTruthy();
    expect(lista.getByText("Tratamiento del 14/03/2026 · Oídio")).toBeTruthy();
  });

  it("sin avisos no hay lista", async () => {
    await poner(tratamiento(), "sincronizado");
    render(<Cuaderno />);
    await screen.findByText("15/03/2026 · Mildiu");
    expect(screen.queryByRole("region", { name: "Avisos de la explotación" })).toBeNull();
  });

  it("los avisos se ven también en el detalle del tratamiento (REQ-80)", async () => {
    await conAvisos();
    const item = await abrirDetalle("15/03/2026 · Mildiu");
    expect(item.getByText(DOSIS.mensaje)).toBeTruthy();
    expect(item.getByText(EFICACIA.mensaje)).toBeTruthy();
    expect(item.queryByText(INTERVALO.mensaje)).toBeNull();
  });

  it("escenario 7: cada aviso con qué ocurre, qué hacer y el texto informativo", async () => {
    const lista = await conAvisos();
    for (const aviso of [DOSIS, EFICACIA, INTERVALO]) {
      const tarjeta = within(lista.getByText(aviso.mensaje).closest("li") as HTMLElement);
      expect(tarjeta.getByText(aviso.queHacer)).toBeTruthy();
      expect(tarjeta.getByText(INFORMATIVO)).toBeTruthy();
    }
  });

  it("escenario 7: un aviso de una parcela dice cuál es, en la lista y en el detalle (REQ-87)", async () => {
    const DE_PARCELA: Esquemas["Aviso"] = { ...INTERVALO, parcelaId: "par-1" };
    const t = await poner(tratamiento(), "sincronizado");
    await base.avisos.put({ tratamientoId: t.id, avisos: [DE_PARCELA, EFICACIA] });
    render(<Cuaderno />);
    await abrirDetalle("15/03/2026 · Mildiu");
    const tarjetas = screen.getAllByText(DE_PARCELA.mensaje).map((p) => within(p.closest("li") as HTMLElement));
    expect(tarjetas).toHaveLength(2);
    for (const tarjeta of tarjetas) expect(tarjeta.getByText("Parcela 1 · Viña Grande")).toBeTruthy();
    // El de la eficacia es de todo el tratamiento: no nombra ninguna parcela.
    for (const p of screen.getAllByText(EFICACIA.mensaje)) {
      expect(within(p.closest("li") as HTMLElement).queryByText(/^Parcela/)).toBeNull();
    }
  });

  it("escenario 1: la fuente de un uso es su fila del listado con todos sus campos y la fecha del listado", async () => {
    const lista = await conAvisos();
    const tarjeta = within(lista.getByText(DOSIS.mensaje).closest("li") as HTMLElement);
    await userEvent.click(tarjeta.getByRole("button", { name: "Ver la fuente" }));

    const fuente = tarjeta.getByRole("region", { name: "Uso autorizado en el listado del MAPA del 23/11/2026" });
    for (const texto of ["NORDOX 75 WG", "ES-00123", "Vigente", "Vid", "Mildiu", "1,5", "2 Kg/ha", "3", "10 días"]) {
      expect(fuente.textContent).toContain(texto);
    }
    expect(fuente.textContent).toContain("No aplicar con temperaturas superiores a 30 ºC.");
  });

  it("escenario 2: la fuente de una norma es el fragmento literal con su fecha y su enlace, como en la 002", async () => {
    const lista = await conAvisos();
    const tarjeta = within(lista.getByText(EFICACIA.mensaje).closest("li") as HTMLElement);
    await userEvent.click(tarjeta.getByRole("button", { name: "Ver la fuente" }));

    const cita = tarjeta.getByRole("region", { name: /RD 1311\/2012, artículo 16, apartado 3/ });
    expect(cita.querySelector("blockquote")?.textContent).toBe(TEXTO_16);
    expect(cita.querySelector("mark")?.textContent).toBe(CITA.extracto);
    expect(cita.textContent).toContain("19/12/2025");
    expect(cita.textContent).toContain(CITA.organismo);
    const enlace = within(cita).getByRole("link", { name: /texto oficial/i }) as HTMLAnchorElement;
    expect(enlace.href).toBe(CITA.urlOficial);
  });

  it("un tratamiento pendiente dice que sus avisos llegarán al enviarlo y no muestra los antiguos", async () => {
    const t = await poner(tratamiento(), "pendiente");
    await base.avisos.put({ tratamientoId: t.id, avisos: [EFICACIA] });
    render(<Cuaderno />);
    const item = await elemento("15/03/2026 · Mildiu");
    expect(item.getByText(AL_ENVIARLO)).toBeTruthy();
    expect(item.queryByText(/aviso$/)).toBeNull();
    expect(screen.queryByText(EFICACIA.mensaje)).toBeNull();
  });
});

describe("preguntar al asistente desde un aviso (REQ-88; historia 2, escenarios 3 y 6)", () => {
  const AVISO: Esquemas["Aviso"] = {
    tipo: "plaga_no_autorizada",
    gravedad: "posible_incumplimiento",
    parcelaId: "par-1",
    numeroRegistro: "ES-00123",
    mensaje: "«NORDOX 75 WG» (nº ES-00123) no figura autorizado contra esta plaga en el cultivo de esta parcela.",
    queHacer: "Revisa la etiqueta del producto o consulta a tu asesor.",
    fechaListado: "2026-11-23",
    fuentes: [],
  };
  const TEXTO_USO = "Producto: NORDOX 75 WG (nº ES-00123)\nCultivo: Vid\nPlaga: Mildiu de la vid";
  const RESPUESTA: Esquemas["Respuesta"] = {
    estado: "respondida",
    bloques: [
      { texto: "El listado solo lo autoriza contra ", citas: [] },
      { texto: "el mildiu de la vid", citas: [0] },
      { texto: ".", citas: [] },
    ],
    citas: [
      {
        norma: "Listado del MAPA",
        unidad: "uso autorizado de NORDOX 75 WG (nº ES-00123)",
        apartado: null,
        extracto: "Plaga: Mildiu de la vid",
        texto: TEXTO_USO,
        fechaActualizacion: "2026-11-23",
        organismo: "Ministerio de Agricultura, Pesca y Alimentación",
        urlOficial: "https://servicio.mapa.gob.es/regfiweb",
      },
    ],
    aviso: "Respuesta informativa: no sustituye al asesoramiento de un técnico.",
    restantes: 12,
  };
  const SERVICIO_EXTERNO = /servicio externo \(la API de Claude, de Anthropic\)/;

  let enviados: unknown[];
  let responder: () => Response | Promise<Response>;

  beforeEach(() => {
    enviados = [];
    responder = () => json(200, RESPUESTA);
    vi.stubGlobal(
      "fetch",
      vi.fn(async (url: string, opciones?: RequestInit) => {
        if (`${opciones?.method} ${url}` !== "POST /api/avisos/pregunta") throw new TypeError("Failed to fetch");
        enviados.push(JSON.parse(String(opciones?.body)));
        return responder();
      }),
    );
  });

  function json(estado: number, cuerpo: unknown) {
    return new Response(JSON.stringify(cuerpo), { status: estado, headers: { "Content-Type": "application/json" } });
  }

  /** La tarjeta del aviso en la lista de la explotación. */
  async function tarjeta() {
    const t = await poner(tratamiento(), "sincronizado");
    await base.avisos.put({ tratamientoId: t.id, avisos: [AVISO] });
    render(<Cuaderno />);
    const lista = within(await screen.findByRole("region", { name: "Avisos de la explotación" }));
    return { t, tarjeta: within(lista.getByText(AVISO.mensaje).closest("li") as HTMLElement) };
  }

  it("escenario 3: envía solo el aviso y muestra la respuesta con sus citas", async () => {
    const { t, tarjeta: aviso } = await tarjeta();
    expect(aviso.getByText(SERVICIO_EXTERNO)).toBeTruthy();
    await userEvent.click(aviso.getByRole("button", { name: "Preguntar al asistente" }));

    const respuesta = within(await aviso.findByRole("region", { name: "Respuesta" }));
    expect(respuesta.getByText("el mildiu de la vid")).toBeTruthy();
    expect(respuesta.getByText(RESPUESTA.aviso)).toBeTruthy();
    expect(enviados).toEqual([
      { tratamientoId: t.id, tipo: AVISO.tipo, parcelaId: "par-1", numeroRegistro: "ES-00123" },
    ]);
    await userEvent.click(respuesta.getByRole("button", { name: /Listado del MAPA, uso autorizado/ }));
    const cita = respuesta.getByRole("region", { name: /Listado del MAPA/ });
    expect(cita.querySelector("mark")?.textContent).toBe("Plaga: Mildiu de la vid");
    expect(cita.textContent).toContain("23/11/2026");
    expect(aviso.getByText(AVISO.mensaje)).toBeTruthy();
  });

  it("escenario 3: mientras espera lo dice y no deja preguntar otra vez", async () => {
    let contestar: (r: Response) => void = () => undefined;
    responder = () => new Promise<Response>((r) => (contestar = r));
    const { tarjeta: aviso } = await tarjeta();
    await userEvent.click(aviso.getByRole("button", { name: "Preguntar al asistente" }));
    expect((await aviso.findByRole("status")).textContent).toBe("Redactando la respuesta…");
    expect((aviso.getByRole("button", { name: "Preguntar al asistente" }) as HTMLButtonElement).disabled).toBe(true);
    contestar(json(200, RESPUESTA));
    await aviso.findByRole("region", { name: "Respuesta" });
    expect(enviados).toHaveLength(1);
  });

  it.each(["faltan_datos_listado", "producto_no_figura"] as const)(
    "REQ-88: en «%s» no se ofrece preguntar, porque su fuente no demuestra el motivo",
    async (tipo) => {
      const t = await poner(tratamiento(), "sincronizado");
      await base.avisos.put({ tratamientoId: t.id, avisos: [{ ...AVISO, tipo }] });
      render(<Cuaderno />);
      expect((await screen.findAllByText(AVISO.mensaje)).length).toBeGreaterThan(0);
      expect(screen.queryByRole("button", { name: "Preguntar al asistente" })).toBeNull();
      expect(screen.queryByText(SERVICIO_EXTERNO)).toBeNull();
    },
  );

  it("REQ-88: si solo responde a una parte, no dice que el resto no está en la normativa", async () => {
    responder = () => json(200, { ...RESPUESTA, estado: "parcial" });
    const { tarjeta: aviso } = await tarjeta();
    await userEvent.click(aviso.getByRole("button", { name: "Preguntar al asistente" }));
    const respuesta = await aviso.findByRole("region", { name: "Respuesta" });
    expect(respuesta.textContent).toContain("el resto no está en las fuentes de este aviso");
    expect(respuesta.textContent).not.toContain("normativa incluida");
  });

  it.each([
    ["sin conexión", () => Promise.reject(new TypeError("Failed to fetch")), /necesitan conexión/],
    ["el límite", () => json(429, { mensaje: "Has llegado al máximo.", disponibleEn: "2026-03-15T23:00:00Z" }),
      /Has llegado al máximo\. Podrás volver a preguntar desde el 16\/03\/2026 a las 0:00/],
    ["un fallo", () => json(503, { mensaje: "Ahora mismo no se puede." }), /Ahora mismo no se puede/],
    ["un aviso que ya no está", () => json(404, { mensaje: "Este aviso ya no está." }), /Este aviso ya no está/],
  ])("escenario 6: con %s lo explica y el aviso se sigue viendo", async (_caso, respuesta, mensaje) => {
    responder = respuesta as () => Response;
    const { tarjeta: aviso } = await tarjeta();
    await userEvent.click(aviso.getByRole("button", { name: "Preguntar al asistente" }));
    expect((await aviso.findByRole("alert")).textContent).toMatch(mensaje);
    expect(aviso.getByText(AVISO.mensaje)).toBeTruthy();
    expect(aviso.queryByRole("region", { name: "Respuesta" })).toBeNull();
    // Se puede volver a intentar.
    responder = () => json(200, RESPUESTA);
    await userEvent.click(aviso.getByRole("button", { name: "Preguntar al asistente" }));
    expect(await aviso.findByRole("region", { name: "Respuesta" })).toBeTruthy();
    expect(aviso.queryByRole("alert")).toBeNull();
  });
});

describe("productos rechazados (REQ-06, REQ-16; R16)", () => {
  const MALO = { id: "pro-9", nombreComercial: "Sin aceptar", numeroRegistro: "X" };

  async function conProductoRechazado() {
    await base.productos.put({ ...MALO, ...activa });
    await encolarRechazada("crear_producto", MALO, [{ campo: "numeroRegistro", mensaje: "No es válido." }]);
  }

  async function seccion() {
    return within(await screen.findByRole("region", { name: "Productos rechazados" }));
  }

  it("muestran su motivo y se corrigen con un formulario con sus datos", async () => {
    await conProductoRechazado();
    render(<Cuaderno />);
    const productos = await seccion();
    expect(productos.getByText(/Sin aceptar/)).toBeTruthy();
    expect(productos.getByText("No es válido.")).toBeTruthy();
    await userEvent.click(productos.getByRole("button", { name: "Corregir" }));
    expect(productos.getByLabelText("Nombre comercial")).toHaveProperty("value", "Sin aceptar");
    const registro = productos.getByLabelText("Número de registro");
    await userEvent.clear(registro);
    await userEvent.click(productos.getByRole("button", { name: "Guardar la corrección" }));
    expect(productos.getByText("Falta el número de registro.")).toBeTruthy();
    await userEvent.type(registro, "ES-00999");
    await userEvent.click(productos.getByRole("button", { name: "Guardar la corrección" }));

    await waitFor(() => expect(screen.queryByRole("region", { name: "Productos rechazados" })).toBeNull());
    expect(await base.cola.toArray()).toMatchObject([
      { entidadId: "pro-9", estado: "pendiente", cuerpo: { ...MALO, numeroRegistro: "ES-00999" } },
    ]);
    expect(await base.productos.get("pro-9")).toMatchObject({ numeroRegistro: "ES-00999" });
  });

  it("se descartan con confirmación", async () => {
    await conProductoRechazado();
    render(<Cuaderno />);
    const productos = await seccion();
    await userEvent.click(productos.getByRole("button", { name: "Descartar" }));
    await userEvent.click(productos.getByRole("button", { name: "Sí, descartar" }));
    await waitFor(() => expect(screen.queryByRole("region", { name: "Productos rechazados" })).toBeNull());
    expect(await base.productos.get("pro-9")).toBeUndefined();
  });

  it("si lo usa un tratamiento sin enviar explica qué hay que hacer antes", async () => {
    await conProductoRechazado();
    vi.spyOn(window.navigator, "onLine", "get").mockReturnValue(false);
    await guardarTratamiento(tratamiento({ productos: [{ productoId: "pro-9", cantidad: 1, unidadMedida: "kg" }] }));
    render(<Cuaderno />);
    const productos = await seccion();
    await userEvent.click(productos.getByRole("button", { name: "Descartar" }));
    await userEvent.click(productos.getByRole("button", { name: "Sí, descartar" }));
    expect(await productos.findByText(/lo usa un tratamiento sin enviar/)).toBeTruthy();
    expect(await base.productos.get("pro-9")).toBeDefined();
    vi.restoreAllMocks();
  });

  it("REQ-06: el tratamiento que espera al producto muestra el motivo, se puede corregir y descartar", async () => {
    await conProductoRechazado();
    vi.spyOn(window.navigator, "onLine", "get").mockReturnValue(false);
    const espera = tratamiento({ productos: [{ productoId: "pro-9", cantidad: 1, unidadMedida: "kg" }] });
    await guardarTratamiento(espera);
    await guardarTratamiento(tratamiento({ problema: "Polilla" }));
    render(<Cuaderno />);
    const item = await elemento("15/03/2026 · Mildiu");
    expect(item.getByText("Pendiente de sincronizar")).toBeTruthy();
    expect(item.getByText(/^Espera a un producto rechazado: «Sin aceptar»/)).toBeTruthy();
    expect(item.getByRole("link", { name: "Corregir" }).getAttribute("href")).toBe(`/tratamiento/${espera.id}/corregir`);
    // El otro pendiente no espera a nada.
    const otro = await elemento("15/03/2026 · Polilla");
    expect(otro.queryByText(/Espera a un producto/)).toBeNull();
    expect(otro.queryByRole("button", { name: "Descartar" })).toBeNull();

    await userEvent.click(item.getByRole("button", { name: "Descartar" }));
    await userEvent.click(item.getByRole("button", { name: "Sí, descartar" }));
    await waitFor(() => expect(screen.queryByText("15/03/2026 · Mildiu")).toBeNull());
    expect((await base.cola.toArray()).map((o) => o.tipo)).toEqual(["crear_producto", "crear_tratamiento"]);
    vi.restoreAllMocks();
  });

  it("sin productos rechazados no hay sección", async () => {
    render(<Cuaderno />);
    await screen.findByText("Aún no has registrado ningún tratamiento.");
    expect(screen.queryByRole("region", { name: "Productos rechazados" })).toBeNull();
  });
});
