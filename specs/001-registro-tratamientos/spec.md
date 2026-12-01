# Especificación de la funcionalidad: Registro de tratamientos fitosanitarios

**Rama**: `001-registro-tratamientos`

**Creada**: 2026-10-26

**Estado**: Aprobada (2026-10-27)

**Modificaciones tras la aprobación** (decisiones del alumno; el resto de la especificación aprobada no cambia):

- 2026-10-27, revisión del plan: se añade REQ-22 (límite de intentos de inicio de sesión).
- 2026-10-27, contraste con la publicación oficial del BOE (tras `/speckit-analyze`). Normas cotejadas: RD
  1311/2012, art. 16 (ap. 1 en la redacción del RD 1050/2022, BOE-A-2022-23051, con el párrafo añadido por el
  RD 34/2025, BOE-A-2025-998, en la redacción del RD 1039/2025, BOE-A-2025-23421; ap. 3 del texto original,
  BOE-A-2012-11605; ap. 5 añadido por el RD 1054/2022, BOE-A-2022-23054) y anexo III, parte I, secciones A y B
  (texto original de 2012, sin modificaciones; el RD 1051/2022 solo añadió A.3 y C, fuera de alcance); Código
  Civil, art. 5.1 (redacción del Decreto 1836/1974, BOE-A-1974-1083). El texto consolidado coincide con el
  publicado. Se corrigen tres diferencias de la spec con la norma:
  1. **Conservación** (REQ-13, contexto): los 3 años cuentan desde la **fecha de emisión** del registro (art. 16.3),
     no desde la fecha del tratamiento.
  2. **Número de identificación de la parcela** (REQ-14 a, historia 4): número de orden correlativo dentro de
     la explotación (anexo III, A.2.a); el nombre pasa a ser opcional.
  3. **Aprovechamiento** (REQ-14 d): se usa el término de la norma en lugar de "uso del suelo"; especie y
     variedad obligatorias en cultivos leñosos (A.2.d); "cultivo actual en los demás" pasa a ser apoyo de REQ-05.
- 2026-11-14, propuesta del tutor (pendientes-tutor #21): se añade REQ-23 (dosis por hectárea calculada) a partir
  del Reglamento de Ejecución (UE) 2023/564, anexo. Contraste literal con la publicación oficial: Reglamento de
  Ejecución (UE) 2023/564, arts. 1–5 y anexo (DO L 74 de 13.3.2023, pp. 4–9, copia del BOE en
  `boe.es/doue/2023/074/L00004-00009.pdf`), y su única modificación, el Reglamento de Ejecución (UE) 2025/2203
  (DO L de 3.11.2025), que solo añade un párrafo al art. 3 (transferencia al formato electrónico) y no cambia el
  anexo. Resultado:
  1. **Dosis** (anexo, fila "Tratamiento de superficies"): "Cantidad en kilogramos o litros de producto
     fitosanitario aplicado por hectárea". La spec no la recogía; se añade como dato **calculado** (REQ-23), sin
     ningún campo nuevo para el agricultor.
  2. **Hora de inicio** ("en su caso", nota 4), **cultivo según los códigos OEPP** ("cuando proceda", nota 5) y
     **etapa BBCH** ("en su caso", nota 7): no se incorporan; pasan a próximos pasos (ver Supuestos).
  3. Sin diferencias en el resto de columnas aplicables: nombre y número de autorización del producto (REQ-01 g),
     fecha (REQ-01 a), número de hectáreas tratadas (REQ-01 f) y unidad de terreno SIGPAC de la parcela
     (REQ-14 b).
- 2026-11-24, revisión previa a H4 (propuesta del agente, aprobada por el alumno; visto bueno del tutor comunicado el
  2026-11-25): se amplía REQ-06 con dos reglas que faltaban, la pertenencia de los registros del dispositivo a su cuenta y
  qué ocurre con un registro que el servidor rechaza, y se añaden sus casos límite. No cambia ningún dato del
  registro ni su base normativa. El 2026-11-25 se añaden sus escenarios 8 a 10 (principio III de la constitución).
- 2026-12-01, funcionalidad 008 (avisos normativos; spec aprobada por el alumno): para comparar cada tratamiento con los
  usos autorizados, el cultivo de cada parcela tratada se elige además del catálogo del listado del MAPA, la plaga puede
  elegirse de él y el producto se enlaza al del listado por su número de registro (REQ-01, REQ-05 y REQ-16). Se
  conservan la especie, la variedad, el texto del problema y el alta libre de productos. Detalle en REQ-91 de la 008.

**Entrada**: descripción del alumno: "Registro de tratamientos fitosanitarios según
docs/conceptos/04-normativa-cuaderno-de-campo.md"

**Base normativa**: Real Decreto 1311/2012, art. 16 y anexo III, parte I, secciones A y B (texto consolidado
de 20/11/2025, contrastado con la publicación oficial el 2026-10-27); Real Decreto 1054/2022, art. 9 y anexo II;
Código Civil, art. 5.1, en la redacción del Decreto 1836/1974 (cómputo del plazo de un mes); Reglamento de
Ejecución (UE) 2023/564, anexo (dosis por hectárea, REQ-23; contrastado con el DOUE el 2026-11-14). Resumen en `docs/conceptos/04-normativa-cuaderno-de-campo.md`, apartados 1 y 2.

## Contexto

Toda explotación agraria debe mantener actualizado un registro de los tratamientos fitosanitarios que realiza,
anotando cada uno en el plazo de un mes, y conservarlo al menos durante los tres años siguientes a su fecha de emisión (RD 1311/2012, art. 16). Desde el
1 de enero de 2027 ese registro debe llevarse en formato electrónico. Esta funcionalidad permite al agricultor
cumplir esa obligación desde el móvil, en el campo y aunque no tenga cobertura.

## Clarifications

### Session 2026-10-27

- Q: ¿Cómo accede el agricultor a su cuaderno: con una cuenta propia protegida por contraseña o sin
  identificarse? → A: Cuenta con correo y contraseña, con recuperación de contraseña por correo electrónico
  (REQ-20, REQ-21).
- Q: ¿Por qué medio avisa el sistema de que vence el plazo de un mes? → A: Dentro de la aplicación y, además,
  por correo electrónico al agricultor (REQ-08).
- Q: ¿Cómo anota el agricultor la valoración de la eficacia: escala cerrada o texto libre? → A: Escala cerrada
  (buena, regular, mala); los matices van en observaciones (REQ-01 j).
- Q: Si la eficacia se añade cuando ya ha vencido el plazo de un mes, ¿cómo queda el tratamiento? → A: Pasa a
  "completo" y queda marcado como "completado fuera de plazo", con la fecha en que se completó (REQ-07).
- Q: ¿Cómo se calcula la fecha en que vence "un mes" desde el tratamiento? → A: De fecha a fecha; si en el mes
  del vencimiento no hay día equivalente, el último día de ese mes (Código Civil, art. 5.1) (REQ-07, REQ-09).

## Escenarios de usuario y pruebas *(obligatorio)*

### Historia de usuario 1 — Registrar un tratamiento (Prioridad: P1)

El agricultor acaba de tratar una o varias parcelas y quiere anotarlo en el cuaderno antes de que se le olvide.
Elige la fecha, las parcelas tratadas, el problema que quería controlar, quién aplicó el producto, el producto o
productos usados con su cantidad y el equipo de aplicación. El sistema le propone el cultivo de cada parcela y
le avisa si falta algún dato obligatorio. Al guardar, el tratamiento queda en el cuaderno.

**Por qué esta prioridad**: es la obligación legal que justifica el cuaderno (RD 1311/2012, art. 16). Sin ella
no hay producto mínimo viable.

**Prueba independiente**: con una explotación que ya tenga una parcela, un aplicador y un equipo dados de alta,
registrar un tratamiento y comprobar que aparece en el cuaderno con todos los campos de la sección B del
anexo III.

**Escenarios de aceptación**:

1. **Dado** una parcela de viñedo (especie *Vitis vinifera*, variedad Airén, 4,2 ha), un aplicador y un equipo
   dados de alta, **cuando** el agricultor registra un tratamiento con fecha de hoy contra mildiu en esa parcela,
   con 3,5 ha tratadas, 2 kg de un producto con su número de registro y el equipo indicado, **entonces** el
   tratamiento queda guardado y aparece en el cuaderno con todos los datos introducidos.
2. **Dado** el formulario de registro, **cuando** el agricultor intenta guardar sin indicar el producto o la
   cantidad, **entonces** el sistema no guarda y señala, en lenguaje llano, qué dato falta.
3. **Dado** una parcela con superficie de 4,2 ha, **cuando** el agricultor indica una superficie tratada de
   5 ha, **entonces** el sistema rechaza el dato y le indica la superficie máxima de la parcela.
4. **Dado** un tratamiento con dos productos en mezcla aplicados sobre dos parcelas, **cuando** se guarda,
   **entonces** el cuaderno muestra cada producto con su cantidad y cada parcela con su superficie tratada.
5. **Dado** que el agricultor no tiene conexión, **cuando** registra un tratamiento, **entonces** el registro
   se guarda en el dispositivo, se marca como pendiente de sincronizar y se sincroniza sin pérdida de datos al
   recuperar la conexión.
6. **Dado** el tratamiento del escenario 1 (2 kg de producto en 3,5 ha tratadas), **cuando** el agricultor lo
   consulta en el cuaderno, **entonces** el producto muestra una dosis de 0,57 kg/ha, sin que el agricultor la
   haya introducido.
7. **Dado** un tratamiento sobre dos parcelas con 1,5 ha y 2 ha tratadas, con 2 kg de un producto A y 1,5 l de un
   producto B en mezcla, **cuando** se consulta en el cuaderno, **entonces** A muestra 0,57 kg/ha y B 0,43 l/ha
   (cantidad de cada producto entre las 3,5 ha tratadas en total).
8. **Dado** un dispositivo con un registro sin enviar de una cuenta A que ha cerrado la sesión, **cuando** otra persona
   entra en él con su cuenta B, **entonces** no ve ningún dato de A, con o sin conexión, y el registro de A no se envía
   hasta que A vuelve a entrar.
9. **Dado** dos registros guardados sin conexión, el primero con una parcela que se dio de baja desde otro dispositivo,
   **cuando** se recupera la conexión, **entonces** el segundo se envía y el primero se conserva en el dispositivo como
   rechazado, con el motivo en lenguaje llano.
10. **Dado** un registro rechazado, **cuando** el agricultor lo corrige, **entonces** se vuelve a enviar; y **cuando** lo
    descarta y lo confirma, **entonces** desaparece del dispositivo y nunca llega al servidor.

---

### Historia de usuario 2 — Completar la eficacia y respetar el plazo de un mes (Prioridad: P2)

La valoración de la eficacia del tratamiento solo se conoce días después de aplicarlo. El agricultor puede
guardar el tratamiento sin ella y completarla más tarde. Mientras tanto el tratamiento figura como "pendiente de
completar", y el sistema le avisa antes de que venza el mes que la norma da para anotarlo.

**Por qué esta prioridad**: el plazo de un mes es la obligación que más fácilmente se incumple, y el aviso es una
de las propuestas de valor del TFG frente al cuaderno en papel.

**Prueba independiente**: guardar un tratamiento sin eficacia y comprobar que aparece como pendiente, que genera
un aviso al acercarse el vencimiento y que deja de estar pendiente al completar la eficacia.

**Escenarios de aceptación**:

1. **Dado** un tratamiento guardado sin valoración de eficacia, **cuando** el agricultor consulta el cuaderno,
   **entonces** el tratamiento aparece como "pendiente de completar" con la fecha en que vence el plazo.
2. **Dado** un tratamiento pendiente cuya fecha de vencimiento está a 7 días o menos, **cuando** el agricultor
   abre la aplicación, **entonces** ve un aviso en lenguaje llano con el tratamiento, el dato que falta y los
   días que quedan.
3. **Dado** un tratamiento pendiente y sincronizado que entra en los 7 días previos al vencimiento, **cuando**
   pasa ese día, **entonces** el agricultor recibe un único correo con el mismo contenido que el aviso; y si el
   plazo vence sin completarlo, recibe un segundo y último correo.
4. **Dado** un tratamiento pendiente, **cuando** el agricultor añade la valoración de eficacia, **entonces** el
   tratamiento pasa a "completo" y el aviso desaparece; si el plazo ya había vencido, queda además marcado como
   "completado fuera de plazo", con la fecha en que se completó.
5. **Dado** un tratamiento con fecha de hace más de un mes, **cuando** el agricultor lo registra por primera vez,
   **entonces** el sistema lo guarda, le informa de que se ha anotado fuera del plazo de un mes y lo marca como
   "anotado fuera de plazo".

---

### Historia de usuario 3 — Consultar, corregir y conservar el registro (Prioridad: P2)

El agricultor consulta sus tratamientos por periodo, parcela o producto (por ejemplo, ante una inspección o
para preparar la solicitud de la PAC) y corrige los errores que detecte. Las correcciones no borran el dato
original: el registro conserva qué se cambió, cuándo y por qué durante al menos tres años.

**Por qué esta prioridad**: la norma obliga a conservar el registro tres años y a tenerlo disponible; un
registro que se puede alterar sin rastro no sirve como prueba ante una inspección.

**Prueba independiente**: registrar varios tratamientos, filtrarlos por parcela y periodo, corregir uno y
anular otro, y comprobar que ambos cambios quedan en el historial.

**Escenarios de aceptación**:

1. **Dado** tratamientos en varias parcelas y meses, **cuando** el agricultor filtra por una parcela y un
   periodo, **entonces** ve solo los tratamientos de esa parcela en ese periodo, ordenados por fecha.
2. **Dado** un tratamiento guardado, **cuando** el agricultor corrige la cantidad de producto, **entonces** el
   tratamiento muestra el valor nuevo y su historial conserva el valor anterior, la fecha del cambio y el motivo.
3. **Dado** un tratamiento registrado por error, **cuando** el agricultor lo anula indicando el motivo,
   **entonces** deja de aparecer en el cuaderno vigente pero sigue disponible, marcado como anulado, en el
   historial.
4. **Dado** un tratamiento cuya emisión más reciente (su anotación o el último cambio de su historial) es de hace
   menos de tres años, **cuando** alguien intenta eliminarlo de forma definitiva, **entonces** el sistema no lo
   permite.

---

### Historia de usuario 4 — Mantener los datos de la explotación que usa el registro (Prioridad: P1)

Para no escribir los mismos datos en cada tratamiento, el agricultor da de alta una vez sus parcelas, las
personas que aplican o asesoran y sus equipos de aplicación, y luego los elige de una lista al registrar.
Esta historia cubre solo los datos que usa el tratamiento; el resto de la sección A se especificará con la
fertilización.

**Por qué esta prioridad**: sin parcelas, aplicadores y equipos no se puede registrar un tratamiento
(RD 1311/2012, anexo III, parte I, sección A).

**Prueba independiente**: dar de alta una parcela con su referencia SIGPAC, un aplicador y un equipo, y
comprobar que aparecen como opciones al registrar un tratamiento.

**Escenarios de aceptación**:

1. **Dado** una explotación sin parcelas, **cuando** el agricultor da de alta una parcela con su referencia
   SIGPAC, superficie, uso SIGPAC y aprovechamiento, cultivo (especie y variedad, obligatorias si es leñoso),
   sistema de cultivo (secano, o regadío con su sistema de riego; aire libre, o protegido con su tipo de
   protección) y, en su caso, el sistema de certificación y el marco de control de plagas, **entonces** el
   sistema le asigna el siguiente número de orden de la explotación y la parcela aparece, con ese número, en la
   lista de parcelas al registrar un tratamiento.
2. **Dado** un aplicador dado de alta con su nombre y su número de carné de usuario profesional, **cuando** el
   agricultor registra un tratamiento, **entonces** puede elegirlo como aplicador.
3. **Dado** un equipo de aplicación con número ROMA, **cuando** se elige en un tratamiento, **entonces** el
   número ROMA queda asociado al tratamiento.
4. **Dado** una parcela con tratamientos registrados, **cuando** el agricultor la da de baja, **entonces** deja
   de ofrecerse para tratamientos nuevos y los tratamientos anteriores la siguen mostrando.

---

### Casos límite

- **Tratamiento de varios días**: un tratamiento que se prolonga varios días se registra como un tratamiento por
  día, porque la fecha es un dato único del registro.
- **Fecha futura**: el sistema no admite fechas posteriores a hoy; los tratamientos planificados quedan fuera de
  alcance.
- **Producto no dado de alta**: el agricultor puede introducir un producto nuevo (nombre comercial y número de
  registro) desde el propio registro, sin salir de él.
- **Parcela con cultivo cambiado**: si el cultivo de la parcela cambia, los tratamientos anteriores conservan el
  cultivo que tenían cuando se registraron.
- **Semilla tratada**: en cultivos herbáceos sembrados con semilla tratada, el agricultor puede indicar el
  producto con que se trató la semilla.
- **Sincronización con conflicto**: si un tratamiento se modificó sin conexión en un dispositivo y también en
  otro, el sistema no pierde ninguna versión: conserva ambas en el historial y pide al agricultor que elija la
  vigente.
- **Otra cuenta en el mismo dispositivo**: si alguien sale con registros sin enviar y otra persona entra con su
  cuenta en el mismo dispositivo, esta no ve los datos de la primera ni envía sus registros, que siguen guardados y
  se envían cuando la primera vuelve a entrar con conexión (REQ-06, REQ-20).
- **Registro rechazado al sincronizar**: si el servidor rechaza un registro guardado sin conexión (por ejemplo,
  porque su parcela se dio de baja desde otro dispositivo), el agricultor ve el motivo y puede corregirlo o
  descartarlo, y los demás se envían. Descartar pide confirmación y solo afecta a registros que nunca llegaron al
  servidor, así que no altera la conservación de REQ-13.
- **Plazo que acaba en un mes más corto**: un tratamiento del 31 de enero vence el 28 de febrero (29 en año
  bisiesto); uno del 30 de marzo vence el 30 de abril (REQ-07).
- **Aviso por correo de un tratamiento sin sincronizar**: el servidor solo conoce los tratamientos
  sincronizados; uno que siga solo en el dispositivo no genera correo, pero sí el aviso dentro de la aplicación.
  Si se sincroniza ya dentro de los 7 días o vencido, el correo correspondiente se envía tras la sincronización.
- **Equipo sin número ROMA**: se admite, porque el ROMA solo se exige "si procede" (anexo III, sección B, h).
- **Cantidad con unidad incoherente**: la cantidad se expresa en kg o en l; el sistema no admite otras unidades
  ni cantidades nulas o negativas.
- **Dosis por hectárea con varias parcelas**: la cantidad de cada producto se anota para todo el tratamiento, no
  por parcela, así que la dosis se calcula con la superficie tratada total (REQ-23) y supone una aplicación
  uniforme. Si en una parcela se aplicó una dosis distinta, el agricultor la registra como un tratamiento aparte.
- **Dosis tras una corrección**: si se corrige la cantidad de un producto o la superficie tratada de una parcela,
  la dosis se recalcula; el historial guarda el dato corregido, no la dosis.

## Requisitos *(obligatorio)*

Cada requisito cita la norma de la que deriva (principio IV de la constitución). Los requisitos marcados como
"apoyo" no derivan de una norma, sino de la constitución o de la usabilidad.

### Requisitos funcionales

**Registro del tratamiento** (historia 1)

- **REQ-01**: El sistema MUST permitir registrar un tratamiento fitosanitario con los datos de la sección B de
  la parte I del anexo III del RD 1311/2012: (a) fecha; (b) parcela o parcelas tratadas, identificadas por su número de orden; (c) plaga o problema a
  controlar; (d) aplicador y, en su caso, asesor; (e) cultivo, con especie y variedad, y, en herbáceos con
  semilla tratada, el producto de tratamiento de la semilla; (f) superficie tratada en hectáreas; (g) producto
  fitosanitario, con nombre comercial y número de registro; (h) equipo de aplicación, con su número ROMA si
  procede; (i) cantidad de producto en kg o l; (j) valoración de la eficacia; (k) observaciones.
  La valoración de la eficacia se elige de una escala cerrada (buena, regular, mala); los matices se escriben en
  observaciones, que es texto libre. Para la 008, el cultivo (e) se elige además del catálogo de cultivos del
  listado del MAPA, y la plaga (c) puede elegirse de su catálogo de plagas o escribirse. *Fuente: RD 1311/2012,
  art. 16 y anexo III, parte I, sección B; escala de la eficacia: apoyo, a contrastar en el plan con los catálogos
  del SIEX (anexo VII); catálogos: listado del MAPA (REQ-91 de la 008).*
- **REQ-02**: El sistema MUST exigir para guardar un tratamiento los datos a, b, c, d (aplicador), e (especie y
  variedad), f, g, h (equipo) e i. El asesor, el número ROMA, el producto de la semilla, la eficacia y las
  observaciones son opcionales al guardar. *Fuente: RD 1311/2012, anexo III, parte I, sección B ("en su caso",
  "si procede").*
- **REQ-03**: Un tratamiento MUST poder incluir varios productos en mezcla, cada uno con su cantidad, y varias
  parcelas, cada una con su superficie tratada. *Apoyo: práctica habitual del caldo de mezcla.*
- **REQ-04**: El sistema MUST rechazar una superficie tratada nula, negativa o mayor que la superficie de la
  parcela; una cantidad de producto nula o negativa; y una fecha posterior al día actual. Cada rechazo MUST
  explicar en lenguaje llano qué dato es incorrecto y por qué. *Apoyo: constitución, principio V.*
- **REQ-05**: Al elegir una parcela, el sistema MUST proponer su cultivo actual (especie y variedad), que el
  agricultor puede cambiar. El tratamiento MUST conservar el cultivo con que se registró aunque el de la parcela
  cambie después. El cultivo del catálogo del MAPA se propone con el último usado en esa parcela (REQ-91 de la
  008). *Fuente: RD 1311/2012, anexo III, parte I, secciones A y B (e).*
- **REQ-06**: El registro de tratamientos MUST funcionar sin conexión: los tratamientos registrados o
  modificados sin conexión se guardan en el dispositivo, se identifican como pendientes de sincronizar y se
  sincronizan sin pérdida al recuperar la conexión. Los registros guardados en un dispositivo pertenecen a la cuenta
  con la que se hicieron: solo se muestran y se envían con esa cuenta. Si el servidor rechaza un registro, MUST
  conservarse en el dispositivo, mostrarse con el motivo en lenguaje llano y poder corregirse o descartarse, sin
  impedir el envío de los demás. *Apoyo: constitución, principios V y VI.*
- **REQ-23**: El cuaderno MUST mostrar, para cada producto de un tratamiento, su **dosis por hectárea**,
  calculada como la cantidad de ese producto dividida entre la **superficie tratada total** del tratamiento (la
  suma de las superficies tratadas de todas sus parcelas), en kg/ha si la cantidad está en kg y en l/ha si está en
  l. La dosis no la introduce el agricultor: se calcula siempre a partir de los datos de REQ-01 f e i y cambia si
  estos se corrigen (REQ-11). Se muestra con dos decimales (2 kg en 3,5 ha → 0,57 kg/ha); si una dosis positiva
  quedara en 0,00, se muestran los decimales necesarios hasta su primera cifra distinta de cero (0,02 l en 5 ha
  → 0,004 l/ha). *Fuente: Reglamento de Ejecución (UE) 2023/564, anexo, fila "Tratamiento de superficies",
  columna "Dosis de aplicación" ("Cantidad en kilogramos o litros de producto fitosanitario aplicado por
  hectárea"). Cálculo con la superficie total: propuesta del tutor (2026-11-14); redondeo: apoyo.*

**Plazo de un mes y eficacia** (historia 2)

- **REQ-07**: Un tratamiento al que le falte la valoración de la eficacia MUST figurar como "pendiente de
  completar", con su fecha de vencimiento: un mes desde la fecha del tratamiento, contado de fecha a fecha
  (15 de marzo → 15 de abril); si en el mes del vencimiento no hay día equivalente, vence el último día de ese
  mes (31 de enero → 28 o 29 de febrero). El mismo cómputo se aplica a REQ-08 y REQ-09 (Código Civil, art. 5.1).
  Al completarla pasa a
  "completo"; si se completa después del vencimiento, queda además marcado como "completado fuera de plazo",
  con la fecha en que se completó. *Fuente: RD 1311/2012, art. 16 (plazo de un mes) y anexo III, sección B (j).*
  *Interpretación:* el art. 16 da un mes para volcar el registro completo. El campo j no lleva "en su caso" ni
  "si procede", así que es obligatorio; como la eficacia solo se conoce días después, se admite guardarlo sin él,
  pero el registro no está completo hasta que se añade, y debe completarse dentro del mes.
- **REQ-08**: El sistema MUST avisar al agricultor, en lenguaje llano, de cada tratamiento pendiente de completar
  cuyo vencimiento esté a 7 días o menos, indicando el tratamiento, el dato que falta y los días restantes; y de
  cada tratamiento vencido sin completar. El aviso MUST mostrarse dentro de la aplicación y, además, enviarse por
  correo electrónico a la dirección de la cuenta: un correo cuando el tratamiento entra en los 7 días previos al
  vencimiento y otro cuando vence sin completar, sin repetirlos. *Fuente: RD 1311/2012, art. 16; antelación de
  7 días y canal de correo: apoyo.*
- **REQ-09**: Si la fecha de un tratamiento es anterior en más de un mes al día en que se registra, el sistema
  MUST guardarlo, informar al agricultor de que se anota fuera del plazo de un mes y marcarlo como "anotado
  fuera de plazo". *Fuente: RD 1311/2012, art. 16.*

**Consulta, corrección y conservación** (historia 3)

- **REQ-10**: El agricultor MUST poder consultar sus tratamientos ordenados por fecha y filtrarlos por periodo,
  parcela, producto y estado (completo, pendiente de completar, anotado fuera de plazo, completado fuera de
  plazo, anulado). *Fuente:
  RD 1311/2012, art. 16 (registro actualizado y disponible).*
- **REQ-11**: El agricultor MUST poder corregir cualquier dato de un tratamiento indicando el motivo. El sistema
  MUST conservar en un historial el valor anterior, el nuevo, la fecha del cambio y el motivo. *Apoyo:
  trazabilidad del registro ante una inspección.*
- **REQ-12**: El agricultor MUST poder anular un tratamiento registrado por error indicando el motivo. Un
  tratamiento anulado deja de contar en el cuaderno vigente, pero se conserva y se puede consultar. *Apoyo:
  trazabilidad del registro.*
- **REQ-13**: El sistema MUST conservar cada tratamiento, con su historial, al menos durante los 3 años siguientes
  a su emisión más reciente, que es la mayor entre la fecha en que se anotó y la fecha del último cambio de su
  historial (cada corrección es también un asiento emitido), y MUST impedir su eliminación definitiva antes de ese
  plazo. *Fuente: RD 1311/2012, art. 16.3 ("Los registros y documentos se conservarán al menos durante los 3 años
  siguientes a su fecha de emisión").*

**Datos de la explotación** (historia 4)

- **REQ-14**: El agricultor MUST poder dar de alta, modificar y dar de baja las parcelas de su explotación con:
  (a) número de identificación: número de orden correlativo dentro de la explotación, que asigna el sistema, es
  único y no se reutiliza tras una baja, y, opcionalmente, un nombre; (b) referencia SIGPAC; (c) superficie (ha);
  (d) uso SIGPAC y aprovechamiento (forestal, pastos o cultivo), indicando si el cultivo es leñoso, con especie y
  variedad obligatorias en los cultivos leñosos y, en los demás, el cultivo actual (este último, *apoyo de
  REQ-05*: permite proponer el cultivo al registrar); (e) sistema de
  cultivo: secano, o regadío con su sistema de riego; y aire libre, o protegido con su tipo de protección; (f) si
  la producción está acogida a un sistema de certificación, cuál, y el marco de control de plagas que aplica
  (art. 10). *Fuente: RD 1311/2012, anexo III, parte I, sección A.2, apartados a–f.*
- **REQ-15**: El agricultor MUST poder dar de alta, modificar y dar de baja a las personas que aplican o asesoran
  (nombre y número de carné de usuario profesional o de asesor) y los equipos de aplicación (descripción, fecha
  de adquisición o de la última inspección, y número ROMA o referencia censal si procede). No se piden el NIF ni
  otros datos personales de aplicadores y asesores, porque la norma solo exige el NIF del titular. *Fuente:
  RD 1311/2012, anexo III, parte I, secciones A.1 (c, h) y B (d); minimización de datos: constitución,
  principio VI.*
- **REQ-16**: El agricultor MUST poder dar de alta un producto fitosanitario (nombre comercial y número de
  registro) desde el propio registro del tratamiento, y reutilizarlo después. Si el número de registro está en el
  listado del MAPA, el producto queda enlazado a él; si no, se guarda igual (REQ-91 y REQ-82 de la 008). *Fuente:
  RD 1311/2012, anexo III, sección B (g).*
- **REQ-17**: Dar de baja una parcela, persona, equipo o producto MUST impedir su uso en tratamientos nuevos sin
  alterar los tratamientos ya registrados. *Apoyo: trazabilidad del registro.*

**Acceso al cuaderno** (transversal)

- **REQ-20**: El agricultor MUST crear una cuenta con su correo electrónico y una contraseña, e identificarse
  con ellos para acceder a su cuaderno. Solo el titular de la cuenta MUST poder ver o modificar los datos de su
  explotación. La sesión MUST conservarse en el dispositivo para poder registrar sin conexión (REQ-06) hasta que
  el agricultor la cierre. *Apoyo: constitución, principios V y VI (RGPD).*
- **REQ-21**: El agricultor que olvide su contraseña MUST poder restablecerla mediante un enlace enviado a su
  correo electrónico. El correo es el único dato personal que se pide para la cuenta. *Apoyo: constitución,
  principio VI (minimización de datos).*
- **REQ-22**: Tras **5 intentos fallidos consecutivos** de inicio de sesión con un mismo correo, sin que pasen
  más de 15 minutos desde el primero (los fallos más antiguos dejan de contar), el sistema MUST
  rechazar durante **15 minutos** los nuevos intentos con ese correo, aunque la contraseña sea correcta, y
  explicarlo en lenguaje llano indicando cuánto falta y que puede recuperar la contraseña (REQ-21). La
  recuperación de contraseña MUST seguir disponible durante la espera. Un inicio de sesión correcto o un
  restablecimiento de contraseña ponen el contador a cero. El comportamiento MUST ser el mismo exista o no una
  cuenta con ese correo, para no revelar qué correos están registrados.
  *Fuente: OWASP, Authentication Cheat Sheet ("Login Throttling": contador asociado a la cuenta y no a la IP;
  recuperación de contraseña disponible durante el bloqueo para evitar la denegación de servicio; respuestas que
  no revelen si la cuenta existe); NIST SP 800-63B-4, apdo. 3.2.2 (como máximo 100 fallos consecutivos; esperas
  crecientes de ejemplo entre 30 s y 1 h). Cifras de 5 intentos, 15 minutos de ventana y 15 minutos de espera:
  propuesta del agente, dentro de esos márgenes.*
  - **Dado** una cuenta con 4 intentos fallidos consecutivos, **cuando** el agricultor falla el quinto,
    **entonces** el sistema rechaza los intentos siguientes durante 15 minutos con un mensaje como "Has fallado
    la contraseña 5 veces. Espera 15 minutos o recupera tu contraseña.", aunque la contraseña sea correcta.
  - **Dado** un correo en espera, **cuando** pasan los 15 minutos e inicia sesión con la contraseña correcta,
    **entonces** entra y el contador vuelve a cero.
  - **Dado** un correo en espera, **cuando** el agricultor restablece la contraseña con el enlace del correo,
    **entonces** puede iniciar sesión enseguida con la contraseña nueva.
  - **Dado** un correo sin cuenta, **cuando** se falla 5 veces, **entonces** el sistema responde igual que con
    una cuenta existente.

(REQ-18 y REQ-19 se reservaron para el registro en lenguaje natural, que pasó a la funcionalidad 006.)

### Entidades clave

- **Cuenta**: correo electrónico y contraseña del agricultor titular; da acceso a una única explotación.
- **Intentos de acceso**: por correo, número de fallos consecutivos y, en su caso, hasta cuándo dura la espera
  (REQ-22).
- **Explotación**: la del agricultor titular. Agrupa todos los datos de esta funcionalidad.
- **Parcela**: unidad de terreno de la explotación. Número de orden (asignado por el sistema) y nombre opcional,
  referencia SIGPAC, superficie, uso SIGPAC y aprovechamiento, si el cultivo es leñoso, cultivo actual (especie y
  variedad), secano o regadío (con sistema de riego), aire libre o
  protegido (con tipo de protección), sistema de certificación y marco de control de plagas, y estado (activa o
  de baja).
- **Persona**: aplicador o asesor. Nombre, tipo y número de carné, estado.
- **Equipo de aplicación**: descripción, fecha de adquisición o de la última inspección, número ROMA o
  referencia censal (si procede), estado.
- **Producto fitosanitario**: nombre comercial y número de registro.
- **Tratamiento**: fecha, plaga o problema, aplicador, asesor (opcional), equipo, valoración de la eficacia
  (buena, regular o mala), observaciones (texto libre), estado (completo, pendiente de completar, anulado),
  marcas de "anotado fuera de plazo" y "completado fuera de plazo", fecha en que se completó, fecha de
  vencimiento del plazo y estado de sincronización.
- **Parcela tratada**: une un tratamiento con una parcela; superficie tratada y cultivo (especie, variedad y
  producto de la semilla, si procede) en el momento del tratamiento.
- **Producto aplicado**: une un tratamiento con un producto; cantidad y unidad (kg o l); dosis por hectárea
  calculada (REQ-23), que no introduce el agricultor.
- **Cambio en el historial**: tratamiento afectado, dato cambiado, valor anterior y nuevo, fecha y motivo; o
  anulación con su motivo.

## Criterios de éxito *(obligatorio)*

### Resultados medibles

- **SC-001**: Con los datos de la explotación ya dados de alta, un agricultor registra un tratamiento completo de
  una parcela y un producto desde el móvil en menos de 2 minutos.
- **SC-002**: El 100 % de los tratamientos guardados contiene los datos obligatorios de REQ-02; ningún
  tratamiento incompleto en esos datos llega a guardarse.
- **SC-003**: En una prueba de 20 tratamientos registrados sin conexión, el 100 % se sincroniza sin pérdida ni
  duplicados al recuperarla.
- **SC-004**: El 100 % de los tratamientos pendientes de completar genera un aviso en la aplicación al menos
  7 días antes del vencimiento del plazo de un mes, y el 100 % de los sincronizados genera además un único correo
  en ese momento.
- **SC-005**: Ante una petición de inspección, el agricultor obtiene el listado de tratamientos de una parcela en
  un periodo dado en menos de 1 minuto.
- **SC-006**: El 100 % de las correcciones y anulaciones queda en el historial con valor anterior, fecha y
  motivo, y ningún tratamiento de menos de 3 años puede eliminarse de forma definitiva.
- **SC-007**: Al menos 4 de cada 5 agricultores de la prueba con usuarios registran su primer tratamiento sin
  ayuda.

## Supuestos

- **Usuario**: el titular de la explotación es el único usuario y registra también los tratamientos que hacen
  otras personas (aplicadores). Accede con su cuenta (REQ-20). El acceso con varios usuarios o roles (asesor,
  aplicador con cuenta propia) queda fuera de alcance.
- **Una explotación por usuario** en esta versión.
- **Lenguaje natural**: el registro por texto o voz que pide el principio V de la constitución se especificará
  como una funcionalidad posterior que reutilice este registro; aquí el registro se hace con un formulario
  pensado para el móvil. Es un **incumplimiento temporal y justificado del principio V** (decisión del alumno del
  2026-10-26: primera iteración SDD más corta y sin depender del presupuesto de la API), que se resuelve con esa
  funcionalidad. Por la misma razón, la confirmación del agricultor antes de guardar un registro generado por la
  IA (principio V) no aplica aquí: todos los datos los introduce el agricultor; se exigirá en la funcionalidad de
  lenguaje natural.
- **Ámbito agrario al aire libre o en invernadero**: los tratamientos de locales y medios de transporte
  (volumen en m³, anexo III, sección B, b y f) quedan fuera de alcance.
- **Productos**: no se comprueba el producto contra el Registro de Productos Fitosanitarios del MAPA (ni su
  autorización para el cultivo, ni la dosis), porque está pendiente de verificar qué datos ofrece y si son
  descargables (módulo 04, pendiente 6). El agricultor introduce el nombre comercial y el número de registro.
- **Plazo de seguridad**: no se registra ni se comprueba en esta funcionalidad; corresponde a la funcionalidad
  de cosechas.
- **Exportación**: la exportación del cuaderno en formato compatible con el SIEX (RD 1054/2022, anexo II) es una
  funcionalidad aparte. La referencia es la documentación técnica agrícola del SIEX del FEGA (v3.11): anexo V
  (definición de variables del REA y del CUE) y anexo VII (catálogos de códigos). Esta funcionalidad guarda los
  datos de forma que puedan exportarse después; el plan revisará el anexo V para que los nombres y valores de
  los datos sean compatibles. Cuando se especifique, la exportación MUST incluir la dosis por hectárea de
  REQ-23 (anexo del Reglamento de Ejecución (UE) 2023/564) y usar un formato legible por máquina (art. 2).
- **Resto de datos del Reglamento de Ejecución (UE) 2023/564**: la hora de inicio ("en su caso"), el cultivo
  según los códigos OEPP ("cuando proceda") y la etapa de desarrollo BBCH ("en su caso") quedan **fuera del
  alcance de esta funcionalidad** y se describen en los próximos pasos de la memoria (propuesta del tutor,
  2026-11-14). Los códigos OEPP exigen un catálogo que el Estado debe poner a disposición (art. 1.3) y la etapa
  BBCH es un dato más que anotaría el agricultor.
- **Justificantes**: adjuntar la documentación justificativa (facturas, recomendaciones del asesor, inspección de
  equipos) queda fuera de alcance; se conserva solo el registro.
- **Resto de la sección A**: se especificarán con la fertilización: los datos generales de la explotación y del
  titular (A.1, a y b), la entidad o agrupación de asesoramiento (A.1.d), la ubicación en zonas del art. 35 y las
  masas de agua y puntos de captación de agua potable de los arts. 33.a y 33.b (A.1, e–g), y las características
  del suelo (A.3). Quedan **fuera del alcance de esta funcionalidad**.
- **Inspección de equipos**: se guarda la fecha de adquisición o de la última inspección, pero no se avisa de su
  caducidad, porque la periodicidad no está en las fuentes consultadas.
- **Antelación del aviso**: los 7 días de REQ-08 son una propuesta del agente, no una cifra normativa.
- **Fuente normativa**: se usan los textos consolidados del BOE, que son informativos. Se contrastaron con la
  publicación oficial el 2026-10-27 (normas y resultado en la cabecera, "Modificaciones tras la aprobación").
