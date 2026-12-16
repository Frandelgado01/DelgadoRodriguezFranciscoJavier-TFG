# Plan de implementación: Avisos normativos del cuaderno

**Rama**: `008-avisos-normativos` | **Fecha**: 2026-12-01 | **Spec**: [spec.md](spec.md) (aprobada por el alumno el 2026-12-01 y clarificada
ese día; plan aprobado por el alumno el 2026-12-01; visto bueno del tutor con comentarios el 2026-12-16, aplicados ese día y pendientes de la
revisión del alumno)

**Cambios del 2026-12-16** (comentarios del tutor): sin la revisión con IA de las condiciones de texto libre (R85 retirada, historia 3 a próximos
pasos); versión del listado y actualización (R91); aviso informativo y no vinculante (REQ-87); evaluación determinista en el CI (R88).

**Entrada**: spec de la 008, planes de la 001 (arquitectura, sesión, cola sin conexión, dosis) y de la 002 (corpus, búsqueda, asistente y
listado del MAPA), y constitución v3.0.0.

**Artefactos de esta fase**: [research.md](research.md) (R80–R90) · [data-model.md](data-model.md) ·
[contracts/openapi.yaml](contracts/openapi.yaml) · [quickstart.md](quickstart.md)

## Resumen

Cuando el agricultor pulsa «Guardar», la API compara el borrador con los usos autorizados del listado del MAPA y con el artículo 16 del
RD 1311/2012, y devuelve sus avisos antes de guardarlo; el agricultor corrige o guarda igualmente. Las reglas son funciones puras de la API, sin
IA, y cada aviso cita la fila del listado (con su fecha) y el requisito de condicionalidad que obliga a respetar las condiciones de la
autorización (RD 1049/2022, anexo I, RLG 7), y dice que es informativo y no vinculante. La IA solo interviene si el agricultor pregunta al
asistente de la 002 desde un aviso, con los datos del tratamiento y sin nada identificativo. Para poder comparar, el cultivo, la plaga y el
producto se eligen del listado al registrar. Una evaluación determinista con tratamientos de referencia se ejecuta en el CI (R88).

## Contexto técnico

**Lenguajes**: Python 3.14 y TypeScript, como en la 001 y la 002.
**Dependencias nuevas**: ninguna. Reutiliza el cliente `anthropic`, la búsqueda y la validación de citas de la 002, y la dosis de la 001.
**Almacenamiento**: PostgreSQL 18; columnas nuevas en tablas de la 001 y la 002 y dos tablas de catálogo (data-model).
**Pruebas**: pytest (reglas sin base de datos; endpoints con un cliente de Claude falso), Vitest, Playwright y la evaluación determinista de
R88 en el CI.
**Plataforma**: la de la 001 (Docker Compose local, Chrome para Android).
**Objetivos**: SC-801 y SC-803 a SC-807 (SC-802, retirado). Los avisos entran en k6 como una consulta más (p95 < 300 ms en
`POST /avisos/comprobar`); la pregunta al asistente no, porque llama a un servicio externo.
**Restricciones**: el gasto de la 008 se suma al de la 002 dentro del mismo límite; sin clave en el CI.
**Escala**: 64 065 usos; un tratamiento tiene pocos productos y parcelas, así que cada comprobación lee unas decenas de usos.

## Comprobación de la constitución (v3.0.0)

| Principio | Cómo se cumple | Antes | Después |
| --- | --- | --- | --- |
| I. Spec anclada | Plan derivado de la spec aprobada; los cambios en la 001 y la 002 se hicieron antes en sus specs (2026-12-01) | ✅ | ✅ |
| II. Humano en el bucle | Aprobación del alumno de este plan y de las tareas; visto bueno del tutor a spec y plan (2026-12-16), con cambios que el alumno revisa antes de implementar; el alumno revisa los tratamientos de referencia (R88) | ⚠ | ✅ cuando el alumno apruebe los cambios |
| III. Pruebas primero | Cada REQ tiene escenarios (tabla de la spec); las reglas son funciones puras probadas sin base de datos; SC-801 en el CI en cada PR | ✅ | ✅ |
| IV. Conformidad con fuente | Cada aviso con fuente literal y fecha; base legal contrastada en el corpus (R80); sin cálculos con datos no interpretables (R81). Desde la v3.0.0 el principio incluye la 008 (reglas deterministas, avisos que nunca bloquean, la IA solo explica) y la 006 mínima | ✅ | ✅ (enmienda 2.1.0 → 3.0.0, aprobada por el tutor el 2026-12-16) |
| V. Centrado en el agricultor | Avisos en lenguaje llano con qué hacer; nunca bloquean; el registro sigue funcionando sin conexión con los catálogos en el móvil | ✅ | ✅ |
| VI. Seguridad y privacidad | Al modelo solo van producto, cultivo, plaga, fecha, dosis, el aviso y sus fuentes (REQ-88); SC-804 lo prueba; no se guarda nada nuevo. Es «lo imprescindible para el RAG» | ✅ | ✅ |
| VII. Simplicidad | Reglas como funciones puras en un solo sitio; sin revisión con IA ni tabla de revisiones; enlace de productos calculado, sin FK nueva; actualización del listado a mano con el script de la 002 | ✅ | ✅ |
| Restricciones técnicas | Haiku para el asistente; PostgreSQL; sin dependencias nuevas | ✅ | ✅ |

**Resultado**: se supera la puerta de diseño. Para la de implementación ya están el visto bueno del tutor a la spec y a este plan (2026-12-16) y la
enmienda del principio IV (2.1.0 → 3.0.0, 2026-12-16); falta que el alumno apruebe los cambios del 2026-12-16.

## Estructura del proyecto

```text
backend/src/cuaderno/
├── avisos/
│   ├── codigos.py         # jerarquía de cultivos y plagas (R82)
│   ├── listado.py         # interpretar dosis e intervalo en la importación (R81)
│   ├── plazo.py           # un mes de fecha a fecha (R89)
│   ├── reglas.py          # REQ-81 a REQ-86, funciones puras (R83)
│   └── servicio.py        # lee de la base de datos y llama a las reglas
├── api/avisos.py, catalogo.py
├── esquemas/aviso.py      # y cambios en esquemas/tratamiento.py (codigoCultivo, codigoPlaga)
└── modelos/catalogo.py
backend/scripts/importar_productos.py (amplía el de la 002), evaluar_avisos.py (R88, sin base de datos ni red)
evaluacion/tratamientos.yaml   # R88
evaluacion/informes/           # tabla de esperado frente a obtenido (R88)
frontend/src/paginas/tratamiento/   # catálogos en el formulario y avisos antes de guardar
frontend/src/paginas/cuaderno/      # avisos por tratamiento, lista, fuente, aviso informativo y «Preguntar al asistente»
frontend/src/sync/                  # descarga de catálogos y avisos
```

**Decisión de estructura**: un paquete `avisos` propio, con las reglas separadas de la base de datos, igual que `consultas` en la 002.

## Hitos propuestos

| Hito | Contenido | Se comprueba | Depende de |
| --- | --- | --- | --- |
| H12 Listado y catálogos en el registro | Campos nuevos del listado, catálogos, `codigoCultivo` y `codigoPlaga` en el registro, enlace de productos | Registrar eligiendo cultivo y plaga, también sin conexión | H10 de la 002 (importación), H4 de la 001 |
| H13 Avisos con reglas | Reglas, borrador antes de guardar, detalle, lista, fuentes, aviso informativo, completar la eficacia (REQ-93), tratamientos de referencia y SC-801 en el CI | Escenarios 1 a 3 y 5 a 12 de la guía; tabla de SC-801 | H12; H8 de la 002 (fragmento del RLG 7) |
| H14 Preguntar al asistente | Preguntas al asistente desde un aviso (REQ-88) | Escenario 4 | H13; H9 de la 002 |
| H15 Cierre | E2E y k6 mínimas, quickstart y converge | Informe con SC-801 y SC-803 a SC-807 | H14 |

Orden con la 002 (hoja de ruta): H8 → H10 → H12 → H9 → H13 → H14 → H11 de la 002 y H15 → la 006.

## Riesgos

| Riesgo | Respuesta |
| --- | --- |
| Avisos falsos por usos mal interpretados | Solo se usan formatos probados (R81); lo demás no genera aviso. SC-801 con usos reales |
| Cultivos del agricultor que no están en el catálogo | Se elige el más cercano del árbol (por ejemplo, «Vid»); si no hay ninguno, se dice que no se puede comprobar |
| El tutor pide cambios en la spec | La spec va antes que el código: se cambia y se propaga |
| Falta de tiempo | Lo último son H14 y la 006; los avisos de reglas (H13) ya muestran la unión |
| Se toma el aviso por asesoramiento | Cada aviso dice que es informativo, no vinculante, y que prevalecen la etiqueta y el listado oficial (REQ-87) |

## Pendientes

1. ~~Completar la eficacia de un tratamiento guardado~~: el alumno decide añadirlo (REQ-93, R90).
2. Visto bueno del tutor a la spec y al plan.
3. ~~Enmienda del principio IV de la constitución (incluye la 008 y la versión mínima de la 006)~~: aplicada el 2026-12-16 (v3.0.0).
4. Revisión por el alumno de los tratamientos de referencia (R88).
5. Aprobación por el alumno de los cambios del 2026-12-16.

## Complejidad justificada

| Pieza | Por qué hace falta | Alternativa más simple descartada porque… |
| --- | --- | --- |
| Catálogos del listado en el móvil | El registro tiene que funcionar sin conexión (REQ-06) eligiendo cultivo y plaga | Escribirlos a mano: no se pueden comparar con los usos |
| Endpoint para el borrador | Avisar antes de guardar y servir a la 006 | Guardar y luego comprobar: descartado en la clarificación |
