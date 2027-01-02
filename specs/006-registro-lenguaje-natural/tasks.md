---
description: "Tareas de implementación de la funcionalidad 006: registro de tratamientos en lenguaje natural (versión mínima)"
---

# Tareas: Registro de tratamientos en lenguaje natural (versión mínima)

**Entrada**: `specs/006-registro-lenguaje-natural/`: [spec.md](spec.md) y [plan.md](plan.md) (aprobados por el alumno el 2026-12-17; el tutor
le ha dicho que empiece, según comunica el alumno el 2026-12-21), [research.md](research.md) (R60–R69), [data-model.md](data-model.md),
[contracts/openapi.yaml](contracts/openapi.yaml), [quickstart.md](quickstart.md) y constitución v3.0.0.

> **Estado**: aprobadas por el alumno el 2026-12-22 (principio II), con las cinco precisiones. La implementación empieza cuando la 008
> esté cerrada (T-300).

**Numeración**: de T-300 a T-318, para que cada `T-xx` sea único en el proyecto (la 008 llega a T-236).

**Reglas**: las de la 001, la 002 y la 008. Un commit por tarea con `Intentos: n`, pruebas primero y en rojo, como mucho 3 intentos, push y CI
tras cada tarea, y parada en el punto de control de cada hito. Cada prueba cita su `REQ-xx`. **Ninguna prueba ni paso del CI llama a la API de
Claude.** Las únicas llamadas reales son las de T-314 y T-316, cada una con permiso del alumno; su gasto se anota en `research.md`, no en el
registro del proceso.

## Precisiones aprobadas (2026-12-22)

Salen de contrastar el plan con la 008 ya implementada. El alumno las aprobó junto con las tareas; T-301 las lleva a los artefactos.

1. **Plaga (R63).** El plan pide que el nombre sea igual al del catálogo. Los nombres del listado son largos («Mildiu de la vid, Plasmopara
   viticola»; «Áfidos, pulgones, Aphididae»), así que «mildiu» o «pulgón» no coincidirían nunca y el aviso de plaga no se podría calcular.
   Propuesta: si no hay un nombre igual, usar la regla de palabras completas del producto, con singular y plural, **solo entre las plagas
   autorizadas** para el producto y el cultivo ya emparejados. Con una sola coincidencia se elige; con ninguna o varias, queda el texto escrito,
   sin plaga del listado, marcado para que el agricultor la elija. No es una búsqueda aproximada.
2. **Valores (R62).** Hoy se comprueba que el fragmento esté en la frase, pero no que el valor salga del fragmento: «2 litros» podría volver con
   cantidad 20. Propuesta: descartar también la cantidad que no figure en el fragmento, en cifra o en letra, y el texto que no esté en él.
3. **Fecha no mencionada.** El formulario normal propone la de hoy; la spec (casos límite) pide que quede vacía si la frase no la dice. Se aplica
   el caso límite, más concreto que la regla general de REQ-64, y se precisa REQ-64.
4. **Pasada real (REQ-69, R68).** En la 008 la misma pregunta dio respuestas distintas. Propuesta: una sola pasada autorizada, con cada frase
   repetida 3 veces y sin elegir la mejor. Antes, una prueba previa con frases distintas de las de referencia.
5. **Paso del borrador al formulario (R64).** Se pasa en memoria, como `mensaje.ts`, y no en el historial del navegador, que lo conservaría al
   recargar (REQ-61).

## Hitos

| Hito | Tareas | Criterio de revisión del alumno |
| --- | --- | --- |
| H16 Extracción y emparejamiento | T-300 a T-310 (11) | Pruebas de REQ-61 a REQ-63, REQ-65, REQ-66 y REQ-68; frases de referencia propuestas |
| H17 Pantalla, evaluación y cierre | T-311 a T-318 (8) | Escenarios de la [guía](quickstart.md); informe con SC-601 a SC-606 |

---

## H16: Extracción y emparejamiento (historia 1)

**Objetivo**: de una frase, obtener solo los datos que dice y emparejarlos con el cuaderno, sin pantalla todavía.

**Prueba independiente**: con el cliente de Claude falso y un cuaderno de prueba, la frase del escenario 1 da los valores esperados.

- [X] T-300 Fusionar en la rama la 008 ya cerrada (H15 aprobado) y comprobar que sus pruebas pasan. Hacer que la utilidad de contrato lea también
  `specs/006-registro-lenguaje-natural/contracts/openapi.yaml`. (Plan, orden de hitos)
- [X] T-301 Llevar las precisiones aprobadas a `spec.md` (REQ-62, REQ-63, REQ-64 y REQ-69), `research.md` (R61 a R64 y R68), `data-model.md` y
  `quickstart.md`. (Principio I)
- [X] T-302 [P] [US1] Escribir las pruebas (deben fallar) de `backend/tests/unit/test_comprobar_menciones.py`: se conserva la mención cuyo
  fragmento está en la frase, sin contar mayúsculas, tildes ni espacios; se descarta la que no está, la de tipo desconocido, la fecha futura o
  mal formada, la cantidad que no figura en el fragmento («2» y «dos» valen para 2; «20», no) y el texto que no está en él; una unidad distinta
  de kg, l o ha es `otra`; la lista vacía es válida. (REQ-62, REQ-65; R62)
- [X] T-303 [US1] Implementar `borradores/comprobar.py`, función pura sin red. Pasan las pruebas de T-302. (REQ-62, REQ-65; R62)
  Corregida el 2026-12-30: fragmento sin cortar palabras ni números y un solo valor por número («dos litros y medio» → 2,5).
  Corregida otra vez el 2026-12-30, tras H16: la mención de fecha futura o no reconocida se conserva sin `fecha` (REQ-65).
  Segunda corrección de los números, tras H16: «1.000» vale 1000, «litro y medio» vale 1,5 y «cuarto» no se lee (REQ-62).
  Corrección de la unidad y los envases: la unidad en el fragmento, un solo número por producto y la cantidad descartada conservada
  con la unidad `otra` (REQ-62, REQ-65).
- [X] T-304 [P] [US1] Escribir las pruebas (deben fallar) de `backend/tests/unit/test_extraer.py` con un cliente falso: la petición lleva solo la
  instrucción, la fecha del día y la frase; la frase va delimitada y no puede cerrar el delimitador; modelo, esfuerzo, `max_tokens` y esquema de
  R60 y R61; un error de la API, un final distinto de `end_turn` o una salida que no cumple el esquema dan `NoDisponible`. (REQ-61, REQ-62,
  REQ-68; SC-603; R60, R61, R67)
- [X] T-305 [US1] Implementar `borradores/extraer.py` con el cliente de la 002. Pasan las pruebas de T-304. (REQ-61, REQ-62, REQ-68; R60, R61)
- [X] T-306 [US2] Escribir las pruebas (deben fallar) de `POST /borradores/frase` en `backend/tests/integration/test_borradores.py` y el
  contrato: 200 con las menciones comprobadas, la fecha del día en hora peninsular y las consultas restantes; lista vacía si no hay tratamiento;
  401 sin sesión; 422 con la frase vacía o de más de 500 caracteres, sin contar; 429 con el mensaje de la 002 y sin llamar al modelo; 503 sin
  clave, con fallo o con salida no válida, devolviendo el uso; responde aunque el modelo de búsqueda se esté cargando; comparte el contador con
  las consultas; no cambia ninguna tabla del cuaderno; una marca en la frase no aparece en los registros ni en la base. (REQ-60, REQ-61, REQ-66,
  REQ-67, REQ-68; SC-603, SC-606; R65, R66)
- [X] T-307 [US2] Implementar `borradores/servicio.py`, `api/borradores.py` y `esquemas/borrador.py`; regenerar `frontend/src/api/openapi.json` y
  los tipos. De las menciones descartadas se registra solo cuántas y por qué regla, nunca su texto. Pasan las pruebas de T-306. (REQ-61, REQ-66 a
  REQ-68; R65, R66)
- [X] T-308 [P] [US1] Escribir las pruebas (deben fallar) de `frontend/tests/borrador/emparejar.test.ts`: parcela por número de orden o nombre;
  producto por número de registro o palabras completas («Decis» → «DECIS EVO»); equipo por palabras completas; plaga según la precisión 1
  («pulgón» → «Áfidos, pulgones, Aphididae» con DECIS EVO en cebada; «mildiu» sin producto → texto marcado); cero o varios candidatos → vacío y
  marcado con lo que se entendió, salvo la plaga, que conserva el texto; los elementos de baja no cuentan; cantidad solo en kg o l (`l` del
  contrato es `L` en el formulario); superficie solo en ha y con una parcela; varias fechas → vacía y marcada; varias parcelas y mezclas de
  productos; sin mención de fecha, vacía. (REQ-63, REQ-65; R63)
- [X] T-309 [US1] Implementar `frontend/src/borrador/emparejar.ts`, función pura que recibe las menciones y los catálogos de `leerCatalogos` y
  devuelve los valores y las marcas. Reutiliza `plagasOrdenadas` y la propuesta de cultivo del formulario. Pasan las pruebas de T-308. (REQ-63,
  REQ-65; R63)
  Corregida el 2026-12-30: entre varias plagas autorizadas que coinciden, la que contiene a todas las demás («pulgón» → 6.2.2.3.3).
  Corregida otra vez el 2026-12-30: una mención de fecha sin `fecha` deja la fecha vacía y marcada con su fragmento (REQ-65).
  Y otra: una mención con la unidad `otra`, aunque no tenga cantidad, deja la cantidad vacía y marcada (REQ-65).
  Corregida el 2027-01-02, a partir de A03 en T-314: antes de comparar se quita un solo artículo inicial de lo dicho (equipos, productos y
  plagas) y, en las parcelas por nombre, también del nombre de la parcela (R63).
- [X] T-310 [P] [US1] Proponer `evaluacion/frases.yaml`: 20 frases de referencia (22 tras H16) con su fecha del día, su cuaderno de prueba y el borrador esperado,
  todas con `revisada: false`; y, aparte, 5 frases de ajuste que no se cuentan en los resultados. Casos: completa, sin coincidencia, ambigua, sin
  fecha, fecha relativa, varias fechas, unidad no válida, mezcla, varias parcelas, sin tratamiento e instrucciones. (REQ-69; R68)
  Tras H16 (2026-12-30) se añade F21, con una fecha futura (REQ-65), y F22, con dos garrafas de 5 litros (REQ-62, REQ-65).

**Punto de control H16**: pruebas en verde y frases propuestas. El alumno empieza a revisarlas (T-315). Aprobado por el alumno el 2026-12-30, con tres correcciones antes de H17 (plaga general, fecha futura marcada y
números: miles, «litro y medio» y «cuarto»).

---

## H17: Pantalla, evaluación y cierre (historias 1 y 2)

**Objetivo**: que el agricultor rellene el formulario con una frase, y medir cuánto acierta.

**Prueba independiente**: escenarios 1 a 11 de la guía.

- [X] T-311 [US1] [US2] Escribir las pruebas (deben fallar) de `frontend/tests/paginas/registro-frase.test.tsx` y
  `frontend/tests/paginas/tratamiento.test.tsx`: «Registrar con una frase» junto al registro normal; campo de 500 caracteres con el aviso de datos
  personales y de servicio externo; formulario con las marcas «De la frase» y «Has escrito: …»; al cambiar un campo desaparece su marca; los no
  mencionados quedan como en el formulario normal, salvo la fecha; nada en Dexie hasta «Guardar»; al guardar, las validaciones de la 001 y los
  avisos de la 008; sin conexión no llama a la API; con 429 y 503, mensaje llano, la frase sigue escrita y se puede abrir el formulario vacío; con
  la lista vacía, dice que no ha entendido un tratamiento. (REQ-60, REQ-64, REQ-67; R64)
- [X] T-312 [US1] [US2] Implementar `paginas/tratamiento/RegistroFrase.tsx`, su ruta y los valores iniciales con marcas en `Tratamiento.tsx`. El
  borrador se pasa en memoria. Pasan las pruebas de T-311. (REQ-60, REQ-64, REQ-67; R64, R69)
- [X] T-313 [US1] Escribir primero las pruebas y después `backend/scripts/evaluar_frases.py`: exporta las frases a JSON para la PWA (una prueba
  comprueba que coincide con el YAML), y con `--real` graba respuestas, tokens, gasto y tiempos, con límite de llamadas y de gasto; se niega si
  queda alguna frase sin revisar. Prueba de Vitest que reproduce las respuestas con `emparejar.ts` y calcula SC-601 y SC-602; hasta T-316 usa
  respuestas simuladas, señaladas como tales. (REQ-69; SC-601, SC-602; R68)
  *Hecho (2027-01-02)*: la lógica está en `backend/src/cuaderno/borradores/evaluacion.py` y el script solo la llama. La exportación
  (`evaluacion/frases.json`) pasa cada repetición por `comprobar`, como la API, y lleva el cuaderno de prueba con la forma de los catálogos de la
  PWA. Las respuestas simuladas (`evaluacion/respuestas-simuladas.yaml`, una repetición por frase) llevan a propósito errores que el modelo
  podría cometer, y la prueba comprueba que no llegan al formulario. `--conjunto ajuste` sirve para T-314. La pasada real se prueba con un
  cliente falso y el script nunca se ha ejecutado con `--real`. La medida está en `frontend/tests/borrador/medir.ts`.
- [X] T-314 **Con permiso del alumno**, prueba previa con las 5 frases de ajuste, una llamada por frase y 0,02 USD como máximo: comprobar que Haiku
  acepta el esquema (R60). Aquí se ajusta la instrucción si hace falta; con T-316 hecha, ya no. (REQ-62; R60)
  *Hecho (2027-01-02)*: las 5 salidas cumplen el esquema. En A03 el modelo devolvió el equipo como «la mochila» y `emparejar` no lo
  reconocía. Se corrigió `emparejar` (artículo inicial, R63) sin cambiar la instrucción ni repetir las llamadas. Con las 5 respuestas
  ya grabadas, pasadas otra vez por `comprobar` y `emparejar`, los 5 borradores coinciden con lo esperado. Gasto y respuestas en R68.
- [X] T-315 **El alumno** revisa las 22 frases y sus borradores esperados, corrige lo que haga falta y las marca con `revisada: true`. Va en su
  propio commit. (REQ-69; principio II)
  *Hecho (2027-01-02)*: el alumno revisó F01 a F22 con sus borradores esperados, con la ayuda de Claude en la aplicación de escritorio, que
  se las explicó, y todas son correctas sin cambios. El agente solo puso la marca `revisada: true` y volvió a exportar `evaluacion/frases.json`.
- [ ] T-316 **Con permiso del alumno**, pasada real única: 22 frases por 3 repeticiones (66 llamadas) y menos de 0,10 USD. Criterio fijado antes de
  medir: SC-601 (90 %) y SC-602 (100 %) sobre todas las repeticiones, y se informa también de cada una. Si no se cumple, no se ajusta ni se
  repite: se para y decide el alumno. Las respuestas grabadas sustituyen a las simuladas en el CI. (REQ-69; SC-601, SC-602, SC-604, SC-605)
  *Pasada hecha (2027-01-02), pendiente de la decisión del alumno*:
  - SC-601: 94,9 %. Cumple.
  - SC-602: 97,4 %. **No cumple**: la plaga de F06 y la de F13, en las 3 repeticiones.
  - SC-604: 100 % de las llamadas por debajo de 10 s. SC-605: 0,0122 USD.
  - No se ha sustituido nada. Detalle en R68.
- [ ] T-317 [US1] Escribir la E2E mínima en `e2e/frase.spec.ts` con la API simulada: frase, borrador con marcas, corregir un campo, aviso de dosis
  de la 008, «Guardar igualmente» y tratamiento en el cuaderno. (REQ-60, REQ-64; principio III)
- [ ] T-318 Recorrer el [quickstart](quickstart.md) (el alumno, los escenarios 1 a 7 y 10; el 10, con un móvil), comprobar que cada REQ tiene una
  prueba que lo cita, escribir el informe con SC-601 a SC-606 y ejecutar `/speckit-converge`. (Principio III; REQ-60 a REQ-69)

**Punto de control H17**: guía recorrida e informe de cierre aprobado por el alumno.

---

## Dependencias y orden

- T-300 necesita la 008 cerrada. T-301 necesita la aprobación de las precisiones. H16 → H17.
- Dentro de H16: T-300 → T-301 → T-302, T-304 y T-308 en paralelo → T-303 y T-305 → T-306 → T-307. T-309 necesita T-308 y los tipos de T-307.
  T-310 puede hacerse desde T-301.
- Dentro de H17: T-311 → T-312 → T-317. T-313 → T-314 → T-316. T-315 puede hacerse desde T-310 y es necesaria para T-316. T-318, al final.

## Trazabilidad REQ → tareas

| Requisito | Pruebas (antes) | Implementación | Validación |
| --- | --- | --- | --- |
| REQ-60 | T-306, T-311 | T-307, T-312 | T-317, T-318 |
| REQ-61 | T-304, T-306 | T-305, T-307 | T-318 |
| REQ-62 | T-302, T-304 | T-303, T-305 | T-314, T-316 |
| REQ-63 | T-308 | T-309 | T-316, T-318 |
| REQ-64 | T-311 | T-312 | T-317, T-318 |
| REQ-65 | T-302, T-308 | T-303, T-309 | T-316, T-318 |
| REQ-66 | T-306 | T-307 | T-318 |
| REQ-67 | T-306, T-311 | T-307, T-312 | T-318 |
| REQ-68 | T-304, T-306 | T-305, T-307 | T-316, T-318 |
| REQ-69 | T-313 | T-310, T-313, T-315 | T-316 |

Criterios de éxito: SC-601 y SC-602 → T-316 (y en el CI, T-313); SC-603 → T-304, T-306 y T-311; SC-604 y SC-605 → T-316; SC-606 → T-306 y
T-318.
