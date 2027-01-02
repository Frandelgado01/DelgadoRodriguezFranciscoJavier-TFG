// @vitest-environment jsdom
// Pruebas de componentes del formulario de registro (T-41; REQ-01 a REQ-06 y REQ-16; research R3 y R16), con el
// cultivo, la plaga y el producto del listado de la 008 (T-209; REQ-91; historia 4; research R87) y los avisos
// antes de guardar (T-219; REQ-80 y REQ-87; research R84).
import "fake-indexeddb/auto";
import { cleanup, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { App } from "../../src/App";
import { dejarBorrador } from "../../src/borrador/pendiente";
import { abrirBase } from "../../src/db/base";
import type { BaseLocal } from "../../src/db/esquema";
import { Cuaderno } from "../../src/paginas/cuaderno/Cuaderno";
import { Tratamiento } from "../../src/paginas/tratamiento/Tratamiento";
import { parcelaVacia, productoVacio, valoresVacios } from "../../src/paginas/tratamiento/datos";
import { guardarSesion } from "../../src/sesion";
import { guardarProducto, guardarTratamiento, type TratamientoNuevo } from "../../src/sync/cola";
import { sincronizar } from "../../src/sync/vaciado";
import { vaciarDispositivo } from "../ayudas";

const CUENTA = { correo: "ana@example.com", explotacionId: "6d1f2a90-0000-4000-8000-000000000001" };
const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/;
const AHORA = new Date("2026-03-15T11:00:00Z");
const activa = { estado: "activa" as const, fechaBaja: null };

const PARCELA = {
  id: "par-1",
  numeroOrden: 1,
  nombre: "Viña Grande",
  superficie: 4.2,
  cultivoEspecie: "Vitis vinifera",
  cultivoVariedad: "Airén",
  ...activa,
};
const SIN_CULTIVO = {
  id: "par-2",
  numeroOrden: 2,
  nombre: null,
  superficie: 2,
  cultivoEspecie: null,
  cultivoVariedad: null,
  ...activa,
};
const DE_BAJA = { ...PARCELA, id: "par-3", numeroOrden: 3, nombre: "Vendida", estado: "baja" as const };
const APLICADOR = { id: "per-1", nombre: "Juan Pérez", tipo: "aplicador", numeroCarne: "CM-1", ...activa };
const ASESOR = { id: "per-2", nombre: "María López", tipo: "asesor", numeroCarne: "AS-1", ...activa };
const EQUIPO = { id: "equ-1", descripcion: "Pulverizador", numeroRoma: "ES13", ...activa };
const PRODUCTO = { id: "pro-1", nombreComercial: "Cobre Nordox", numeroRegistro: "ES-00123", ...activa };
const AZUFRE = { id: "pro-2", nombreComercial: "Azufre líquido", numeroRegistro: "ES-00456", ...activa };

// Catálogos del listado guardados en el dispositivo (datos de prueba con la forma de GET /catalogo/*).
const VID = "0101020700000000";
const VID_VINIFICACION = "0101020702000000";
const TRIGO = "0102010100000000";
const MILDIU = "8.48.5.3";
const OIDIO = "8.10.1";
const POLILLA = "6.2.4.22.14";
const CULTIVOS = [
  { codigo: VID, nombre: "Vid" },
  { codigo: VID_VINIFICACION, nombre: "Vid de vinificación" },
  { codigo: TRIGO, nombre: "Trigo blando" },
];
const PLAGAS = [
  { codigo: MILDIU, nombre: "Mildiu de la vid" },
  { codigo: OIDIO, nombre: "Oídio de la vid" },
  { codigo: POLILLA, nombre: "Polilla del racimo" },
];
const PRODUCTOS_LISTADO = [
  { numeroRegistro: "ES-00123", nombre: "NORDOX 75 WG", estado: "Vigente" },
  { numeroRegistro: "ES-00777", nombre: "COBRE ANTIGUO", estado: "Cancelado" },
];
// El cobre (ES-00123) está autorizado contra el mildiu en la vid, contra el oídio solo en la de vinificación y
// contra la polilla solo en el trigo.
const USOS = [
  { numeroRegistro: "ES-00123", codigoCultivo: VID, codigoPlaga: MILDIU },
  { numeroRegistro: "ES-00123", codigoCultivo: VID_VINIFICACION, codigoPlaga: OIDIO },
  { numeroRegistro: "ES-00123", codigoCultivo: TRIGO, codigoPlaga: POLILLA },
];

let base: BaseLocal;

const opciones = (etiqueta: string, indice = 0) =>
  [...(screen.getAllByLabelText(etiqueta)[indice] as HTMLSelectElement).options].map((o) => o.text);

async function abrir(id?: string) {
  render(<Tratamiento id={id} />);
  await screen.findByLabelText("Fecha");
}

async function escribir(etiqueta: string, texto: string, indice = 0) {
  const campo = screen.getAllByLabelText(etiqueta)[indice] as HTMLElement;
  await userEvent.clear(campo);
  await userEvent.type(campo, texto);
}

async function elegir(etiqueta: string, texto: string, indice = 0) {
  await userEvent.selectOptions(screen.getAllByLabelText(etiqueta)[indice] as HTMLElement, texto);
}

const pulsar = (nombre: string) => userEvent.click(screen.getByRole("button", { name: nombre }));

/** Escenario 1 de la historia 1, con el cultivo del listado (REQ-91). */
async function rellenar() {
  await elegir("Parcela", "Parcela 1 · Viña Grande");
  await elegir("Cultivo del listado", "Vid");
  await escribir("Superficie tratada (ha)", "3,5");
  await escribir("Plaga o problema a controlar", "Mildiu");
  await elegir("Aplicador", "Juan Pérez");
  await elegir("Producto", "Cobre Nordox (nº ES-00123)");
  await escribir("Cantidad", "2");
  await elegir("Equipo de aplicación", "Pulverizador (ROMA ES13)");
}

const enCola = () => base.cola.orderBy("orden").toArray();
const cuerpo = async () => (await enCola()).find((o) => o.tipo === "crear_tratamiento")?.cuerpo as TratamientoNuevo;

/** Texto del error junto a un campo. */
function errorDe(etiqueta: string, indice = 0): string {
  const campo = screen.getAllByLabelText(etiqueta)[indice];
  return (campo?.getAttribute("aria-describedby") ?? "")
    .split(" ")
    .map((id) => document.getElementById(id))
    .filter((nodo) => nodo?.getAttribute("role") === "alert")
    .map((nodo) => nodo?.textContent)
    .join("");
}

beforeEach(async () => {
  vi.useFakeTimers({ now: AHORA, toFake: ["Date"] });
  await vaciarDispositivo();
  vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch"))); // sin conexión
  await guardarSesion(CUENTA);
  base = abrirBase(CUENTA.explotacionId);
  await base.parcelas.bulkPut([SIN_CULTIVO, PARCELA, DE_BAJA]);
  await base.personas.bulkPut([APLICADOR, ASESOR]);
  await base.equipos.put(EQUIPO);
  await base.productos.bulkPut([PRODUCTO, AZUFRE]);
  await base.cultivosListado.bulkPut(CULTIVOS);
  await base.plagasListado.bulkPut(PLAGAS);
  await base.productosListado.bulkPut(PRODUCTOS_LISTADO);
  await base.usosExplotacion.bulkPut(USOS);
  window.history.replaceState(null, "", "/tratamiento/nuevo");
});

afterEach(async () => {
  cleanup();
  await sincronizar();
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

describe("registrar un tratamiento (REQ-01, REQ-06)", () => {
  it("escenario 1 sin conexión: guarda en el dispositivo, encola y vuelve al cuaderno", async () => {
    await abrir();
    expect(screen.getByLabelText("Fecha")).toHaveProperty("value", "2026-03-15");
    await rellenar();
    await pulsar("Guardar el tratamiento");

    await waitFor(() => expect(window.location.pathname).toBe("/"));
    const guardado = await cuerpo();
    expect(guardado).toEqual({
      id: guardado.id,
      registradoEn: AHORA.toISOString(),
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
          codigoCultivo: VID,
        },
      ],
      productos: [{ productoId: "pro-1", cantidad: 2, unidadMedida: "kg" }],
      eficacia: null,
      observaciones: null,
      codigoPlaga: null,
    });
    expect(guardado.id).toMatch(UUID);
    expect(await base.tratamientos.get(guardado.id)).toMatchObject({ estadoSincronizacion: "pendiente" });
  });

  it("guarda también los datos opcionales", async () => {
    await abrir();
    await rellenar();
    await escribir("Fecha", "2026-03-10");
    await elegir("Asesor (opcional)", "María López");
    await escribir("Producto de tratamiento de la semilla (opcional)", "Tebuconazol");
    await elegir("Eficacia (opcional)", "Regular");
    await escribir("Observaciones (opcional)", "Sin viento");
    await pulsar("Guardar el tratamiento");
    await waitFor(async () => expect(await enCola()).toHaveLength(1));
    expect(await cuerpo()).toMatchObject({
      fecha: "2026-03-10",
      asesorId: "per-2",
      eficacia: "regular",
      observaciones: "Sin viento",
    });
    expect((await cuerpo()).parcelas[0]?.productoSemilla).toBe("Tebuconazol");
  });

  it("la fecha propuesta es la de hoy en Madrid aunque en UTC sea ayer", async () => {
    vi.setSystemTime(new Date("2026-06-30T22:30:00Z"));
    await abrir();
    expect(screen.getByLabelText("Fecha")).toHaveProperty("value", "2026-07-01");
  });

  it("se llega desde el cuaderno y la página tiene su dirección", async () => {
    window.history.replaceState(null, "", "/");
    render(<App />);
    await userEvent.click(await screen.findByRole("link", { name: "Registrar un tratamiento" }));
    expect(window.location.pathname).toBe("/tratamiento/nuevo");
    expect(await screen.findByRole("heading", { level: 1, name: "Registrar un tratamiento" })).toBeTruthy();
  });
});

describe("listas sin conexión (REQ-01, REQ-06, REQ-17)", () => {
  it("ofrece solo los elementos activos, con las parcelas por su número de orden", async () => {
    await abrir();
    expect(opciones("Parcela")).toEqual(["Elige una parcela", "Parcela 1 · Viña Grande", "Parcela 2"]);
    expect(opciones("Aplicador")).toEqual(["Elige quién lo aplicó", "Juan Pérez"]);
    expect(opciones("Asesor (opcional)")).toEqual(["Sin asesor", "María López"]);
    expect(opciones("Equipo de aplicación")).toEqual(["Elige un equipo", "Pulverizador (ROMA ES13)"]);
    expect(opciones("Producto")).toEqual([
      "Elige un producto",
      "Azufre líquido (nº ES-00456)",
      "Cobre Nordox (nº ES-00123)",
    ]);
    expect(opciones("Unidad")).toEqual(["kg", "L"]);
    expect(opciones("Eficacia (opcional)")).toEqual(["Aún no la sé", "Buena", "Regular", "Mala"]);
  });

  it("si faltan parcelas, aplicadores o equipos lo dice y enlaza con los datos de la explotación", async () => {
    await base.equipos.clear();
    await abrir();
    expect(screen.getByText(/Antes de registrar un tratamiento/)).toBeTruthy();
    expect(screen.getByRole("link", { name: "Datos de la explotación" }).getAttribute("href")).toBe("/explotacion");
  });

  it("no pide la dosis por hectárea, que se calcula (REQ-23)", async () => {
    await abrir();
    expect(screen.queryByLabelText(/dosis/i)).toBeNull();
  });
});

describe("cultivo propuesto (REQ-05)", () => {
  it("al elegir la parcela propone su cultivo, que se puede cambiar", async () => {
    await abrir();
    await rellenar();
    expect(screen.getByLabelText("Especie")).toHaveProperty("value", "Vitis vinifera");
    expect(screen.getByLabelText("Variedad")).toHaveProperty("value", "Airén");
    await escribir("Variedad", "Tempranillo");
    await pulsar("Guardar el tratamiento");
    await waitFor(async () => expect(await enCola()).toHaveLength(1));
    expect((await cuerpo()).parcelas[0]).toMatchObject({ cultivoVariedad: "Tempranillo" });
  });

  it("al cambiar de parcela propone el cultivo de la nueva", async () => {
    await abrir();
    await elegir("Parcela", "Parcela 1 · Viña Grande");
    await elegir("Parcela", "Parcela 2");
    expect(screen.getByLabelText("Especie")).toHaveProperty("value", "");
  });
});

describe("varias parcelas y mezcla de productos (REQ-03, escenario 4)", () => {
  it("añade y quita parcelas y productos", async () => {
    await abrir();
    await rellenar();
    await pulsar("Añadir otra parcela");
    await elegir("Parcela", "Parcela 2", 1);
    await escribir("Superficie tratada (ha)", "1,25", 1);
    await escribir("Especie", "Triticum aestivum", 1);
    await escribir("Variedad", "Cabal", 1);
    await elegir("Cultivo del listado", "Trigo blando", 1);
    await pulsar("Añadir otro producto");
    await elegir("Producto", "Azufre líquido (nº ES-00456)", 1);
    await escribir("Cantidad", "1,5", 1);
    await elegir("Unidad", "L", 1);
    await pulsar("Añadir otro producto");
    await userEvent.click(screen.getAllByRole("button", { name: "Quitar este producto" })[2] as HTMLElement);
    await pulsar("Guardar el tratamiento");

    await waitFor(async () => expect(await enCola()).toHaveLength(1));
    const guardado = await cuerpo();
    expect(
      guardado.parcelas.map((p) => [p.parcelaId, p.superficieTratada, p.cultivoVariedad, p.codigoCultivo]),
    ).toEqual([
      ["par-1", 3.5, "Airén", VID],
      ["par-2", 1.25, "Cabal", TRIGO],
    ]);
    expect(guardado.productos).toEqual([
      { productoId: "pro-1", cantidad: 2, unidadMedida: "kg" },
      { productoId: "pro-2", cantidad: 1.5, unidadMedida: "L" },
    ]);
  });

  it("con una sola línea no se puede quitar", async () => {
    await abrir();
    expect(screen.queryByRole("button", { name: "Quitar esta parcela" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Quitar este producto" })).toBeNull();
  });
});

describe("avisos antes de guardar (REQ-02, REQ-04)", () => {
  it("escenario 2: señala junto a su campo cada dato que falta y no guarda", async () => {
    await abrir();
    await pulsar("Guardar el tratamiento");
    expect(await screen.findByText("Revisa los datos marcados.")).toBeTruthy();
    expect(errorDe("Parcela")).toBe("Elige la parcela.");
    expect(errorDe("Superficie tratada (ha)")).toBe("Falta la superficie tratada.");
    expect(errorDe("Especie")).toBe("Falta la especie del cultivo.");
    expect(errorDe("Cultivo del listado")).toBe("Elige el cultivo del listado.");
    expect(errorDe("Plaga o problema a controlar")).toBe("Falta la plaga o el problema que querías controlar.");
    expect(errorDe("Aplicador")).toBe("Falta quién aplicó el producto.");
    expect(errorDe("Producto")).toBe("Elige el producto.");
    expect(errorDe("Cantidad")).toBe("Falta la cantidad de producto.");
    expect(errorDe("Equipo de aplicación")).toBe("Falta el equipo de aplicación.");
    expect(await enCola()).toEqual([]);
    expect(await base.tratamientos.count()).toBe(0);
  });

  it("escenario 3: rechaza una superficie mayor que la de la parcela y dice la máxima", async () => {
    await abrir();
    await rellenar();
    await escribir("Superficie tratada (ha)", "5");
    await pulsar("Guardar el tratamiento");
    await waitFor(() =>
      expect(errorDe("Superficie tratada (ha)")).toBe(
        "La superficie tratada (5 ha) es mayor que la de la parcela (4,2 ha).",
      ),
    );
    expect(await enCola()).toEqual([]);

    await escribir("Superficie tratada (ha)", "4,2");
    await pulsar("Guardar el tratamiento");
    await waitFor(async () => expect(await enCola()).toHaveLength(1));
  });

  it("rechaza una fecha futura, una cantidad que no es un número y una superficie con 3 decimales", async () => {
    await abrir();
    await rellenar();
    await escribir("Fecha", "2026-03-16");
    await escribir("Cantidad", "dos");
    await escribir("Superficie tratada (ha)", "3,505");
    await pulsar("Guardar el tratamiento");
    await waitFor(() => expect(errorDe("Fecha")).toBe("La fecha no puede ser posterior a hoy."));
    expect(errorDe("Cantidad")).toBe("La cantidad tiene que ser un número.");
    expect(errorDe("Superficie tratada (ha)")).toMatch(/2 decimales/);
    expect(await enCola()).toEqual([]);
  });

  it("guardar dos veces seguidas no crea dos tratamientos", async () => {
    await abrir();
    await rellenar();
    await userEvent.dblClick(screen.getByRole("button", { name: "Guardar el tratamiento" }));
    await waitFor(() => expect(window.location.pathname).toBe("/"));
    expect(await enCola()).toHaveLength(1);
  });
});

describe("producto nuevo desde el formulario (REQ-16, REQ-06)", () => {
  async function abrirAlta() {
    await abrir();
    await rellenar();
    await pulsar("Dar de alta un producto nuevo");
    return within(screen.getByRole("group", { name: "Producto nuevo" }));
  }

  it("lo da de alta sin conexión ni salir del formulario, lo elige y lo encola antes", async () => {
    const alta = await abrirAlta();
    await userEvent.type(alta.getByLabelText("Nombre comercial"), "Mildiu Stop");
    await userEvent.type(alta.getByLabelText("Número de registro"), "ES-00999");
    await userEvent.click(alta.getByRole("button", { name: "Dar de alta" }));
    await waitFor(() => expect(opciones("Producto")).toContain("Mildiu Stop (nº ES-00999)"));
    const elegido = (await base.productos.toArray()).find((p) => p["nombreComercial"] === "Mildiu Stop");
    await waitFor(() => expect(screen.getByLabelText("Producto")).toHaveProperty("value", elegido?.id));
    // Lo demás sigue como estaba.
    expect(screen.getByLabelText("Plaga o problema a controlar")).toHaveProperty("value", "Mildiu");

    await pulsar("Guardar el tratamiento");
    await waitFor(async () => expect(await enCola()).toHaveLength(2));
    expect((await enCola()).map((o) => o.tipo)).toEqual(["crear_producto", "crear_tratamiento"]);
    expect((await cuerpo()).productos).toEqual([{ productoId: elegido?.id, cantidad: 2, unidadMedida: "kg" }]);
  });

  it("avisa si ya hay uno con el mismo número de registro y deja usar el que hay", async () => {
    const alta = await abrirAlta();
    await userEvent.type(alta.getByLabelText("Nombre comercial"), "Otro cobre");
    await userEvent.type(alta.getByLabelText("Número de registro"), " es-00456 ");
    await userEvent.click(alta.getByRole("button", { name: "Dar de alta" }));
    expect(await alta.findByText(/Ya tienes «Azufre líquido» con ese número de registro/)).toBeTruthy();
    expect(await enCola()).toEqual([]);

    await userEvent.click(alta.getByRole("button", { name: "Usar «Azufre líquido»" }));
    expect(screen.getByLabelText("Producto")).toHaveProperty("value", "pro-2");
    expect(screen.queryByRole("group", { name: "Producto nuevo" })).toBeNull();
    expect(await enCola()).toEqual([]);
  });

  it("si se insiste, lo da de alta igualmente", async () => {
    const alta = await abrirAlta();
    await userEvent.type(alta.getByLabelText("Nombre comercial"), "Otro azufre");
    await userEvent.type(alta.getByLabelText("Número de registro"), "ES-00456");
    await userEvent.click(alta.getByRole("button", { name: "Dar de alta" }));
    await userEvent.click(await alta.findByRole("button", { name: "Dar de alta igualmente" }));
    await waitFor(async () => expect(await enCola()).toMatchObject([{ tipo: "crear_producto" }]));
  });

  it("pide los dos datos y respeta su longitud", async () => {
    const alta = await abrirAlta();
    await userEvent.click(alta.getByRole("button", { name: "Dar de alta" }));
    expect(alta.getByText("Falta el nombre comercial.")).toBeTruthy();
    expect(alta.getByText("Falta el número de registro.")).toBeTruthy();
    await userEvent.type(alta.getByLabelText("Nombre comercial"), "Cobre");
    await userEvent.type(alta.getByLabelText("Número de registro"), "x".repeat(31));
    await userEvent.click(alta.getByRole("button", { name: "Dar de alta" }));
    expect(alta.getByText("Puede tener como mucho 30 caracteres.")).toBeTruthy();
    expect(await enCola()).toEqual([]);
  });
});

describe("cultivo y plaga del listado (REQ-91, REQ-06; historia 4)", () => {
  const plagas = () => opciones("Plaga del listado (opcional)");
  const grupos = () =>
    [...(screen.getByLabelText("Plaga del listado (opcional)") as HTMLSelectElement).querySelectorAll("optgroup")].map(
      (grupo) => [grupo.label, [...grupo.querySelectorAll("option")].map((o) => o.text)],
    );
  const tratamientoDe = (id: string, fecha: string, codigoCultivo: string) => ({
    id,
    fecha,
    registradoEn: `${fecha}T10:00:00.000Z`,
    estadoSincronizacion: "sincronizado" as const,
    parcelaIds: ["par-1"],
    productoIds: ["pro-1"],
    parcelas: [
      { parcelaId: "par-1", superficieTratada: 1, cultivoEspecie: "Vitis", cultivoVariedad: "Airén", codigoCultivo },
    ],
  });

  it("escenario 5: sin conexión ofrece los cultivos guardados en el dispositivo, por nombre", async () => {
    await abrir();
    expect(opciones("Cultivo del listado")).toEqual(["Elige el cultivo", "Trigo blando", "Vid", "Vid de vinificación"]);
  });

  it("escenario 1: cada parcela lleva su cultivo del listado sin perder la especie y la variedad", async () => {
    await abrir();
    await rellenar();
    await elegir("Cultivo del listado", "Vid de vinificación");
    expect(screen.getByLabelText("Especie")).toHaveProperty("value", "Vitis vinifera");
    expect(screen.getByLabelText("Variedad")).toHaveProperty("value", "Airén");
    await pulsar("Guardar el tratamiento");
    await waitFor(async () => expect(await enCola()).toHaveLength(1));
    expect((await cuerpo()).parcelas[0]).toMatchObject({
      cultivoEspecie: "Vitis vinifera",
      cultivoVariedad: "Airén",
      codigoCultivo: VID_VINIFICACION,
    });
  });

  it("escenario 1: al elegir la parcela propone el último cultivo del listado usado en ella", async () => {
    await base.tratamientos.bulkPut([
      tratamientoDe("t-antiguo", "2026-02-01", VID),
      tratamientoDe("t-reciente", "2026-03-01", VID_VINIFICACION),
    ]);
    await abrir();
    await elegir("Parcela", "Parcela 1 · Viña Grande");
    expect(screen.getByLabelText("Cultivo del listado")).toHaveProperty("value", VID_VINIFICACION);
    // En una parcela sin tratamientos no propone ninguno: hay que elegirlo.
    await elegir("Parcela", "Parcela 2");
    expect(screen.getByLabelText("Cultivo del listado")).toHaveProperty("value", "");
  });

  it("el cultivo del listado es obligatorio en cada parcela", async () => {
    await abrir();
    await rellenar();
    await elegir("Cultivo del listado", "Elige el cultivo");
    await pulsar("Guardar el tratamiento");
    await waitFor(() => expect(errorDe("Cultivo del listado")).toBe("Elige el cultivo del listado."));
    expect(await enCola()).toEqual([]);
  });

  it("escenario 2: pone primero las plagas autorizadas para el producto y el cultivo", async () => {
    await abrir();
    await rellenar();
    expect(grupos()).toEqual([
      ["Autorizadas para el producto y el cultivo", ["Mildiu de la vid"]],
      ["Resto del listado", ["Oídio de la vid", "Polilla del racimo"]],
    ]);
    // El uso de un cultivo más general vale para el concreto; el de uno más concreto no vale para el general.
    await elegir("Cultivo del listado", "Vid de vinificación");
    expect(grupos()).toEqual([
      ["Autorizadas para el producto y el cultivo", ["Mildiu de la vid", "Oídio de la vid"]],
      ["Resto del listado", ["Polilla del racimo"]],
    ]);
  });

  it("escenario 2 (T-236): una plaga general autorizada pone también entre las autorizadas las que contiene, sin conexión", async () => {
    // REQ-83: la misma jerarquía que las reglas. «Gramíneas anuales» (1.2.1.1) cubre «Vallico» (1.2.1.1.10), pero no
    // a su hermana «Ciperáceas anuales» (1.2.1.2) ni a la más general «Gramíneas» (1.2.1).
    await base.plagasListado.bulkPut([
      { codigo: "1.2.1", nombre: "Gramíneas" },
      { codigo: "1.2.1.1", nombre: "Gramíneas anuales" },
      { codigo: "1.2.1.1.10", nombre: "Vallico, Lolium rigidum" },
      { codigo: "1.2.1.2", nombre: "Ciperáceas anuales" },
    ]);
    await base.usosExplotacion.put({ numeroRegistro: "ES-00123", codigoCultivo: VID, codigoPlaga: "1.2.1.1" });
    await abrir();
    await rellenar();
    expect(grupos()).toEqual([
      ["Autorizadas para el producto y el cultivo", ["Gramíneas anuales", "Mildiu de la vid", "Vallico, Lolium rigidum"]],
      ["Resto del listado", ["Ciperáceas anuales", "Gramíneas", "Oídio de la vid", "Polilla del racimo"]],
    ]);
  });

  it("escenario 2: sin producto del listado elegido ofrece todas las plagas por nombre, y «otra» la primera", async () => {
    await abrir();
    expect(plagas()).toEqual([
      "Otra: escríbela en «Plaga o problema a controlar»",
      "Mildiu de la vid",
      "Oídio de la vid",
      "Polilla del racimo",
    ]);
    expect(grupos()).toEqual([]);
  });

  it("escenario 2: guarda el código de la plaga elegida y conserva el texto del problema", async () => {
    await abrir();
    await rellenar();
    await elegir("Plaga del listado (opcional)", "Mildiu de la vid");
    await pulsar("Guardar el tratamiento");
    await waitFor(async () => expect(await enCola()).toHaveLength(1));
    expect(await cuerpo()).toMatchObject({ codigoPlaga: MILDIU, problema: "Mildiu" });
  });

  it("escenario 2: con el problema vacío, elegir una plaga lo rellena con su nombre", async () => {
    await abrir();
    await elegir("Plaga del listado (opcional)", "Polilla del racimo");
    expect(screen.getByLabelText("Plaga o problema a controlar")).toHaveProperty("value", "Polilla del racimo");
  });

  it("escenario 2: con «otra» guarda el problema escrito y sin código de plaga", async () => {
    await abrir();
    await rellenar();
    await escribir("Plaga o problema a controlar", "Granizo");
    await elegir("Plaga del listado (opcional)", "Otra: escríbela en «Plaga o problema a controlar»");
    await pulsar("Guardar el tratamiento");
    await waitFor(async () => expect(await enCola()).toHaveLength(1));
    expect(await cuerpo()).toMatchObject({ codigoPlaga: null, problema: "Granizo" });
  });

  it("al corregir un rechazado recupera la plaga elegida", async () => {
    const datos = {
      id: "bbbbbbbb-0000-4000-8000-000000000001",
      registradoEn: "2026-03-01T10:00:00.000Z",
      fecha: "2026-03-01",
      problema: "Mildiu",
      aplicadorId: "per-1",
      asesorId: null,
      equipoId: "equ-1",
      parcelas: [
        {
          parcelaId: "par-1",
          superficieTratada: 1,
          cultivoEspecie: "Vitis",
          cultivoVariedad: "Airén",
          productoSemilla: null,
          codigoCultivo: VID,
        },
      ],
      productos: [{ productoId: "pro-1", cantidad: 1, unidadMedida: "kg" as const }],
      eficacia: null,
      observaciones: null,
      codigoPlaga: MILDIU,
    };
    await base.cola.add({
      idOperacion: crypto.randomUUID(),
      tipo: "crear_tratamiento",
      entidadId: datos.id,
      versionBase: null,
      cuerpo: datos,
      creadaEn: "2026-03-01T10:00:00Z",
      intentos: 1,
      estado: "rechazada",
      errores: [{ campo: "", mensaje: "Revísalo." }],
      codigoRechazo: 422,
    });
    await abrir(datos.id);
    expect(screen.getByLabelText("Plaga del listado (opcional)")).toHaveProperty("value", MILDIU);
  });
});

describe("producto nuevo con el listado (REQ-91, REQ-16; historia 4)", () => {
  async function abrirAlta() {
    await abrir();
    await pulsar("Dar de alta un producto nuevo");
    return within(screen.getByRole("group", { name: "Producto nuevo" }));
  }

  it("escenario 3: con un número del listado propone su nombre oficial y dice su estado", async () => {
    const alta = await abrirAlta();
    await userEvent.type(alta.getByLabelText("Número de registro"), "es-00777");
    expect(alta.getByLabelText("Nombre comercial")).toHaveProperty("value", "COBRE ANTIGUO");
    expect(alta.getByText("Figura en el listado del MAPA como «COBRE ANTIGUO». Estado: Cancelado.")).toBeTruthy();
    await userEvent.click(alta.getByRole("button", { name: "Dar de alta" }));
    await waitFor(async () =>
      expect(await enCola()).toMatchObject([
        { tipo: "crear_producto", cuerpo: { nombreComercial: "COBRE ANTIGUO", numeroRegistro: "es-00777" } },
      ]),
    );
  });

  it("escenario 3: no cambia el nombre que ya ha escrito el agricultor", async () => {
    const alta = await abrirAlta();
    await userEvent.type(alta.getByLabelText("Nombre comercial"), "Mi cobre");
    await userEvent.type(alta.getByLabelText("Número de registro"), "ES-00777");
    expect(alta.getByLabelText("Nombre comercial")).toHaveProperty("value", "Mi cobre");
    expect(alta.getByText(/Figura en el listado del MAPA como «COBRE ANTIGUO»/)).toBeTruthy();
  });

  it("escenario 4: con un número que no está en el listado lo dice y lo guarda igual", async () => {
    const alta = await abrirAlta();
    await userEvent.type(alta.getByLabelText("Nombre comercial"), "Mildiu Stop");
    await userEvent.type(alta.getByLabelText("Número de registro"), "ES-00999");
    expect(alta.getByText(/No figura en el listado del MAPA/)).toBeTruthy();
    await userEvent.click(alta.getByRole("button", { name: "Dar de alta" }));
    await waitFor(async () => expect(await enCola()).toMatchObject([{ tipo: "crear_producto" }]));
  });
});

describe("avisos antes de guardar (REQ-80, REQ-87; historia 1, escenarios 9 y 10; historia 2, escenario 7)", () => {
  const AVISO = {
    tipo: "dosis_superior",
    gravedad: "posible_incumplimiento",
    parcelaId: null,
    mensaje: "La dosis de «NORDOX 75 WG» (nº ES-00123) es de 3 kg/ha, mayor que la máxima autorizada (2 kg/ha).",
    queHacer: "Revisa la etiqueta del producto o consulta a tu asesor.",
    fechaListado: "2026-11-23",
    fuentes: [],
  };
  const INFORMATIVO =
    /es informativo y no es asesoramiento vinculante.*prevalecen la etiqueta del producto y el listado oficial/;
  const LLEGARAN = "Guardado en el dispositivo. Los avisos de este tratamiento se mostrarán cuando se envíe.";

  afterEach(() => vi.restoreAllMocks());

  /** API que responde a la comprobación del borrador; lo demás, sin conexión. */
  function comprobacion(respuesta: () => Response) {
    const enviados: unknown[] = [];
    vi.stubGlobal(
      "fetch",
      vi.fn(async (url: string, opciones: RequestInit) => {
        if (`${opciones.method} ${url}` !== "POST /api/avisos/comprobar") throw new TypeError("Failed to fetch");
        enviados.push(JSON.parse(String(opciones.body)));
        return respuesta();
      }),
    );
    return enviados;
  }
  const json = (estado: number, cuerpo: unknown) =>
    new Response(JSON.stringify(cuerpo), { status: estado, headers: { "Content-Type": "application/json" } });

  it("escenario 10: con conexión comprueba el borrador y muestra los avisos antes de guardar", async () => {
    const enviados = comprobacion(() => json(200, { avisos: [AVISO] }));
    await abrir();
    await rellenar();
    await pulsar("Guardar el tratamiento");

    const avisos = within(await screen.findByRole("region", { name: "Antes de guardar, revisa estos avisos" }));
    expect(avisos.getByText(AVISO.mensaje)).toBeTruthy();
    expect(avisos.getByText(AVISO.queHacer)).toBeTruthy();
    expect(avisos.getByText(INFORMATIVO)).toBeTruthy();
    expect(enviados).toMatchObject([{ parcelas: [{ parcelaId: "par-1", codigoCultivo: VID }] }]);
    expect(await enCola()).toEqual([]);
    expect(window.location.pathname).toBe("/tratamiento/nuevo");
  });

  it("escenario 7: antes de guardar, un aviso de una parcela dice cuál es (REQ-87)", async () => {
    comprobacion(() => json(200, { avisos: [{ ...AVISO, tipo: "cultivo_no_autorizado", parcelaId: "par-1" }] }));
    await abrir();
    await rellenar();
    await pulsar("Guardar el tratamiento");

    const avisos = within(await screen.findByRole("region", { name: "Antes de guardar, revisa estos avisos" }));
    expect(avisos.getByText("Parcela 1 · Viña Grande")).toBeTruthy();
  });

  it("escenario 10: «Corregir» vuelve al formulario sin guardar y con los datos", async () => {
    comprobacion(() => json(200, { avisos: [AVISO] }));
    await abrir();
    await rellenar();
    await pulsar("Guardar el tratamiento");
    await userEvent.click(await screen.findByRole("button", { name: "Corregir" }));

    expect(screen.queryByRole("region", { name: "Antes de guardar, revisa estos avisos" })).toBeNull();
    expect(screen.getByLabelText("Cantidad")).toHaveProperty("value", "2");
    expect(await enCola()).toEqual([]);
  });

  it("escenario 10: «Guardar igualmente» lo guarda igual que sin avisos", async () => {
    comprobacion(() => json(200, { avisos: [AVISO] }));
    await abrir();
    await rellenar();
    await pulsar("Guardar el tratamiento");
    await userEvent.click(await screen.findByRole("button", { name: "Guardar igualmente" }));

    await waitFor(() => expect(window.location.pathname).toBe("/"));
    expect(await enCola()).toMatchObject([{ tipo: "crear_tratamiento" }]);
  });

  it("sin avisos guarda directamente", async () => {
    const enviados = comprobacion(() => json(200, { avisos: [] }));
    await abrir();
    await rellenar();
    await pulsar("Guardar el tratamiento");

    await waitFor(() => expect(window.location.pathname).toBe("/"));
    expect(enviados).toHaveLength(1);
    expect(await enCola()).toHaveLength(1);
    render(<Cuaderno />);
    await screen.findByRole("heading", { level: 1, name: "Cuaderno" });
    expect(screen.queryByText(LLEGARAN)).toBeNull();
  });

  it("escenario 9: sin conexión no comprueba, guarda y dice que los avisos llegarán al enviarlo", async () => {
    const enviados = comprobacion(() => json(200, { avisos: [AVISO] }));
    vi.spyOn(window.navigator, "onLine", "get").mockReturnValue(false);
    await abrir();
    await rellenar();
    await pulsar("Guardar el tratamiento");

    await waitFor(() => expect(window.location.pathname).toBe("/"));
    expect(enviados).toEqual([]);
    expect(await enCola()).toHaveLength(1);
    cleanup();
    render(<Cuaderno />);
    expect(await screen.findByText(LLEGARAN)).toBeTruthy();
  });

  it.each([
    ["sin cobertura", () => Promise.reject(new TypeError("Failed to fetch"))],
    ["error del servidor", () => json(503, { mensaje: "No disponible" })],
  ])("si falla la comprobación (%s) guarda igual y lo dice", async (_caso, respuesta) => {
    comprobacion(respuesta as () => Response);
    await abrir();
    await rellenar();
    await pulsar("Guardar el tratamiento");

    await waitFor(() => expect(window.location.pathname).toBe("/"));
    expect(await enCola()).toHaveLength(1);
    cleanup();
    render(<Cuaderno />);
    expect(await screen.findByText(LLEGARAN)).toBeTruthy();
  });
});

describe("corregir un registro rechazado (REQ-06, escenario 10; R16)", () => {
  const RECHAZADO: TratamientoNuevo = {
    id: "aaaaaaaa-0000-4000-8000-000000000001",
    registradoEn: "2026-03-01T10:00:00.000Z",
    fecha: "2026-03-01",
    problema: "Oídio",
    aplicadorId: "per-1",
    asesorId: "per-2",
    equipoId: "equ-1",
    parcelas: [
      {
        parcelaId: "par-3",
        superficieTratada: 1.5,
        cultivoEspecie: "Vitis",
        cultivoVariedad: "Bobal",
        productoSemilla: "T",
        codigoCultivo: "0101020700000000",
      },
    ],
    productos: [{ productoId: "pro-2", cantidad: 1.5, unidadMedida: "L" }],
    eficacia: "buena",
    observaciones: "Con viento",
  };

  async function sembrar(errores: { campo: string; mensaje: string }[], codigoRechazo = 422, cambios = {}) {
    const datos = { ...RECHAZADO, ...cambios };
    await base.tratamientos.put({
      ...datos,
      estadoSincronizacion: "rechazado",
      parcelaIds: ["par-3"],
      productoIds: ["pro-2"],
    });
    await base.cola.add({
      idOperacion: crypto.randomUUID(),
      tipo: "crear_tratamiento",
      entidadId: datos.id,
      versionBase: null,
      cuerpo: datos,
      creadaEn: "2026-03-01T10:00:00Z",
      intentos: 1,
      estado: "rechazada",
      errores,
      codigoRechazo,
    });
  }
  async function sembrarProductoRechazado() {
    const malo = { id: "pro-9", nombreComercial: "Sin aceptar", numeroRegistro: "X" };
    await base.productos.put({ ...malo, ...activa });
    await base.cola.add({
      idOperacion: crypto.randomUUID(),
      tipo: "crear_producto",
      entidadId: malo.id,
      versionBase: null,
      cuerpo: malo,
      creadaEn: "2026-03-01T10:00:00Z",
      intentos: 1,
      estado: "rechazada",
      errores: [{ campo: "numeroRegistro", mensaje: "No es válido." }],
      codigoRechazo: 422,
    });
  }
  const DE_BAJA_ERROR = { campo: "parcelas.0.parcelaId", mensaje: "Esta parcela está de baja." };
  async function elegirViña() {
    await elegir("Parcela", "Parcela 1 · Viña Grande");
    await elegir("Cultivo del listado", "Vid");
  }

  it("abre el formulario con sus datos y los errores junto a su campo", async () => {
    await sembrar([DE_BAJA_ERROR]);
    await abrir(RECHAZADO.id);
    expect(screen.getByRole("heading", { level: 1, name: "Corregir el tratamiento" })).toBeTruthy();
    expect(screen.getByLabelText("Fecha")).toHaveProperty("value", "2026-03-01");
    expect(screen.getByLabelText("Plaga o problema a controlar")).toHaveProperty("value", "Oídio");
    expect(screen.getByLabelText("Superficie tratada (ha)")).toHaveProperty("value", "1,5");
    expect(screen.getByLabelText("Variedad")).toHaveProperty("value", "Bobal");
    expect(screen.getByLabelText("Cultivo del listado")).toHaveProperty("value", VID);
    expect(screen.getByLabelText("Aplicador")).toHaveProperty("value", "per-1");
    expect(screen.getByLabelText("Asesor (opcional)")).toHaveProperty("value", "per-2");
    expect(screen.getByLabelText("Producto")).toHaveProperty("value", "pro-2");
    expect(screen.getByLabelText("Cantidad")).toHaveProperty("value", "1,5");
    expect(screen.getByLabelText("Unidad")).toHaveProperty("value", "L");
    expect(screen.getByLabelText("Eficacia (opcional)")).toHaveProperty("value", "buena");
    expect(screen.getByLabelText("Observaciones (opcional)")).toHaveProperty("value", "Con viento");
    expect(errorDe("Parcela")).toBe("Esta parcela está de baja.");
    // La parcela de baja no se ofrece: hay que elegir otra.
    expect(screen.getByLabelText("Parcela")).toHaveProperty("value", "");
  });

  it("al guardarlo lo vuelve a encolar con el mismo id y conserva cuándo se anotó", async () => {
    await sembrar([DE_BAJA_ERROR]);
    await abrir(RECHAZADO.id);
    await elegirViña();
    await pulsar("Guardar la corrección");
    await waitFor(() => expect(window.location.pathname).toBe("/"));
    const [operacion] = await enCola();
    expect(operacion).toMatchObject({ estado: "pendiente", entidadId: RECHAZADO.id, errores: [] });
    expect(operacion?.cuerpo).toMatchObject({ id: RECHAZADO.id, registradoEn: RECHAZADO.registradoEn });
    expect((operacion?.cuerpo as TratamientoNuevo).parcelas[0]?.parcelaId).toBe("par-1");
    expect(await base.tratamientos.get(RECHAZADO.id)).toMatchObject({ estadoSincronizacion: "pendiente" });
  });

  it("no deja guardar sin cambiar el elemento que ya no está disponible", async () => {
    await sembrar([DE_BAJA_ERROR]);
    await abrir(RECHAZADO.id);
    await pulsar("Guardar la corrección");
    await waitFor(() => expect(errorDe("Parcela")).toBe("Elige la parcela."));
    expect(await enCola()).toMatchObject([{ estado: "rechazada" }]);
  });

  it("si el rechazo fue por el momento del registro, usa el de ahora", async () => {
    await sembrar([{ campo: "registradoEn", mensaje: "Revisa la hora." }], 422, { parcelas: [] });
    await abrir(RECHAZADO.id);
    expect(screen.getByText("Revisa la hora.")).toBeTruthy();
    await elegirViña();
    await escribir("Superficie tratada (ha)", "1");
    await pulsar("Guardar la corrección");
    await waitFor(async () => expect(await cuerpo()).toMatchObject({ registradoEn: AHORA.toISOString() }));
  });

  it("si la fecha corregida es posterior a cuando se anotó, usa el momento de ahora", async () => {
    await sembrar([DE_BAJA_ERROR]);
    await abrir(RECHAZADO.id);
    await elegirViña();
    await escribir("Fecha", "2026-03-10");
    await pulsar("Guardar la corrección");
    await waitFor(async () =>
      expect(await cuerpo()).toMatchObject({ fecha: "2026-03-10", registradoEn: AHORA.toISOString() }),
    );
  });

  it("muestra arriba el motivo que no es de un campo y, con un 409, guarda con un id nuevo", async () => {
    await sembrar([{ campo: "", mensaje: "Ya existe otro tratamiento con este identificador." }], 409);
    await abrir(RECHAZADO.id);
    expect(screen.getByText("Ya existe otro tratamiento con este identificador.")).toBeTruthy();
    await elegirViña();
    await pulsar("Guardar la corrección");
    await waitFor(async () => expect((await enCola())[0]?.estado).toBe("pendiente"));
    expect((await enCola())[0]?.entidadId).not.toBe(RECHAZADO.id);
  });

  it("REQ-06: abre también un pendiente que espera a un producto rechazado, para cambiar de producto", async () => {
    await sembrarProductoRechazado();
    const datos = { ...RECHAZADO, parcelas: RECHAZADO.parcelas.map((p) => ({ ...p, parcelaId: "par-1" })) };
    datos.productos = [{ productoId: "pro-9", cantidad: 1, unidadMedida: "kg" }];
    vi.spyOn(window.navigator, "onLine", "get").mockReturnValue(false);
    await guardarTratamiento(datos);
    await abrir(RECHAZADO.id);
    expect(screen.getByLabelText("Producto")).toHaveProperty("value", "pro-9");
    await elegir("Producto", "Cobre Nordox (nº ES-00123)");
    await pulsar("Guardar la corrección");
    await waitFor(() => expect(window.location.pathname).toBe("/"));
    const operacion = (await enCola()).find((o) => o.tipo === "crear_tratamiento");
    expect(operacion).toMatchObject({ entidadId: RECHAZADO.id, estado: "pendiente" });
    expect(await cuerpo()).toMatchObject({
      id: RECHAZADO.id,
      registradoEn: RECHAZADO.registradoEn,
      productos: [{ productoId: "pro-1" }],
    });
    vi.restoreAllMocks();
  });

  it("si ya no está rechazado lo dice y no muestra el formulario", async () => {
    render(<Tratamiento id="no-existe" />);
    expect(await screen.findByText(/ya no está rechazado/)).toBeTruthy();
    expect(screen.queryByLabelText("Fecha")).toBeNull();
  });

  it("se abre con su dirección", async () => {
    await sembrar([DE_BAJA_ERROR]);
    window.history.replaceState(null, "", `/tratamiento/${RECHAZADO.id}/corregir`);
    render(<App />);
    expect(await screen.findByRole("heading", { level: 1, name: "Corregir el tratamiento" })).toBeTruthy();
  });

  it("se puede usar un producto dado de alta sin conexión", async () => {
    await guardarProducto({ id: "pro-9", nombreComercial: "Recién dado de alta", numeroRegistro: "ES-9" });
    await sembrar([DE_BAJA_ERROR]);
    await abrir(RECHAZADO.id);
    expect(opciones("Producto")).toContain("Recién dado de alta (nº ES-9)");
  });
});

describe("borrador de una frase (T-311 de la 006; REQ-64, REQ-80; R64)", () => {
  const DE_LA_FRASE = { tipo: "de-la-frase" } as const;
  const sinEmparejar = (entendido: string) => ({ tipo: "sin-emparejar", entendido }) as const;

  /** Borrador como el que deja «Registrar con una frase»: sin aplicador ni superficie, que la frase no dice. */
  function borrador(conSegundoProducto = false) {
    const valores = valoresVacios();
    valores.fecha = "2026-03-14";
    valores.parcelas = [
      {
        ...parcelaVacia(),
        parcelaId: "par-1",
        cultivoEspecie: "Vitis vinifera",
        cultivoVariedad: "Airén",
        codigoCultivo: VID,
      },
    ];
    valores.productos = [{ ...productoVacio(), productoId: "pro-1", cantidad: "2", unidadMedida: "L" }];
    if (conSegundoProducto) valores.productos.push(productoVacio());
    valores.problema = "mildiu";
    valores.equipoId = "equ-1";
    dejarBorrador({
      valores,
      marcas: {
        fecha: DE_LA_FRASE,
        "parcelas.0.parcelaId": DE_LA_FRASE,
        "productos.0.productoId": DE_LA_FRASE,
        "productos.0.cantidad": DE_LA_FRASE,
        ...(conSegundoProducto ? { "productos.1.productoId": sinEmparejar("Mancozeb") } : {}),
        codigoPlaga: sinEmparejar("mildiu"),
        problema: DE_LA_FRASE,
        equipoId: DE_LA_FRASE,
      },
    });
  }

  /** Textos que describen un campo: su ayuda, su marca y su error. */
  function descripcionDe(etiqueta: string, indice = 0): string {
    const campo = screen.getAllByLabelText(etiqueta)[indice];
    return (campo?.getAttribute("aria-describedby") ?? "")
      .split(" ")
      .map((id) => document.getElementById(id)?.textContent ?? "")
      .join(" ");
  }

  afterEach(() => {
    dejarBorrador(null);
    vi.restoreAllMocks();
  });

  it("abre el formulario con los valores del borrador y sus marcas «De la frase» y «Has escrito: …»", async () => {
    borrador(true);
    await abrir();

    expect(screen.getByText(/Borrador preparado a partir de tu frase/)).toBeTruthy();
    expect(screen.getByLabelText("Fecha")).toHaveProperty("value", "2026-03-14");
    expect(screen.getByLabelText("Parcela")).toHaveProperty("value", "par-1");
    expect(screen.getAllByLabelText("Cantidad")[0]).toHaveProperty("value", "2");
    for (const campo of ["Fecha", "Parcela", "Cantidad", "Equipo de aplicación", "Plaga o problema a controlar"]) {
      expect(descripcionDe(campo)).toContain("De la frase");
    }
    expect(descripcionDe("Producto", 1)).toContain("Has escrito: «Mancozeb»");
    expect(descripcionDe("Plaga del listado (opcional)")).toContain("Has escrito: «mildiu»");
    // Lo no mencionado queda como en el formulario normal, sin marca.
    expect(screen.getByLabelText("Aplicador")).toHaveProperty("value", "");
    expect(screen.getByLabelText("Eficacia (opcional)")).toHaveProperty("value", "");
    expect(descripcionDe("Aplicador")).toBe("");
  });

  it("al cambiar un campo desaparece su marca y las demás siguen", async () => {
    borrador();
    await abrir();
    await escribir("Cantidad", "3");
    await elegir("Equipo de aplicación", "Pulverizador (ROMA ES13)");

    expect(descripcionDe("Cantidad")).not.toContain("De la frase");
    expect(descripcionDe("Equipo de aplicación")).not.toContain("De la frase");
    expect(descripcionDe("Fecha")).toContain("De la frase");
  });

  it("al elegir la plaga del listado desaparece «Has escrito»", async () => {
    borrador();
    await abrir();
    await elegir("Plaga del listado (opcional)", "Mildiu de la vid");
    expect(descripcionDe("Plaga del listado (opcional)")).not.toContain("Has escrito");
  });

  it("nada se guarda en el dispositivo hasta «Guardar»", async () => {
    borrador();
    await abrir();
    expect(await enCola()).toEqual([]);
    expect(await base.tratamientos.count()).toBe(0);
  });

  it("al guardar se aplican las validaciones de la 001 (REQ-02, REQ-04)", async () => {
    borrador();
    await abrir();
    await pulsar("Guardar el tratamiento");

    expect(errorDe("Aplicador")).not.toBe("");
    expect(errorDe("Superficie tratada (ha)")).not.toBe("");
    expect(await enCola()).toEqual([]);
  });

  it("y, con conexión, los avisos de la 008 antes de guardar (REQ-80)", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (url: string, opciones: RequestInit) => {
        if (`${opciones.method} ${url}` !== "POST /api/avisos/comprobar") throw new TypeError("Failed to fetch");
        return new Response(
          JSON.stringify({
            avisos: [
              {
                tipo: "dosis_superior",
                gravedad: "posible_incumplimiento",
                parcelaId: null,
                mensaje: "La dosis es mayor que la máxima autorizada.",
                queHacer: "Revisa la etiqueta del producto.",
                fechaListado: "2026-11-23",
                fuentes: [],
              },
            ],
          }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        );
      }),
    );
    borrador();
    await abrir();
    await elegir("Aplicador", "Juan Pérez");
    await escribir("Superficie tratada (ha)", "1");
    await pulsar("Guardar el tratamiento");

    expect(await screen.findByRole("region", { name: "Antes de guardar, revisa estos avisos" })).toBeTruthy();
    expect(await enCola()).toEqual([]);
  });

  it("el borrador se usa una sola vez: al volver a abrir el formulario, está vacío y con la fecha de hoy", async () => {
    borrador();
    await abrir();
    cleanup();
    await abrir();
    expect(screen.getByLabelText("Fecha")).toHaveProperty("value", "2026-03-15");
    expect(screen.queryByText(/Borrador preparado a partir de tu frase/)).toBeNull();
  });
});
