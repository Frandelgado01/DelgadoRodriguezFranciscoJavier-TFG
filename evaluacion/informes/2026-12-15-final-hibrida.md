# Evaluación de las respuestas, conjunto de final

Fecha: 2026-12-15. Búsqueda: vectores y texto con RRF (R23), 20 fragmentos, sobre la instantánea `corpus/`. Generador: `claude-haiku-5-5` (esfuerzo low). Juez: `claude-sonnet-5-5` (esfuerzo low). Preguntas evaluadas: 40.

## Notas

- Una sola ejecución (T-137): Haiku no da siempre la misma respuesta, y en el conjunto de ajuste la variación entre pasadas fue grande (SC-102 entre el 78,3 % y el 90,5 %; SC-103 entre 7 y 10 de 12). Las cifras deben leerse con esa variación.

| Criterio | Resultado | Umbral | ¿Se cumple? |
| --- | --- | --- | --- |
| SC-101 (recuperación) | 27 de 30 preguntas con respuesta (90,0 %) | al menos el 90 % | sí |
| SC-102 (fidelidad) | 46 de 48 afirmaciones respaldadas (95,8 %); 0 no evaluables, contadas aparte y no como respaldadas | al menos el 90 % | sí |
| SC-103 (cita correcta) | 20 de 30 preguntas con respuesta (66,7 %) | al menos el 85 % | no se cumple |
| SC-104 (abstención, sin respuesta) | 10 de 10 (100,0 %) | al menos el 90 % (9 de 10) | sí |
| SC-104 (abstención, con respuesta) | 10 de 30 (33,3 %) | como mucho el 10 % | no se cumple |
| SC-105 (citas) | 20 de 20 respuestas mostradas con cita y extractos del fragmento (100,0 %) | el 100 % | sí |
| SC-106 (tiempo) | 40 de 40 en menos de 15 s, de la búsqueda a la validación (100,0 %) | al menos el 95 % | sí |
| SC-107 (plazos) | medido en el punto de control de H10: 50 de 50 usos | el 100 % | sí (H10) |
| SC-108 (gasto) | 0,18300 USD: generador 0,07014 USD, 522266 tokens de entrada y 35834 de salida; juez 0,11286 USD, 37530 tokens de entrada y 3780 de salida | tope de 1,00000 USD | sí |

## Afirmaciones no respaldadas o no evaluables

| Pregunta | Afirmación | Juez |
| --- | --- | --- |
| F07 | Las operaciones de mezcla y carga se realizarán en puntos alejados de las masas de agua superficiales, y en ningún caso a menos de 25 metros de las mismas | no respaldada: El extracto admite una excepción: con equipos dotados de mezcladores-incorporadores la distancia mínima baja a 10 metros, y la afirmación presenta los 25 metros como absolutos. |
| F23 | se considerarán casos de incumplimiento intencionado. | no respaldada: El extracto dice que solo las reiteraciones adicionales del mismo incumplimiento, con el beneficiario informado y sin motivo justificado, se consideran intencionadas; la afirmación omite esas condiciones y lo generaliza. |

## Acuerdo entre el alumno y el juez

El alumno etiquetó a ciegas, sin el veredicto ni el motivo del juez, las afirmaciones de 10 respuestas elegidas al azar con semilla fija (F06, F14, F26, F27, F29, F22, F23, F13, F18 y F11), en `evaluacion/etiquetado/2026-12-15-final-hibrida-etiquetas.yaml`. Calculado con `scripts/evaluar.py --acuerdo` el 2026-12-16.

| Afirmaciones | Coincidencias | Kappa de Cohen |
| --- | --- | --- |
| Las 24 etiquetadas | 20 de 24 (83,3 %) | 0,28 |
| Las 20 sin F23 | 18 de 20 (90,0 %) | 0,00 |

Se dan las dos cifras porque F23 no se etiquetó a ciegas: antes del etiquetado, el resumen de la evaluación mostró al alumno el veredicto del juez sobre F23 (la afirmación 2, no respaldada, en la tabla anterior). Sin F23, el juez da como respaldadas las 20 afirmaciones, así que la kappa vale 0 aunque coincidan 18 de 20: con un solo valor del juez no se puede medir el acuerdo más allá del azar.

Afirmaciones en las que no coinciden (el juez, respaldada; el alumno, no respaldada):

| Pregunta | Afirmación | Motivo del juez |
| --- | --- | --- |
| F14, 1 | Los productos se guardarán en armarios, cuartos o partes debidamente identificadas de los locales, ventilados y provistos de cerradura, con objeto de mantenerlos fuera del alcance del personal ajeno a la explotación | El extracto dice literalmente lo mismo; la mención a los menores solo añade énfasis. |
| F23, 3 | se determinarán los porcentajes de reducción que corresponda a cada uno de ellos y se sumarán, sin que supere el 20 %. | El extracto lo dice literalmente para más de un incumplimiento no intencionado recurrente en un año natural. |
| F23, 4 | el organismo pagador podrá elevar este porcentaje hasta el 10 %. | El extracto lo dice para un incumplimiento no intencionado con consecuencias graves o riesgo grave. |
| F13, 2 | es la que se realiza a través de la página web del comercializador o por correo postal, teléfono o fax, sin la presencia del comprador en el establecimiento. | El extracto define la venta a distancia con los mismos medios y sin el comprador en el establecimiento. |

Lectura del acuerdo: el juez es más indulgente que el alumno. Las 4 afirmaciones en las que no coinciden son respaldadas para el juez y no respaldadas para el alumno, y ninguna al revés. Por eso SC-102 (46 de 48, 95,8 %) probablemente sobrestima la fidelidad de las respuestas. La muestra es pequeña: 10 respuestas y 24 afirmaciones. El juez no se cambia después de ver el conjunto final (decisión del alumno, 2026-12-16): hacerlo más estricto y volver a evaluar este conjunto ya no sería una medición independiente. Una instrucción más estricta del juez, comprobada con un conjunto etiquetado nuevo, queda para Próximos pasos.

## Fallos por pregunta

| Pregunta | Esperado | Obtenido | Fallos |
| --- | --- | --- | --- |
| F02: Me ha sobrado caldo al terminar de tratar, ¿lo puedo tirar en la linde? | RD 1311/2012, artículo 39 | sin_respaldo | SC-101: el artículo esperado no está entre los fragmentos; SC-104: se abstiene y la pregunta tiene respuesta; SC-103: no cita el artículo esperado |
| F05: ¿Cuándo puede volver a entrar la cuadrilla a la viña después de tratar? | RD 1311/2012, artículo 35 | sin_respaldo (el modelo: parcial; descartada por R25, regla 4: un bloque sin cita contiene una cantidad: «Lo que sí encuentro: la reentrada tiene dos límites a la vez. El primero es el intervalo que marque la etiqueta del producto que hayas usado. El segundo es que la cuadrilla no puede entrar hasta que las partes de la planta que tocan a las personas estén secas. ») | SC-104: se abstiene y la pregunta tiene respuesta; SC-103: no cita el artículo esperado |
| F07: ¿Puedo meter la manguera en el pozo para llenar el tanque? | RD 1311/2012, artículo 32 | respondida: RD 1311/2012, artículo 32; RD 1311/2012, artículo 36 | SC-102: 1 de 3 afirmaciones no respaldadas |
| F12: ¿Puedo pasar lo que queda de una garrafa a una botella más pequeña? | RD 285/2021, artículo 7 | sin_respaldo | SC-101: el artículo esperado no está entre los fragmentos; SC-104: se abstiene y la pregunta tiene respuesta; SC-103: no cita el artículo esperado |
| F16: ¿Cuánto tiempo tengo para apuntar que he abonado? | RD 1051/2022, artículo 4 | sin_respaldo | SC-104: se abstiene y la pregunta tiene respuesta; SC-103: no cita el artículo esperado |
| F17: ¿Puedo echar abono con el campo nevado? | RD 1051/2022, artículo 4; Decreto 80/2025, anexo I | sin_respaldo | SC-104: se abstiene y la pregunta tiene respuesta; SC-103: no cita el artículo esperado |
| F19: ¿Se puede esparcir purín con cañón? | RD 1051/2022, artículo 10 | sin_respaldo (el modelo: respondida; descartada por R25, regla 4: un bloque sin cita contiene una cantidad: «  Hay dos excepciones, y dependen de la forma de la parcela: - ») | SC-104: se abstiene y la pregunta tiene respuesta; SC-103: no cita el artículo esperado |
| F20: Si pongo algo falso en el cuaderno digital, ¿quién responde? | RD 1054/2022, artículo 9 | sin_respaldo (el modelo: respondida; descartada por R25, regla 4: un bloque sin cita contiene una cantidad: « Esto está en el Real Decreto 1054/2022, que regula el cuaderno digital.  También hay una regla específica para las ayudas de la PAC. ») | SC-104: se abstiene y la pregunta tiene respuesta; SC-103: no cita el artículo esperado |
| F23: Si repito el mismo fallo sin querer, ¿cuánto me quitan de la PAC? | RD 1049/2022, artículo 15 | respondida: RD 1049/2022, artículo 15 | SC-102: 1 de 4 afirmaciones no respaldadas |
| F24: ¿Cuántos meses tiene que estar viva la hierba entre las olivas para cobrar el ecorrégimen? | RD 1048/2022, artículo 42 | sin_respaldo | SC-104: se abstiene y la pregunta tiene respuesta; SC-103: no cita el artículo esperado |
| F25: ¿Hasta qué día puedo picar los sarmientos para el ecorrégimen? | RD 1048/2022, artículo 43 | sin_respaldo | SC-101: el artículo esperado no está entre los fragmentos; SC-104: se abstiene y la pregunta tiene respuesta; SC-103: no cita el artículo esperado |
| F30: En zona vulnerable, ¿se puede abonar una ladera muy empinada? | Decreto 80/2025, anexo I | sin_respaldo | SC-104: se abstiene y la pregunta tiene respuesta; SC-103: no cita el artículo esperado |
