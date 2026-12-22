# Informe de cierre: Avisos normativos del cuaderno (008, H15)

Fecha: 2026-12-22 (primera versión, 2026-12-21, con el código ee6034e). Código medido: 466db98. Detalle de las medidas en [research.md](research.md) (R84 y R86).

**Estado**: H15 abierto, pendiente de la aprobación del alumno. T-231 a T-236 están hechas; SC-806 ya está medido. T-235 cambia el resultado
de un tratamiento de referencia (C07), que **no se ha modificado**: lo revisa el alumno. Hasta entonces la evaluación del CI fallaría, así que
estos cambios no se han subido y el CI y el flujo de rendimiento no se han ejecutado con ellos.

## Criterios de éxito

| Criterio | Resultado | Estado |
| --- | --- | --- |
| SC-801: avisos esperados | 27 de 28 (96 %) con T-235: C07 da ahora un aviso informativo y esperaba ninguno. Antes, 28 de 28 | **Pendiente de revisar C07** |
| SC-803: fuentes | En la demo, 50 avisos y ninguno sin fuente; sus 80 fuentes (10 filas del listado y 70 citas de normas) coinciden con el listado o el corpus | Cumplido |
| SC-804: sin datos identificativos | Las pruebas con el cliente falso revisan la petición que saldría hacia Claude | Cumplido |
| SC-805: avisos en menos de 2 s | 10 medidas entre 0,13 y 1,10 s desde «Guardar» | Cumplido en el portátil; no medido en un móvil real |
| SC-806: registrar en menos de 2 minutos | Medido por el alumno: «1,49» (unidad por confirmar), en un ordenador con Chrome, sin avisos | Cumplido |
| SC-807: gasto | 0,0809 USD en la 008 y 0,747 USD con la 002, dentro del límite de unos 10 € | Cumplido |

SC-802 se retiró el 2026-12-16.

- **SC-801** no detectó el fallo de T-234: ningún tratamiento de referencia usa las plagas afectadas. Con T-235, C07 (AMPEXIO anotado en
  litros con la dosis máxima en Kg/ha) da un aviso `faltan_datos_listado` que dice que la dosis no se ha comprobado y por qué. Es el caso límite
  que pedía T-235, pero el resultado esperado lo decide el alumno ([informe de la evaluación](../../evaluacion/informes/2026-12-22-avisos.md)).
- **SC-806**: el alumno dio el tiempo como «1,49 segundos»; registrar un tratamiento en 1,49 s no parece posible, y puede ser 1 min 49 s. En
  los dos casos son menos de 2 minutos. Ya había usado el formulario antes y le costó encontrar la plaga. No se midió en un móvil, y fue antes
  de T-236, que pone entre las autorizadas las plagas que cubre un uso más general. El alumno comprobó también que, en los avisos de la
  eficacia, «Ver la fuente» muestra el art. 16 y el anexo III (T-233).
- **SC-805** se midió en un navegador que imita un Pixel 7, con una sola conexión y pocos tratamientos.

### Gasto (SC-807)

| Llamadas reales de la 008 | Llamadas | USD |
| --- | --- | --- |
| Pregunta de T-230 | 1 | 0,0028 |
| Diagnóstico | 3 | 0,0076 |
| Primera ronda | 20 | 0,0501 |
| Segunda ronda | 20 | 0,0170 |
| Pulsaciones del alumno | 2 | 0,0034 |
| **Total** | **46** | **0,0809** |

No supera el máximo de 0,10 USD que T-230 fijaba al principio. Los límites posteriores los autorizó el alumno. La segunda pulsación se ha
calculado restando a los tokens del día los de las llamadas ya contadas. La 002 suma 0,6663 USD.

## Rendimiento (T-231)

Umbral de la constitución: p95 menor de 300 ms y menos del 1 % de peticiones fallidas, con 20 usuarios durante 2 minutos.

**`POST /avisos/comprobar` lo cumple en GitHub Actions.** El criterio, fijado antes de medir, pedía que pasaran 3 ejecuciones del mismo commit.
No se han hecho más.

| Ejecución | Procesador | Peticiones | Fallidas | Mediana | p95 |
| --- | --- | --- | --- | --- | --- |
| 1 | AMD EPYC 9V74 | 2 266 | 0 % | 35 ms | 186 ms |
| 2 | Intel Xeon Platinum 8573C | 2 329 | 0 % | 24 ms | 43 ms |
| 3 | Intel Xeon Platinum 8573C | 2 338 | 0 % | 22 ms | 32 ms |

Servidor: `ubuntu-24.04`, 4 CPU virtuales (2 núcleos) y 15 GiB de memoria. Usa un listado ficticio del mismo tamaño que el real.

**En el portátil del alumno no lo cumple** (Intel i5-8250U, con otros programas abiertos):

| Código | Pasada | Mediana | p95 |
| --- | --- | --- | --- |
| Antes de corregir las lecturas | primera | 5,13 s | 11,67 s |
| Antes de corregir las lecturas | segunda | 5,71 s | 20,83 s |
| Después | primera | 86 ms | 1,99 s |
| Después | con la API instrumentada | 95 ms | 0,68 s |
| Después | última | 551 ms | 1,75 s |

Con un solo usuario, el p95 en el portátil es de 143 ms. No se ha demostrado cuánto de la diferencia se debe a los otros programas.

**`GET /avisos` supera los 300 ms**: 0,37 s de mediana, con 1 000 tratamientos y un solo usuario en el portátil; antes tardaba entre 15 y 18 s.
Con 20 usuarios no se ha medido. El alumno lo deja como excepción anotada y **no enmienda la constitución por ahora**: espera a medir toda la
API con T-67 de la 001 (decisión del 2026-12-22). El motivo de aceptar la excepción mientras tanto está pendiente de que lo complete el alumno.

## Recorrido de la guía (T-232)

Hecho por el agente con un navegador automatizado, sobre una base temporal con el listado real del 18/12/2026 y sin llamadas a Claude.

| Escenarios | Resultado |
| --- | --- |
| 1, 2, 3, 5, 6, 7, 8, 9, 11 y 12 | Superados |
| 4 (asistente) | Superado a mano por el alumno el 2026-12-21; no se repite porque es de pago |
| 10 (listado nuevo) | No recorrido; lo cubre `test_req91_un_listado_nuevo_cambia_los_avisos_y_su_fecha` |

Los requisitos vigentes (REQ-80 a REQ-88 y REQ-91 a REQ-93) tienen pruebas que los citan.

## Tareas propuestas por `/speckit-converge`, hechas

| Tarea | Qué se ha hecho | Intentos | Commit |
| --- | --- | --- | --- |
| T-234 | Los códigos de cultivo y plaga se guardan sin espacios a los lados. El listado del 18/12/2026 se volvió a importar en la demo, con una copia de la base antes: siguen los 33 tratamientos, los 21 productos de la explotación, los 2 120 productos del listado y los 64 974 usos, y los 1 602 usos con espacios pasan a 0 | 0 | 4de734f |
| T-235 | Si la dosis máxima está en kg/ha o l/ha y la cantidad en la otra unidad, un aviso informativo `faltan_datos_listado` dice que la dosis no se ha comprobado y por qué, con la fila del uso como fuente. Tipo existente, sin cambiar el contrato; se precisaron REQ-84, REQ-88 y el caso límite en la especificación | 1 | b7ea492 |
| T-236 | La PWA pone entre las autorizadas las plagas que cubre la de un uso más general, sin conexión, con la misma jerarquía de REQ-83 que las reglas; 15 casos compartidos lo comprueban en pytest y Vitest | 0 | 466db98 |

`/speckit-converge` no se ha vuelto a ejecutar (indicación del alumno).

## Pruebas (2026-12-22)

| Prueba | Resultado |
| --- | --- |
| Backend (pytest) | 1 162 en verde con T-235; con T-236 se repitieron los casos compartidos y la jerarquía (126 en verde) |
| PWA (Vitest), lint y tipos | 428 en verde |
| E2E (Playwright) | 6 en verde |
| Evaluación SC-801 | 27 de 28: C07, pendiente de revisar |
| CI y flujo de rendimiento | **No ejecutados**: los commits no se han subido hasta que el alumno revise C07 |

## Pendiente para cerrar y fusionar

1. Revisar el resultado esperado de C07 en `evaluacion/tratamientos.yaml`.
2. Subir los commits y comprobar que el CI y el flujo de rendimiento quedan en verde.
3. Completar el motivo de la excepción de `GET /avisos` en Decisiones.
4. Confirmar la unidad del tiempo de SC-806.
5. Aprobar el punto de control de H15.

Las demás limitaciones, incluida la del asistente (16 de 20, con un criterio de 18), están en [spec.md](spec.md), «Limitaciones conocidas».
