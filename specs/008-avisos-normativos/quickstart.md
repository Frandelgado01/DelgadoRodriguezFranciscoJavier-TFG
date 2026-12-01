# Guía de validación: Avisos normativos del cuaderno

Parte del entorno de la 001 y la 002 ([quickstart de la 002](../002-consultas-normativas/quickstart.md)): corpus cargado y listado del MAPA
importado. Las órdenes exactas se confirman al implementar.

## Preparación

1. Entorno de la 002 en marcha, con `CUADERNO_CLAVE_ANTHROPIC` para las historias 2 y 3 (sin ella, todo lo demás funciona).
2. Volver a importar el listado para que tenga los campos nuevos (R81): `uv run python scripts/importar_productos.py <fichero>`.
3. Una cuenta de prueba con parcelas de viña y de trigo, un aplicador, un equipo y dos productos dados de alta con números de registro del
   listado, uno de ellos cancelado.

## Pruebas automáticas

| Qué | Dónde | ¿Gasta? |
| --- | --- | --- |
| Interpretación de la dosis y del intervalo, jerarquía de códigos, plazo de un mes, reglas | `backend/tests/unit` (pytest) | No |
| Endpoints de avisos y catálogos, privacidad de las peticiones al modelo (cliente falso) | `backend/tests/integration`, `contract` | No |
| SC-801 con los tratamientos de referencia | pytest, en cada PR | No |
| Formulario con catálogos, avisos antes de guardar, cuaderno con avisos | `frontend/tests` (Vitest) | No |
| E2E mínima: registrar con aviso de dosis y «Guardar igualmente» | `e2e/` (Playwright), modelo simulado | No |
| SC-802 (revisión de condiciones) | `uv run python scripts/evaluar_avisos.py` | **Sí: pedir permiso al alumno** |

## Escenarios de validación manual (demo)

1. **Sin avisos (H1: 1)**: registrar un tratamiento correcto, con la eficacia → se guarda sin avisos.
2. **Dosis (H1: 6)**: el mismo con el triple de cantidad → al pulsar «Guardar» sale el aviso con la dosis calculada y la máxima. «Corregir» vuelve
   al formulario; «Guardar igualmente» lo guarda (H1: 10).
3. **Fuente (H2: 1, 2)**: abrir la fuente del aviso → fila del uso tal como en el listado, con su fecha, y el RLG 7 del RD 1049/2022.
4. **Asistente (H2: 3, 4)**: «Preguntar al asistente» → respuesta con citas; en los registros de la API, la petición no lleva nombres ni correo.
5. **Cultivo y plaga (H1: 3, 4)**: el producto en un cultivo no autorizado y después en una plaga no autorizada → avisos con los autorizados.
6. **Jerarquía (clarificación 1)**: un uso para «Vid» y un tratamiento en «Vid de vinificación» → sin aviso; al revés → aviso.
7. **Producto cancelado (H1: 5)**: el producto cancelado con una fecha posterior a la cancelación → aviso; con una anterior → sin aviso.
8. **Intervalo (H1: 8)**: dos tratamientos con el mismo producto en la misma parcela con menos días que el intervalo → aviso en los dos.
9. **Eficacia (H1: 2, 12, 13)**: un tratamiento sin eficacia → aviso con la fecha de vencimiento. Completarla desde el detalle, también sin
   conexión → al sincronizar, el aviso desaparece. Completarla en dos dispositivos → el segundo queda rechazado sin sobrescribir.
10. **Texto libre (H3)**: un producto con una condición que afecta → aviso «a revisar» con la condición literal y la marca de IA; mientras se
    revisa, «revisando» sin esperar (H3: 5).
11. **Sin conexión (H1: 9; H4: 5)**: cortar la red, registrar eligiendo de las listas → se guarda y se dice que los avisos llegarán al enviarlo.
12. **Lista de avisos (H1: 11)**: el cuaderno muestra cuántos avisos tiene cada tratamiento y la lista de todos.

## Resultado esperado para cerrar la fase 7

Pruebas en verde, SC-801 al 100 % en el CI, informe de SC-802 versionado (aunque no se cumpla) y gasto registrado junto con el de la 002.
