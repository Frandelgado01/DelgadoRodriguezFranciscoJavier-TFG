# Informe de cierre: Avisos normativos del cuaderno (008, H15)

Fecha: 2026-12-21. Código medido: ee6034e. Detalle de las medidas en [research.md](research.md) (R84 y R86).

**Estado**: H15 abierto. T-231 y T-233 están cerradas; T-232 sigue abierta porque falta medir SC-806. Hay un fallo sin corregir (T-234) y otras
dos tareas propuestas, a la espera de la decisión del alumno.

## Criterios de éxito

| Criterio | Resultado | Estado |
| --- | --- | --- |
| SC-801: avisos esperados | 28 de 28 tratamientos de referencia (100 %), todos revisados; se comprueba en el CI en cada PR | Cumplido |
| SC-803: fuentes | En la demo, 50 avisos y ninguno sin fuente; sus 80 fuentes (10 filas del listado y 70 citas de normas) coinciden con el listado o el corpus | Cumplido |
| SC-804: sin datos identificativos | Las pruebas con el cliente falso revisan la petición que saldría hacia Claude | Cumplido |
| SC-805: avisos en menos de 2 s | 10 medidas entre 0,13 y 1,10 s desde «Guardar» | Cumplido en el portátil; no medido en un móvil real |
| SC-806: registrar en menos de 2 minutos | Lo mide el alumno en la demo, con los pasos de la [guía](quickstart.md) | **Pendiente** |
| SC-807: gasto | 0,0809 USD en la 008 y 0,747 USD con la 002, dentro del límite de unos 10 € | Cumplido |

SC-802 se retiró el 2026-12-16.

- **SC-801** no detectó el fallo de T-234: ningún tratamiento de referencia usa las plagas afectadas.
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
Con 20 usuarios no se ha medido. El alumno lo deja como excepción anotada, que se revisará con T-67 de la 001.

## Recorrido de la guía (T-232)

Hecho por el agente con un navegador automatizado, sobre una base temporal con el listado real del 18/12/2026 y sin llamadas a Claude.

| Escenarios | Resultado |
| --- | --- |
| 1, 2, 3, 5, 6, 7, 8, 9, 11 y 12 | Superados |
| 4 (asistente) | Superado a mano por el alumno el 2026-12-21; no se repite porque es de pago |
| 10 (listado nuevo) | No recorrido; lo cubre `test_req91_un_listado_nuevo_cambia_los_avisos_y_su_fecha` |

Los requisitos vigentes (REQ-80 a REQ-88 y REQ-91 a REQ-93) tienen pruebas que los citan.

## Fallo encontrado, sin corregir (T-234)

Tres plagas del listado del 18/12/2026 traen un espacio al final del código: «Gramíneas anuales», «Ciperáceas anuales» y «Ciperáceas
plurianuales». Aparecen en 1 602 usos de 106 productos.

- Si el agricultor elige una de ellas, el servidor rechaza el tratamiento y **no se registra**.
- Una plaga que contienen puede dar un aviso falso: ocurre con «Avenas locas» y QUICK 5 EC.

En la demo no hay tratamientos afectados. Mientras tanto se puede elegir «otra».

## Tareas propuestas por `/speckit-converge`

| Tarea | Qué falta | Gravedad |
| --- | --- | --- |
| T-234 | Limpiar esos códigos al importar el listado y volver a importarlo | Alta |
| T-235 | Decir por qué no se compara la dosis cuando la unidad no es la del uso, o quitarlo de la spec | Media |
| T-236 | Mostrar entre las plagas autorizadas también las que cubre un uso más general | Baja |

Ninguna está implementada.

## Pendiente para cerrar y fusionar

1. SC-806, que mide el alumno.
2. Decidir sobre T-234 a T-236: la constitución no permite fusionar si `/speckit-converge` deja tareas pendientes.
3. Decidir si la excepción de `GET /avisos` necesita una enmienda: la constitución fija los 300 ms sin excepciones.

Las demás limitaciones, incluida la del asistente (16 de 20, con un criterio de 18), están en [spec.md](spec.md), «Limitaciones conocidas».
