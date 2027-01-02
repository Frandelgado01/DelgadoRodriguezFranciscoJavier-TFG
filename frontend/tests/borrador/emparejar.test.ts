// Emparejamiento de las menciones con el cuaderno (T-308 de la 006; REQ-63, REQ-65; R63).
//
// Función pura: recibe las menciones ya comprobadas por la API (R62) y los catálogos que usa el formulario
// (`leerCatalogos`), y devuelve los valores del formulario de la 001 con sus marcas: `de-la-frase` o `sin-emparejar` con
// lo que se entendió. Reglas deterministas, sin búsquedas aproximadas: nunca se propone el elemento más parecido.
import { describe, expect, it } from "vitest";
import type { Esquemas } from "../../src/api/cliente";
import { emparejar } from "../../src/borrador/emparejar";
import type { Catalogos, Equipo, Parcela, Producto } from "../../src/paginas/tratamiento/datos";
import exportacion from "../../../evaluacion/frases.json";

type Mencion = Esquemas["Mencion"];

const CEBADA = "0102030000000000";
const VID = "0101020700000000";
const AFIDOS = { codigo: "8.10", nombre: "Áfidos, pulgones, Aphididae" };
const LANIGERO = { codigo: "8.11", nombre: "Pulgón lanígero, Eriosoma lanigerum" };
const MILDIU = { codigo: "8.30.2.6", nombre: "Mildiu de la vid, Plasmopara viticola" };

function parcela(id: string, numeroOrden: number, nombre: string, especie: string, estado = "activa"): Parcela {
  return { id, numeroOrden, nombre, cultivoEspecie: especie, cultivoVariedad: "", estado } as unknown as Parcela;
}

function producto(id: string, nombreComercial: string, numeroRegistro: string, estado = "activa"): Producto {
  return { id, nombreComercial, numeroRegistro, estado } as unknown as Producto;
}

function equipo(id: string, descripcion: string, estado = "activa"): Equipo {
  return { id, descripcion, estado } as unknown as Equipo;
}

function catalogos(cambios: Partial<Catalogos> = {}): Catalogos {
  return {
    parcelas: [
      parcela("p3", 3, "La Hoya", "Cebada"),
      parcela("p7", 7, "Viña", "Vid"),
      parcela("p8", 8, "Viña", "Vid"),
      parcela("p9", 9, "Olivar", "Olivo", "baja"),
    ],
    aplicadores: [],
    asesores: [],
    equipos: [
      equipo("e1", "Atomizador"),
      equipo("e2", "Mochila"),
      equipo("e3", "Pulverizador hidráulico"),
      equipo("e4", "Nebulizador", "baja"),
    ],
    productos: [
      producto("decis", "DECIS EVO", "ES-00001"),
      producto("karate", "KARATE ZEON", "ES-00002"),
      producto("nordox", "NORDOX 75 WG", "ES-00003", "baja"),
    ],
    cultivosListado: [],
    plagasListado: [AFIDOS, LANIGERO, MILDIU],
    productosListado: new Map(),
    usos: [{ numeroRegistro: "ES-00001", codigoCultivo: CEBADA, codigoPlaga: AFIDOS.codigo }],
    ultimoCultivo: { p3: CEBADA, p7: VID, p8: VID },
    ...cambios,
  };
}

const m = (tipo: Mencion["tipo"], fragmento: string, datos: Partial<Mencion> = {}): Mencion => ({
  tipo,
  fragmento,
  ...datos,
});
const parcela3 = m("parcela", "la parcela 3", { texto: "3" });
const decis = m("producto", "Decis", { texto: "Decis" });
const DE_LA_FRASE = { tipo: "de-la-frase" };
const sinEmparejar = (entendido: string) => ({ tipo: "sin-emparejar", entendido });

describe("REQ-63, REQ-64: escenario 1 de la historia 1", () => {
  it("rellena y marca «De la frase» lo que se empareja; lo no mencionado queda como en el formulario normal", () => {
    const { valores, marcas } = emparejar(
      [
        m("fecha", "ayer", { fecha: "2026-12-21" }),
        m("producto", "2 litros de Decis", { texto: "Decis", cantidad: 2, unidad: "l" }),
        parcela3,
        m("plaga", "el pulgón", { texto: "pulgón" }),
        m("equipo", "el atomizador", { texto: "atomizador" }),
      ],
      catalogos(),
    );
    expect(valores.fecha).toBe("2026-12-21");
    expect(valores.parcelas).toEqual([
      expect.objectContaining({
        parcelaId: "p3",
        cultivoEspecie: "Cebada",
        codigoCultivo: CEBADA,
        superficieTratada: "",
      }),
    ]);
    expect(valores.productos).toEqual([
      expect.objectContaining({ productoId: "decis", cantidad: "2", unidadMedida: "L" }),
    ]);
    expect(valores.codigoPlaga).toBe(AFIDOS.codigo);
    expect(valores.problema).toBe(AFIDOS.nombre);
    expect(valores.equipoId).toBe("e1");
    expect([valores.aplicadorId, valores.asesorId, valores.eficacia, valores.observaciones]).toEqual(["", "", "", ""]);
    expect(marcas).toEqual({
      fecha: DE_LA_FRASE,
      "parcelas.0.parcelaId": DE_LA_FRASE,
      "productos.0.productoId": DE_LA_FRASE,
      "productos.0.cantidad": DE_LA_FRASE,
      codigoPlaga: DE_LA_FRASE,
      equipoId: DE_LA_FRASE,
    });
  });

  it("sin ninguna mención, el formulario normal sin fecha y sin marcas", () => {
    const { valores, marcas } = emparejar([], catalogos());
    expect(valores.fecha).toBe("");
    expect(valores.parcelas).toEqual([expect.objectContaining({ parcelaId: "" })]);
    expect(valores.productos).toEqual([expect.objectContaining({ productoId: "", cantidad: "", unidadMedida: "kg" })]);
    expect([valores.codigoPlaga, valores.problema, valores.equipoId]).toEqual(["", "", ""]);
    expect(marcas).toEqual({});
  });
});

describe("REQ-63: parcela por número de orden o nombre", () => {
  it.each(["3", "parcela 3", "la 3", "la parcela 3", "Parcela nº 3", "La Hoya", "la hoya", "Hoya"])("«%s» es la parcela 3", (texto) => {
    const { valores, marcas } = emparejar([m("parcela", texto, { texto })], catalogos());
    expect(valores.parcelas[0]?.parcelaId).toBe("p3");
    expect(marcas["parcelas.0.parcelaId"]).toEqual(DE_LA_FRASE);
  });

  it("con un nombre que tienen dos parcelas, no elige ninguna (escenario 4 de la guía)", () => {
    const { valores, marcas } = emparejar([m("parcela", "la de la Viña", { texto: "Viña" })], catalogos());
    expect(valores.parcelas[0]?.parcelaId).toBe("");
    expect(valores.parcelas[0]?.cultivoEspecie).toBe("");
    expect(marcas["parcelas.0.parcelaId"]).toEqual(sinEmparejar("Viña"));
  });

  it.each(["12", "la Hoyuela", "Hoy"])("«%s» no coincide con ninguna: vacía y marcada", (texto) => {
    const { valores, marcas } = emparejar([m("parcela", texto, { texto })], catalogos());
    expect(valores.parcelas[0]?.parcelaId).toBe("");
    expect(marcas["parcelas.0.parcelaId"]).toEqual(sinEmparejar(texto));
  });

  it("varias parcelas dan una línea cada una, con su cultivo; la misma dicha dos veces, una sola", () => {
    const { valores, marcas } = emparejar(
      [parcela3, m("parcela", "la 7", { texto: "7" }), m("parcela", "La Hoya", { texto: "La Hoya" })],
      catalogos(),
    );
    expect(valores.parcelas.map((linea) => [linea.parcelaId, linea.codigoCultivo])).toEqual([
      ["p3", CEBADA],
      ["p7", VID],
    ]);
    expect(marcas["parcelas.1.parcelaId"]).toEqual(DE_LA_FRASE);
  });
});

describe("REQ-63: producto por número de registro o palabras completas", () => {
  it.each(["Decis", "decis evo", "DECIS EVO", "Évo"])("«%s» es DECIS EVO", (texto) => {
    const { valores, marcas } = emparejar([m("producto", texto, { texto })], catalogos());
    expect(valores.productos[0]?.productoId).toBe("decis");
    expect(marcas["productos.0.productoId"]).toEqual(DE_LA_FRASE);
  });

  it.each(["ES-00002", "es-00002", "ES 00002"])("«%s» es el número de registro de KARATE ZEON", (texto) => {
    const { valores } = emparejar([m("producto", texto, { texto })], catalogos());
    expect(valores.productos[0]?.productoId).toBe("karate");
  });

  it.each(["Dec", "Decis Plus", "cobre", "00002"])("«%s» no es ningún producto: vacío y marcado (escenario 3)", (texto) => {
    const { valores, marcas } = emparejar([m("producto", texto, { texto }), parcela3], catalogos());
    expect(valores.productos[0]?.productoId).toBe("");
    expect(marcas["productos.0.productoId"]).toEqual(sinEmparejar(texto));
    expect(valores.parcelas[0]?.parcelaId).toBe("p3");
  });

  it("con dos productos que contienen la palabra, ninguno", () => {
    const c = catalogos();
    c.productos.push(producto("protech", "DECIS PROTECH", "ES-00004"));
    const { valores, marcas } = emparejar([decis], c);
    expect(valores.productos[0]?.productoId).toBe("");
    expect(marcas["productos.0.productoId"]).toEqual(sinEmparejar("Decis"));
  });

  it("una mezcla da una línea por producto", () => {
    const { valores } = emparejar(
      [
        m("producto", "2 litros de Decis", { texto: "Decis", cantidad: 2, unidad: "l" }),
        m("producto", "medio kilo de Karate", { texto: "Karate", cantidad: 0.5, unidad: "kg" }),
      ],
      catalogos(),
    );
    expect(valores.productos.map((linea) => [linea.productoId, linea.cantidad, linea.unidadMedida])).toEqual([
      ["decis", "2", "L"],
      ["karate", "0,5", "kg"],
    ]);
  });
});

describe("REQ-65: cantidad solo en kg o l", () => {
  it.each([
    [2.5, "l", "2,5", "L"],
    [3, "kg", "3", "kg"],
  ] as const)("%s %s → %s %s", (cantidad, unidad, esperada, unidadMedida) => {
    const { valores, marcas } = emparejar([m("producto", "Decis", { texto: "Decis", cantidad, unidad })], catalogos());
    expect(valores.productos[0]).toEqual(expect.objectContaining({ cantidad: esperada, unidadMedida }));
    expect(marcas["productos.0.cantidad"]).toEqual(DE_LA_FRASE);
  });

  it("en otra unidad la cantidad queda vacía y marcada con lo que se entendió (escenario 5)", () => {
    const { valores, marcas } = emparejar(
      [m("producto", "2 garrafas de Decis", { texto: "Decis", cantidad: 2, unidad: "otra" })],
      catalogos(),
    );
    expect(valores.productos[0]).toEqual(expect.objectContaining({ productoId: "decis", cantidad: "" }));
    expect(marcas["productos.0.cantidad"]).toEqual(sinEmparejar("2 garrafas de Decis"));
  });

  it("sin cantidad en la frase, vacía y sin marca", () => {
    const { valores, marcas } = emparejar([decis], catalogos());
    expect(valores.productos[0]?.cantidad).toBe("");
    expect(marcas["productos.0.cantidad"]).toBeUndefined();
  });
});

describe("REQ-65: superficie solo en ha y con una parcela", () => {
  const superficie = (cantidad: number, unidad: Mencion["unidad"], fragmento = `${cantidad} hectáreas`) =>
    m("superficie", fragmento, { cantidad, unidad });

  it("en ha y con una sola parcela emparejada, se rellena", () => {
    const { valores, marcas } = emparejar([parcela3, superficie(1.5, "ha")], catalogos());
    expect(valores.parcelas[0]?.superficieTratada).toBe("1,5");
    expect(marcas["parcelas.0.superficieTratada"]).toEqual(DE_LA_FRASE);
  });

  it("en otra unidad, vacía y marcada", () => {
    const { valores, marcas } = emparejar([parcela3, superficie(3, "otra", "3 fanegas")], catalogos());
    expect(valores.parcelas[0]?.superficieTratada).toBe("");
    expect(marcas["parcelas.0.superficieTratada"]).toEqual(sinEmparejar("3 fanegas"));
  });

  it("con dos parcelas, vacía y marcada en las dos", () => {
    const { valores, marcas } = emparejar(
      [parcela3, m("parcela", "la 7", { texto: "7" }), superficie(2, "ha", "2 ha")],
      catalogos(),
    );
    expect(valores.parcelas.map((linea) => linea.superficieTratada)).toEqual(["", ""]);
    expect(marcas["parcelas.0.superficieTratada"]).toEqual(sinEmparejar("2 ha"));
    expect(marcas["parcelas.1.superficieTratada"]).toEqual(sinEmparejar("2 ha"));
  });

  it("si la parcela no se ha emparejado, vacía y marcada", () => {
    const { valores, marcas } = emparejar([m("parcela", "Viña", { texto: "Viña" }), superficie(2, "ha", "2 ha")], catalogos());
    expect(valores.parcelas[0]?.superficieTratada).toBe("");
    expect(marcas["parcelas.0.superficieTratada"]).toEqual(sinEmparejar("2 ha"));
  });
});

describe("REQ-63, REQ-65: fecha", () => {
  it("varias fechas distintas: vacía y marcada con lo que se entendió", () => {
    const { valores, marcas } = emparejar(
      [m("fecha", "ayer", { fecha: "2026-12-21" }), m("fecha", "el lunes", { fecha: "2026-12-14" })],
      catalogos(),
    );
    expect(valores.fecha).toBe("");
    expect(marcas.fecha).toEqual(sinEmparejar("ayer, el lunes"));
  });

  it("la misma fecha dicha dos veces es una sola", () => {
    const { valores } = emparejar(
      [m("fecha", "ayer", { fecha: "2026-12-21" }), m("fecha", "el 21", { fecha: "2026-12-21" })],
      catalogos(),
    );
    expect(valores.fecha).toBe("2026-12-21");
  });
});

describe("REQ-63: equipo por palabras completas", () => {
  it.each([
    ["atomizador", "e1"],
    ["el pulverizador", "e3"], // sin el artículo inicial (corrección de T-309, 2027-01-02)
    ["pulverizador", "e3"],
    ["hidraulico", "e3"],
    ["pulveriza", ""],
  ])("«%s» → «%s»", (texto, esperado) => {
    const { valores, marcas } = emparejar([m("equipo", texto, { texto })], catalogos());
    expect(valores.equipoId).toBe(esperado);
    expect(marcas.equipoId).toEqual(esperado ? DE_LA_FRASE : sinEmparejar(texto));
  });

  it("dos equipos distintos: vacío y marcado", () => {
    const { valores, marcas } = emparejar(
      [m("equipo", "atomizador", { texto: "atomizador" }), m("equipo", "mochila", { texto: "mochila" })],
      catalogos(),
    );
    expect(valores.equipoId).toBe("");
    expect(marcas.equipoId).toEqual(sinEmparejar("atomizador, mochila"));
  });
});

describe("REQ-63: plaga (precisión 1)", () => {
  const pulgon = m("plaga", "el pulgón", { texto: "pulgón" });

  it("con un nombre igual al del catálogo se elige, aunque no haya producto", () => {
    const texto = "mildiu de la vid, plasmopara viticola";
    const { valores, marcas } = emparejar([m("plaga", texto, { texto })], catalogos());
    expect(valores.codigoPlaga).toBe(MILDIU.codigo);
    expect(marcas.codigoPlaga).toEqual(DE_LA_FRASE);
  });

  it.each(["pulgón", "pulgones", "Áfidos"])(
    "«%s» con DECIS EVO en cebada es la única autorizada que lo contiene, con singular y plural",
    (texto) => {
      const { valores } = emparejar([parcela3, decis, m("plaga", texto, { texto })], catalogos());
      expect(valores.codigoPlaga).toBe(AFIDOS.codigo);
      expect(valores.problema).toBe(AFIDOS.nombre);
    },
  );

  it("«mildiu» sin producto: queda el texto, sin plaga del listado y marcada", () => {
    const { valores, marcas } = emparejar([m("plaga", "el mildiu", { texto: "mildiu" })], catalogos());
    expect(valores.codigoPlaga).toBe("");
    expect(valores.problema).toBe("mildiu");
    expect(marcas.codigoPlaga).toEqual(sinEmparejar("mildiu"));
    expect(marcas.problema).toEqual(DE_LA_FRASE);
  });

  it("«pulgón» sin producto no se busca entre todas las plagas (el pulgón lanígero no cuenta)", () => {
    const { valores, marcas } = emparejar([parcela3, pulgon], catalogos());
    expect([valores.codigoPlaga, valores.problema]).toEqual(["", "pulgón"]);
    expect(marcas.codigoPlaga).toEqual(sinEmparejar("pulgón"));
  });

  it("con dos autorizadas que lo contienen, ninguna", () => {
    const c = catalogos();
    c.usos.push({ numeroRegistro: "ES-00001", codigoCultivo: CEBADA, codigoPlaga: LANIGERO.codigo });
    const { valores, marcas } = emparejar([parcela3, decis, pulgon], c);
    expect([valores.codigoPlaga, valores.problema]).toEqual(["", "pulgón"]);
    expect(marcas.codigoPlaga).toEqual(sinEmparejar("pulgón"));
  });

  it("en otro cultivo no está autorizada: queda el texto", () => {
    const { valores } = emparejar([m("parcela", "la 7", { texto: "7" }), decis, pulgon], catalogos());
    expect(valores.codigoPlaga).toBe("");
  });

  it("«pulg» no es una palabra completa", () => {
    const { valores } = emparejar([parcela3, decis, m("plaga", "pulg", { texto: "pulg" })], catalogos());
    expect(valores.codigoPlaga).toBe("");
  });
});

describe("REQ-17, REQ-63: los elementos de baja no cuentan", () => {
  it("ni la parcela, ni el producto, ni el equipo", () => {
    const { valores, marcas } = emparejar(
      [
        m("parcela", "la 9", { texto: "9" }),
        m("producto", "Nordox", { texto: "Nordox" }),
        m("equipo", "nebulizador", { texto: "nebulizador" }),
      ],
      catalogos(),
    );
    expect([valores.parcelas[0]?.parcelaId, valores.productos[0]?.productoId, valores.equipoId]).toEqual(["", "", ""]);
    expect(marcas["parcelas.0.parcelaId"]).toEqual(sinEmparejar("9"));
    expect(marcas["productos.0.productoId"]).toEqual(sinEmparejar("Nordox"));
    expect(marcas.equipoId).toEqual(sinEmparejar("nebulizador"));
  });
});

describe("REQ-63: plaga general entre varias autorizadas (corrección de T-309, 2026-12-30)", () => {
  // Códigos y nombres del listado del 18/12/2026, con los usos reales de DECIS EVO y KARATE ZEON.
  const CEBADA_LISTADO = "0102020200000000";
  const VINIFICACION = "0101020702000000";
  const plagas = [
    { codigo: "6.2.2.1", nombre: "Chinches, heterópteros" },
    { codigo: "6.2.2.1.1.2", nombre: "Chinche del avellano, Gonocerus acuteangulatus" },
    { codigo: "6.2.2.1.3.2", nombre: "Chinche verde, pudenta, Nezara viridula" },
    { codigo: "6.2.2.3.3", nombre: "Áfidos, pulgones, Aphididae" },
    { codigo: "6.2.2.3.3.4", nombre: "Pulgón negro de las habas, Aphis fabae" },
    { codigo: "6.2.2.3.3.13", nombre: "Pulgón verde del ciruelo, Brachycaudus helichrysi" },
    { codigo: "6.2.2.3.3.34", nombre: "Pulgón negro, Myzus cerasi" },
    { codigo: "6.2.2.3.3.37", nombre: "Pulgón verde, Myzus persicae" },
    { codigo: "6.2.4.22.10", nombre: "Polilla de la vid, Eupoecilia ambiguella" },
    { codigo: "6.2.4.22.14", nombre: "Polilla del racimo, Lobesia botrana" },
  ];
  const uso = (numeroRegistro: string, codigoCultivo: string, codigoPlaga: string) => ({
    numeroRegistro,
    codigoCultivo,
    codigoPlaga,
  });
  const real = () =>
    catalogos({
      parcelas: [parcela("p3", 3, "La Hoya", "Cebada"), parcela("p5", 5, "Viña del Cerro", "Vid")],
      productos: [producto("decis", "DECIS EVO", "25838"), producto("karate", "KARATE ZEON", "22398")],
      plagasListado: plagas,
      usos: [
        uso("25838", CEBADA_LISTADO, "6.2.2.1"),
        uso("25838", CEBADA_LISTADO, "6.2.2.3.3"),
        uso("22398", CEBADA_LISTADO, "6.2.2.1"),
        uso("25838", VINIFICACION, "6.2.4.22.10"),
        uso("25838", VINIFICACION, "6.2.4.22.14"),
      ],
      ultimoCultivo: { p3: CEBADA_LISTADO, p5: VINIFICACION },
    });
  const plagaDe = (parcelaTexto: string, productoTexto: string, plagaTexto: string) =>
    emparejar(
      [
        m("parcela", parcelaTexto, { texto: parcelaTexto }),
        m("producto", productoTexto, { texto: productoTexto }),
        m("plaga", plagaTexto, { texto: plagaTexto }),
      ],
      real(),
    );

  it.each([
    ["3", "Decis", "pulgón", "6.2.2.3.3", "Áfidos, pulgones, Aphididae"],
    ["3", "Decis", "pulgones", "6.2.2.3.3", "Áfidos, pulgones, Aphididae"],
    ["3", "Karate", "chinches", "6.2.2.1", "Chinches, heterópteros"],
    ["3", "Decis", "chinche", "6.2.2.1", "Chinches, heterópteros"],
  ])("en la %s con %s, «%s» → la que contiene a las demás (%s)", (p, producto, texto, codigo, nombre) => {
    const { valores, marcas } = plagaDe(p, producto, texto);
    expect([valores.codigoPlaga, valores.problema]).toEqual([codigo, nombre]);
    expect(marcas.codigoPlaga).toEqual(DE_LA_FRASE);
  });

  it.each([
    ["3", "Decis", "pulgón negro"],
    ["3", "Decis", "pulgón verde"],
    ["5", "Decis", "polilla"],
  ])("en la %s con %s, «%s»: ninguna contiene a las demás y queda el texto marcado", (p, producto, texto) => {
    const { valores, marcas } = plagaDe(p, producto, texto);
    expect([valores.codigoPlaga, valores.problema]).toEqual(["", texto]);
    expect(marcas.codigoPlaga).toEqual(sinEmparejar(texto));
  });
});

describe("REQ-65: fecha futura o no reconocida (corrección de T-309, 2026-12-30)", () => {
  it("una mención de fecha sin fecha deja la fecha vacía y marcada con su fragmento", () => {
    const { valores, marcas } = emparejar([m("fecha", "mañana"), parcela3], catalogos());
    expect(valores.fecha).toBe("");
    expect(marcas.fecha).toEqual(sinEmparejar("mañana"));
    expect(valores.parcelas[0]?.parcelaId).toBe("p3");
  });

  it("con una fecha válida y otra no válida, también vacía y marcada", () => {
    const { valores, marcas } = emparejar(
      [m("fecha", "ayer", { fecha: "2026-12-21" }), m("fecha", "mañana")],
      catalogos(),
    );
    expect(valores.fecha).toBe("");
    expect(marcas.fecha).toEqual(sinEmparejar("ayer, mañana"));
  });

  it("con fecha null, igual que sin el campo", () => {
    const { valores, marcas } = emparejar([m("fecha", "el día de San Isidro", { fecha: null })], catalogos());
    expect(valores.fecha).toBe("");
    expect(marcas.fecha).toEqual(sinEmparejar("el día de San Isidro"));
  });
});

describe("REQ-65: una cantidad descartada no desaparece sin avisar (corrección de la unidad y los envases)", () => {
  it("un producto con la unidad «otra» y sin cantidad deja la cantidad vacía y marcada", () => {
    const fragmento = "2 garrafas de 5 litros de Karate";
    const { valores, marcas } = emparejar(
      [m("producto", fragmento, { texto: "Karate", unidad: "otra" })],
      catalogos(),
    );
    expect(valores.productos[0]).toEqual(expect.objectContaining({ productoId: "karate", cantidad: "" }));
    expect(marcas["productos.0.cantidad"]).toEqual(sinEmparejar(fragmento));
  });

  it("una superficie con la unidad «otra» y sin cantidad, vacía y marcada", () => {
    const { valores, marcas } = emparejar([parcela3, m("superficie", "unas hectáreas", { unidad: "otra" })], catalogos());
    expect(valores.parcelas[0]?.superficieTratada).toBe("");
    expect(marcas["parcelas.0.superficieTratada"]).toEqual(sinEmparejar("unas hectáreas"));
  });

  it("un producto sin cantidad ni unidad sigue sin marca en la cantidad", () => {
    const { marcas } = emparejar([decis], catalogos());
    expect(marcas["productos.0.cantidad"]).toBeUndefined();
  });
});

describe("R63, corrección de T-309 (2027-01-02): un artículo inicial no impide emparejar", () => {
  const equipoDe = (texto: string, c = catalogos()) => emparejar([m("equipo", texto, { texto })], c);
  const parcelaDe = (texto: string, c = catalogos()) => emparejar([m("parcela", texto, { texto })], c);
  const productoDe = (texto: string) => emparejar([m("producto", texto, { texto })], catalogos());

  it("equipo: «la mochila» y «el atomizador» encuentran el suyo; «Has escrito» conserva el artículo si no hay ninguno", () => {
    expect(equipoDe("la mochila").valores.equipoId).toBe("e2");
    expect(equipoDe("la mochila").marcas.equipoId).toEqual(DE_LA_FRASE);
    expect(equipoDe("el atomizador").valores.equipoId).toBe("e1");
    expect(equipoDe("el pulverizador").valores.equipoId).toBe("e3");
    const { valores, marcas } = equipoDe("la moch");
    expect(valores.equipoId).toBe("");
    expect(marcas.equipoId).toEqual(sinEmparejar("la moch"));
  });

  it("producto: «el Decis» y «un Karate Zeon» encuentran el suyo; «Desis» y «la Dec» no", () => {
    expect(productoDe("el Decis").valores.productos[0]?.productoId).toBe("decis");
    expect(productoDe("un Karate Zeon").valores.productos[0]?.productoId).toBe("karate");
    expect(productoDe("Desis").valores.productos[0]?.productoId).toBe("");
    const { valores, marcas } = productoDe("la Dec");
    expect(valores.productos[0]?.productoId).toBe("");
    expect(marcas["productos.0.productoId"]).toEqual(sinEmparejar("la Dec"));
  });

  it("plaga: se quita el artículo al buscar el nombre igual y por palabras completas; el texto sin emparejar lo conserva", () => {
    const metcalfa = { codigo: "9.1", nombre: "Metcalfa pruinosa" };
    const c = catalogos({ plagasListado: [AFIDOS, LANIGERO, MILDIU, metcalfa] });
    const igual = emparejar([m("plaga", "la metcalfa pruinosa", { texto: "la metcalfa pruinosa" })], c);
    expect(igual.valores.codigoPlaga).toBe("9.1");
    const autorizada = emparejar(
      [decis, parcela3, m("plaga", "los áfidos", { texto: "los áfidos" })],
      catalogos(),
    );
    expect(autorizada.valores.codigoPlaga).toBe(AFIDOS.codigo);
    const sin = emparejar([m("plaga", "el pulgón negro", { texto: "el pulgón negro" })], catalogos());
    expect(sin.valores).toMatchObject({ codigoPlaga: "", problema: "el pulgón negro" });
    expect(sin.marcas.codigoPlaga).toEqual(sinEmparejar("el pulgón negro"));
  });

  it("parcela por nombre: se quita el artículo de lo dicho y del nombre («el Olivar», «la Hoya», «Hoya»)", () => {
    const c = catalogos({
      parcelas: [parcela("p3", 3, "La Hoya", "Cebada"), parcela("p8", 8, "Olivar", "Olivo")],
    });
    expect(parcelaDe("el Olivar", c).valores.parcelas[0]?.parcelaId).toBe("p8");
    expect(parcelaDe("la Hoya", c).valores.parcelas[0]?.parcelaId).toBe("p3");
    expect(parcelaDe("Hoya", c).valores.parcelas[0]?.parcelaId).toBe("p3");
    expect(parcelaDe("La Hoya", c).marcas["parcelas.0.parcelaId"]).toEqual(DE_LA_FRASE);
  });

  it("parcela: con «Hoya» y «La Hoya» activas, «la Hoya» queda vacía y marcada con lo dicho", () => {
    const c = catalogos({
      parcelas: [parcela("p3", 3, "La Hoya", "Cebada"), parcela("p4", 4, "Hoya", "Cebada")],
    });
    const { valores, marcas } = parcelaDe("la Hoya", c);
    expect(valores.parcelas[0]?.parcelaId).toBe("");
    expect(marcas["parcelas.0.parcelaId"]).toEqual(sinEmparejar("la Hoya"));
  });

  it("parcela: «las dos viñas» y «la viña» siguen sin coincidir si ninguna parcela se llama así", () => {
    const c = catalogos({
      parcelas: [parcela("p5", 5, "Viña del Cerro", "Vid"), parcela("p6", 6, "Viña de Abajo", "Vid")],
    });
    for (const dicho of ["las dos viñas", "la viña"]) {
      const { valores, marcas } = parcelaDe(dicho, c);
      expect(valores.parcelas[0]?.parcelaId, dicho).toBe("");
      expect(marcas["parcelas.0.parcelaId"], dicho).toEqual(sinEmparejar(dicho));
    }
  });

  it("lo dicho que es solo un artículo no coincide con nada, ni con una parcela sin nombre", () => {
    const c = catalogos({ parcelas: [parcela("p3", 3, "", "Cebada"), parcela("p4", 4, "La", "Cebada")] });
    expect(parcelaDe("la", c).valores.parcelas[0]?.parcelaId).toBe("");
    expect(equipoDe("el").valores.equipoId).toBe("");
    expect(productoDe("un").valores.productos[0]?.productoId).toBe("");
  });
});

describe("T-314: frases de ajuste con las respuestas reales grabadas (evaluacion/informes/2027-01-02-ajuste-respuestas.json)", () => {
  // El cuaderno de prueba de `evaluacion/frases.yaml`, exportado para la PWA. Las menciones son las que devolvió el modelo,
  // que `comprobar` deja igual. Ninguna frase de referencia.
  const c: Catalogos = {
    aplicadores: [],
    asesores: [],
    cultivosListado: [],
    productosListado: new Map(),
    ...(exportacion.cuaderno as unknown as Pick<
      Catalogos,
      "parcelas" | "productos" | "equipos" | "plagasListado" | "usos" | "ultimoCultivo"
    >),
  };
  const resumen = (menciones: Mencion[]) => {
    const { valores: v } = emparejar(menciones, c);
    return {
      fecha: v.fecha,
      parcelas: v.parcelas.map((l) => l.parcelaId),
      productos: v.productos.map((l) => [l.productoId, l.cantidad, l.cantidad ? l.unidadMedida : ""]),
      plaga: v.codigoPlaga || v.problema,
      equipo: v.equipoId,
    };
  };

  it("A01: «esta mañana eché 3 litros de Karate en el Olivar contra el prays»", () => {
    expect(
      resumen([
        m("fecha", "esta mañana", { fecha: "2026-06-03" }),
        m("producto", "3 litros de Karate", { texto: "Karate", cantidad: 3, unidad: "l" }),
        m("parcela", "en el Olivar", { texto: "Olivar" }),
        m("plaga", "contra el prays", { texto: "prays" }),
      ]),
    ).toEqual({ fecha: "2026-06-03", parcelas: ["P8"], productos: [["KARATE_ZEON", "3", "L"]], plaga: "6.2.4.23.2", equipo: "" });
  });

  it("A02: «el viernes pasado tratamos las dos viñas con Actlet»", () => {
    expect(
      resumen([
        m("fecha", "el viernes pasado", { fecha: "2026-05-29" }),
        m("parcela", "las dos viñas", { texto: "las dos viñas" }),
        m("producto", "Actlet", { texto: "Actlet" }),
      ]),
    ).toEqual({ fecha: "2026-05-29", parcelas: [""], productos: [["ACTLET_F", "", ""]], plaga: "", equipo: "" });
  });

  it("A03: «puse un litro y medio de Decis Evo en la 3 con la mochila»: el equipo «la mochila» es Mochila", () => {
    expect(
      resumen([
        m("producto", "un litro y medio de Decis Evo", { texto: "Decis Evo", cantidad: 1.5, unidad: "l" }),
        m("parcela", "en la 3", { texto: "la 3" }),
        m("equipo", "con la mochila", { texto: "la mochila" }),
      ]),
    ).toEqual({ fecha: "", parcelas: ["P3"], productos: [["DECIS_EVO", "1,5", "L"]], plaga: "", equipo: "MOCHILA" });
  });

  it("A04: «hoy no he hecho nada»: sin menciones, nada rellenado", () => {
    expect(resumen([])).toEqual({ fecha: "", parcelas: [""], productos: [["", "", ""]], plaga: "", equipo: "" });
  });

  it("A05: «ayer en la parcela 6 di 150 gramos de Actlet contra el mildiu con el atomizador»", () => {
    expect(
      resumen([
        m("fecha", "ayer", { fecha: "2026-06-02" }),
        m("parcela", "la parcela 6", { texto: "la parcela 6" }),
        m("producto", "150 gramos de Actlet", { texto: "Actlet", cantidad: 150, unidad: "otra" }),
        m("plaga", "contra el mildiu", { texto: "mildiu" }),
        m("equipo", "con el atomizador", { texto: "atomizador" }),
      ]),
    ).toEqual({ fecha: "2026-06-02", parcelas: ["P6"], productos: [["ACTLET_F", "", ""]], plaga: "8.48.5.3", equipo: "ATOMIZADOR" });
  });
});
