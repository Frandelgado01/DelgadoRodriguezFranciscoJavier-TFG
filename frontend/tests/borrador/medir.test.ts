// Medida de SC-601 y SC-602 sobre un borrador (T-313 de la 006; REQ-69; R68).
//
// SC-601: de los datos que la frase menciona y que se pueden emparejar (los campos con valor en el borrador esperado), cuántos
// quedan rellenados con el valor correcto. SC-602: de los campos rellenados, cuántos tienen el valor esperado; un campo rellenado
// que debía quedar vacío es un dato inventado o un «más parecido».
import { describe, expect, it } from "vitest";
import { parcelaVacia, productoVacio, valoresVacios, type Valores } from "../../src/paginas/tratamiento/datos";
import { medir, porcentaje, sumar, type Esperado } from "./medir";

const vacio: Esperado = {
  fecha: null,
  parcelas: [{ parcela: null, superficie: null }],
  productos: [{ producto: null, cantidad: null, unidad: null }],
  plaga: { codigo: null, problema: "" },
  equipo: null,
  marcados: [],
};

function borrador(cambios: Partial<Valores> = {}): Valores {
  return { ...valoresVacios(), fecha: "", ...cambios };
}

const completo: Esperado = {
  fecha: "2026-05-11",
  parcelas: [{ parcela: "P3", superficie: 4 }],
  productos: [{ producto: "DECIS", cantidad: 2.5, unidad: "L" }],
  plaga: { codigo: "6.2.2.3.3", problema: "Áfidos, pulgones, Aphididae" },
  equipo: "MOCHILA",
  marcados: [],
};

const rellenado = (): Valores =>
  borrador({
    fecha: "2026-05-11",
    parcelas: [{ ...parcelaVacia(), parcelaId: "P3", superficieTratada: "4" }],
    productos: [{ ...productoVacio(), productoId: "DECIS", cantidad: "2,5", unidadMedida: "L" }],
    codigoPlaga: "6.2.2.3.3",
    problema: "Áfidos, pulgones, Aphididae",
    equipoId: "MOCHILA",
  });

describe("REQ-69, SC-601 y SC-602: medida de un borrador", () => {
  it("un borrador igual al esperado acierta todos los datos mencionados y no inventa ninguno", () => {
    expect(medir(completo, rellenado())).toEqual({
      mencionados: 7,
      acertados: 7,
      rellenados: 7,
      correctos: 7,
      fallos: [],
      inventados: [],
    });
  });

  it("un campo esperado que queda vacío cuenta como fallo de SC-601, no de SC-602", () => {
    const valores = rellenado();
    valores.equipoId = "";
    valores.productos = valores.productos.map((l) => ({ ...l, cantidad: "" }));
    const medida = medir(completo, valores);
    expect(medida).toMatchObject({ mencionados: 7, acertados: 5, rellenados: 5, correctos: 5, inventados: [] });
    expect(medida.fallos).toEqual(["productos.0.cantidad", "equipoId"]);
  });

  it("un campo rellenado que debía quedar vacío es un dato inventado (SC-602)", () => {
    const valores = borrador({ equipoId: "MOCHILA", fecha: "2026-05-12" });
    expect(medir(vacio, valores)).toMatchObject({
      mencionados: 0,
      acertados: 0,
      rellenados: 2,
      correctos: 0,
      inventados: ["fecha", "equipoId"],
    });
  });

  it("un valor distinto del esperado es a la vez un fallo y un campo rellenado sin apoyo", () => {
    const valores = rellenado();
    valores.parcelas = valores.parcelas.map((l) => ({ ...l, parcelaId: "P5" }));
    const medida = medir(completo, valores);
    expect(medida.fallos).toEqual(["parcelas.0.parcelaId"]);
    expect(medida.inventados).toEqual(["parcelas.0.parcelaId"]);
    expect(medida).toMatchObject({ acertados: 6, correctos: 6, rellenados: 7 });
  });

  it("la cantidad se compara con su unidad, y 2,5 es igual a 2.5", () => {
    const valores = rellenado();
    valores.productos = valores.productos.map((l) => ({ ...l, unidadMedida: "kg" }));
    expect(medir(completo, valores).fallos).toEqual(["productos.0.cantidad"]);
  });

  it("la unidad por omisión del formulario no cuenta como rellenada si no hay cantidad", () => {
    expect(medir(vacio, borrador())).toMatchObject({ rellenados: 0, inventados: [] });
  });

  it("la plaga escrita sin código del listado cuenta como un campo con su texto", () => {
    const esperado: Esperado = { ...vacio, plaga: { codigo: null, problema: "polilla del racimo" } };
    expect(medir(esperado, borrador({ problema: "polilla del racimo" }))).toMatchObject({
      mencionados: 1,
      acertados: 1,
      rellenados: 1,
      correctos: 1,
    });
    expect(medir(esperado, borrador({ problema: "Polilla del racimo, Lobesia botrana", codigoPlaga: "6.2.4.22.14" })))
      .toMatchObject({ acertados: 0, inventados: ["plaga"] });
  });

  it("una línea de más con valor es inventada; una de menos deja sin rellenar lo esperado", () => {
    const esperado: Esperado = {
      ...vacio,
      parcelas: [
        { parcela: "P5", superficie: null },
        { parcela: "P6", superficie: null },
      ],
    };
    const una = borrador({ parcelas: [{ ...parcelaVacia(), parcelaId: "P5" }] });
    expect(medir(esperado, una)).toMatchObject({ mencionados: 2, acertados: 1, fallos: ["parcelas.1.parcelaId"] });
    const tres = borrador({
      parcelas: ["P5", "P6", "P8"].map((parcelaId) => ({ ...parcelaVacia(), parcelaId })),
    });
    expect(medir(esperado, tres).inventados).toEqual(["parcelas.2.parcelaId"]);
  });
});

describe("REQ-69: suma y porcentaje", () => {
  it("suma las medidas y da el porcentaje; sin datos que contar, el 100 %", () => {
    const total = sumar([medir(completo, rellenado()), medir(vacio, borrador({ equipoId: "MOCHILA" }))]);
    expect(total).toMatchObject({ mencionados: 7, acertados: 7, rellenados: 8, correctos: 7 });
    expect(porcentaje(total.acertados, total.mencionados)).toBe(100);
    expect(porcentaje(total.correctos, total.rellenados)).toBeCloseTo(87.5);
    expect(porcentaje(0, 0)).toBe(100);
  });
});
