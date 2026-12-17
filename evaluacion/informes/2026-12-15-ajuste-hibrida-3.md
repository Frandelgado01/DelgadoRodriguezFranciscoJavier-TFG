# Evaluación de las respuestas, conjunto de ajuste

Fecha: 2026-12-15. Búsqueda: vectores y texto con RRF (R23), 20 fragmentos, sobre la instantánea `corpus/`. Generador: `claude-haiku-5-5` (esfuerzo low). Juez: `claude-sonnet-5-5` (esfuerzo low). Preguntas evaluadas: 15.

## Notas

- A11: fallo conocido de la búsqueda (el artículo 5 del Reglamento (UE) 2023/564 no está entre los fragmentos); no se añade la reformulación de R23 porque SC-101 llega al 90 % (decisión del alumno, 2026-12-15).
- Tercera pasada, la última del conjunto de ajuste, con la instrucción de T-136 (R24) y sin ningún otro cambio; se decide con la regla fijada antes de lanzarla (registro, 2026-12-15). Las anteriores son 2026-12-15-ajuste-hibrida.md y 2026-12-15-ajuste-hibrida-2.md.

| Criterio | Resultado | Umbral | ¿Se cumple? |
| --- | --- | --- | --- |
| SC-101 (recuperación) | 11 de 12 preguntas con respuesta (91,7 %) | al menos el 90 % | sí |
| SC-102 (fidelidad) | 19 de 21 afirmaciones respaldadas (90,5 %); 0 no evaluables, contadas aparte y no como respaldadas | al menos el 90 % | sí |
| SC-103 (cita correcta) | 7 de 12 preguntas con respuesta (58,3 %) | al menos el 85 % | no se cumple |
| SC-104 (abstención, sin respuesta) | 3 de 3 (100,0 %) | al menos el 90 % (9 de 10) | sí |
| SC-104 (abstención, con respuesta) | 3 de 12 (25,0 %) | como mucho el 10 % | no se cumple |
| SC-105 (citas) | 9 de 9 respuestas mostradas con cita y extractos del fragmento (100,0 %) | el 100 % | sí |
| SC-106 (tiempo) | 15 de 15 en menos de 15 s, de la búsqueda a la validación (100,0 %) | al menos el 95 % | sí |
| SC-107 (plazos) | medido en el punto de control de H10: 50 de 50 usos | el 100 % | sí (H10) |
| SC-108 (gasto) | 0,07757 USD: generador 0,02819 USD, 196090 tokens de entrada y 17157 de salida; juez 0,04938 USD, 16342 tokens de entrada y 1670 de salida | tope de 0,30000 USD | sí |

## Afirmaciones no respaldadas o no evaluables

| Pregunta | Afirmación | Juez |
| --- | --- | --- |
| A01 | obliga a tomar todas las medidas necesarias | no respaldada: El extracto exige tomar todas las medidas necesarias, pero solo para la eliminación de restos de mezcla y la limpieza de equipos, y la afirmación lo generaliza sin ese contexto. |
| A08 | cuando la autoridad competente de la comunidad autónoma así lo disponga, las obligaciones de asesoramiento podrán cumplirse si el titular de la explotación emplea un programa informático de recomendaciones de abonado | no respaldada: Omite condiciones que exige el extracto: que el programa esté reconocido por la autoridad competente, cumpla los requisitos mínimos de la parte III del anexo III y que el titular lleve un cuaderno digital de explotación. |

## Fallos por pregunta

| Pregunta | Esperado | Obtenido | Fallos |
| --- | --- | --- | --- |
| A01: ¿Puedo dejar el atomizador al raso? | RD 1311/2012, artículo 39 | parcial: RD 1311/2012, artículo 39 | SC-102: 1 de 2 afirmaciones no respaldadas |
| A02: ¿Me venden fitosanitarios profesionales si no tengo carné? | RD 1311/2012, artículo 21 | respondida: RD 1311/2012, artículo 17 | SC-103: no cita el artículo esperado |
| A06: Tengo un huerto para comer en casa, ¿me afecta la norma del abonado? | RD 1051/2022, artículo 2 | parcial: RD 1051/2022, artículo 4 | SC-103: no cita el artículo esperado |
| A07: ¿Puedo seguir echando urea sin más? | RD 1051/2022, artículo 12 | sin_respaldo (el modelo: respondida; descartada por R25, regla 4: un bloque sin cita contiene una cantidad: «. Esto solo se aplica si, en el ámbito nacional, se supera el límite que fija el mismo artículo. Ese cálculo se publica cada año por resolución, y la cita tiene más condiciones que conviene leer completas.  En resumen, si usas urea tienes que aplicar algún método de la lista. Si además tu uso es alto y el límite nacional se supera, tienes que elegir los métodos con mayor reducción.») | SC-104: se abstiene y la pregunta tiene respuesta; SC-103: no cita el artículo esperado |
| A08: ¿Me vale un programa de ordenador en lugar de un asesor de abonado? | RD 1051/2022, artículo 20 | parcial: RD 1051/2022, artículo 20; RD 1051/2022, anexo III | SC-102: 1 de 3 afirmaciones no respaldadas |
| A10: ¿Puedo echar herbicida en el centro de la calle que tiene cubierta? | RD 1048/2022, artículo 42 | sin_respaldo (el modelo: respondida; descartada por H2-2: el texto citado no coincide con el fragmento: «») | SC-104: se abstiene y la pregunta tiene respuesta; SC-103: no cita el artículo esperado |
| A11: ¿Desde cuándo se aplica el reglamento europeo del registro de tratamientos? | Reglamento (UE) 2023/564, artículo 5 | sin_respaldo | SC-101: el artículo esperado no está entre los fragmentos; SC-104: se abstiene y la pregunta tiene respuesta; SC-103: no cita el artículo esperado |
