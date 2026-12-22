# Investigación: Avisos normativos del cuaderno

Decisiones del plan de la 008 (R80 a R91), con su motivo y las alternativas descartadas. R85 queda retirada el 2026-12-16 (comentarios del
tutor). Los recuentos del listado del MAPA son del
fichero del 23/11/2026, medidos el 2026-12-01. Los fragmentos del corpus se han leído en las fuentes de la instantánea de la 002.

## R80. Base legal de cada aviso

- **Decisión**: cada aviso lleva una o dos fuentes:

  | Aviso | Fuente del listado | Fuente del corpus |
  | --- | --- | --- |
  | Falta la eficacia (REQ-81) | — | RD 1311/2012, art. 16 (registro actualizado; plazo de un mes) y anexo III, sección B (j) |
  | Producto que no figura, cancelado o caducado (REQ-82) | Datos del producto (estado y fechas) | RD 1049/2022, anexo I, RLG 7 |
  | Cultivo o plaga no autorizados (REQ-83) | Usos del producto | RD 1049/2022, anexo I, RLG 7 |
  | Dosis superior a la máxima (REQ-84) | Uso aplicado (dosis máxima) | RD 1049/2022, anexo I, RLG 7 |
  | Intervalo menor (REQ-85) | Uso aplicado (intervalo) | RD 1049/2022, anexo I, RLG 7 |

  El **RLG 7** del anexo I del RD 1049/2022 (requisitos legales de gestión de la condicionalidad) recoge el artículo 55, frases primera y
  segunda, del Reglamento (CE) 1107/2009, «relativo a la correcta utilización de productos fitosanitarios, que incluirá la aplicación de los
  principios de buenas prácticas fitosanitarias y el cumplimiento de las condiciones establecidas en la autorización de comercialización de
  productos fitosanitario y especificadas en la etiqueta». Está en el corpus de la 002 (BOE-A-2022-23049) y además explica la consecuencia
  práctica: es un requisito de la condicionalidad de las ayudas de la PAC.
  En la eficacia, la implementación de H13 dejó solo el art. 16; T-233 añade el anexo III (2026-12-21). Texto comprobado en el corpus, Parte I:
  «j. Valoración de la eficacia del tratamiento.». La Parte II, de los usos no agrarios, lo repite con la letra i y no se cita.
- **Motivo**: es el único fragmento del corpus que obliga en general a respetar las condiciones de la autorización. El RD 1311/2012 solo lo
  dice para la aplicación aérea (art. 27.3: «autorizados para el cultivo y plaga de que se trate») y, para la dosis, que la cantidad se calcule
  «ajustada a la dosis de utilización» (art. 36, letra f), que trata de la preparación de la mezcla. Ninguno de los dos cubre el caso general.
- **Límite**: el Reglamento (CE) 1107/2009 no está en el corpus; se cita a través del RD 1049/2022, que lo reproduce. Se dice así en la memoria.
- **Alternativas**: citar solo la fila del listado (el aviso tendría fuente, pero no la obligación); añadir el Reglamento 1107/2009 al corpus
  (amplía la 002 cuando su evaluación ya está preparada).

## R81. Datos del listado que usan las reglas

- **Decisión**: la importación de la 002 (R27) guarda además, sin interpretar, estos campos del listado, y la 008 los interpreta al comprobar:

  | Campo del listado | Columna | Cómo se usa | Usos interpretables |
  | --- | --- | --- | --- |
  | `CodigoAgente` y `Agente` | `codigo_plaga`, `plaga` | Plaga del uso (REQ-83) | 64 065 (100 %) |
  | `Dosis_Max` y `Unidad Medida dosis` | `dosis_max`, `unidad_dosis` | Solo si la unidad es `Kg/ha` o `l/ha` (REQ-84) | 35 932 (56 %) |
  | `Dosis_Min` | `dosis_min` | Se muestra en la fuente; no genera avisos | — |
  | `IntervaloAplicaciones` | `intervalo` (literal) y `intervalo_min_dias` | «7», «7 días», «7-14», «7-14 días»: se toma el número menor (REQ-85) | 33 133 (52 %) |
  | `Aplicaciones` | `aplicaciones` (literal) | Solo se muestra; el máximo de aplicaciones queda para próximos pasos | 53 115 (83 %) serían interpretables |
  | `CondicionamientoEspecifico` | `condicionamiento` (ya estaba) | Solo se muestra en la fuente (su revisión con IA pasa a próximos pasos) | 57 958 con texto, 183 caracteres de media |
  | `Fecha_Cancelacion` | `fecha_cancelacion` | Producto cancelado en la fecha del tratamiento (REQ-82) | 99 productos cancelados |

  El intervalo y la dosis se interpretan una sola vez, en la importación, con una función pura probada con los valores reales más frecuentes;
  lo que no encaja queda NULL y la regla no se aplica. El literal se conserva siempre para la fuente.
- **Motivo**: interpretar en la importación da una sola regla, probada, y consultas sencillas; conservar el literal permite comprobarla (REQ-87).
- **Corrección**: la spec daba primero un 25 % para el intervalo y un 59 % para las aplicaciones, contando solo «N días» y «N» o «N-M». Con
  los formatos reales («7», «7-14 días», «Máx. 3») son el 52 % y el 83 %; la spec se ha corregido.
- **Alternativas**: interpretar al vuelo en cada comprobación (repite trabajo y complica las pruebas); usar `g/ha`, `Kg/Hl` o `%` (necesitan
  el volumen de caldo, que el cuaderno no registra).

## R82. Jerarquía de cultivos y plagas

- **Decisión** (clarificación del 2026-12-01): un uso cubre el cultivo o la plaga del tratamiento si su código es igual o un **antepasado**:
  - **Cultivos**: código de 16 cifras en pares; el antepasado se obtiene poniendo a `00` los pares finales. «Vid» es `0101020700000000` y
    «Vid de vinificación», `0101020702000000`.
  - **Plagas**: código con puntos; el antepasado es un prefijo por segmentos. «Oídios» es `8.30` y «Oídio de la vid», `8.30.2.6`.

  La función es pura y se prueba con esos ejemplos y con códigos que comparten prefijo sin ser antepasados (`8.3` frente a `8.30`).
- **Motivo**: es como está construido el listado; comparar solo el código exacto daría avisos falsos.
- **Alternativas**: código exacto (descartado en la clarificación); una tabla de equivalencias a mano (no escala a 452 cultivos y 714 plagas).

## R83. Motor de reglas

- **Decisión**: un módulo de la API, `avisos/reglas.py`, con funciones puras: reciben los datos del tratamiento (o del borrador), los usos del
  producto que le aplican, los tratamientos anteriores de las mismas parcelas con el mismo producto y la fecha del listado, y devuelven la
  lista de avisos en un orden fijo. Sin acceso a la base de datos ni a la red, y sin IA (REQ-86).
  - **Usos aplicables**: los del producto cuyo cultivo cubre el de la parcela (R82) y, si hay plaga del listado, cuya plaga la cubre. Si hay
    varios, el más permisivo: la mayor dosis máxima y el menor intervalo, cada uno de los que lo tengan interpretable.
  - **Varias parcelas**: el cultivo y el intervalo se comprueban por parcela, y el aviso dice cuál; la dosis es una sola (REQ-23 de la 001).
  - **Dosis**: la de `dominio/dosis.py` de la 001, exacta, frente a `dosis_max` con la misma unidad (`kg` con `Kg/ha`, `L` con `l/ha`).
  - **Intervalo**: días entre la fecha del tratamiento y la de cualquier otro de la misma parcela con el mismo producto, antes o después; se
    avisa si es menor que `intervalo_min_dias`.
  - **Producto**: se busca en el listado por su número de registro normalizado (R87). Cancelado si `fecha_cancelacion` ≤ fecha del
    tratamiento; fecha de caducidad pasada si `fecha_caducidad` < fecha del tratamiento. El texto del aviso da el estado o la fecha
    y remite a la etiqueta o al asesor, sin afirmar que el producto esté caducado (REQ-82).
  - **Aviso informativo** (REQ-87): la PWA muestra junto a cada aviso, antes de guardar y en el cuaderno, un texto fijo: es informativo, no es
    asesoramiento vinculante y, ante cualquier duda, prevalecen la etiqueta del producto y el listado oficial. Es el mismo texto en todos, así
    que va en un solo componente y no en cada plantilla.
- **Motivo**: funciones puras = resultados iguales para los mismos datos, pruebas sin base de datos y una sola implementación (en la API).
- **Alternativas**: reglas también en la PWA para avisar sin conexión (duplica la lógica y necesita 64 065 usos en el móvil; descartado en la
  spec); un motor de reglas genérico (más piezas de las que piden cinco reglas, principio VII).

## R84. Comprobar el borrador antes de guardar

- **Decisión**: `POST /api/avisos/comprobar` recibe los datos del tratamiento sin guardarlo y devuelve sus avisos de reglas. La PWA lo llama al
  pulsar «Guardar» si hay conexión; si hay avisos, los muestra con «Corregir» y «Guardar igualmente»; si no hay conexión o la llamada falla,
  guarda como en la 001 y lo dice. El mismo servicio calcula los avisos de un tratamiento guardado (`GET /api/tratamientos/{id}/avisos`) y la
  lista de la explotación (`GET /api/avisos`). La 006 usará el mismo endpoint con su borrador.
- **Motivo**: una sola forma de calcular (R83) para el borrador, el detalle y la 006; nunca bloquea (REQ-80).
- **Alternativas**: guardar y luego comprobar (descartado en la clarificación); comprobar en cada cambio de campo (más peticiones y avisos a
  medio escribir).
- **Rendimiento medido (T-231, 2026-12-21): NO cumple el umbral de la constitución (p95 < 300 ms).** `rendimiento/avisos.js` con k6 2.4.0:
  20 usuarios virtuales durante 2 minutos, 1 s de pausa entre peticiones (R12 de la 001 no la fija; se fijó antes de medir) y 50 explotaciones
  con 30 parcelas y 1 000 tratamientos, en contenedores en el portátil del alumno (Intel i5-8250U, con otros programas abiertos), sin pasar por
  Caddy y con un solo proceso de la API, como en la demo.

  | Medida | Peticiones | Fallidas | Mediana | p95 | Máximo |
  | --- | --- | --- | --- | --- | --- |
  | 20 usuarios, 2 min (la del umbral) | 386 | 0 % | 5,13 s | **11,67 s** | 12,62 s |
  | 1 usuario, 20 s (diagnóstico) | 17 | — | 192 ms | 358 ms | 389 ms |

  Causa: `comprobar` lee todos los tratamientos de la explotación, con sus parcelas y productos, para buscar los de la misma parcela y el mismo
  producto (REQ-85). Esa lectura es la mayor parte del tiempo (223 de 257 ms en una petición con el perfilador), casi todo en Python, y con un
  solo proceso las peticiones simultáneas se esperan unas a otras. Una sola petición de `GET /api/avisos` tarda entre 15 y 18 s con esos 1 000
  tratamientos, de los que 87 tienen avisos: vuelve a consultar el listado para cada tratamiento.
- **Lecturas corregidas (T-231, 2026-12-21, aprobado por el alumno): mejora mucho, pero SIGUE SIN CUMPLIR el umbral.** `comprobar` lee solo los
  tratamientos no anulados con alguna de las parcelas y de los productos del borrador, y compara el número de registro con la misma función
  que las reglas. `GET /avisos` consulta una vez por petición el listado, su fecha y las citas, y busca los otros tratamientos por parcela.
  Las reglas, los avisos, el contrato y el umbral no cambian: las respuestas son idénticas a las del código anterior en la demo y en una
  muestra de la base de k6, y lo comprueba `tests/integration/test_avisos_lecturas.py`.

  Tiempo por petición con un usuario, medido dentro de la API:

  | Operación | Antes | Base / Python | Después | Base / Python | Consultas |
  | --- | --- | --- | --- | --- | --- |
  | `POST /avisos/comprobar` | 276 ms | 87 / 189 ms | 37 ms | 19 / 18 ms | 21 → 20 |
  | `GET /avisos` | 22,3 s | 7,4 / 14,9 s | 0,53 s | 0,05 / 0,47 s | 3 098 → 11 |

  k6 con el mismo escenario y la misma pausa de 1 s, **en el portátil del alumno y con otros programas abiertos**, por lo que las pasadas varían
  mucho. Se dan todas:

  | Código | Pasada | Peticiones | Mediana | p95 |
  | --- | --- | --- | --- | --- |
  | Anterior | primera | 386 | 5,13 s | 11,67 s |
  | Anterior | repetida justo después de la última del nuevo | 323 | 5,71 s | 20,83 s |
  | Nuevo | primera | 1 755 | 86 ms | **1,99 s** |
  | Nuevo | con la API instrumentada para el diagnóstico | 2 011 | 95 ms | **0,68 s** |
  | Nuevo | última | 1 472 | 551 ms | **1,75 s** |
  | Nuevo | 1 usuario, 20 s (no es la del umbral) | — | 73 ms | 143 ms |

  Ninguna petición falló. `GET /avisos` por HTTP, con 1 000 tratamientos y un usuario: de 15,0–18,4 s (3 peticiones) a una mediana de 0,37 s
  (11 peticiones, entre 0,34 y 2,02 s); también por encima de 300 ms. Le quedan sobre todo las reglas (207 ms), leer los tratamientos (149 ms) y
  preparar los del intervalo (101 ms).

  Dónde está el tiempo que queda en `comprobar`: en esperar, no en calcular. En la pasada instrumentada, las 1 636 peticiones de hasta 300 ms
  tardan 102 ms de media, y las 375 más lentas, 651 ms: 410 en las consultas, 77 esperando una conexión, 20 al confirmar y 144 en el resto. Se
  concentran al arrancar, cuando los 20 usuarios piden a la vez, y en un tramo de 20 s. Cada petición hace 20 consultas, 11 de ellas de la sesión
  y de la validación de la 001, y las atiende un solo proceso de Python. La explicación más probable es que se forma cola en ese proceso, que
  comparte el procesador con la base, k6 y los demás programas; no se ha demostrado qué parte es del portátil.
- **k6 en GitHub Actions (T-231, 2026-12-21): CUMPLE el umbral.** Criterio fijado por el alumno antes de medir: 3 ejecuciones del mismo commit, y
  las 3 con un p95 menor de 300 ms y menos del 1 % de peticiones fallidas. Son todas las que se han hecho, sobre ee6034e
  ([ejecución 50875688117](https://github.com/Frandelgado01/DelgadoRodriguezFranciscoJavier-TFG/actions/runs/50875688117), 3 intentos), con
  20 usuarios durante 2 minutos, 1 s de pausa y un solo proceso de la API:

  | Ejecución | Procesador | Peticiones | Fallidas | Mediana | p95 | Máximo |
  | --- | --- | --- | --- | --- | --- | --- |
  | 1 | AMD EPYC 9V74 | 2 266 | 0 % | 35 ms | **186 ms** | 869 ms |
  | 2 | Intel Xeon Platinum 8573C | 2 329 | 0 % | 24 ms | **43 ms** | 853 ms |
  | 3 | Intel Xeon Platinum 8573C | 2 338 | 0 % | 22 ms | **32 ms** | 786 ms |

  Servidor: `ubuntu-24.04` de GitHub, 4 CPU virtuales (2 núcleos) y 15 GiB de memoria. Diferencias con el portátil, además de la máquina: el
  listado es ficticio, del mismo tamaño que el real, y los contenedores usan la red del servidor y no la de Compose. El resultado vale para ese
  servidor; en el portátil del alumno el umbral sigue sin cumplirse.
- **Excepción (decisión del alumno, 2026-12-21)**: `GET /avisos` se deja en 0,37 s, por encima de los 300 ms, y se revisará con T-67 de la 001. Con
  20 usuarios no se ha medido: los 0,37 s son una mediana con un solo usuario. El 2026-12-22 el alumno decide no enmendar la constitución
  hasta medir toda la API con T-67. Motivo del alumno: «De 0,37 a 0,30 segundos van 0,07, que no es prácticamente nada de tiempo; por tanto, sería una pérdida de tiempo que podríamos emplear en implementar algo más importante».

## R85. Revisión de las condiciones con la IA (retirada el 2026-12-16)

- **Decisión anterior**: justo después de guardar, la IA revisaba las condiciones de texto libre de los usos aplicables con una salida
  estructurada (por condición, si afecta y por qué), mostraba como «a revisar» las que afectaban y guardaba el resultado con una huella para no
  repetirlo.
- **Retirada**: el tutor pide (2026-12-16) acotar la 008 a comprobaciones deterministas y dejar a la IA solo la explicación del aviso. La historia
  3, REQ-89, REQ-90, SC-802 y la tabla `revision_condiciones` pasan a próximos pasos. Las condiciones siguen visibles, literales, en la fuente.

## R86. Preguntar al asistente desde un aviso

- **Decisión**: `POST /api/avisos/pregunta` con el tratamiento y el aviso. La API compone la pregunta (por qué sale el aviso) con los datos permitidos (REQ-88) y envía como bloques citables solo las
  **fuentes del aviso**: la **fila del uso** y el **fragmento del RLG 7** (hasta el 2026-12-21, además, los 20 fragmentos de la búsqueda de la 002). La respuesta pasa por las mismas comprobaciones de la 002 (R25): sin cita, no se muestra. No se guarda.
- **Detalle** (2026-12-20, al implementar):
  - El aviso se identifica por su tipo, su parcela y el **número de registro** del producto: un tratamiento con dos productos puede tener dos
    avisos del mismo tipo. Se vuelve a calcular en el servidor; si ya no existe, 404.
  - Se añaden las fuentes del propio aviso: los usos y el RLG 7, o el art. 16 del RD 1311/2012 en los de la eficacia. Como mucho **10 filas** de
    usos (hay productos con más de 500), y la pregunta dice cuándo no están todas.
  - La plaga es la del listado. Si es «otra», se dice eso y no se envía lo que escribió el agricultor, porque un texto libre puede llevar
    nombres (REQ-88, SC-804). Las observaciones tampoco se envían.
- **Correcciones** (2026-12-21, tras la llamada real de T-230):
  - Las filas de usos van **sin el condicionamiento**: el modelo lo usó para señalar otro posible incumplimiento (la época de aplicación), que
    es la revisión de texto libre retirada con la historia 3. No se envía, en vez de pedir al modelo que lo ignore.
  - La pregunta dice que el tratamiento ya está realizado y guardado y que no se puede modificar en el cuaderno, porque el modelo hablaba de
    «corregirlo», y pide explicar solo ese aviso y qué se puede hacer ahora. En los avisos de la eficacia dice que lo único que se puede hacer
    es anotarla (REQ-93). La instrucción de la 002 no cambia.
  - El texto informativo final da la fecha de la normativa y, aparte, la del listado si está entre las fuentes; antes ponía la más reciente a
    todas. Si la respuesta solo cita el listado, la parte de la normativa es la de todo el corpus, como en las respuestas sin citas. En las
    consultas de la 002 el texto no cambia.
- **Diagnóstico del escenario 4** (2026-12-21): en la prueba a mano, el aviso de dosis de AMPEXIO salió como «sin respaldo». Se repitió 3 veces
  la misma pregunta con la API real, mirando la respuesta antes de validarla: las 3 fueron «parcial» y pasaron la validación, así que el fallo
  es intermitente y **no se sabe** si fue una abstención del modelo o un descarte. La llamada fallida tuvo la misma entrada (17 594 tokens) y
  1 535 tokens de salida, que no permiten distinguirlo. Las 3 respuestas son parciales porque los fragmentos no dicen qué hacer ahora.
- **Cambios tras el diagnóstico** (2026-12-21, aprobados por el alumno aunque la causa del fallo **queda sin determinar**):
  - La pregunta pide solo por qué sale el aviso y nombra sus fuentes. Lo que se puede hacer ya está en la tarjeta (REQ-87), y los fragmentos no
    lo responden.
  - `validar` recibe los **valores admitidos** del aviso (vacío en las consultas de la 002, que no cambian). Se quitan del texto sin cita antes
    de buscar cantidades, casando el valor entero con su unidad: «11,5 kg/ha», «1,5 l» o «1,5 kg/ha/año» no casan con «1,5 kg/ha». Un número de
    registro sin letras solo se admite detrás de «nº» o «número».
  - Sin respuesta que mostrar («sin respaldo» o «fuera de ámbito»), el mensaje es propio de los avisos: el de la 002 decía que no estaba en la
    normativa, y el aviso tiene su fuente a la vista. El estado del contrato no cambia.
  - `validar` devuelve también el **motivo** cuando no hay respuesta, de una lista cerrada: `abstencion_sin_respaldo`,
    `abstencion_fuera_de_ambito`, `sin_estado`, `cantidad_sin_cita`, `cita_no_valida` o `sin_citas`. En las preguntas desde un aviso sale en
    `docker compose logs api`; no va en la respuesta de la API ni se registra en las consultas de la 002.
- **Comprobación con 20 llamadas, primera ronda** (2026-12-21, versión f42ee50): **criterio no cumplido**. Se muestran 9 de 20, y 6 de ellas explican el aviso con
  una cita que apoya el motivo (se pedían 18). Se usó el código del servicio, sin tocar el cupo ni la base. Tipos sin probar, porque no están en los datos de
  demostración: `falta_eficacia`, `eficacia_vencida`, `producto_no_figura` y `producto_caducado`.

  | N.º | Aviso | Estado | Explica el motivo con una cita que lo apoya | Motivo registrado y dato que descartó | Citas que no vienen al caso |
  | --- | --- | --- | --- | --- | --- |
  | 1 | Dosis | sin respaldo | — | `cantidad_sin_cita`: «RD 1049/2022» | — |
  | 2 | Dosis | sin respaldo | — | `cantidad_sin_cita`: «RD 1049/2022» | — |
  | 3 | Dosis | sin respaldo | — | `cantidad_sin_cita`: «RD 1049/2022» y «1107/2009» | — |
  | 4 | Dosis | sin respaldo | — | `cantidad_sin_cita`: «RD 1049/2022» | — |
  | 5 | Dosis | sin respaldo | — | `cantidad_sin_cita`: «RD 1049/2022» y «1107/2009» | — |
  | 6 | Dosis | respondida | Sí | — | No |
  | 7 | Dosis | sin respaldo | — | `cantidad_sin_cita`: «RD 1049/2022» | — |
  | 8 | Dosis | sin respaldo | — | `cantidad_sin_cita`: «0,5 kg por hectárea» | — |
  | 9 | Dosis | respondida | No: lo explica bien, pero no cita la dosis máxima | — | Estado «Vigente» |
  | 10 | Dosis | respondida | Sí | — | No |
  | 11 | Cultivo (AMPEXIO) | parcial | Sí | — | La dosis: señala además que supera la máxima |
  | 12 | Cultivo (ACTLET F) | sin respaldo | — | `cantidad_sin_cita`: «dos cultivos» | Anexo III del RD 1311/2012 (no se mostró) |
  | 13 | Cultivo (TRIUMPH) | sin respaldo | — | `cantidad_sin_cita`: «RD 1049/2022» | Estado «Cancelado» (no se mostró) |
  | 14 | Plaga | respondida | Sí | — | La dosis mínima |
  | 15 | Plaga | respondida | Sí | — | No |
  | 16 | Intervalo | sin respaldo | — | `cantidad_sin_cita`: «RD 1049/2022» | — |
  | 17 | Intervalo | respondida | Sí | — | No |
  | 18 | Producto cancelado | parcial | No: «probablemente», y no cita el estado | — | No |
  | 19 | Producto cancelado | parcial | No: cita el estado, pero dice que no sabe por qué sale | — | Anexo III del RD 1311/2012 |
  | 20 | Faltan datos del listado | sin respaldo | — | `abstencion_sin_respaldo` | — |

  - Ninguna respuesta mostrada inventa datos, habla de la época ni propone corregir el tratamiento, aunque la 18 y la 19 nombran la corrección al
    enumerar lo que no han encontrado. Las 11 sin respuesta tienen su motivo registrado.
  - 8 de los 10 descartes se deben al **número de la norma** escrito sin cita. La pregunta nombra ahora «RD 1049/2022, anexo I», así que el primer
    cambio probablemente los ha aumentado: con la pregunta anterior se mostraron las 3 del diagnóstico. Es una muestra pequeña.
  - Los otros dos son el mismo valor escrito de otra forma («kg por hectárea») y un recuento («dos cultivos»).
  - La fuente del producto cancelado que se envía no lleva la fecha de cancelación, y la 18 y la 19 lo dicen.
  - Varias respuestas terminan diciendo que no saben qué hacer con el tratamiento guardado, aunque ya no se les pregunta.
  - No demuestra la causa del fallo de la prueba a mano: aquella pregunta era otra y no quedó registrado su motivo.
- **Segunda ronda de cambios** (2026-12-21, aprobados por el alumno tras los fallos de la comprobación):
  - La pregunta ya no nombra las normas, y entre los valores admitidos están los números de las que son fuente del aviso («1049/2022»); los de
    otras normas y los de artículos siguen descartando.
  - «kg por hectárea» vale como «kg/ha», con la misma cifra exacta. Un recuento («dos cultivos») sigue descartando.
  - La fuente del producto que se envía lleva la fecha de cancelación o la de caducidad, la que cause el aviso; antes solo iba el estado, que
    no demuestra el motivo.
  - Se envían **solo las fuentes del aviso**, sin búsqueda en el corpus: las respuestas citaban fragmentos ajenos (anexo III). Lo que se reutiliza
    de la 002 es la redacción con citas, la validación y el límite, y el corpus del que sale la norma. No hace falta el codificador, así que se puede
    preguntar mientras se carga. El texto informativo nombra solo las normas enviadas.
  - `faltan_datos_listado` y `producto_no_figura` no están entre los tipos que admite la petición (`TipoPreguntable`): 422 antes de reservar la
    consulta. La PWA no muestra el botón en ellos.
  - La pregunta pide citar la **línea que demuestra el aviso**, según su tipo. En los de la eficacia es la del plazo del art. 16.1, que habla del
    registro del tratamiento y no nombra la eficacia: está en el anexo III, sección B (j), que no es fuente del aviso.
- **Comprobación con 20 llamadas, segunda ronda** (2026-12-21, versión 29426d8): **criterio no cumplido**. Se muestran las 20, y 16 explican el aviso
  con una cita que apoya el motivo (se pedían 18). No es comparable sin más con la primera: se hizo después de ajustar con los fallos de aquella y
  con otro reparto de avisos (8 de dosis, 3 de cultivo, 3 de plaga, 2 de intervalo, 2 de producto cancelado y 2 de eficacia; sin «faltan datos del
  listado»). Los dos de eficacia se prepararon quitando la eficacia a dos tratamientos dentro de una transacción que se deshizo. Sin probar:
  `producto_caducado`.

  | N.º | Aviso | Estado | Explica el motivo con una cita que lo apoya | Citas que no vienen al caso |
  | --- | --- | --- | --- | --- |
  | 1 | Dosis | respondida | Sí | No |
  | 2 | Dosis | respondida | Sí | Estado «Vigente» |
  | 3 | Dosis | respondida | Sí | No |
  | 4 | Dosis | respondida | Sí | Estado «Vigente» |
  | 5 | Dosis | respondida | Sí | Estado «Vigente» |
  | 6 | Dosis | respondida | Sí | No |
  | 7 | Dosis | respondida | Sí | No |
  | 8 | Dosis | respondida | Sí | No |
  | 9 | Cultivo (AMPEXIO) | respondida | Sí | No |
  | 10 | Cultivo (ACTLET F) | parcial | No: da los dos cultivos autorizados, pero no confirma que sea la causa | No |
  | 11 | Cultivo (TRIUMPH) | parcial | Sí | Estado «Cancelado» |
  | 12 | Plaga | respondida | Sí | No |
  | 13 | Plaga | respondida | Sí | No |
  | 14 | Plaga | parcial | Sí | No |
  | 15 | Intervalo | parcial | Sí, con una frase confusa sobre el tratamiento anterior | No |
  | 16 | Intervalo | parcial | No: cita el intervalo, pero dice que falta la unidad y no relaciona las fechas | No |
  | 17 | Producto cancelado | parcial | Sí | No |
  | 18 | Producto cancelado | parcial | Sí | No |
  | 19 | Falta la eficacia | parcial | No: cita el plazo, pero la fuente no nombra la eficacia | No |
  | 20 | Eficacia vencida | parcial | No: lo mismo que la 19 | No |

  - Las otras dos condiciones se cumplen: ninguna inventa datos, habla de la época ni propone corregir (la 6, la 14 y la 18 dicen que no saben si se
    puede), y no hay ninguna sin respuesta, así que no hay motivos que registrar.
  - La 2, la 4 y la 5 toman el estado «Vigente», que es del producto, por el del listado o la ficha.
  - Lo que falta en las 4 que no explican: el art. 16.1 no nombra la eficacia (está en el anexo III, que no es fuente del aviso); el listado da el
    intervalo de AMPEXIO como «8», sin unidad; y nada dice que «Vid» no quede cubierta por «Vid de mesa» ni «Vid de vinificación».
  - Era la última ronda de ajustes acordada: no se cambia nada más. El alumno acepta el resultado, sin cumplir el criterio, como limitación
    documentada (`spec.md`, Limitaciones conocidas).
- **Gasto en llamadas reales** (SC-807): T-230, 1 llamada, 0,0028 USD; diagnóstico, 3 llamadas, 0,0076 USD; comprobación, primera ronda,
  20 llamadas, 0,0501 USD; segunda ronda, 20 llamadas, 0,0170 USD; las dos preguntas a mano del alumno,
  0,0034 USD. **Total de la 008: 46 llamadas y 0,0809 USD.** El gasto de la segunda pregunta del alumno se deduce restando a los tokens del día los
  de las llamadas ya contadas.
- **Motivo**: reutiliza todo el asistente de la 002; el contexto del tratamiento es lo que lo une al cuaderno.
- **Alternativas**: un asistente aparte para los avisos (duplicaría la validación de citas).

## R87. Catálogos sin conexión y enlace de productos

- **Decisión**:
  - **Catálogos**: la importación crea `cultivo_listado` (452) y `plaga_listado` (714) con los códigos y nombres que aparecen en los usos, y la
    PWA los descarga con los datos maestros junto con los productos del listado (número, nombre y estado, 2 099). Para ordenar primero las plagas
    autorizadas, descarga también los pares cultivo–plaga de los productos que usa la explotación.
  - **Enlace**: un producto de la 001 está enlazado al del listado si su número de registro coincide **exactamente** tras quitar espacios y
    pasar a mayúsculas. No se quita el prefijo `ES-`: el listado tiene 1 148 números con él y 951 sin él, y son registros distintos. Sin columna
    nueva en `producto`: el enlace se calcula al comprobar.
- **Motivo**: el registro funciona sin conexión (REQ-06) y los catálogos ocupan poco; el enlace calculado no se desincroniza al importar un
  listado nuevo.
- **Alternativas**: descargar todos los usos al móvil (64 065 filas, para nada si los avisos se calculan en la API); guardar el enlace en una FK
  (hay que rehacerlo en cada importación).

## R88. Evaluación de los avisos

- **Decisión** (2026-12-16, comentarios del tutor): `evaluacion/tratamientos.yaml` con tratamientos de referencia construidos por el agente a
  partir de usos reales del listado del 23/11/2026 y **revisados por el alumno**: al menos dos por cada tipo de REQ-81 a REQ-85 y algunos
  correctos, sin avisos. Cada uno lleva sus datos y los avisos esperados (tipo y, si es de una parcela, cuál); los datos y los usos de los
  productos, copiados sin cambios del listado, van una sola vez en una sección común del fichero, para no repetirlos en cada tratamiento
  (decisión del alumno, 2026-12-17). Una fecha `hoy` fija hace repetible el plazo de la eficacia.
  - **SC-801**: `backend/scripts/evaluar_avisos.py` lee el fichero, calcula los avisos con las funciones puras de R83, **sin base de datos, sin
    red y sin llamar a Claude**, y escribe una tabla en Markdown con cada tratamiento, los avisos esperados, los obtenidos y si coinciden. Termina
    con código 1 si alguno no coincide o si hay tratamientos sin revisar. El CI lo ejecuta en cada PR, en el trabajo del backend, y falla por
    debajo del 100 %. La tabla del cierre se versiona en `evaluacion/informes/` para el capítulo de resultados.
  - **SC-804** (privacidad): prueba que inspecciona la petición que se enviaría al modelo al preguntar desde un aviso, con un cliente falso.
- **Motivo**: sin la historia 3, ningún aviso depende del modelo; la evaluación es repetible, gratuita y se puede ejecutar en cada PR. Llevar
  los usos en el fichero evita depender del listado (unos 50 MB, sin versionar) en el CI.
- **Alternativas**: medir con la API (innecesario sin avisos de la IA, y con gasto); leer los usos de la base de datos con el listado importado
  (el CI no tiene el listado); medir con tratamientos reales del alumno (pocos y sin todos los tipos de aviso).

## R90. Completar la eficacia (REQ-93)

- **Decisión**: una versión reducida de T-48 y T-49 de la 001.
  - **API**: `PATCH /api/tratamientos/{id}` con `idOperacion`, `versionBase` y solo `eficacia`; cualquier otro campo da 422 explicando que
    en esta versión solo se completa la eficacia. Si `versionBase` es la actual y el tratamiento no tiene eficacia, la guarda, sube `version` y
    guarda un cambio `correccion` con `id = idOperacion` y las instantáneas anterior y nueva (R4 de la 001: un reintento encuentra el cambio y
    responde 200 sin aplicarlo otra vez). Si la versión no coincide o ya hay eficacia, responde 409 **sin** registrar un conflicto.
  - **PWA**: la operación `corregir_tratamiento` de la cola (ya prevista en el esquema local de la 001), con el mismo vaciado, la misma
    clasificación de respuestas y el mismo «rechazado» de R16: un 409 queda como rechazo que se puede descartar.
- **Motivo**: es lo mínimo para resolver el aviso de REQ-81 con la arquitectura ya hecha; el conflicto completo de R5 (guardar ambas versiones y
  elegir) queda en próximos pasos junto con H6.
- **Alternativas**: H5 completo (fuera del alcance); completar solo con conexión (incumple REQ-06 de la 001, que incluye las modificaciones).

## R89. Plazo de un mes del aviso de eficacia

- **Decisión**: la regla de REQ-07 de la 001 (de fecha a fecha; último día del mes si no existe el día) en una función pura de la API, probada con
  los casos de la spec de la 001 (31 de enero → 28 o 29 de febrero; 30 de marzo → 30 de abril). Solo se usa para el aviso; la columna generada y
  los correos de H5 siguen en próximos pasos.
- **Motivo**: el aviso de REQ-81 necesita el vencimiento y H5 no está implementado.
- **Alternativas**: implementar ya H5 completo (fuera del alcance acordado el 2026-12-01).

## R91. Versión del listado y actualización

- **Decisión**: los avisos usan el listado del MAPA del 23/11/2026. Se actualiza a mano: quien administra el servicio (en el TFG, el alumno)
  descarga el listado nuevo y lo importa desde `backend/` con `uv run --env-file ../.env python scripts/importar_productos.py <fichero.json>
  --fecha AAAA-MM-DD` (el script de la 002, ampliado en T-202). La importación sustituye la anterior en una transacción y guarda la fecha en
  `producto_autorizado.fecha_listado`. Como los avisos no se guardan (R83), la siguiente comprobación, detalle o lista ya usa el listado nuevo;
  el almacén `avisos` de la PWA se renueva en la siguiente sincronización. Cada aviso calculado con el listado lleva `fechaListado`.
- **Motivo**: es lo que ya hace la 002 y basta para la demo; con avisos calculados al vuelo no hay nada que migrar al cambiar de listado.
- **Alternativas**: descarga automática periódica (más piezas de las que pide la demo, principio VII); guardar los avisos con la versión del
  listado (el historial de avisos queda fuera del alcance, spec, Supuestos).
