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

El `texto` y la `cantidad` de una mención tienen que salir de su `fragmento` (R62, precisión 2).

La instrucción pide no deducir nada que la frase no diga, no extraer personas, eficacia ni observaciones (Supuestos de la spec) y
devolver la lista vacía si la frase no describe un tratamiento.

## R62. Comprobación de los fragmentos en la API

**Decisión**: la API descarta toda mención cuyo `fragmento`, normalizado (minúsculas, sin tildes, espacios simples), no esté en la frase
normalizada; también los tipos desconocidos (REQ-62, REQ-65). Es una función pura
(`borradores/comprobar.py`) probada sin red.

**Precisión 2 (2026-12-22)**: comprobar que el fragmento esté en la frase no basta, porque «2 litros» podría volver con cantidad 20.
Se descarta también la cantidad que no figure en su fragmento, en cifra o en letra («2» y «dos» valen para 2; «20», no), y el texto
que no esté en su fragmento, normalizado igual.

**Corrección de T-303 (2026-12-30)**: el fragmento no puede empezar ni acabar a mitad de una palabra o de un número: «5 litros de
Decis» no está en «2,5 litros de Decis». Cada número del fragmento da un solo valor, no sus partes: en cifra («2,5»), en letra de 1 a
999 («treinta y cinco», «ciento veinte», «veintitrés») y con «y medio» detrás del número o de la palabra que lo sigue («dos litros y
medio», «2 y medio»: 2,5, y no 2 ni 0,5). Un número en letra que no se sabe leer entero («dos mil», «dos y tres») no da ningún valor,
y la cantidad queda vacía, nunca aproximada. El fallo se encontró al revisar el código con Claude en la app de escritorio.

**Segunda corrección de T-303 (2026-12-30)**: en una cifra, un punto seguido de exactamente tres cifras separa los miles («1.000» y
«12.500» valen 1000 y 12 500, no 1 ni 12,5), y la coma es la decimal («1.000,5»); un punto con otro número de cifras detrás es la
decimal («1.5» vale 1,5). «litro y medio» y «kilo y medio», sin número delante, valen 1,5. Una cantidad con «cuarto» o «cuartos» no se
lee: «tres cuartos de litro», «un cuarto de litro» o «dos litros y cuarto» no dan ningún valor y la cantidad queda vacía. La propuso
Claude en la app de escritorio al revisar H16 y la aprobó el alumno.

**Corrección de la unidad y los envases (T-303 y T-309, 2026-12-30)**: la encontró el alumno al revisar las frases.

- **Unidad en el fragmento**: `kg` vale si el fragmento tiene «kg», «kilo», «kilos», «kilogramo» o «kilogramos»; `l`, con «l»,
  «litro» o «litros»; `ha`, con «ha», «hectárea» o «hectáreas» (palabras completas, normalizadas). Si no, la unidad pasa a `otra` y
  la cantidad se conserva, como con «2 garrafas»: la PWA deja el campo vacío y marcado.
- **Un solo número**: en un producto, se quita del fragmento su `texto` (el nombre tal como se dice) y, si queda más de un número
  (cada uno cuenta una vez, aunque se repita su valor o no se sepa leer), la cantidad se descarta. «2 garrafas de 5 litros de
  Karate» no da 2, ni 5, ni 10; en «2 litros de Karate 10 CS», con el texto «Karate 10 CS», queda solo el 2. La cantidad tiene que
  estar entre los números del fragmento sin el nombre.
- **Nada desaparece sin avisar**: una cantidad descartada de un producto o de una superficie (no está en el fragmento, no se lee,
  hay más de un número, no es un número mayor que cero o falta en una superficie) deja la mención con su fragmento, sin `cantidad` y
  con la unidad `otra`, y cuenta en la regla `cantidad`. Si el fragmento no está en la frase, la mención se descarta entera. Una
  cantidad nula en un producto vale como no dicha.
- **Motivo del alumno**: quien dice «dos garrafas de 5 litros» puede haber dejado una a la mitad, así que multiplicar daría 10 litros
  sin ser cierto.

**Corrección de T-303 y T-309 (2026-12-30), fecha futura o no reconocida (REQ-65)**: la API no descarta la mención de tipo fecha
cuya fecha es futura, mal formada o falta: si su fragmento está en la frase, la conserva con el fragmento y sin el campo `fecha`, y
cuenta el valor descartado en la regla `fecha`. Así la PWA puede dejar la fecha vacía y marcada con ese fragmento (R63). Si el
fragmento no está en la frase, se descarta como cualquier otra mención. La propuso Claude en la app de escritorio al revisar H16 y la
aprobó el alumno.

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
- **Plaga**: nombre igual en el catálogo de plagas del listado (REQ-91 de la 008). Si no hay ninguno igual (precisión 1, 2026-12-22),
  la regla de palabras completas del producto, con singular y plural, **solo entre las plagas autorizadas** para el producto y el
  cultivo ya emparejados (las que pone primero `plagasOrdenadas`, con la jerarquía de REQ-83). Con una sola coincidencia se elige.
  **Corrección de T-309 (2026-12-30)**: con varias, se elige la que contiene a todas las demás en la jerarquía de códigos del listado
  («pulgón» con DECIS EVO en cebada coincide con «Áfidos, pulgones, Aphididae», 6.2.2.3.3, y con los «Pulgón …» que cuelgan de ella:
  se elige 6.2.2.3.3; «chinches» con KARATE ZEON en cebada da 6.2.2.1). Con ninguna, o con varias sin ninguna que contenga a las
  demás («pulgón negro», «pulgón verde», «polilla»), queda el texto escrito («otra», que la 001 permite), sin plaga del listado y
  marcado para que el agricultor la elija. La corrección la propuso Claude en la app de escritorio al revisar H16 y la aprobó el
  alumno. No es una búsqueda aproximada. Motivo: los nombres del
  listado son largos («Mildiu de la vid, Plasmopara viticola»), y con el nombre igual «mildiu» o «pulgón» no coincidirían nunca.
- **Fecha**: la de la mención; sin mención de fecha, vacía (precisión 3), y con varias fechas, vacía y marcada. Una mención de
  fecha sin el campo `fecha` (futura o no reconocida, R62) deja la fecha vacía y marcada con su fragmento, aunque haya otra fecha
  válida (corrección de T-309, 2026-12-30).
- **Cantidad**: solo con unidad `kg` o `l` (REQ-65). **Superficie**: solo en `ha` y si hay una sola parcela emparejada. Una mención
  con la unidad `otra`, tenga o no cantidad, deja el campo vacío y marcado con su fragmento (corrección de la unidad y los envases,
  2026-12-30).
- **Artículo inicial (corrección de T-309, 2027-01-02, a partir de A03 en T-314)**: antes de comparar se quita un solo artículo
  inicial («el», «la», «los», «las», «un», «una», «unos», «unas»).
  - Equipos, productos y plagas: se quita de lo dicho, tanto en la regla de palabras completas como al buscar el nombre igual de la
    plaga («la mochila» → «Mochila»; «el Decis» → «DECIS EVO»).
  - Parcelas por nombre: se quita de lo dicho y también del nombre de la parcela, porque se exige el nombre igual. «el Olivar»
    encuentra «Olivar», y «la Hoya» y «Hoya» encuentran «La Hoya». Si hay dos parcelas activas, «Hoya» y «La Hoya», ninguna: queda
    vacía y marcada.
  - Lo dicho que es solo un artículo no coincide con nada.
  - «Has escrito: …» y el texto de la plaga sin emparejar conservan lo dicho tal cual, con su artículo.
  - Sigue sin ser una búsqueda aproximada: «la moch», «las dos viñas», «la viña» (si ninguna parcela se llama así) y «Desis» siguen
    sin coincidir.
  - Motivo: en la prueba previa el modelo devolvió el equipo de A03 como «la mochila» y no se encontraba. No se cambia la instrucción.
  - La propuso Claude Code a partir de A03; Claude en la aplicación de escritorio detectó que faltaban los nombres de parcela; la
    aprobó el alumno.

**Motivo**: datos mínimos (REQ-61): las listas no salen del móvil. Mismo resultado siempre, probado con Vitest. Funciona con lo dado de
alta sin conexión.

**Alternativa descartada**: emparejar en la API (no vería lo que aún no se ha sincronizado y obligaría a la API a leer el cuaderno).

## R64. El borrador en el formulario de la 001

**Decisión**: la página nueva «Registrar con una frase» (`paginas/tratamiento/RegistroFrase.tsx`) llama a la API, empareja y navega al
formulario de tratamiento con el borrador en memoria, como `mensaje.ts`, y no en el historial del navegador, que lo conservaría al
recargar (REQ-61; precisión 5, 2026-12-22). `Tratamiento.tsx` acepta unos valores iniciales y un mapa de
marcas: «De la frase» para lo rellenado y «Has escrito: …» para lo no emparejado. Al rellenar la parcela se propone su cultivo como
siempre (REQ-05 de la 001). Los campos no mencionados quedan como en el formulario normal, salvo la fecha, que queda vacía si la frase
no la dice (precisión 3: el caso límite de la spec es más concreto que la regla general de REQ-64). Nada se escribe en Dexie hasta «Guardar», que sigue el camino normal: validaciones de la 001 y avisos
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

1. `evaluacion/frases.yaml`: 22 frases (eran 20; F21 y F22 se añadieron tras H16) con su cuaderno de prueba y el borrador esperado. El agente propone un borrador del
   conjunto; el alumno lo revisa y lo corrige antes de medir (como el etiquetado de la 002). Incluye los casos de la spec: sin
   coincidencia, ambigua, sin fecha, unidad no válida, sin tratamiento, varias fechas e instrucciones.
2. `backend/scripts/evaluar_frases.py --real`: con permiso del alumno, una sola pasada real que guarda las menciones devueltas en
   `evaluacion/informes/AAAA-MM-DD-frases-respuestas.json`, con los tokens y el gasto (SC-605) y los tiempos (SC-604). **Precisión 4
   (2026-12-22)**: en la 008 la misma pregunta dio respuestas distintas, así que cada frase se repite 3 veces en esa única pasada y no
   se elige la mejor: SC-601 y SC-602 se calculan sobre todas las repeticiones, y se informa también de cada una. Antes, una prueba
   previa con 5 frases de ajuste, distintas de las de referencia y que no cuentan en los resultados, para comprobar el esquema y
   ajustar la instrucción si hace falta; después de la pasada ya no se ajusta.
   **Llamadas fallidas (fijado antes de la pasada, 2027-01-02)**: una llamada que falla (error de la API, final distinto de
   `end_turn` o salida que no cumple el esquema) cuenta como un borrador vacío, como ya hace el programa: no rellena ningún campo,
   así que baja SC-601 y no afecta a SC-602. No se repite. El informe dice cuántas hubo.
   **Commit con el que se mide (T-316)**: el código de `46371ee`, con el CI en verde y el árbol de trabajo limpio. El commit que
   añade este texto solo cambia la documentación.
3. Una prueba de Vitest reproduce esas respuestas con `emparejar.ts` y calcula SC-601 y SC-602; el CI falla si no se cumplen. Antes de
   la pasada real usa respuestas simuladas escritas a mano.
   **Concreción (T-313, 2027-01-02)**:
   - El script exporta a `evaluacion/frases.json` las frases de referencia, el cuaderno de prueba y cada repetición ya pasada por
     `comprobar`, como la da la API.
   - Vitest la lee y compara campo a campo con el borrador esperado. SC-601 = campos esperados con su valor / campos esperados con
     valor; SC-602 = campos rellenados con el valor esperado / campos rellenados.
   - Las respuestas simuladas están en `evaluacion/respuestas-simuladas.yaml`; la exportación y la prueba lo dicen.

**Estimación del gasto** (a comprobar en la pasada): 66 peticiones (22 frases por 3 repeticiones; 66 es también el límite de
llamadas por omisión de `evaluar_frases.py`) de alrededor de 1 000 tokens de entrada y 200 de salida, del orden de 0,015 USD
con los precios de Haiku 5.5 (la estimación anterior, de 0,005 USD, era para una sola repetición); muy por debajo de SC-605.

**Gasto de la prueba previa (T-314, 2027-01-02)**
- Condiciones: con permiso del alumno; las 5 frases de ajuste, una llamada por frase y un tope de 0,02 USD; `claude-haiku-5-5` con
  esfuerzo `low`.
- Total: 0,0010 USD (0,0010065), 5 020 tokens de entrada y 1 009 de salida, calculado con los tokens de cada llamada y los precios
  de `consultas/evaluacion.py` (Anthropic, s. f., «Pricing», consultada el 15 de diciembre de 2026).
- Por llamada:

  | Frase | Entrada | Salida | USD | Segundos |
  | --- | --- | --- | --- | --- |
  | A01 | 1 007 | 161 | 0,00018 | 3,3 |
  | A02 | 1 002 | 500 | 0,00035 | 2,7 |
  | A03 | 1 005 | 134 | 0,00017 | 1,5 |
  | A04 | 990 | 11 | 0,00011 | 0,9 |
  | A05 | 1 016 | 203 | 0,00020 | 1,3 |

- Resultado: las 5 salidas cumplen el esquema (R60). El borrador de A03 no coincide con el esperado: el modelo devolvió el equipo
  como «la mochila» y `emparejar` no lo reconoce. Se resolvió con la regla del artículo inicial de R63 (2027-01-02), sin cambiar la
  instrucción ni repetir las llamadas. Con las 5 respuestas grabadas, pasadas otra vez por `comprobar` y `emparejar`, los 5 borradores
  coinciden con lo esperado.
- Las respuestas están en `evaluacion/informes/2027-01-02-ajuste-respuestas.json`.

**Pasada real (T-316, 2027-01-02)**
- Condiciones: con permiso del alumno, una sola vez; 22 frases por 3 repeticiones (66 llamadas), tope de 0,10 USD; código de
  `46371ee`. Respuestas tal como llegaron en `evaluacion/informes/2027-01-02-frases-respuestas.json` (commit `3e7d5af`).
- Llamadas fallidas: 0. La pasada no se paró.
- Gasto (SC-605): 0,0122 USD (0,0122278), 66 453 tokens de entrada y 11 165 de salida, calculado con los mismos precios que
  T-314. Cumple: menos de 0,10 USD.
- Tiempos (SC-604): de 0,56 a 2,67 s por llamada, con una media de 1,32 s. 66 de 66 por debajo de 10 s (100 %). Es el tiempo de
  la llamada al modelo desde el script, sin la red del móvil ni la API del cuaderno.
- SC-601: 225/237 (94,9 %) en total, y 75/79 en cada repetición. Cumple (≥ 90 %).
- SC-602: 225/231 (97,4 %) en total, y 75/77 en cada repetición. **No cumple (criterio: 100 %).** Los 6 campos que no coinciden
  son la plaga de F06 y la de F13, en las 3 repeticiones. Ninguno es un dato que no esté en la frase.
  - F06: el modelo da la plaga como «la polilla del racimo» y, sin parcela, queda como texto con el artículo; se esperaba
    «polilla del racimo».
  - F13: el modelo da las dos parcelas en una sola mención («5 y 6»), `emparejar` no la reconoce y, sin cultivo, la plaga queda
    como el texto «mildiu» en lugar de 8.48.5.3.
- Repeticiones: las 3 dan el mismo formulario en las 22 frases. En 10 cambia solo la forma del fragmento o del texto («la parcela
  3» frente a «parcela 3»).
- Pendiente de la decisión del alumno. No se han sustituido las respuestas simuladas ni cambiado el código, la instrucción, las
  frases ni los criterios, y no se ha repetido la pasada.

**Motivo**: el CI no tiene clave ni gasta, y aun así comprueba el emparejamiento con respuestas reales del modelo.

## R69. Dictado

**Decisión**: no se implementa nada de voz. El campo es un `textarea` normal; el micrófono lo pone el teclado del móvil (Supuestos).
Se comprueba a mano en la guía con un móvil.
