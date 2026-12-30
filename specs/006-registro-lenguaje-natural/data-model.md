# Modelo de datos: Registro de tratamientos en lenguaje natural (versión mínima)

**Rama**: `006-registro-lenguaje-natural` | **Fecha**: 2026-12-17 | **Spec**: [spec.md](spec.md)

La 006 **no añade tablas ni columnas** ni cambia los almacenes de Dexie. La frase, las menciones y el borrador son transitorios: viven
en la petición o en la pantalla y no se guardan (REQ-61, REQ-64). El único dato persistente es el consumo, en la tabla de la 002
(`consumo_consulta`), con el mismo contador que las consultas (REQ-66).

## Entidades transitorias

| Entidad | Dónde vive | Campos | Reglas |
| --- | --- | --- | --- |
| Frase | Petición a la API | `frase` (1 a 500 caracteres) | No se guarda ni va a los registros (R66) |
| Mención | Respuesta de la API | `tipo`, `fragmento`, `texto`, `fecha`, `cantidad`, `unidad` (contrato) | El fragmento está en la frase; el texto y la cantidad, en el fragmento; la fecha no es futura: si lo es o no se reconoce, la mención de fecha llega sin `fecha`; la unidad está en el fragmento, y una cantidad descartada deja la mención sin `cantidad` y con la unidad `otra` (R62) |
| Borrador | Memoria de la PWA, como `mensaje.ts`; no en el historial del navegador (R64) | Los campos del formulario de la 001, cada uno con su marca: `de-la-frase`, `sin-emparejar` (con el texto entendido) o ninguna | Se convierte en tratamiento solo al pulsar «Guardar» (R64) |
| Frase de referencia | `evaluacion/frases.yaml` (versionado) | `frase`, fecha del día, `cuaderno` de prueba, `esperado` (campo → valor o vacío), `revisada` | La revisa el alumno antes de medir; las 5 frases de ajuste van aparte y no cuentan (R68) |

## Correspondencia entre menciones y campos del formulario (anexo III del RD 1311/2012, parte I, sección B)

| Mención | Campo | Regla de emparejamiento (R63) |
| --- | --- | --- |
| `fecha` | (a) fecha | Directa; sin mención, vacía (R64) |
| `parcela` | (b) parcela; (e) cultivo propuesto por la 001 | Número de orden o nombre igual |
| `plaga` | (c) plaga o problema | Nombre igual en el catálogo; si no, palabras completas entre las autorizadas para el producto y el cultivo (una sola, o la que contiene a todas las demás en la jerarquía del listado); si no, texto marcado |
| `superficie` | (f) superficie tratada | Solo en `ha` y con una sola parcela |
| `producto` | (g) producto e (i) cantidad | Registro igual o palabras completas de un solo nombre; cantidad solo en `kg` o `l` |
| `equipo` | (h) equipo | Palabras completas de un solo nombre |

El aplicador y el asesor (d), la eficacia (j) y las observaciones (k) no se extraen (Supuestos de la spec).
