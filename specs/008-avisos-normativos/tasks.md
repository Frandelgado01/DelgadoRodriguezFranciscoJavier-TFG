---
description: "Tareas de implementación de la funcionalidad 008: avisos normativos del cuaderno"
---

# Tareas: Avisos normativos del cuaderno

**Entrada**: `specs/008-avisos-normativos/`: [spec.md](spec.md) (aprobada el 2026-12-01, con REQ-93, y cambiada el 2026-12-16 con los
comentarios del tutor), [plan.md](plan.md), [research.md](research.md) (R80–R91, sin R85), [data-model.md](data-model.md),
[contracts/openapi.yaml](contracts/openapi.yaml), [quickstart.md](quickstart.md) y constitución v3.0.0.

> Aprobadas por el alumno el 2026-12-01 y recortadas el 2026-12-16 con los comentarios del tutor (visto bueno a la spec y al plan; enmienda del
> principio IV aplicada como v3.0.0). Antes de implementar, el alumno aprueba estos cambios (principio II).

**Numeración**: de T-200 a T-236 (T-234 a T-236, propuestas por `/speckit-converge`), para que cada `T-xx` sea único en el proyecto (la 001 llega a T-85 y la 002 a T-143). Se renumeró el
2026-12-16 al recortar, antes de implementar ninguna: las de la revisión con IA de las condiciones de texto libre (historia 3) y la medición de
SC-802 se quitan, y la evaluación pasa a H13. La lista anterior (T-200 a T-236) está en el historial de git.

**Reglas**: las de la 001 y la 002. Un commit por tarea con `Intentos: n`, pruebas primero y en rojo, como mucho 3 intentos, push y CI tras cada
tarea, y parada en el punto de control de cada hito. Cada prueba cita su `REQ-xx`. **Ninguna prueba ni paso del CI llama a la API de Claude**:
se usa el cliente falso de la 002. La única llamada real (T-230) se hace con permiso del alumno, y se anota el gasto.

## Hitos

| Hito | Tareas | Criterio de revisión del alumno |
| --- | --- | --- |
| H12 Listado y catálogos en el registro | T-200 a T-210 (11) | Registrar eligiendo cultivo y plaga de las listas, también sin conexión; un producto dado de alta con un número del listado sale enlazado |
| H13 Avisos con reglas | T-211 a T-225 (15) | Escenarios 1 a 3 y 5 a 12 de la [guía](quickstart.md): avisos antes de guardar, «Guardar igualmente», fuente literal con la fecha del listado, aviso informativo, completar la eficacia y lista de avisos; SC-801 al 100 % en el CI con su tabla |
| H14 Preguntar al asistente | T-226 a T-230 (5) | Preguntar al asistente desde un aviso (escenario 4) |
| H15 Cierre | T-231 a T-233 (3) | Informe con SC-801 y SC-803 a SC-807 y gasto dentro del límite |

Si falta tiempo, lo último es H14; H13 ya muestra la unión del registro con la normativa (plan, Riesgos).

---

## H12: Listado y catálogos en el registro (historia 4)

**Objetivo**: que cada tratamiento tenga el cultivo, la plaga y el producto con los códigos del listado, para poder compararlo.

**Prueba independiente**: registrar un tratamiento eligiendo de las listas y comprobar que quedan los códigos del listado.

- [X] T-200 Fusionar en la rama la 002 con H8 y H10 aprobados (corpus, búsqueda e importación del listado) y comprobar que sus pruebas pasan.
  Generalizar la utilidad de contrato para leer también `specs/008-avisos-normativos/contracts/openapi.yaml`. (Plan, orden de hitos)
- [X] T-201 [P] [US4] Escribir las pruebas (deben fallar) de la interpretación del listado en `backend/tests/unit/test_listado.py`: intervalo
  «7», «7 días», «7-14» y «7-14 días» → 7; «-», «--», vacío y cualquier otro texto → NULL; dosis máxima solo con unidad `Kg/ha` o `l/ha`, y con
  `%`, `ml/Hl`, «(ver nota)» u otras, la dosis se guarda pero no se marca como comparable. Y en
  `backend/tests/integration/test_importar_productos.py`, con una muestra del listado: se guardan `codigo_plaga` (NOT NULL), `dosis_min` y
  `dosis_max` (NUMERIC(12,4), NULL), `unidad_dosis`, `aplicaciones` e `intervalo` literales, `intervalo_min_dias` (SMALLINT, NULL, CHECK > 0) y
  `fecha_cancelacion`; la fecha del listado se guarda como en la 002 (R91); se crean `cultivo_listado` y `plaga_listado` con los códigos de los usos; un código que deja de aparecer y está en un
  tratamiento se conserva; importar dos veces no duplica. (REQ-82, REQ-83, REQ-84, REQ-85, REQ-91; R81)
- [X] T-202 [US4] Implementar `avisos/listado.py`, la migración de las columnas y tablas de T-201 (incluido el índice (`numero_registro`,
  `codigo_cultivo`, `codigo_plaga`) y el cambio de nombre de `agente` a `plaga`) y ampliar `scripts/importar_productos.py`. Pasan las pruebas
  de T-201. (REQ-82 a REQ-85, REQ-91; R81)
- [X] T-203 [P] [US4] Escribir las pruebas (deben fallar) de la jerarquía en `backend/tests/unit/test_codigos.py`: «Vid»
  `0101020700000000` cubre «Vid de vinificación» `0101020702000000` y no al revés; un código se cubre a sí mismo; «Oídios» `8.30` cubre
  «Oídio de la vid» `8.30.2.6`; `8.3` no cubre `8.30`; cadenas vacías o mal formadas no cubren nada. (REQ-83; R82)
- [X] T-204 [US4] Implementar `avisos/codigos.py`. Pasan las pruebas de T-203. (REQ-83; R82)
- [X] T-205 [US4] Escribir las pruebas (deben fallar) del registro con códigos en `backend/tests/integration/test_registrar_tratamiento.py` y
  el contrato: cada parcela de `POST /tratamientos` exige `codigoCultivo` del catálogo (falta o desconocido → 422 con mensaje llano);
  `codigoPlaga` es opcional (null es «otra») y uno desconocido da 422; los dos se devuelven en `GET /tratamientos/{id}` y en la lista, y entran
  en la instantánea del cambio `creacion`, así que un reintento con otro código da 409. (REQ-91)
- [X] T-206 [US4] Escribir la migración (`tratamiento_parcela.codigo_cultivo` TEXT NULL, FK → `cultivo_listado`; `tratamiento.codigo_plaga` TEXT
  NULL, FK → `plaga_listado`), los modelos, los esquemas y el servicio; regenerar `frontend/src/api/openapi.json` y los tipos. Pasan las pruebas de
  T-205. (REQ-91)
- [X] T-207 [P] [US4] Escribir las pruebas (deben fallar) de los catálogos en `backend/tests/integration/test_catalogo.py` y el contrato:
  `GET /catalogo/cultivos`, `/catalogo/plagas` y `/catalogo/productos`; `/catalogo/usos-explotacion` devuelve solo los pares de los productos de
  la explotación; el enlace es exacto tras quitar espacios y pasar a mayúsculas (« es-00123 » enlaza con `ES-00123`; `00123` no); sin sesión,
  401. (REQ-91; R87)
- [X] T-208 [US4] Implementar `api/catalogo.py` y `modelos/catalogo.py`. Pasan las pruebas de T-207. (REQ-91; R87)
- [X] T-209 [US4] Escribir las pruebas (deben fallar) de la PWA en `frontend/tests/sync/catalogo.test.ts` y
  `frontend/tests/paginas/tratamiento.test.tsx`: los catálogos se descargan con los datos maestros a los almacenes `cultivosListado`,
  `plagasListado`, `productosListado` y `usosExplotacion` y se usan sin conexión (H4-5); cada parcela pide el cultivo del catálogo, propuesto con
  el último usado en esa parcela, sin perder especie y variedad (H4-1); la lista de plagas pone primero las autorizadas para el producto y el
  cultivo y permite «otra» (H4-2); dar de alta un producto con un número del listado propone su nombre oficial y su estado (H4-3), y con uno que
  no está se guarda igual (H4-4). (REQ-91, REQ-06)
- [X] T-210 [US4] Implementar la versión 2 de `BaseLocal` en `frontend/src/db/esquema.ts`, `frontend/src/sync/catalogo.ts` y los cambios del
  formulario en `frontend/src/paginas/tratamiento/`. Pasan las pruebas de T-209. (REQ-91)

**Punto de control H12**: un tratamiento registrado sin conexión con cultivo y plaga del listado llega al servidor con sus códigos.

---

## H13: Avisos con reglas (historias 1 y 2)

**Objetivo**: avisar de lo que falta o puede no cumplir, antes de guardar y en el cuaderno, con su fuente, y medirlo de forma determinista.

**Prueba independiente**: los tratamientos de referencia muestran exactamente los avisos esperados (SC-801), en el CI.

- [X] T-211 [P] [US1] Escribir las pruebas (deben fallar) del plazo en `backend/tests/unit/test_plazo.py`: 15 de marzo → 15 de abril; 31 de enero →
  28 de febrero y 29 en bisiesto; 30 de marzo → 30 de abril; 31 de agosto → 30 de septiembre. (REQ-81; R89)
- [X] T-212 [US1] Implementar `avisos/plazo.py`. Pasan las pruebas de T-211. (REQ-81; R89)
- [X] T-213 [P] [US1] Escribir las pruebas (deben fallar) de las reglas en `backend/tests/unit/test_reglas.py`, sin base de datos: H1-1 sin avisos;
  H1-2 falta la eficacia con su vencimiento, y vencida; H1-3 cultivo no autorizado con los autorizados; H1-4 plaga no autorizada; H1-5 producto que
  no figura, cancelado (con la cancelación anterior a la fecha del tratamiento sí; posterior, no) y con la fecha de caducidad anterior a la del
  tratamiento, con un texto que no afirma que esté caducado; H1-6 3 kg en 1 ha con máxima de 2 kg/ha; H1-7 dosis en `%` sin aviso; H1-8 intervalo
  de 10 días con otro tratamiento a 6, antes o después; casos límite de la spec: varios usos (el más permisivo), varias parcelas (cultivo e
  intervalo por parcela, dosis única), unidad distinta de la del uso, plaga «otra», producto sin usos, tratamiento sin códigos
  (`faltan_datos_listado` y ningún otro aviso del listado), cultivo más general que el del uso; los avisos del listado llevan su fecha; mismo
  resultado y mismo orden en dos ejecuciones. (REQ-81 a REQ-86; R83)
- [X] T-214 [US1] Implementar `avisos/reglas.py`, con los mensajes y el qué hacer en plantillas en lenguaje llano. Pasan las pruebas de T-213.
  (REQ-81 a REQ-87; R83)
- [X] T-215 [US1] Escribir las pruebas (deben fallar) de la API en `backend/tests/integration/test_avisos.py` y el contrato: `POST /avisos/comprobar`
  devuelve los avisos sin guardar nada ni contar para el límite, y 422 si los datos no cumplen REQ-02 o REQ-04; `GET /tratamientos/{id}/avisos` y
  `GET /avisos` con los de cada tratamiento; las fuentes llevan la fila del uso literal con la fecha del listado y la cita del RLG 7 del RD 1049/2022
  o del art. 16 del RD 1311/2012 (H2-1, H2-2); otra explotación, 404; corregir la causa hace desaparecer el aviso; importar un listado nuevo
  cambia los avisos de un tratamiento ya guardado y su `fechaListado` (Supuestos, R91). (REQ-80, REQ-86, REQ-87; R80, R84, R91)
- [X] T-216 [US1] Implementar `avisos/servicio.py`, `api/avisos.py` y `esquemas/aviso.py`, localizando en el corpus el fragmento del RLG 7
  (BOE-A-2022-23049, anexo I) y el art. 16 del RD 1311/2012; si no están cargados, el aviso sale solo con la fuente del listado. Regenerar el
  OpenAPI y los tipos. Pasan las pruebas de T-215. (REQ-80, REQ-86, REQ-87; R80, R84, R91)
- [X] T-217 [US1] Escribir las pruebas (deben fallar) de completar la eficacia en `backend/tests/integration/test_completar_eficacia.py` y el
  contrato: `PATCH /tratamientos/{id}` con `idOperacion`, `versionBase` y `eficacia` la guarda, sube `version` y guarda un cambio `correccion` con
  `id = idOperacion` y las instantáneas anterior y nueva; el reintento da 200 sin aplicarla otra vez; otro campo, 422; versión distinta o
  eficacia ya puesta, 409 sin sobrescribir ni registrar un conflicto; otra explotación, 404. (REQ-93; R90)
- [X] T-218 [US1] Implementar el `PATCH` reducido en `servicios/tratamientos.py` y `api/tratamientos.py`. Pasan las pruebas de T-217. (REQ-93; R90)
- [X] T-219 [US1] Escribir las pruebas (deben fallar) de la PWA en `frontend/tests/paginas/tratamiento.test.tsx` y
  `frontend/tests/sync/cola.test.ts`: con conexión, «Guardar» comprueba el borrador y, con avisos, los muestra con el texto informativo de REQ-87
  (H2-7), «Corregir» (vuelve sin guardar) y «Guardar igualmente» (guarda); sin avisos guarda directamente; sin conexión o si falla la
  comprobación, guarda y dice que los avisos llegarán al enviarlo (H1-9, H1-10); completar la eficacia encola `corregir_tratamiento` con
  `versionBase`, funciona sin conexión y un 409 queda como rechazo que se puede descartar (H1-12, H1-13). (REQ-80, REQ-87, REQ-93, REQ-06; R84, R90)
- [X] T-220 [US1] Implementar la comprobación al guardar en `frontend/src/paginas/tratamiento/`, el componente del texto informativo, completar la
  eficacia en `frontend/src/paginas/cuaderno/Detalle.tsx` y la operación en `frontend/src/sync/`. Pasan las pruebas de T-219. (REQ-80, REQ-87,
  REQ-93)
- [X] T-221 [US2] Escribir las pruebas (deben fallar) del cuaderno en `frontend/tests/paginas/cuaderno.test.tsx`: cuántos avisos tiene cada
  tratamiento y la lista de todos (H1-11); cada aviso con su mensaje, qué hacer, el texto informativo (H2-7) y su fuente: la fila del uso con todos
  sus campos y la fecha del listado, o la cita como en la 002 (H2-1, H2-2); los avisos se guardan en el almacén `avisos`, se ven sin conexión y se
  renuevan al sincronizar; un tratamiento pendiente dice que sus avisos llegarán al enviarlo. (REQ-80, REQ-87)
- [X] T-222 [US2] Implementar los avisos del cuaderno en `frontend/src/paginas/cuaderno/` y su descarga en `frontend/src/sync/`. Pasan las pruebas
  de T-221. (REQ-80, REQ-87)
- [X] T-223 [US1] Redactar `evaluacion/tratamientos.yaml` a partir de usos reales del listado del 23/11/2026: al menos dos tratamientos por cada
  tipo de REQ-81 a REQ-85 y cuatro correctos, sin avisos, cada uno con sus datos y los avisos esperados; los datos y los usos de los productos,
  copiados del listado, en una sección común (R88). **El alumno los revisa** (campo `revisada`). Se puede hacer desde el principio del hito. (REQ-92; R88)
- [X] T-224 [US1] Escribir las pruebas (deben fallar) de la evaluación en `backend/tests/unit/test_evaluar_avisos.py`, con un fichero de muestra:
  calcula los avisos con las reglas de T-214 sin base de datos ni red (sin cliente de Claude); la tabla tiene una fila por tratamiento con los
  avisos esperados, los obtenidos y si coinciden, y el total; termina con código 1 si alguno no coincide o hay tratamientos sin revisar.
  (REQ-92; R88)
- [X] T-225 [US1] Implementar `scripts/evaluar_avisos.py`, añadirlo al trabajo del backend en `.github/workflows/ci.yml` (falla por debajo del
  100 %) y versionar en `evaluacion/informes/` la tabla con los tratamientos revisados. Pasan las pruebas de T-224 y SC-801 al 100 %. (REQ-92;
  SC-801)

**Punto de control H13**: escenarios 1 a 3 y 5 a 12 de la guía recorridos por el alumno y SC-801 al 100 % en el CI, con la tabla versionada.

---

## H14: Preguntar al asistente desde un aviso (historia 2)

**Objetivo**: que el agricultor pueda preguntar al asistente por un aviso; es el único uso de la IA en la 008.

**Prueba independiente**: con el cliente falso, la pregunta envía solo los datos permitidos y respeta las reglas de la 002.

- [X] T-226 [US2] Escribir las pruebas (deben fallar) de la pregunta desde un aviso en `backend/tests/integration/test_pregunta_aviso.py`, con el
  cliente falso: la petición lleva solo los datos de REQ-88, la fila del uso y el fragmento del RLG 7 como bloques citables, sin nombres ni correo
  (SC-804, H2-4); la respuesta pasa por las comprobaciones de la 002 y, sin cita, sale como sin respaldo (H2-5); cuenta para el límite; un aviso
  que ya no existe, 404; sin servicio, 503 (H2-6). (REQ-88; R86)
- [X] T-227 [US2] Implementar `POST /avisos/pregunta` reutilizando el servicio de consultas de la 002. Pasan las pruebas de T-226. (REQ-88; R86)
- [X] T-228 [US2] Escribir las pruebas (deben fallar) de la PWA en `frontend/tests/paginas/cuaderno.test.tsx`: «Preguntar al asistente» muestra la
  respuesta con sus citas (H2-3); sin conexión, con el límite o si falla, lo explica sin perder el aviso (H2-6). (REQ-88)
- [X] T-229 [US2] Implementar la pregunta en `frontend/src/paginas/cuaderno/`. Pasan las pruebas de T-228. (REQ-88)
- [X] T-230 **Con permiso del alumno**, hacer una pregunta real desde el aviso de dosis del escenario 2 de la guía, para comprobarla con Haiku.
  Máximo 0,10 USD; anotar el gasto. (REQ-88; SC-807)

**Punto de control H14**: escenario 4 de la guía recorrido por el alumno. Aprobado el 2026-12-21, con la limitación documentada en
`spec.md`.

---

## H15: Cierre

- [X] T-231 Escribir la E2E mínima en `e2e/avisos.spec.ts`, con la API simulada como en la 002: registrar con un aviso de dosis, ver el texto
  informativo, «Guardar igualmente» y abrir la fuente. Añadir `POST /avisos/comprobar` a la prueba k6 de la 001 con p95 < 300 ms. (SC-805;
  REQ-80, REQ-87) **Cerrada el 2026-12-21**: el umbral se cumple en las 3 ejecuciones de GitHub Actions; en el portátil del alumno, no
  (research, R84).
- [X] T-232 Recorrer el [quickstart](quickstart.md), comprobar que cada REQ tiene una prueba que lo cita, medir SC-806 en la demo y ejecutar
  `/speckit-converge`. (Principio III; REQ-80 a REQ-88, REQ-91 a REQ-93) **Cerrada el 2026-12-22**: SC-806 lo midió el alumno (1 min 49 s,
  menos de 2 minutos); el escenario 10 está cubierto solo por su prueba automática
  ([informe de cierre](informe-cierre.md)).
- [X] T-233 **Antes de T-232**, en los avisos de la eficacia (falta y vencida), añadir como segunda fuente el fragmento del anexo III del
  RD 1311/2012 que nombra la eficacia, comprobando antes su texto literal en el corpus. Es una corrección de la fuente que ve el agricultor: el
  art. 16.1 da el plazo, pero no la nombra. Primero la especificación y las pruebas. Llegará también al asistente, que recibe las fuentes del aviso,
  pero **su efecto en las respuestas no se ha medido**. (REQ-81, REQ-87)

**Punto de control H15**: informe de cierre. Aprobado el 2026-12-22: la 008 queda cerrada, con las limitaciones documentadas en `spec.md`
y en el [informe de cierre](informe-cierre.md).

---

## Dependencias y orden

- T-200 necesita H8 y H10 de la 002 (ya fusionadas en la rama). H12 → H13 → H14 → H15. H14 necesita además H9 de la 002 (asistente y límite).
- Dentro de H12: T-201 y T-203 en paralelo → T-202 y T-204 → T-205 y T-207 en paralelo → T-206 y T-208 → T-209 → T-210.
- Dentro de H13: T-211 y T-213 en paralelo → T-212 y T-214 → T-215 → T-216 → T-217 → T-218 → T-219 → T-220 → T-221 → T-222 → T-224 → T-225.
  **T-223 puede hacerse desde el principio**, para que el alumno revise mientras se implementa; T-225 la necesita revisada.
- Dentro de H14: T-226 → T-227 → T-228 → T-229 → T-230.
- La 006 (versión mínima) usa `POST /avisos/comprobar` de T-216.

## Trazabilidad REQ → tareas

| Requisito | Pruebas (antes) | Implementación | Validación |
| --- | --- | --- | --- |
| REQ-80 | T-215, T-219, T-221 | T-216, T-220, T-222 | T-231, T-232 |
| REQ-81 | T-211, T-213, T-233 | T-212, T-214, T-233 | T-225 |
| REQ-82 | T-201, T-213 | T-202, T-214 | T-225 |
| REQ-83 | T-201, T-203, T-213 | T-202, T-204, T-214 | T-225 |
| REQ-84 | T-201, T-213 | T-202, T-214 | T-225, T-231 |
| REQ-85 | T-201, T-213 | T-202, T-214 | T-225 |
| REQ-86 | T-213, T-215 | T-214, T-216 | T-225 |
| REQ-87 | T-215, T-219, T-221 | T-214, T-216, T-220, T-222 | T-231 |
| REQ-88 | T-226, T-228 | T-227, T-229 | T-230 |
| REQ-89, REQ-90 | Retirados (historia 3, próximos pasos) | — | — |
| REQ-91 | T-201, T-205, T-207, T-209 | T-202, T-206, T-208, T-210 | T-232 |
| REQ-92 | T-224 | T-223, T-225 | T-225 (CI) |
| REQ-93 | T-217, T-219 | T-218, T-220 | T-232 |

Criterios de éxito: SC-801 → T-225 (en cada PR); SC-802 → retirado; SC-803 → T-215 y T-221; SC-804 → T-226; SC-805 → T-231; SC-806 → T-232;
SC-807 → T-230 (0,10 USD como máximo, que se suman a los de la 002).

## Phase 16: Convergence

Añadida por `/speckit-converge` el 2026-12-21 (T-232). Propuestas pendientes de la aprobación del alumno: no se implementan sin su permiso.

- [X] T-234 Quitar los espacios de los lados de los códigos de plaga y de cultivo al importar el listado y volver a importarlo, con la prueba
  primero. El listado del 18/12/2026 trae tres con un espacio final: «Gramíneas anuales» (`1.2.1.1 `), «Ciperáceas anuales» y «Ciperáceas
  plurianuales», en 1 602 usos de 106 productos. Al elegirlas de la lista, el servidor rechaza el tratamiento (422), y una plaga que contienen,
  como «Avenas locas», da un aviso falso de plaga no autorizada. per REQ-83, REQ-91 (contradicts)
- [X] T-235 Decir por qué no se compara la dosis cuando la unidad de la cantidad no es la del uso (L frente a kg/ha), o quitarlo de la
  especificación: hoy no se compara y no se dice nada. per Casos límite, REQ-84 (partial)
- [X] T-236 Poner entre las plagas autorizadas del formulario también las que cubre un uso más general, con la jerarquía de REQ-83: hoy
  `plagasOrdenadas` solo compara el código exacto. per US4/AC2 (partial)
