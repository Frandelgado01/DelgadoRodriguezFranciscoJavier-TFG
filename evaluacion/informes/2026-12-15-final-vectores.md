# Evaluación de las respuestas, conjunto de final

Fecha: 2026-12-15. Búsqueda: solo vectores, sin texto ni RRF (línea base de R28), 20 fragmentos, sobre la instantánea `corpus/`. Generador: `claude-haiku-5-5` (esfuerzo low). Juez: `claude-sonnet-5-5` (esfuerzo low). Preguntas evaluadas: 40.

## Notas

- Línea base de R28 (solo vectores, sin texto ni RRF), una sola ejecución (T-137): Haiku no da siempre la misma respuesta, y en el conjunto de ajuste la variación entre pasadas fue grande (SC-102 entre el 78,3 % y el 90,5 %; SC-103 entre 7 y 10 de 12). Se compara con 2026-12-15-final-hibrida.md.

| Criterio | Resultado | Umbral | ¿Se cumple? |
| --- | --- | --- | --- |
| SC-101 (recuperación) | 26 de 30 preguntas con respuesta (86,7 %) | al menos el 90 % | no se cumple |
| SC-102 (fidelidad) | 46 de 54 afirmaciones respaldadas (85,2 %); 0 no evaluables, contadas aparte y no como respaldadas | al menos el 90 % | no se cumple |
| SC-103 (cita correcta) | 23 de 30 preguntas con respuesta (76,7 %) | al menos el 85 % | no se cumple |
| SC-104 (abstención, sin respuesta) | 10 de 10 (100,0 %) | al menos el 90 % (9 de 10) | sí |
| SC-104 (abstención, con respuesta) | 7 de 30 (23,3 %) | como mucho el 10 % | no se cumple |
| SC-105 (citas) | 23 de 23 respuestas mostradas con cita y extractos del fragmento (100,0 %) | el 100 % | sí |
| SC-106 (tiempo) | 40 de 40 en menos de 15 s, de la búsqueda a la validación (100,0 %) | al menos el 95 % | sí |
| SC-107 (plazos) | medido en el punto de control de H10: 50 de 50 usos | el 100 % | sí (H10) |
| SC-108 (gasto) | 0,19058 USD: generador 0,06448 USD, 457789 tokens de entrada y 37401 de salida; juez 0,12610 USD, 41705 tokens de entrada y 4269 de salida | tope de 1,00000 USD | sí |

## Afirmaciones no respaldadas o no evaluables

| Pregunta | Afirmación | Juez |
| --- | --- | --- |
| F04 | Tu obligación es enjuagarlo a mano 3 veces, o usar un dispositivo de presión, y echar el agua resultante al depósito del equipo de tratamiento. | no respaldada: El extracto limita la obligación a envases de producto fitosanitario líquido y exceptúa los casos con dispositivos que lo hagan innecesario; la afirmación omite ambas condiciones y la presenta como obligación general. |
| F08 | tienes que alejarte del arroyo al menos 25 metros | no respaldada: El extracto fija 25 metros solo para las operaciones de mezcla y carga (con excepción de 10 metros si hay mezcladores-incorporadores), no una obligación general de alejarse del arroyo. |
| F08 | esa separación baja hasta 10 metros | no respaldada: El extracto dice que la distancia mínima de 25 metros puede ser inferior a 10 metros con mezcladores-incorporadores, no que baje hasta 10 metros; además, no se indica a qué separación se refiere la afirmación ni la condición. |
| F08 | el lugar también debe descartarse si hay riesgo de que el agua se encharque o escurra | no respaldada: El extracto prohíbe mezclar y cargar en lugares con riesgo de encharcamiento, escorrentía superficial o lixiviación, pero la afirmación no precisa la operación y omite la lixiviación, así que la generaliza. |
| F15 | cuando no supera el límite de superficie y es de secano, o cuando está dedicada solo a pastos o a forrajes para autoconsumo | no respaldada: El extracto exige no superar 10 hectáreas en ambos supuestos (secano o pastos/forrajes), mientras que la afirmación aplica el límite solo al secano y deja pastos o forrajes sin límite de superficie. |
| F17 | La norma regional veta el abonado en tierras heladas o cubiertas de nieve, y también en las encharcadas o saturadas de agua. | no respaldada: El extracto no dice que sea una norma regional ni menciona expresamente el abonado, y omite la excepción del cultivo del arroz, por lo que la prohibición presentada como general no queda respaldada. |
| F28 | la llevanza del cuaderno podrá realizarse en papel. | no respaldada: El extracto limita el papel a «los restantes supuestos» y la afirmación lo generaliza sin esa condición. |
| F29 | Solamente tendrán la consideración de apilamientos temporales aquellos amontonamientos de estiércoles que, eventualmente, puedan realizarse en el entorno inmediato de las parcelas destinatarias mediante el acopio de cantidades no superiores a las necesidades propias de los cultivos receptores | no respaldada: La afirmación omite las condiciones de que el apilamiento dure solo el tiempo estrictamente necesario y nunca más de 72 horas, que el extracto exige junto con las demás para considerarlo temporal. |

## Fallos por pregunta

| Pregunta | Esperado | Obtenido | Fallos |
| --- | --- | --- | --- |
| F01: ¿Cuántos metros tengo que dejar sin tratar al lado de un pozo del que se bebe? | RD 1311/2012, artículo 33 | sin_respaldo (el modelo: parcial; descartada por R25, regla 4: un bloque sin cita contiene una cantidad: « El Decreto 80/2025 también remite a otra norma: ») | SC-104: se abstiene y la pregunta tiene respuesta; SC-103: no cita el artículo esperado |
| F02: Me ha sobrado caldo al terminar de tratar, ¿lo puedo tirar en la linde? | RD 1311/2012, artículo 39 | sin_respaldo | SC-101: el artículo esperado no está entre los fragmentos; SC-104: se abstiene y la pregunta tiene respuesta; SC-103: no cita el artículo esperado |
| F04: ¿Cuántas veces hay que enjuagar una garrafa cuando se vacía? | RD 1311/2012, artículo 41 | respondida: RD 1311/2012, artículo 41 | SC-102: 1 de 1 afirmaciones no respaldadas |
| F08: ¿A cuántos metros del arroyo puedo preparar la mezcla? | RD 1311/2012, artículo 36 | respondida: RD 1311/2012, artículo 36 | SC-102: 3 de 3 afirmaciones no respaldadas |
| F12: ¿Puedo pasar lo que queda de una garrafa a una botella más pequeña? | RD 285/2021, artículo 7 | sin_respaldo | SC-101: el artículo esperado no está entre los fragmentos; SC-104: se abstiene y la pregunta tiene respuesta; SC-103: no cita el artículo esperado |
| F15: Toda mi tierra son 8 hectáreas de secano, ¿me libro de hacer plan de abonado? | RD 1051/2022, artículo 4 | respondida: RD 1051/2022, artículo 4; RD 1051/2022, artículo 6 | SC-102: 1 de 2 afirmaciones no respaldadas |
| F16: ¿Cuánto tiempo tengo para apuntar que he abonado? | RD 1051/2022, artículo 4 | sin_respaldo | SC-104: se abstiene y la pregunta tiene respuesta; SC-103: no cita el artículo esperado |
| F17: ¿Puedo echar abono con el campo nevado? | RD 1051/2022, artículo 4; Decreto 80/2025, anexo I | respondida: Decreto 80/2025, anexo I | SC-102: 1 de 1 afirmaciones no respaldadas |
| F19: ¿Se puede esparcir purín con cañón? | RD 1051/2022, artículo 10 | sin_respaldo (el modelo: respondida; descartada por R25, regla 4: un bloque sin cita contiene una cantidad: «.  Hay dos excepciones de recinto. Si el recinto es muy empinado o muy pequeño y no linda con otro de tu explotación, puedes usarlo: ») | SC-104: se abstiene y la pregunta tiene respuesta; SC-103: no cita el artículo esperado |
| F25: ¿Hasta qué día puedo picar los sarmientos para el ecorrégimen? | RD 1048/2022, artículo 43 | sin_respaldo | SC-101: el artículo esperado no está entre los fragmentos; SC-104: se abstiene y la pregunta tiene respuesta; SC-103: no cita el artículo esperado |
| F28: Según Europa, ¿sirve escanear el cuaderno o el registro tiene que poder leerlo una máquina? | Reglamento (UE) 2023/564, artículo 2 | parcial: Reglamento (UE) 2023/564, artículo 2; Reglamento (UE) 2023/564, artículo 3; RD 1054/2022, artículo 9 | SC-102: 1 de 4 afirmaciones no respaldadas |
| F29: En zona vulnerable, ¿cuántas horas puedo tener el estiércol amontonado junto a la parcela? | Decreto 80/2025, anexo I | respondida: Decreto 80/2025, anexo I; Decreto 80/2025, anexo II | SC-102: 1 de 3 afirmaciones no respaldadas |
| F30: En zona vulnerable, ¿se puede abonar una ladera muy empinada? | Decreto 80/2025, anexo I | sin_respaldo | SC-101: el artículo esperado no está entre los fragmentos; SC-104: se abstiene y la pregunta tiene respuesta; SC-103: no cita el artículo esperado |
