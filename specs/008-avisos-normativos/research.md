# Investigación: Avisos normativos del cuaderno

Decisiones del plan de la 008 (R80 a R89), con su motivo y las alternativas descartadas. Los recuentos del listado del MAPA son del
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
  | Condición «a revisar» (REQ-89) | Condición literal del uso o del producto | — |

  El **RLG 7** del anexo I del RD 1049/2022 (requisitos legales de gestión de la condicionalidad) recoge el artículo 55, frases primera y
  segunda, del Reglamento (CE) 1107/2009, «relativo a la correcta utilización de productos fitosanitarios, que incluirá la aplicación de los
  principios de buenas prácticas fitosanitarias y el cumplimiento de las condiciones establecidas en la autorización de comercialización de
  productos fitosanitario y especificadas en la etiqueta». Está en el corpus de la 002 (BOE-A-2022-23049) y además explica la consecuencia
  práctica: es un requisito de la condicionalidad de las ayudas de la PAC.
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
  | `CondicionamientoEspecifico` | `condicionamiento` (ya estaba) | Revisión de la IA (REQ-89) | 57 958 con texto, 183 caracteres de media |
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

## R85. Revisión de las condiciones con la IA

- **Decisión**:
  1. **Cuándo**: la PWA llama a `POST /api/tratamientos/{id}/revision` justo después de guardar con conexión o de sincronizar, sin esperar la
     respuesta para seguir; el cuaderno muestra «revisando» hasta que llega. La API la ejecuta en esa petición (hasta 25 s) y guarda el
     resultado. Si se repite con los mismos datos y el mismo listado, devuelve el guardado sin llamar al modelo (huella, REQ-90). Sin tareas en
     segundo plano ni *worker*.
  2. **Qué se envía**: el nombre del producto, el cultivo, la plaga, la fecha, la dosis y la lista numerada de condiciones literales de los usos
     aplicables y del producto. Nada identificativo (REQ-89, como REQ-88).
  3. **Qué devuelve**: salida estructurada con una herramienta de esquema fijo: por cada condición, su número, `afecta` (sí o no) y una
     explicación de una o dos frases. El código descarta números que no estén en la lista y **muestra siempre la condición desde la base de
     datos**, nunca el texto del modelo.
  4. **Modelo**: Claude Haiku 5.5, como la 002, con el mismo cliente, tiempo máximo y reintento (R24 de la 002).
  5. **Límite**: cada revisión cuenta como una consulta en `consumo_consulta` (REQ-36 de la 002). Con el límite alcanzado, devuelve 429 con el
     momento en que se puede volver a pedir, y los avisos de reglas siguen.
- **Motivo**: sin esperar al guardar y sin infraestructura nueva (principio VII); el resultado se puede comprobar porque la condición es
  siempre el literal.
- **Alternativas**: `BackgroundTasks` de FastAPI o un *worker* (estado en curso más difícil de mostrar y de probar); texto libre del modelo
  (no se puede validar).

## R86. Preguntar al asistente desde un aviso

- **Decisión**: `POST /api/avisos/pregunta` con el tratamiento y el aviso. La API compone la pregunta («¿Por qué me avisa de … y qué puedo
  hacer?») con los datos permitidos (REQ-88), recupera fragmentos del corpus como en la 002 y añade la **fila del uso** y el **fragmento del
  RLG 7** como bloques citables más. La respuesta pasa por las mismas comprobaciones de la 002 (R25): sin cita, no se muestra. No se guarda.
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

- **Decisión**: `evaluacion/tratamientos.yaml` con tratamientos de referencia construidos por el agente a partir de usos reales del listado y
  **revisados por el alumno**: dos o más por cada aviso de REQ-81 a REQ-85, varios correctos sin avisos, y diez con condiciones de texto libre
  (cinco que afectan y cinco que no). Cada uno lleva los avisos esperados.
  - **SC-801** (reglas): prueba de pytest en cada PR, sin coste: los avisos calculados son exactamente los esperados.
  - **SC-802** (IA): una sola medición final con coste, pidiendo permiso al alumno. No hace falta un juez: la respuesta esperada es sí o no por
    condición, así que se cuentan aciertos, avisos de más y avisos que se escapan.
  - **SC-804** (privacidad): prueba que inspecciona la petición que se enviaría al modelo con un cliente falso.
- **Motivo**: lo determinista se prueba siempre; lo que depende del modelo se mide una vez, como en la 002.
- **Alternativas**: medir con tratamientos reales del alumno (pocos y sin todos los tipos de aviso).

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
