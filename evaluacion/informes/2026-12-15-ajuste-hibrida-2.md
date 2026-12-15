# Evaluación de las respuestas, conjunto de ajuste

Fecha: 2026-12-15. Búsqueda: vectores y texto con RRF (R23), 20 fragmentos, sobre la instantánea `corpus/`. Generador: `claude-haiku-5-5` (esfuerzo low). Juez: `claude-sonnet-5-5` (esfuerzo low). Preguntas evaluadas: 15.

## Notas

- A11: fallo conocido de la búsqueda (el artículo 5 del Reglamento (UE) 2023/564 no está entre los fragmentos); no se añade la reformulación de R23 porque SC-101 llega al 90 % (decisión del alumno, 2026-12-15).
- Segunda pasada, con la instrucción cambiada en T-136 (R24, 2026-12-15); la primera es 2026-12-15-ajuste-hibrida.md.

| Criterio | Resultado | Umbral | ¿Se cumple? |
| --- | --- | --- | --- |
| SC-101 (recuperación) | 11 de 12 preguntas con respuesta (91,7 %) | al menos el 90 % | sí |
| SC-102 (fidelidad) | 18 de 23 afirmaciones respaldadas (78,3 %); 0 no evaluables, contadas aparte y no como respaldadas | al menos el 90 % | no se cumple |
| SC-103 (cita correcta) | 8 de 12 preguntas con respuesta (66,7 %) | al menos el 85 % | no se cumple |
| SC-104 (abstención, sin respuesta) | 3 de 3 (100,0 %) | al menos el 90 % (9 de 10) | sí |
| SC-104 (abstención, con respuesta) | 3 de 12 (25,0 %) | como mucho el 10 % | no se cumple |
| SC-105 (citas) | 9 de 9 respuestas mostradas con cita y extractos del fragmento (100,0 %) | el 100 % | sí |
| SC-106 (tiempo) | 15 de 15 en menos de 15 s, de la búsqueda a la validación (100,0 %) | al menos el 95 % | sí |
| SC-107 (plazos) | medido en el punto de control de H10: 50 de 50 usos | el 100 % | sí (H10) |
| SC-108 (gasto) | 0,08379 USD: generador 0,02756 USD, 196090 tokens de entrada y 15895 de salida; juez 0,05624 USD, 18304 tokens de entrada y 1963 de salida | tope de 0,30000 USD | sí |

## Afirmaciones no respaldadas o no evaluables

| Pregunta | Afirmación | Juez |
| --- | --- | --- |
| A02 | Quien recoge el producto tiene que acreditar que tiene autorización o poder de esa persona o de ese titular para recibirlo en su nombre. | no respaldada: El extracto exige la acreditación solo cuando la entrega es a nombre de una persona jurídica o del titular de una explotación; la afirmación lo generaliza a cualquier persona. |
| A02 | Solo se pueden suministrar a empresas de tratamientos con personal que tenga un carné concreto, o a usuarios profesionales que tengan ese mismo carné, sin perjuicio de lo que diga la autorización del producto. | no respaldada: La afirmación omite que la restricción solo se aplica a fitosanitarios que son gases tóxicos, muy tóxicos o mortales (o que los generan), y la generaliza a cualquier producto. |
| A03 | La petición ... se acreditará por la posesión de un carné expedido por el órgano competente de la comunidad autónoma. | no respaldada: El extracto dice que el cumplimiento de los requisitos de formación se acredita con el carné; la petición es la solicitud del carné, que se realiza en la comunidad autónoma de residencia, y no se acredita por el carné. |
| A07 | Cuando se utilice urea o soluciones nitrogenadas ureicas deberá emplearse, al menos, uno de los métodos indicados en la parte B del anexo V | no respaldada: El extracto añade alternativas (otro método de eficiencia similar demostrada o llevar un cuaderno digital de explotación) que la afirmación omite, por lo que presenta como único requisito algo más restringido. |
| A08 | cuando la autoridad competente de la comunidad autónoma así lo disponga, las obligaciones de asesoramiento podrán cumplirse si el titular de la explotación emplea un programa informático de recomendaciones de abonado, reconocido por dicha autoridad competente | no respaldada: El extracto añade condiciones que la afirmación omite: que el programa cumpla los requisitos mínimos de la parte III del anexo III y que el titular lleve un cuaderno digital de explotación. |

## Fallos por pregunta

| Pregunta | Esperado | Obtenido | Fallos |
| --- | --- | --- | --- |
| A02: ¿Me venden fitosanitarios profesionales si no tengo carné? | RD 1311/2012, artículo 21 | respondida: RD 1311/2012, artículo 21; RD 1311/2012, artículo 24; RD 1311/2012, artículo 17 | SC-102: 2 de 4 afirmaciones no respaldadas |
| A03: Vivo en Castilla-La Mancha, ¿dónde pido el carné? | RD 1311/2012, artículo 20 | parcial: RD 1311/2012, artículo 20 | SC-102: 1 de 2 afirmaciones no respaldadas |
| A05: ¿Puedo tener en la nave productos caducados? | RD 285/2021, artículo 4 | sin_respaldo (el modelo: parcial; descartada por R25, regla 4: un bloque sin cita contiene una cantidad: «Esta regla es general para todos los operadores, así que aplica también a tu explotación en lo que se refiere a los productos fitosanitarios caducados. Lo que no he encontrado en los fragmentos es qué ocurre con esos productos caducados si ya están en tu nave, ni si la regla se aplica igual a un ag…») | SC-104: se abstiene y la pregunta tiene respuesta; SC-103: no cita el artículo esperado |
| A06: Tengo un huerto para comer en casa, ¿me afecta la norma del abonado? | RD 1051/2022, artículo 2 | parcial: RD 1051/2022, artículo 4; RD 1048/2022, artículo 35 | SC-103: no cita el artículo esperado |
| A07: ¿Puedo seguir echando urea sin más? | RD 1051/2022, artículo 12 | respondida: RD 1051/2022, artículo 12; RD 1051/2022, anexo V | SC-102: 1 de 4 afirmaciones no respaldadas |
| A08: ¿Me vale un programa de ordenador en lugar de un asesor de abonado? | RD 1051/2022, artículo 20 | parcial: RD 1051/2022, artículo 20; RD 1051/2022, anexo III | SC-102: 1 de 3 afirmaciones no respaldadas |
| A10: ¿Puedo echar herbicida en el centro de la calle que tiene cubierta? | RD 1048/2022, artículo 42 | sin_respaldo (el modelo: respondida; descartada por R25, regla 4: un bloque sin cita contiene una cantidad: «Depende de qué tipo de cubierta tengas, pero en los dos casos la regla general es que no puedes echar herbicida en el centro de la calle. Si la cubierta es vegetal, espontánea o sembrada, la norma prohíbe los herbicidas en ese punto:») | SC-104: se abstiene y la pregunta tiene respuesta; SC-103: no cita el artículo esperado |
| A11: ¿Desde cuándo se aplica el reglamento europeo del registro de tratamientos? | Reglamento (UE) 2023/564, artículo 5 | sin_respaldo | SC-101: el artículo esperado no está entre los fragmentos; SC-104: se abstiene y la pregunta tiene respuesta; SC-103: no cita el artículo esperado |
