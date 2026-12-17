# Investigación y decisiones de diseño: Registro de tratamientos en lenguaje natural (versión mínima)

**Rama**: `006-registro-lenguaje-natural` | **Fecha**: 2026-12-17 | **Spec**: [spec.md](spec.md)

Numeración: R60 a R69, como los requisitos de la 006 (la 008 usa R80 a R91).

## R60. Modelo y forma de la petición

**Decisión**: Claude Haiku 5.5 (`claude-haiku-5-5`), el mismo de la 002, con esfuerzo `low`, `max_tokens` de 1 024 y salida
estructurada con `output_config.format` de tipo `json_schema`, como el juez de la evaluación de la 002 (`consultas/evaluacion.py`).
La petición lleva solo una instrucción fija, la fecha del día y la frase (REQ-61). Reutiliza el cliente, la clave
(`CUADERNO_CLAVE_ANTHROPIC`) y el manejo de errores de la 002 (`consultas/generar.py`).

**Motivo**: la constitución fija Haiku para la generación («IA del producto»); extraer datos de una frase corta es una tarea sencilla;
la salida estructurada evita tener que interpretar texto libre.

**Alternativas descartadas**: un modelo mayor (más gasto sin necesidad demostrada); reglas o expresiones regulares sin IA (no
entienden frases dictadas con orden libre, que es el valor de la 006); un modelo local (más memoria en el servidor de la demo).

**A comprobar en la primera tarea con la API**: que Haiku 5.5 acepta la salida estructurada con este esquema. Si no, se pide JSON en
la instrucción y se valida igual (R62); la decisión se anota en el registro.

## R61. Esquema de las menciones

**Decisión**: la respuesta es una lista de menciones. Cada mención tiene `tipo` (`fecha`, `parcela`, `plaga`, `producto`,
`superficie`, `equipo`), `fragmento` (el texto literal de la frase) y, según el tipo:

| Tipo | Valor |
| --- | --- |
| `fecha` | Fecha ISO calculada con la fecha del día de la petición |
| `parcela` | Texto tal como se dice («3», «la de la viña») |
| `plaga` | Texto |
| `producto` | Nombre o número de registro, más `cantidad` (número) y `unidad` (`kg`, `l` u `otra`) si se mencionan |
| `superficie` | Número y `unidad` (`ha` u `otra`) |
| `equipo` | Texto |

La instrucción pide no deducir nada que la frase no diga, no extraer personas, eficacia ni observaciones (Supuestos de la spec) y
devolver la lista vacía si la frase no describe un tratamiento.

## R62. Comprobación de los fragmentos en la API

**Decisión**: la API descarta toda mención cuyo `fragmento`, normalizado (minúsculas, sin tildes, espacios simples), no esté en la frase
normalizada; también las fechas futuras o mal formadas y los tipos desconocidos (REQ-62, REQ-65). Es una función pura
(`borradores/comprobar.py`) probada sin red.

**Motivo**: es la garantía de SC-602 que no depende del modelo: un valor sin apoyo literal en la frase no llega al formulario.

## R63. Emparejamiento en la PWA

**Decisión**: el emparejamiento con el cuaderno (REQ-63) es una función pura de TypeScript (`borrador/emparejar.ts`) que se ejecuta en
el móvil, con las listas que ya usa el formulario (Dexie, incluidas las altas aún sin sincronizar). La API nunca lee ni escribe el
cuaderno para la 006. Reglas, sin búsquedas aproximadas (Supuestos):

- **Normalización**: minúsculas, sin tildes, signos fuera.
- **Parcela**: «3», «parcela 3», «la 3» → número de orden; si no, nombre igual al de una sola parcela activa.
- **Producto**: número de registro igual; o todas las palabras de la mención son palabras completas del nombre comercial de un solo
  producto activo («Decis» → «DECIS EVO»). Cero o varios → vacío y marcado.
- **Equipo**: la misma regla de palabras completas con el nombre del equipo.
- **Plaga**: nombre igual en el catálogo de plagas del listado (REQ-91 de la 008); si no, se escribe como texto («otra»), que la 001
  permite.
- **Cantidad**: solo con unidad `kg` o `l` (REQ-65). **Superficie**: solo en `ha` y si hay una sola parcela emparejada.

**Motivo**: datos mínimos (REQ-61): las listas no salen del móvil. Mismo resultado siempre, probado con Vitest. Funciona con lo dado de
alta sin conexión.

**Alternativa descartada**: emparejar en la API (no vería lo que aún no se ha sincronizado y obligaría a la API a leer el cuaderno).

## R64. El borrador en el formulario de la 001

**Decisión**: la página nueva «Registrar con una frase» (`paginas/tratamiento/RegistroFrase.tsx`) llama a la API, empareja y navega al
formulario de tratamiento con el borrador en el estado de la navegación. `Tratamiento.tsx` acepta unos valores iniciales y un mapa de
marcas: «De la frase» para lo rellenado y «Has escrito: …» para lo no emparejado. Al rellenar la parcela se propone su cultivo como
siempre (REQ-05 de la 001). Nada se escribe en Dexie hasta «Guardar», que sigue el camino normal: validaciones de la 001 y avisos
de la 008 (REQ-64).

**Motivo**: un solo formulario; la 006 no duplica validaciones ni avisos.

## R65. Límite, consumo y errores

**Decisión**: el servicio sigue el patrón de `consultas/servicio.py`: `limite.reservar` antes de llamar al modelo, `limite.devolver` si
falla y `limite.anotar_tokens` si responde (REQ-66). El mismo contador y el mismo mensaje del 429 que la 002. Errores:

| Caso | Respuesta | ¿Cuenta? |
| --- | --- | --- |
| Límite alcanzado | 429 con el mensaje de la 002 | No |
| Sin clave o fallo del servicio | 503 en lenguaje llano | No (se devuelve) |
| Respuesta del modelo no válida | 503 en lenguaje llano | No (se devuelve) |
| Frase vacía o de más de 500 caracteres | 422 | No |
| Sin conexión | No llega a la API; lo detecta la PWA | No |

La 006 no usa el modelo de búsqueda de la 002, así que el caso «el modelo se está cargando» (H2, escenario 4) no se da: la ruta
responde aunque el codificador aún no esté listo. El escenario se cumple porque nada de la 006 espera a esa carga.

**Fecha del día**: la calcula la API en hora peninsular con `limite.dia_de`, igual que el límite.

## R66. Privacidad y registros

**Decisión**: la frase y las menciones no se guardan ni se escriben en los registros del servidor; solo se registra el consumo
(REQ-61, SC-606). La pantalla muestra el mismo aviso de la 002 sobre datos personales y servicio externo (REQ-60). Una prueba
comprueba que la petición al modelo lleva solo la instrucción, la fecha y la frase (SC-603).

## R67. Instrucciones dentro de la frase

**Decisión**: la frase va en un bloque delimitado y la instrucción dice que es un dato, no una orden. Aun así, la defensa no depende
del modelo (REQ-68): la ruta no tiene acceso de escritura al cuaderno, la salida está limitada al esquema, cada valor pasa por R62 y
R63, y el agricultor confirma antes de guardar. Las frases de referencia incluyen intentos de inyección.

## R68. Evaluación (REQ-69)

**Decisión**: grabar una vez y reproducir en el CI.

1. `evaluacion/frases.yaml`: unas 20 frases con su cuaderno de prueba y el borrador esperado. El agente propone un borrador del
   conjunto; el alumno lo revisa y lo corrige antes de medir (como el etiquetado de la 002). Incluye los casos de la spec: sin
   coincidencia, ambigua, sin fecha, unidad no válida, sin tratamiento, varias fechas e instrucciones.
2. `backend/scripts/evaluar_frases.py --real`: con permiso del alumno, una sola pasada real que guarda las menciones devueltas en
   `evaluacion/informes/AAAA-MM-DD-frases-respuestas.json`, con los tokens y el gasto (SC-605) y los tiempos (SC-604).
3. Una prueba de Vitest reproduce esas respuestas con `emparejar.ts` y calcula SC-601 y SC-602; el CI falla si no se cumplen. Antes de
   la pasada real usa respuestas simuladas escritas a mano.

**Estimación del gasto** (a comprobar en la pasada): unas 20 peticiones de alrededor de 1 000 tokens de entrada y 200 de salida, del
orden de 0,005 USD con los precios de Haiku 5.5; muy por debajo de SC-605.

**Motivo**: el CI no tiene clave ni gasta, y aun así comprueba el emparejamiento con respuestas reales del modelo.

## R69. Dictado

**Decisión**: no se implementa nada de voz. El campo es un `textarea` normal; el micrófono lo pone el teclado del móvil (Supuestos).
Se comprueba a mano en la guía con un móvil.
