<!--
Informe de impacto de sincronización
- Versión: 2.1.0 → 3.0.0 (MAJOR: se redefine el principio IV). Enmienda propuesta por el agente en el plan de la 008
  (2026-12-01) y aprobada por el tutor (correo del 2026-12-16) y por el alumno.
- Motivo: el tutor revisó el 2026-12-01 que el registro de tratamientos (001) y las consultas normativas (002) eran
  «dos aplicaciones distintas»; la 008 las une avisando, sin bloquear, de lo que puede no cumplir cada tratamiento.
  El alumno devolvió ese día al alcance una versión mínima de la 006. El tutor da su visto bueno el 2026-12-16 con
  estos límites: la 008 solo hace comprobaciones deterministas contra el listado del MAPA y la IA solo explica el
  aviso; la 006 es mínima (texto escrito, que puede venir del dictado del teclado del móvil; la IA rellena el
  borrador y el agricultor lo confirma); lo demás es trabajo futuro.
- Principios modificados: IV. Conformidad normativa con fuente (alcance del producto: se añaden los avisos
  normativos de la 008 y la versión mínima de la 006; reglas de los avisos).
- Secciones modificadas: ninguna más.
- TODO pendientes: ninguno.
- Enmiendas pendientes: ninguna.
- Plantillas: .specify/templates/*.md ✅ sin cambios.
- Documentos que la citan: specs/008-avisos-normativos/plan.md y tasks.md ✅ pasan a citar la v3.0.0;
  specs/001-registro-tratamientos/plan.md y specs/002-consultas-normativas/plan.md ⚠ citan versiones anteriores; su
  comprobación de constitución no cambia, porque la enmienda no les quita ni les añade obligaciones.
- Historial: 1.0.0 → 1.1.0 (2026-10-27, MINOR): umbrales de k6 y TODO(METRICAS_RAG). 1.1.0 → 1.1.1 (2026-10-27,
  PATCH): límite de 3 intentos de corrección por tarea en el bucle de implementación. 1.1.1 → 2.0.0 (2026-11-09,
  MAJOR): principios II y IV y "IA del producto", acuerdos de la tutoría anotada el 2026-11-09. 2.0.0 → 2.1.0
  (2026-12-16, MINOR): "Métricas del RAG" con SC-101 a SC-106 y SC-108 de la 002, aprobada por el alumno.
  2.1.0 → 3.0.0 (2026-12-16, MAJOR): principio IV con la 008 y la 006 mínima, aprobada por el tutor el 2026-12-16.
-->

# Constitución del Cuaderno de Campo

## Principios fundamentales

### I. La especificación es la fuente de verdad (*spec-anchored*)

- Todo comportamiento del sistema MUST estar descrito en un `spec.md` versionado antes de implementarse.
- Un cambio de requisito MUST hacerse primero en `spec.md` y propagarse después a `plan.md`, `tasks.md`,
  código y pruebas, en ese orden.
- El código que no corresponda a ningún requisito MUST eliminarse o motivar un cambio de la especificación.
- No se promete regenerar código idéntico: la conformidad con la especificación se demuestra con pruebas y con
  `/speckit-converge`.

**Motivo:** la especificación viva es lo que hace el sistema mantenible y auditable ante cambios normativos.

### II. Humano en el bucle

- El alumno MUST aprobar de forma explícita cada artefacto (constitución, especificación, plan, tareas) antes
  de pasar a la fase siguiente.
- El tutor MUST dar su visto bueno a la especificación y al plan de cada funcionalidad antes de implementarla, y
  revisa la PR al cerrar cada hito.
- Ningún cambio llega a `main` sin que el alumno lo haya revisado y entendido.
- Las decisiones del alumno (aceptar, rechazar o cambiar una propuesta de la IA) MUST quedar en
  `docs/proceso/registro-iteraciones.md`.

**Motivo:** el alumno responde del TFG; lo que no entiende no lo puede defender.

### III. Pruebas primero y trazabilidad (NO NEGOCIABLE)

- Cada requisito `REQ-xx` MUST tener criterios de aceptación Dado/Cuando/Entonces verificables.
- Los criterios de aceptación MUST convertirse en pruebas antes de implementar la tarea; la prueba falla
  primero y pasa después.
- Cada tarea `T-xx` MUST enlazar a su `REQ-xx`; cada commit de implementación empieza por `T-xx:`; cada prueba
  indica en su nombre o docstring el `REQ-xx` que verifica.
- Una funcionalidad no se da por terminada si algún `REQ-xx` no tiene prueba que pase.

**Motivo:** la cadena REQ → T → commit → prueba es la evidencia de que el producto cumple lo especificado.

### IV. Conformidad normativa con fuente

- Cada requisito derivado de una norma MUST citar la norma concreta (artículo o ficha oficial). Ámbito:
  normativa europea directamente aplicable, estatal y de Castilla-La Mancha.
- El producto implementa el registro de tratamientos fitosanitarios, las consultas normativas (RAG), los avisos
  normativos del cuaderno y una versión mínima del registro en lenguaje natural. Fertilización, labores, cosechas
  y la exportación compatible con el SIEX quedan como próximos pasos; los datos se nombran según el anexo V del
  SIEX para facilitarla. No hay integración real con el SIEX.
- Los avisos normativos MUST calcularse con reglas deterministas contra el listado de productos autorizados del
  MAPA (producto autorizado, cultivo y plaga, dosis máxima, intervalo entre aplicaciones) y las obligaciones del
  cuaderno, citar su fuente con la fecha del listado y decir que son informativos. MUST NOT bloquear el
  registro. La IA no genera ni cambia avisos: solo explica uno cuando el agricultor pregunta.
- El registro en lenguaje natural es mínimo: el agricultor escribe el tratamiento (puede usar el dictado del
  teclado del móvil), la IA rellena un borrador con los avisos y el agricultor lo confirma antes de guardar. Lo
  demás queda como trabajo futuro.
- El módulo RAG MUST citar la fuente de cada respuesta. Si no encuentra respaldo en el corpus, MUST decir que
  no lo sabe en lugar de responder.
- Nunca se inventan datos normativos, plazos ni cifras.

**Motivo:** un error normativo puede costar al agricultor sanciones o ayudas.

### V. Centrado en el agricultor

- Las tareas de registro MUST poder hacerse desde el móvil en el campo, por texto o voz, en lenguaje natural.
- El registro de datos MUST funcionar sin conexión y sincronizarse al recuperarla (PWA).
- Todo registro que la IA genere a partir de lenguaje natural MUST mostrarse al agricultor para que lo confirme
  antes de guardarse.
- Los avisos de obligaciones y plazos MUST usar lenguaje llano, sin jerga jurídica innecesaria.

**Motivo:** el objetivo del TFG es reducir el tiempo y la fricción que la normativa supone para el agricultor.

### VI. Seguridad y privacidad

- Nunca se suben secretos al repositorio: las claves van en `.env` (ignorado) y las variables se documentan
  en `.env.example`.
- Los datos personales y de la explotación se tratan conforme al RGPD: mínimos necesarios y sin enviarse a
  servicios externos salvo lo imprescindible para el RAG.
- El pipeline MUST incluir análisis estático y de dependencias; una vulnerabilidad alta o crítica bloquea la
  fusión.

**Motivo:** el código generado por IA puede introducir dependencias inseguras o exponer datos.

### VII. Simplicidad

- Se implementa solo lo que pide la especificación (YAGNI); toda complejidad añadida MUST justificarse en
  `plan.md`.
- Se prefiere la solución más simple que cumpla los criterios de aceptación.

**Motivo:** el alcance y el tiempo de un TFG son limitados, y el código simple es más fácil de revisar.

## Restricciones técnicas

- **Frontend:** PWA con React + TypeScript.
- **Backend:** Python + FastAPI.
- **Datos:** PostgreSQL con pgvector (una sola base de datos para datos y vectores).
- **IA del producto:** Claude API con gasto propio mínimo y un límite de gasto de unos 10 € en la consola;
  generación con Claude Haiku; embeddings con Voyage AI (cuota gratuita) o con un modelo local, a decidir en el
  plan de la 002. Un modelo local de generación se evalúa solo como alternativa (pendientes-tutor #14).
- **Pruebas:** pytest (unitarias e integración), Playwright (E2E), k6 (rendimiento).
- **Umbrales de rendimiento (k6):** con 20 usuarios virtuales durante 2 minutos sobre una base sembrada con
  50 explotaciones (30 parcelas y 1 000 tratamientos cada una), el pipeline MUST fallar si no se cumple:
  menos del 1 % de peticiones fallidas (`http_req_failed: rate<0.01`); p95 < 500 ms al registrar un tratamiento;
  p95 < 300 ms en consultas y resto de peticiones. Son **umbrales iniciales** (plan 001, research R12) y se
  revisarán con las mediciones de la fase 7.
- **Métricas del RAG:** las fija la funcionalidad 002 (criterios de éxito de su spec; research R28) y se miden
  con un conjunto de preguntas de referencia versionado y revisado por el alumno, con un conjunto de ajuste y
  otro final distintos (REQ-43). Umbrales iniciales:
  - **Recuperación (SC-101):** en al menos el 90 % de las preguntas con respuesta, el artículo esperado está
    entre los fragmentos recuperados.
  - **Fidelidad (SC-102):** al menos el 90 % de las afirmaciones están respaldadas por el extracto citado, según
    un modelo juez distinto del que genera; junto al resultado se informa del acuerdo del juez con el
    etiquetado a mano del alumno.
  - **Cita correcta (SC-103):** en al menos el 85 % de las preguntas con respuesta, se cita el artículo esperado.
  - **Abstención (SC-104):** dice que no lo sabe en al menos 9 de cada 10 preguntas sin respuesta y en no más
    del 10 % de las que la tienen.
  - **Citas (SC-105):** el 100 % de las respuestas mostradas tiene al menos una cita, y el 100 % de los
    fragmentos citados coincide con el corpus.
  - **Tiempo (SC-106):** el 95 % de las respuestas llega en menos de 15 s con conexión.
  - **Gasto (SC-108):** la evaluación y la demo caben en el límite de gasto de "IA del producto".

  Son umbrales orientativos: con 40 preguntas, cada pregunta con respuesta pesa más de 3 puntos. El pipeline
  mide SC-101 con el conjunto de ajuste en cada PR, sin llamar al modelo, y solo informa del resultado; lo que
  llama al modelo se ejecuta a mano, con el visto bueno del alumno. El conjunto final se evalúa una sola vez y no
  se usa para ajustar el sistema: un umbral no alcanzado se informa en la memoria y no se corrige a la vista de
  ese resultado.
- **CI/CD:** GitHub Actions; contenedores Docker.
- **Despliegue:** local con Docker Compose y demo; sin despliegue público.
- **Idioma:** artefactos, interfaz, commits y documentación en español.

## Flujo de desarrollo y puertas de calidad

- **Ciclo SDD:** Constitución → Especificar → Clarificar → Planificar → Tareas → Implementar → Validar. Cada
  funcionalidad nueva recorre las fases 2 a 7 como una iteración corta.
- **Ramas:** `main` siempre estable. Una rama corta por funcionalidad, fusionada por PR. La documentación puede
  ir directa a `main`.
- **Puertas de fusión:** una PR solo se fusiona si (1) el pipeline está en verde, (2) `/speckit-converge` no
  deja tareas pendientes y (3) el alumno la ha revisado.
- **Bucle de implementación:** el agente itera implementar–probar–corregir con un límite de **3 intentos de
  corrección por tarea**. Un intento es cada cambio de código seguido de una ejecución de las pruebas de la tarea
  que siguen fallando; la primera ejecución en rojo (la esperada al escribir las pruebas primero) no cuenta, y un
  fallo del CI en esa tarea cuenta como un intento. Si alcanza el límite, se detiene sin hacer commit y consulta
  al alumno, presentando las pruebas que fallan, lo intentado y si cree que el requisito está mal definido; en
  ese caso se vuelve a la fase 2. El número es una propuesta del agente, sin fuente.
- **Commits:** uno por tarea, en español; en implementación empiezan por `T-xx:`.
- **Registro:** cada iteración relevante se anota en `docs/proceso/registro-iteraciones.md` en el mismo commit
  que el trabajo que registra.

## Gobernanza

- Esta constitución prevalece sobre cualquier otra práctica del proyecto. `CLAUDE.md` y
  `docs/proceso/forma-de-trabajo.md` la desarrollan y no pueden contradecirla.
- **Enmiendas:** las propone el alumno o el agente; las aprueba el alumno, y el tutor si afectan a un principio.
  Cada enmienda se anota como decisión en el registro.
- **Versionado semántico:** MAJOR si se elimina o redefine un principio; MINOR si se añade un principio o
  sección o se amplía de forma material; PATCH si solo se aclara la redacción.
- **Cumplimiento:** cada `plan.md` MUST superar la comprobación de constitución antes de generar tareas, y cada
  PR se revisa contra estos principios.

**Versión**: 3.0.0 | **Ratificada**: 2026-10-23 | **Última enmienda**: 2026-12-16
