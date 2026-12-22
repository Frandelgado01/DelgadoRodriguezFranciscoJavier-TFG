# Hoja de ruta del desarrollo

Orden de las funcionalidades del Cuaderno de Campo. Historia: aceptado por el alumno el 2026-10-26; **reducido en la tutoría
anotada el 2026-11-09** (001, 002 y 006); recortado el 2026-11-25 para entregar el 2 de diciembre; y **reorientado el
2026-12-01** tras la revisión del tutor: el registro y las consultas eran «dos aplicaciones distintas», y el TFG se centra en
**unirlas**. Cada funcionalidad implementada recorre las fases 2–7 del ciclo SDD en su propia rama corta (`NNN-nombre`) y se
fusiona en `main` por PR cuando `/speckit-converge` da "Converged" y el pipeline está en verde. Base para los apartados 3.6
(Planificación temporal) y 6 (Próximos pasos).

## Funcionalidades que se implementan

| # | Funcionalidad | Qué aporta | IA en el producto | Base normativa (módulo 04) | Estado |
| --- | --- | --- | --- | --- | --- |
| 001 | Registro de tratamientos fitosanitarios (hasta H4) | Registrar con y sin conexión, con la dosis por hectárea; base del proyecto (PWA, API, base de datos, Docker, CI) | No | RD 1311/2012, art. 16 y anexo III (A y B); Reglamento (UE) 2023/564 | H1–H4 implementados; H4 pendiente de la aprobación del alumno |
| 002 | Consultas normativas (RAG) | Respuestas a dudas citando el artículo, comprobación de la fuente, listado de productos del MAPA y evaluación | Sí: RAG | Corpus: RD 1311/2012, 285/2021, 1048/2022, 1049/2022, 1051/2022, 1054/2022, Reglamento (UE) 2023/564, Decreto 80/2025 (CLM); listado del MAPA | Spec, plan y tareas aprobados; sin implementar |
| 008 | Avisos normativos del cuaderno | **Une el registro con el RAG**: compara cada tratamiento con los usos autorizados y la normativa, avisa de lo que falta o puede no cumplir, cita la fuente y deja preguntar al asistente sobre el aviso | Sí: la IA explica y revisa las condiciones de texto libre; las reglas las calcula el sistema | Listado del MAPA; RD 1311/2012, art. 16; corpus de la 002 | Spec aprobada por el alumno el 2026-12-01; pendiente del tutor |

| 006 | Registro en lenguaje natural (versión mínima) | El agricultor dicta con el teclado del móvil, la IA rellena el borrador del tratamiento, la 008 lo comprueba y el agricultor lo confirma antes de guardar | Sí: LLM (extracción de campos, no RAG) | Constitución, principio V | Después de la 008; lo último si falta tiempo |

**Alcance de la 008** (decisión del alumno del 2026-12-01): una muestra de cada tipo de aviso, no todos. Falta de un dato (eficacia
y plazo de un mes), autorización (producto, cultivo y plaga), dosis, historial (intervalo entre aplicaciones) y condiciones de texto
libre. Para poder comparar, el cultivo, la plaga y el producto se eligen del listado del MAPA al registrar (cambio de la 001).

## Próximos pasos (no se implementan)

Se explican en el apartado final de la memoria, con su base normativa y el orden en que se abordarían. El alcance completo de la
aplicación se describe ahí.

| # | Funcionalidad | Qué aporta | IA en el producto | Base normativa (módulo 04) | Requisitos previos |
| --- | --- | --- | --- | --- | --- |
| 001 H5 | Avisos de plazo completos | Correos de aviso y de vencimiento, «anotado fuera de plazo» y «completado fuera de plazo» (la 008 solo muestra el aviso de eficacia pendiente y permite completarla) | No | RD 1311/2012, art. 16 | 001 |
| 001 H6 | Consulta, corrección e historial | Filtros, correcciones con motivo, anulación, historial y conflictos de sincronización; conservación de tres años | No | RD 1311/2012, art. 16.3 | 001 |
| 008+ | Resto de avisos | Número máximo de aplicaciones por campaña, equipos y carnés, avisos por correo o notificación del móvil | Igual que la 008 | Listado del MAPA; normas por contrastar | 008 |
| 003 | Cosechas con comprobación del plazo de seguridad | "¿Puedo cosechar ya?" sobre los tratamientos reales de la parcela | Usa los datos de producto de la 002 | Listado del MAPA; registro voluntario de apoyo | 001, 002 y 008 |
| 004 | Fertilización y plan de abonado (con el resto de la sección A) | Segunda obligación legal; datos del titular, asesoramiento, zonas y suelo | No | RD 1051/2022, art. 4; RD 1311/2012, anexo III (A y C); Decreto 80/2025 (zonas vulnerables) | Anexos del Decreto 80/2025 |
| 005 | Labores de ecorregímenes con avisos de plazo | Prácticas PAC anotadas en el plazo de un mes | No | RD 1048/2022, arts. 30–45 | 001 |
| 007 | Exportación compatible con el SIEX | Cuaderno exportable según el contenido del anexo II del RD 1054/2022 | No | RD 1054/2022, anexo II; FEGA, documentación técnica SIEX (anexos V y VII) | 001 a 005 |

**Transversal:** las pruebas E2E (Playwright), las de rendimiento (k6) y el pipeline completo (análisis estático y de dependencias,
evaluaciones del RAG y de los avisos) crecen con cada funcionalidad, con lo mínimo que demuestre cada una.

## Orden de trabajo (desde el 2026-12-01)

1. **Cerrar H4 de la 001** con la aprobación del alumno tras la demo.
2. **008: clarificar, planificar y tareas**, con el visto bueno del tutor a la spec y al plan antes de implementar.
3. **Implementar la 002**: corpus y búsqueda (H8), listado del MAPA (H10, antes porque la 008 lo necesita) y respuestas con citas
   (H9).
4. **Implementar la 008**: catálogo del MAPA en el registro, avisos con reglas, fuente y preguntas al asistente, y revisión de
   condiciones de texto libre.
5. **Evaluar**: preguntas de referencia de la 002 y tratamientos de referencia de la 008, en una sola medición final cada uno.
6. **Cierre** (tras la 006 si entra): E2E y k6 mínimos, `/speckit-converge` y fusión en `main`.
7. **006 (versión mínima)**: spec cuando la 008 esté planificada; se implementa tras la 008, y es lo primero que se aplaza si
   falta tiempo.
8. **Memoria en paralelo**, con la unión registro–RAG como eje de los capítulos 4 y 5.

**Por qué este orden:** la 008 depende del corpus, del listado y del asistente de la 002, y del registro de la 001. La evaluación va
al final porque mide el sistema completo.

## Calendario

La entrega ya no es el 2 de diciembre (decisión del alumno, 2026-12-01). **Pendiente:** la nueva fecha de entrega y la de defensa.
Con ellas se reparte el orden de trabajo en el calendario y se dibuja el diagrama de Gantt del apartado 3.6. El recorte del
2026-11-25 queda sustituido por el alcance de arriba; su historia está en el registro del proceso.
