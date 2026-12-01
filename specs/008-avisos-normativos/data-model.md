# Modelo de datos: Avisos normativos del cuaderno

Cambios sobre los modelos de la 001 y la 002, y tablas nuevas. Los avisos **no** se guardan: se calculan (R83). Convenciones de la 001
(claves foráneas sin cascada salvo que se diga, fechas en `Europe/Madrid`).

## Cambios en la 001

### `tratamiento_parcela` (REQ-91; modifica REQ-01 e y REQ-05)

| Columna nueva | Tipo | Restricciones |
| --- | --- | --- |
| `codigo_cultivo` | TEXT | NULL (los tratamientos anteriores no lo tienen); FK → `cultivo_listado` |

La API exige `codigoCultivo` en cada parcela de `POST /tratamientos`. La especie y la variedad siguen siendo obligatorias (anexo III, B.e).

### `tratamiento` (REQ-91; modifica REQ-01 c)

| Columna nueva | Tipo | Restricciones |
| --- | --- | --- |
| `codigo_plaga` | TEXT | NULL (opcional: «otra» o tratamientos anteriores); FK → `plaga_listado` |

El texto de `problema` sigue siendo obligatorio. Las dos columnas entran en la instantánea del cambio `creacion` (idempotencia, R4 de la 001).

### `tratamiento` y `cambio` al completar la eficacia (REQ-93; R90)

Sin columnas nuevas: se actualiza `eficacia`, sube `version` y se guarda un `cambio` de tipo `correccion` con `id = idOperacion`,
`version_base`, `version_resultante` y las instantáneas anterior y nueva. `completado_en` y las marcas de «fuera de plazo» siguen en H5.
En la PWA, la operación `corregir_tratamiento` de la cola lleva `idOperacion`, `versionBase` y la eficacia.

### `producto`

Sin cambios. El enlace con el listado se calcula por el número de registro normalizado (R87).

## Cambios en la 002

### `producto_autorizado`

| Columna nueva | Tipo | Restricciones |
| --- | --- | --- |
| `fecha_cancelacion` | DATE | NULL |

### `uso_autorizado` (R81)

| Columna nueva | Tipo | Restricciones |
| --- | --- | --- |
| `codigo_plaga` | TEXT | NOT NULL; FK → `plaga_listado` |
| `dosis_min`, `dosis_max` | NUMERIC(12,4) | NULL; tal como vienen |
| `unidad_dosis` | TEXT | NOT NULL, literal (`Kg/ha`, `l/ha`, `%`, «(ver nota)»…) |
| `aplicaciones` | TEXT | NOT NULL, literal |
| `intervalo` | TEXT | NOT NULL, literal |
| `intervalo_min_dias` | SMALLINT | NULL; el número menor si el literal es «N», «N días», «N-M» o «N-M días»; CHECK > 0 |

Índice nuevo (`numero_registro`, `codigo_cultivo`, `codigo_plaga`). La columna `agente` de la 002 pasa a llamarse `plaga`.

## Tablas nuevas

### `cultivo_listado` y `plaga_listado` (REQ-91)

| Columna | Tipo | Restricciones |
| --- | --- | --- |
| `codigo` | TEXT | PK |
| `nombre` | TEXT | NOT NULL, literal |

Se rellenan en la importación con los códigos que aparecen en los usos (452 cultivos y 714 plagas en el listado del 23/11/2026) y se sustituyen
en la misma transacción que los usos. Un código que deje de aparecer y esté en un tratamiento se conserva, para no romper la FK.

### `revision_condiciones` (REQ-89, REQ-90)

| Columna | Tipo | Restricciones |
| --- | --- | --- |
| `tratamiento_id` | UUID | FK → `tratamiento`, PK compuesta |
| `huella` | TEXT | PK compuesta; SHA-256 de los datos enviados al modelo y de la fecha del listado |
| `estado` | TEXT | NOT NULL, CHECK IN (`hecha`, `fallida`) |
| `resultado` | JSONB | NULL; por condición: número, `afecta` y explicación |
| `creada_en` | TIMESTAMPTZ | NOT NULL |

Solo se consulta la fila con la huella actual: si cambian los datos o el listado, la revisión anterior deja de valer y la PWA pide otra. Las
`fallida` no impiden reintentar. No guarda nada identificativo; las explicaciones son del modelo y se muestran marcadas como tales.

## Aviso (calculado, no se guarda)

| Campo | Contenido |
| --- | --- |
| `tipo` | `falta_eficacia`, `eficacia_vencida`, `producto_no_figura`, `producto_cancelado`, `producto_caducado`, `faltan_datos_listado`, `cultivo_no_autorizado`, `plaga_no_autorizada`, `dosis_superior`, `intervalo_menor`, `condicion_a_revisar` |
| `gravedad` | `falta`, `posible_incumplimiento` o `a_revisar` |
| `parcelaId` | Si es de una parcela concreta (cultivo, intervalo) |
| `mensaje` y `queHacer` | Texto llano generado por el código con plantillas (salvo la explicación de `condicion_a_revisar`, que es de la IA) |
| `fuentes` | Usos o datos del producto (literales y fecha del listado) y fragmentos del corpus (R80) |

Orden fijo: por gravedad y, dentro, por tipo y parcela, para que el resultado sea siempre el mismo (REQ-86).

## PWA (IndexedDB)

En la base de la explotación (R16 de la 001), almacenes nuevos de solo lectura, descargados con los datos maestros:

- `cultivosListado`, `plagasListado`, `productosListado` (número, nombre y estado), `usosExplotacion` (pares cultivo–plaga de los productos de
  la explotación).
- `avisos`: la última respuesta de `GET /avisos`, por tratamiento, para ver los avisos sin conexión.

## Correspondencia con los requisitos

| Requisito | Datos |
| --- | --- |
| REQ-80, REQ-86 | Aviso calculado; `avisos` en la PWA |
| REQ-81 | `tratamiento.eficacia` y `fecha` |
| REQ-82 | `producto_autorizado` (estado y fechas) |
| REQ-83 | `uso_autorizado.codigo_cultivo` y `codigo_plaga`; `tratamiento_parcela.codigo_cultivo`; `tratamiento.codigo_plaga` |
| REQ-84 | `uso_autorizado.dosis_max` y `unidad_dosis`; dosis de la 001 |
| REQ-85 | `uso_autorizado.intervalo_min_dias`; tratamientos anteriores de la parcela |
| REQ-87 | Literales de `uso_autorizado` y `producto_autorizado`; `fragmento` de la 002 |
| REQ-89, REQ-90 | `revision_condiciones`; `consumo_consulta` de la 002 |
| REQ-91 | `cultivo_listado`, `plaga_listado`; almacenes de la PWA |
| REQ-93 | `tratamiento.eficacia` y `version`; `cambio` (`correccion`); operación `corregir_tratamiento` de la cola |
