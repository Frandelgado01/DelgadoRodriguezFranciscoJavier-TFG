# Plan de implementación: Registro de tratamientos en lenguaje natural (versión mínima)

**Rama**: `006-registro-lenguaje-natural` | **Fecha**: 2026-12-17 | **Spec**: [spec.md](spec.md) (aprobada por el alumno el
2026-12-17)

**Estado**: aprobado por el alumno (2026-12-17, «Sí, lo apruebo»); el tutor da paso a empezar (comunicado por el alumno el
2026-12-21); tareas en [tasks.md](tasks.md), pendientes de la aprobación del alumno

**Entrada**: spec de la 006; planes de la 001 (formulario, sesión, PWA sin conexión), de la 002 (cliente de Claude, límite y consumo)
y de la 008 (catálogos del listado y avisos al guardar); constitución v3.0.0.

**Artefactos de esta fase**: [research.md](research.md) (R60–R69) · [data-model.md](data-model.md) ·
[contracts/openapi.yaml](contracts/openapi.yaml) · [quickstart.md](quickstart.md)

## Resumen

El agricultor escribe o dicta una frase. La API la envía a Claude Haiku con la fecha del día y recibe una lista de menciones con su
fragmento literal; descarta las que no están en la frase y devuelve el resto, contando el uso en el límite de la 002. En el móvil, una
función pura empareja las menciones con las parcelas, los productos, los equipos y el catálogo de plagas, y abre el formulario de la
001 con lo emparejado y marcado. Lo que no se empareja queda vacío con lo que se entendió. Guardar sigue el camino normal: validaciones
de la 001 y avisos de la 008. No se guarda nada nuevo en la base de datos.

## Contexto técnico

**Lenguajes**: Python 3.14 y TypeScript, como en la 001, la 002 y la 008.
**Dependencias nuevas**: ninguna. Reutiliza el cliente `anthropic`, la clave y el límite de la 002.
**Almacenamiento**: ninguno nuevo. La frase y las menciones no se guardan; el consumo va a la tabla de la 002.
**Pruebas**: pytest (comprobación de fragmentos sin red; ruta con un cliente de Claude falso), Vitest (emparejamiento, página y
evaluación reproducida), Playwright (un recorrido con la API simulada) y una pasada real de la evaluación con permiso del alumno.
**Plataforma**: la de la 001 (Docker Compose local; el móvil para el dictado).
**Objetivos**: SC-601 a SC-606. La ruta nueva no entra en k6 porque llama a un servicio externo, como la consulta de la 002.
**Restricciones**: el gasto se suma al de la 002 dentro del mismo límite; sin clave en el CI.

## Comprobación de la constitución (v3.0.0)

| Principio | Cómo se cumple | Antes | Después |
| --- | --- | --- | --- |
| I. Spec anclada | Plan derivado de la spec aprobada; sin cambios en las specs de la 001, la 002 ni la 008 | ✅ | ✅ |
| II. Humano en el bucle | El alumno aprueba spec, plan y tareas; visto bueno del tutor antes de implementar; el alumno revisa las frases de referencia y autoriza la pasada real; el agricultor confirma cada borrador | ✅ | ✅ |
| III. Pruebas primero | Cada REQ con escenarios; funciones puras probadas sin red; SC-601 y SC-602 en el CI con respuestas grabadas (R68) | ✅ | ✅ |
| IV. Conformidad con fuente | Versión mínima tal como la describe el principio IV: frase, borrador con los avisos de la 008 y confirmación. Nunca se inventa un dato (R62, R63) | ✅ | ✅ |
| V. Centrado en el agricultor | Mensajes en lenguaje llano; sin conexión o con el límite alcanzado se sigue a mano sin perder la frase | ✅ | ✅ |
| VI. Seguridad y privacidad | Solo salen la frase y la fecha; nada se guarda; la ruta no puede escribir en el cuaderno; frases con intentos de inyección en la evaluación | ✅ | ✅ |
| VII. Simplicidad | Sin tablas nuevas; un formulario; reglas de emparejamiento exactas, sin búsquedas aproximadas | ✅ | ✅ |
| Restricciones técnicas | Haiku; sin dependencias nuevas | ✅ | ✅ |

**Resultado**: se supera la puerta de diseño. El tutor ha dado paso a empezar (2026-12-21); para implementar falta que el alumno
apruebe las tareas.

## Estructura del proyecto

```text
backend/src/cuaderno/
├── borradores/
│   ├── extraer.py         # petición a Claude y lectura de la salida estructurada (R60, R61)
│   ├── comprobar.py       # descartar menciones sin fragmento en la frase, fechas futuras (R62)
│   └── servicio.py        # límite, consumo y errores (R65)
├── api/borradores.py      # POST /borradores/frase
└── esquemas/borrador.py
backend/scripts/evaluar_frases.py   # pasada real que graba las respuestas (R68)
evaluacion/frases.yaml              # frases de referencia revisadas por el alumno (R68)
evaluacion/informes/                # respuestas grabadas e informe de SC-601 a SC-605
frontend/src/borrador/emparejar.ts  # emparejamiento puro con el cuaderno (R63)
frontend/src/paginas/tratamiento/RegistroFrase.tsx  # «Registrar con una frase» (R64)
frontend/src/paginas/tratamiento/Tratamiento.tsx    # valores iniciales y marcas del borrador
```

**Decisión de estructura**: un paquete `borradores` aparte de `consultas`, porque no usa la búsqueda ni el corpus; comparte con ella
solo el cliente y el límite.

## Hitos propuestos

| Hito | Contenido | Se comprueba | Depende de |
| --- | --- | --- | --- |
| H16 Extracción y emparejamiento | Ruta de la API con el modelo falso, comprobación de fragmentos, límite y errores; `emparejar.ts`; borrador del conjunto de frases | Pruebas de REQ-61, REQ-62, REQ-63, REQ-65, REQ-66 y REQ-68 | H13 de la 008 (catálogo de plagas y avisos al guardar) |
| H17 Pantalla, evaluación y cierre | «Registrar con una frase», borrador en el formulario, mensajes sin conexión y de límite, E2E; frases revisadas por el alumno, pasada real y SC-601/SC-602 en el CI; quickstart y converge | Escenarios de la guía; informe con SC-601 a SC-606 | H16 |

Orden (hoja de ruta): la 006 va después de la 008 y es lo primero que se aplaza si falta tiempo. Si se aplaza, la spec y este plan
quedan como base de «Próximos pasos».

## Riesgos

| Riesgo | Respuesta |
| --- | --- |
| El modelo deduce datos que la frase no dice | R62 los descarta en la API; SC-602 lo mide; el agricultor confirma |
| Una palabra que está en el nombre de dos productos dados de alta («Decis» con dos productos que la contienen) | Dos candidatos → vacío y marcado; nunca el más parecido |
| El dictado escribe mal el nombre | Queda vacío con «Has escrito: …» y se elige a mano |
| Haiku 5.5 no acepta la salida estructurada | Plan alternativo de R60, anotado en el registro |
| Falta de tiempo | Es la funcionalidad que se aplaza primero; la 008 ya muestra la unión del registro y el RAG |

## Pendientes

1. Aprobación por el alumno de las tareas y de sus precisiones ([tasks.md](tasks.md)).
2. Revisión por el alumno de las frases de referencia (R68).
3. Permiso del alumno para la pasada real de la evaluación (R68, SC-605).

## Complejidad justificada

Sin piezas que lo requieran: no hay tablas, dependencias ni servicios nuevos.
