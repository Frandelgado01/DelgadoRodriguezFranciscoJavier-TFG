# Evaluación de las respuestas, conjunto de ajuste

Fecha: 2026-12-15. Búsqueda: vectores y texto con RRF (R23), 20 fragmentos, sobre la instantánea `corpus/`. Generador: `claude-haiku-5-5` (esfuerzo low). Juez: `claude-sonnet-5-5` (esfuerzo low). Preguntas evaluadas: 15.

| Criterio | Resultado | Umbral | ¿Se cumple? |
| --- | --- | --- | --- |
| SC-101 (recuperación) | 11 de 12 preguntas con respuesta (91,7 %) | al menos el 90 % | sí |
| SC-102 (fidelidad) | 21 de 24 afirmaciones respaldadas (87,5 %); 0 no evaluables, contadas aparte y no como respaldadas | al menos el 90 % | no se cumple |
| SC-103 (cita correcta) | 10 de 12 preguntas con respuesta (83,3 %) | al menos el 85 % | no se cumple |
| SC-104 (abstención, sin respuesta) | 3 de 3 (100,0 %) | al menos el 90 % (9 de 10) | sí |
| SC-104 (abstención, con respuesta) | 2 de 12 (16,7 %) | como mucho el 10 % | no se cumple |
| SC-105 (citas) | 10 de 10 respuestas mostradas con cita y extractos del fragmento (100,0 %) | el 100 % | sí |
| SC-106 (tiempo) | 15 de 15 en menos de 15 s, de la búsqueda a la validación (100,0 %) | al menos el 95 % | sí |
| SC-107 (plazos) | medido en el punto de control de H10: 50 de 50 usos | el 100 % | sí (H10) |
| SC-108 (gasto) | 0,08445 USD: generador 0,02885 USD, 194890 tokens de entrada y 18727 de salida; juez 0,05560 USD, 18531 tokens de entrada y 1854 de salida | tope de 0,50000 USD | sí |

## Afirmaciones no respaldadas o no evaluables

| Pregunta | Afirmación | Juez |
| --- | --- | --- |
| A07 | Cuando se utilice urea o soluciones nitrogenadas ureicas deberá emplearse, al menos, uno de los métodos indicados en la parte B del anexo V, cualquier otro para el que se haya demostrado una eficiencia similar a la hora de reducir emisiones de amoniaco | no respaldada: La afirmación omite la tercera alternativa del extracto (llevar un cuaderno digital de explotación sin estar obligado a ello), por lo que presenta las opciones de forma incompleta. |
| A07 | aquellas explotaciones que apliquen más del 20 % de sus necesidades de nitrógeno mediante urea o soluciones nitrogenadas ureicas, deberán elegir entre los métodos de la parte B del anexo V, aquellos que garanticen una reducción de las emisiones igual o superior al 30 % respecto a la técnica de referencia | no respaldada: Omite la condición previa: la obligación solo rige en la siguiente campaña si en un año el nitrógeno aportado como urea y soluciones ureicas supera el 30 % del nitrógeno total comercializado a nivel nacional. |
| A08 | cuando la autoridad competente de la comunidad autónoma así lo disponga, las obligaciones de asesoramiento podrán cumplirse si el titular de la explotación emplea un programa informático de recomendaciones de abonado | no respaldada: Omite condiciones del extracto: el programa debe estar reconocido por la autoridad competente, cumplir los requisitos de la parte III del anexo III y el titular debe llevar un cuaderno digital de explotación. |

## Fallos por pregunta

| Pregunta | Esperado | Obtenido | Fallos |
| --- | --- | --- | --- |
| A06: Tengo un huerto para comer en casa, ¿me afecta la norma del abonado? | RD 1051/2022, artículo 2 | sin_respaldo | SC-104: se abstiene y la pregunta tiene respuesta; SC-103: no cita el artículo esperado |
| A07: ¿Puedo seguir echando urea sin más? | RD 1051/2022, artículo 12 | respondida: RD 1051/2022, artículo 12 | SC-102: 2 de 2 afirmaciones no respaldadas |
| A08: ¿Me vale un programa de ordenador en lugar de un asesor de abonado? | RD 1051/2022, artículo 20 | parcial: RD 1051/2022, artículo 20; RD 1051/2022, anexo III | SC-102: 1 de 2 afirmaciones no respaldadas |
| A11: ¿Desde cuándo se aplica el reglamento europeo del registro de tratamientos? | Reglamento (UE) 2023/564, artículo 5 | sin_respaldo | SC-101: el artículo esperado no está entre los fragmentos; SC-104: se abstiene y la pregunta tiene respuesta; SC-103: no cita el artículo esperado |
