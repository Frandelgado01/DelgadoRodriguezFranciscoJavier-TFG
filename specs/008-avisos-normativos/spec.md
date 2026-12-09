# Especificación de la funcionalidad: Avisos normativos del cuaderno

**Rama**: `008-avisos-normativos`

**Creada**: 2026-12-01

**Estado**: Aprobada por el alumno (2026-12-01, «Sí, la apruebo»); pendiente del visto bueno del tutor

**Modificación tras la aprobación** (2026-12-01, decisión del alumno durante el plan): se añade REQ-93, completar la eficacia de un
tratamiento guardado, para que el aviso de REQ-81 se pueda resolver desde la aplicación.

**Entrada**: revisión del tutor comunicada por el alumno el 2026-12-01: el registro de tratamientos (001) y las consultas
normativas (002) son «dos aplicaciones distintas» y no bastan para un buen TFG; el valor está en unirlas. El alumno aprueba
ese día el enfoque propuesto por el agente: comprobar cada tratamiento con la normativa y con los usos autorizados, **avisar
y nunca bloquear**, reglas calculadas por el sistema y la IA para explicar y para revisar las condiciones de texto libre,
cultivo, plaga y producto elegidos del listado del MAPA, y **una muestra de cada tipo de aviso**; lo demás pasa a próximos
pasos.

**Numeración**: requisitos REQ-80 a REQ-93 y criterios SC-801 a SC-807, para no confundirlos con los de la 001 (REQ-01 a
REQ-23) ni con los de la 002 (REQ-30 a REQ-43).

**Datos de partida** (listado del MAPA «Productos Autorizados para el Cuaderno de Explotaciones Agrarias», del 23/11/2026,
medido el 2026-12-01): 2 099 productos y 64 065 usos. Cada uso trae el cultivo y la plaga con su código (452 cultivos y 714
plagas distintos), la dosis mínima y máxima con su unidad, el número de aplicaciones, el intervalo entre ellas, el plazo de
seguridad y unas condiciones en texto libre. La dosis está en kg/ha o en l/ha en 35 932 usos (56 %); el resto, en
concentración (%, por hectolitro) o «ver nota». El número de aplicaciones es un número, un intervalo («1-3») o un máximo («Máx. 3») en
53 115 usos (83 %), y el intervalo entre aplicaciones es un número de días o un intervalo («7-14 días») en 33 133 (52 %)
(recuento corregido en el plan, R81).

## Contexto

El agricultor registra sus tratamientos (001) y puede preguntar dudas sobre la normativa (002), pero la aplicación no le
dice si lo que ha registrado cumple. Esta funcionalidad lo hace: compara cada tratamiento con las condiciones de uso
autorizadas del producto y con las obligaciones del cuaderno, le avisa en lenguaje llano de lo que falta o de lo que
puede no cumplir, le enseña la fuente literal y le deja preguntar al asistente sobre ese aviso concreto.

Dos principios la guían:

- **Avisar, nunca bloquear.** El cuaderno tiene que reflejar lo que se hizo en el campo (RD 1311/2012, art. 16). Impedir
  guardar un tratamiento incorrecto haría que el registro dejara de ser fiel.
- **Lo comprobable lo decide el sistema; la IA explica.** Las reglas con datos estructurados (cultivo, plaga, dosis,
  fechas) dan siempre el mismo resultado y se pueden probar. La IA solo interviene donde la condición es texto libre, y
  entonces el aviso dice «a revisar», nunca «incumple».

## Clarifications

### Session 2026-12-01

- Q: ¿Un uso autorizado para un cultivo o una plaga general cubre los más concretos que contiene? → A: Sí, en cultivos y en
  plagas, según el árbol de códigos del listado; lo concreto no cubre lo general (REQ-83).
- Q: ¿Los avisos se enseñan antes de guardar o solo después? → A: Antes: con conexión, al pulsar «Guardar» se comprueba el
  borrador y, si hay avisos, se elige «Corregir» o «Guardar igualmente»; después siguen en el cuaderno. Sin conexión, se
  comprueba al enviarlo (REQ-80).
- Q: ¿Cuándo revisa la IA las condiciones de texto libre? → A: Sola, una vez, justo después de guardar o sincronizar, sin
  hacer esperar; el resultado aparece en el cuaderno y cuenta en el límite diario; al llegar al límite se dice y se puede
  pedir más tarde (REQ-89, REQ-90).
- Q: ¿Puede el agricultor marcar un aviso como «ya revisado» para que deje de salirle? → A: No; ningún aviso se puede marcar:
  todos desaparecen solo cuando se corrigen los datos que los causan (REQ-80, REQ-89).

## Escenarios de usuario y pruebas *(obligatorio)*

### Historia de usuario 1 — Ver los avisos de un tratamiento (Prioridad: P1)

El agricultor registra un tratamiento y, al pulsar «Guardar» con conexión o cuando se sincroniza, la aplicación le muestra
los avisos que tenga: datos que faltan y posibles incumplimientos de las condiciones de uso del producto.

**Por qué esta prioridad**: es la unión del registro con la normativa que pide el tutor, y el objetivo central del TFG.

**Prueba independiente**: con el listado cargado, registrar tratamientos de referencia (uno correcto y uno por cada tipo de
aviso) y comprobar que cada uno muestra exactamente los avisos esperados.

**Escenarios de aceptación**:

1. **Dado** un tratamiento con un producto autorizado para ese cultivo y esa plaga, a una dosis dentro del máximo y con la
   eficacia anotada, **cuando** se guarda, **entonces** no se muestra ningún aviso.
2. **Dado** un tratamiento sin la eficacia, **cuando** se consulta, **entonces** se avisa de que falta y de la fecha en que
   vence el plazo de un mes, citando el artículo 16 del RD 1311/2012.
3. **Dado** un producto que el listado no autoriza para el cultivo elegido, **cuando** se guarda el tratamiento,
   **entonces** se avisa de que ese uso no figura entre los autorizados, mostrando los cultivos para los que sí lo está.
4. **Dado** un producto autorizado para el cultivo pero no para la plaga elegida, **cuando** se guarda, **entonces** se avisa
   de que esa plaga no figura entre los usos autorizados para ese cultivo.
5. **Dado** un producto cancelado o con la fecha de caducidad del listado anterior a la del tratamiento, o que no figura en
   el listado, **cuando** se guarda, **entonces** se avisa de ello con la fecha del listado y, si está cancelado o con la fecha
   de caducidad pasada, se remite a la etiqueta o al asesor, sin afirmar si se podía usar.
6. **Dado** un uso autorizado con una dosis máxima de 2 kg/ha y un tratamiento con 3 kg en 1 ha, **cuando** se guarda,
   **entonces** se avisa de que la dosis calculada (3 kg/ha) supera la máxima autorizada (2 kg/ha).
7. **Dado** un uso cuya dosis está en concentración (por ejemplo, %), **cuando** se guarda el tratamiento, **entonces** no se
   compara la dosis y no se muestra ningún aviso de dosis.
8. **Dado** un uso con un intervalo de 10 días entre aplicaciones y dos tratamientos con el mismo producto en la misma parcela
   separados por 6 días, **cuando** se guarda el segundo, **entonces** se avisa de que el intervalo es menor que el
   autorizado.
9. **Dado** un tratamiento guardado sin conexión, **cuando** se registra, **entonces** se informa de que los avisos se
   mostrarán al enviarlo, y se muestran en el cuaderno en cuanto se sincroniza.
10. **Dado** un borrador con avisos y conexión, **cuando** el agricultor pulsa «Guardar», **entonces** ve los avisos antes de
    que se guarde y elige «Corregir», que vuelve al formulario sin guardar, o «Guardar igualmente», que lo guarda igual que sin
    avisos: ningún aviso impide guardar ni obliga a corregir.
11. **Dado** varios tratamientos con avisos, **cuando** el agricultor abre el cuaderno, **entonces** ve cuántos tiene cada
    tratamiento y una lista de todos los avisos abiertos de su explotación.
12. **Dado** un tratamiento guardado sin la eficacia, **cuando** el agricultor la completa desde su detalle, con o sin conexión,
    **entonces** el tratamiento queda con la eficacia, el cambio queda en el historial y el aviso de REQ-81 desaparece al
    sincronizarse.
13. **Dado** que la eficacia ya se completó desde otro dispositivo, **cuando** se envía la de este, **entonces** no se sobrescribe y
    el registro queda rechazado con el motivo en lenguaje llano, como en REQ-06 de la 001.

---

### Historia de usuario 2 — Comprobar la fuente del aviso y preguntar por él (Prioridad: P1)

El agricultor quiere saber por qué la aplicación le avisa y qué debe hacer, con el texto oficial delante.

**Por qué esta prioridad**: un aviso sin fuente no sirve ante una inspección, y es donde el registro y el asistente se unen.

**Prueba independiente**: abrir la fuente de cada tipo de aviso y comparar con el listado o la norma; preguntar al asistente
desde un aviso y comprobar que la respuesta cita y no recibe datos personales.

**Escenarios de aceptación**:

1. **Dado** un aviso calculado con el listado, **cuando** el agricultor abre su fuente, **entonces** ve la fila del uso
   autorizado tal como figura en el listado (producto, cultivo, plaga, dosis, aplicaciones, intervalo, condiciones) y su
   fecha.
2. **Dado** un aviso basado en una norma, **cuando** abre su fuente, **entonces** ve el fragmento literal del artículo, la
   fecha de su última actualización y el enlace al texto oficial, igual que en una cita de la 002.
3. **Dado** un aviso, **cuando** pulsa «Preguntar al asistente», **entonces** el asistente responde sobre ese aviso con el
   producto, el cultivo, la plaga, la fecha y la dosis del tratamiento, citando sus fuentes como en la 002.
4. **Dado** esa pregunta, **cuando** se envía, **entonces** fuera del servidor solo salen esos datos del tratamiento y los
   fragmentos o usos citados: ni el nombre de la explotación, ni las parcelas, ni las personas, ni el correo.
5. **Dado** que el asistente no encuentra respaldo para explicar el aviso, **cuando** responde, **entonces** dice que no lo
   sabe y el aviso y su fuente se siguen viendo.
6. **Dado** que no hay conexión o falla el asistente, **cuando** el agricultor pulsa «Preguntar al asistente», **entonces**
   se le explica en lenguaje llano y el aviso se sigue viendo.

---

### Historia de usuario 3 — Revisar las condiciones de texto libre (Prioridad: P2)

Algunas condiciones de uso solo están escritas en texto («no aplicar en cultivos cuyos frutos se destinen a conserva»,
«dosis máxima por aplicación: 8 kg/ha»). La IA las lee junto con el tratamiento y marca las que pueden afectarle.

**Por qué esta prioridad**: muestra el papel de la IA dentro del registro, con sus límites medidos. Va después porque los
avisos de la historia 1 no dependen de ella.

**Prueba independiente**: pasar un conjunto de tratamientos de referencia con condiciones de texto libre cuyo resultado se
conoce y medir aciertos, avisos de más y avisos que se escapan.

**Escenarios de aceptación**:

1. **Dado** un uso con una condición de texto libre que afecta al tratamiento, **cuando** se revisa, **entonces** se muestra un
   aviso «a revisar» con la condición literal y una frase que explica por qué puede afectarle.
2. **Dado** un uso con condiciones que no afectan al tratamiento, **cuando** se revisa, **entonces** no se muestra ningún aviso.
3. **Dado** cualquier aviso «a revisar», **cuando** se muestra, **entonces** dice que lo ha generado la IA, que puede
   equivocarse y que el agricultor debe comprobar la condición literal, que siempre aparece completa.
4. **Dado** que falla la IA, no hay conexión o se ha llegado al límite diario de consultas, **cuando** se revisa, **entonces**
   los avisos de la historia 1 se muestran igual, se informa de que las condiciones de texto libre no se han podido revisar y
   se puede pedir la revisión más tarde.
5. **Dado** un tratamiento recién guardado, **cuando** la IA aún está revisando, **entonces** el agricultor ya ve los avisos de
   la historia 1 y una indicación de que la revisión está en curso, sin tener que esperar.
6. **Dado** un tratamiento que ya se revisó y no ha cambiado, **cuando** se vuelve a consultar, **entonces** no se repite la
   revisión.

---

### Historia de usuario 4 — Elegir cultivo, plaga y producto del listado al registrar (Prioridad: P1)

Para poder comparar el tratamiento con los usos autorizados, el agricultor elige el cultivo, la plaga y el producto de las
listas del listado oficial, en lugar de escribirlos.

**Por qué esta prioridad**: sin estos datos no se puede calcular ningún aviso de la historia 1. Además acelera el registro.

**Prueba independiente**: registrar un tratamiento eligiendo de las listas y comprobar que quedan los códigos del listado.

**Escenarios de aceptación**:

1. **Dado** el formulario de registro, **cuando** el agricultor elige una parcela, **entonces** elige además el cultivo de la
   lista del listado, propuesto con el último que usó en esa parcela, sin perder la especie y la variedad de la 001.
2. **Dado** un producto y un cultivo elegidos, **cuando** abre la lista de plagas, **entonces** aparecen primero las
   autorizadas para ese producto y ese cultivo, y puede elegir cualquier otra del listado o «otra», que se anota en el texto
   del problema.
3. **Dado** un producto que el agricultor da de alta con un número de registro que está en el listado, **cuando** lo guarda,
   **entonces** queda enlazado al producto del listado y se proponen su nombre oficial y su estado.
4. **Dado** un producto con un número de registro que no está en el listado, **cuando** lo da de alta, **entonces** se guarda
   igual (REQ-16 de la 001) y sus tratamientos llevan el aviso de producto que no figura.
5. **Dado** que no hay conexión, **cuando** registra, **entonces** puede elegir el cultivo y la plaga de las listas guardadas
   en el dispositivo.

---

### Casos límite

- **Varios usos para el mismo producto, cultivo y plaga**: se compara con el más permisivo (la mayor dosis máxima, el menor
  intervalo) y la fuente los muestra todos. Avisar con el más estricto haría saltar avisos falsos.
- **Cultivo o plaga más general que el del uso**: si el agricultor elige «Vid» y el producto solo está autorizado para «Vid de
  mesa», se avisa, porque no se sabe si su vid es de mesa; la fuente muestra para qué cultivo concreto lo está.
- **Producto sin usos en el listado** (hay 3): se trata como no autorizado para ese cultivo y se dice que no tiene usos.
- **Varias parcelas en un tratamiento**: la dosis es una sola para todo el tratamiento (REQ-23 de la 001); el intervalo se
  comprueba en cada parcela.
- **Dosis en «ver nota», «ver condicionado específico» o concentración**: no se compara la dosis; si la nota tiene un máximo
  por hectárea, lo trata la historia 3.
- **Intervalo o aplicaciones no numéricos** («según etiqueta»): no se compara.
- **El listado cambia** (un producto se cancela o cambia un uso): los avisos se recalculan con el listado vigente, pero un
  producto cancelado después de la fecha del tratamiento no genera aviso, porque estaba autorizado cuando se aplicó.
- **Tratamiento anterior a esta funcionalidad, sin cultivo ni plaga del listado**: se avisa de que faltan esos datos para
  comprobarlo, y no se calcula ningún otro aviso del listado.
- **Producto con unidad distinta de la del uso** (cantidad en L y dosis máxima en kg/ha): no se compara y se dice por qué.
- **Plaga escrita a mano («otra»)**: no se compara la plaga; el resto de comprobaciones sigue.
- **Aviso resuelto**: si el agricultor completa la eficacia o la corrección cambia los datos, el aviso desaparece porque se
  recalcula; no hay que cerrarlo a mano, y tampoco se puede.
- **Aviso «a revisar» equivocado**: si la IA marca una condición que no afecta, el aviso sigue visible mientras no cambien los
  datos o el listado, con la indicación de que puede ser un error de la IA. Es un límite que se mide en SC-802 y se declara en la
  memoria.

## Requisitos *(obligatorio)*

Cada requisito cita la norma o la fuente de la que deriva (principio IV de la constitución). Los marcados como "apoyo"
derivan de la constitución, de la usabilidad o de las decisiones del alumno del 2026-12-01.

### Requisitos funcionales

**Comprobaciones con reglas** (historia 1)

- **REQ-80**: El sistema MUST comprobar cada tratamiento con el listado del MAPA y con las obligaciones del cuaderno. Con
  conexión, MUST comprobar el borrador al pulsar «Guardar» y, si tiene avisos, mostrarlos antes de guardarlo con las opciones
  «Corregir» y «Guardar igualmente»; sin conexión, al enviarlo. Los avisos MUST verse además en el detalle del tratamiento y
  en una lista de los avisos abiertos de la explotación. La comprobación del borrador MUST servir igual para un borrador que no
  venga del formulario (la 006). Ningún aviso MUST poder marcarse como revisado ni ocultarse: solo desaparece cuando se corrigen
  los datos que lo causan.
  Ningún aviso MUST impedir guardar, sincronizar ni corregir un tratamiento. *Fuente: RD 1311/2012, art. 16 (el registro
  refleja lo realizado); apoyo: decisión del alumno del 2026-12-01.*
- **REQ-81**: El sistema MUST avisar de que falta la valoración de la eficacia y de la fecha en que vence el plazo de un mes,
  con el cómputo de REQ-07 de la 001, y avisar de que ha vencido si es el caso. Es la muestra de los avisos de «falta algo por
  registrar»; el correo y los demás avisos de REQ-08 siguen en próximos pasos. *Fuente: RD 1311/2012, art. 16 y anexo III,
  sección B (j); Código Civil, art. 5.1.*
- **REQ-82**: El sistema MUST avisar si el producto no figura en el listado, si en la fecha del tratamiento figuraba como
  cancelado o si su fecha de caducidad en el listado es anterior a la del tratamiento. El aviso MUST decir solo lo que da el listado
  (el estado o la fecha) y remitir a la etiqueta o al asesor; MUST NOT afirmar que el producto está caducado o que no se podía usar,
  porque el listado no lo dice (por ejemplo, un producto «Vigente» con la fecha pasada puede estar en renovación). *Fuente: listado del
  MAPA (estado, fechas de caducidad y de cancelación); corrección de H10 de la 002 (a1945a4).*
- **REQ-83**: El sistema MUST avisar si el listado no autoriza el producto para el cultivo elegido, y, si lo autoriza, si no lo
  autoriza para la plaga elegida, mostrando los cultivos o plagas autorizados. Un uso para un cultivo o una plaga general
  (por ejemplo, «Vid» u «Oídios») cubre los que contiene en el árbol de códigos del listado («Vid de vinificación», «Oídio de
  la vid»); uno concreto no cubre el general. *Fuente: listado del MAPA (usos por cultivo y plaga, códigos jerárquicos).*
- **REQ-84**: Cuando la dosis máxima del uso está en kg/ha o en l/ha y su unidad coincide con la de la cantidad, el sistema
  MUST avisar si la dosis por hectárea calculada (REQ-23 de la 001) supera la máxima. En cualquier otra unidad MUST NOT
  compararla. *Fuente: listado del MAPA (dosis máxima); Reglamento de Ejecución (UE) 2023/564, anexo (dosis de aplicación).*
- **REQ-85**: Cuando el intervalo entre aplicaciones del uso es un número de días o un intervalo de días («7-14 días», del que
  se toma el menor), el sistema MUST avisar si en alguna parcela del tratamiento hay otro tratamiento con el mismo producto a
  menos días. Es la muestra de los avisos que usan el historial;
  el número máximo de aplicaciones queda para próximos pasos. *Fuente: listado del MAPA (intervalo entre aplicaciones).*
- **REQ-86**: Las comprobaciones de REQ-82 a REQ-85 MUST hacerse con el uso más permisivo cuando haya varios aplicables, y MUST
  dar siempre el mismo resultado para los mismos datos y el mismo listado, sin intervenir la IA. *Apoyo: constitución,
  principios III y IV (verificable, sin inventar).*

**Fuente y asistente** (historia 2)

- **REQ-87**: Cada aviso MUST mostrar en lenguaje llano qué ocurre y qué puede hacer el agricultor, y permitir abrir su fuente:
  la fila del uso autorizado tal como figura en el listado, con su fecha, o el fragmento literal de la norma del corpus con su
  fecha y su enlace (REQ-39 de la 002). *Fuente: constitución, principios IV y V.*
- **REQ-88**: Desde cada aviso, el agricultor MUST poder preguntar al asistente de la 002 sobre ese aviso. La pregunta MUST
  llevar solo el producto, el cultivo, la plaga, la fecha, la dosis y el aviso, y la respuesta MUST cumplir REQ-31 a REQ-38 de
  la 002. MUST NOT salir del servidor el nombre de la explotación, de las parcelas o de las personas, ni el correo. *Apoyo:
  constitución, principio VI (datos mínimos); modifica REQ-35 de la 002, que no permitía enviar datos del tratamiento.*

**Condiciones de texto libre** (historia 3)

- **REQ-89**: El sistema MUST pedir a la IA que revise las condiciones de texto libre de los usos aplicables al tratamiento y
  mostrar como «a revisar» las que puedan afectarle, con la condición literal completa, una explicación breve y la indicación
  de que la ha generado la IA y puede equivocarse. A la IA MUST enviarse solo el producto, el cultivo, la plaga, la fecha, la
  dosis y las condiciones del listado, como en REQ-88. La IA MUST NOT generar avisos de incumplimiento ni cambiar los de
  REQ-81 a REQ-85. *Apoyo: constitución, principios IV y VI.*
- **REQ-90**: La revisión de REQ-89 MUST empezar sola justo después de guardar o sincronizar el tratamiento, sin retrasar el
  guardado ni los avisos de REQ-81 a REQ-85, y su resultado MUST aparecer en el cuaderno al terminar. MUST hacerse una sola vez
  por cada combinación de datos del tratamiento y versión del listado y contar dentro del límite de consultas de la 002
  (REQ-36). Si se ha llegado al límite o falla, MUST mostrarse el resto de avisos, informar de que no se han podido revisar las
  condiciones y permitir pedir la revisión más tarde. *Apoyo: constitución (límite de gasto).*

**Registro con el listado** (historia 4)

- **REQ-91**: Al registrar, el agricultor MUST elegir el cultivo de cada parcela tratada del catálogo de cultivos del listado, y
  MAY elegir la plaga del catálogo, con las autorizadas para el producto y el cultivo primero, o escribirla («otra»). Se
  conservan la especie, la variedad y el texto del problema de la 001. Un producto dado de alta con un número de registro del
  listado MUST quedar enlazado a él. Las listas MUST estar disponibles sin conexión. *Fuente: listado del MAPA; modifica
  REQ-01 (c, e, g), REQ-05 y REQ-16 de la 001.*

**Completar la eficacia** (historia 1)

- **REQ-93**: El agricultor MUST poder completar la valoración de la eficacia de un tratamiento guardado que no la tenga, con o sin
  conexión, sin motivo. El cambio MUST quedar en el historial con el valor anterior y el nuevo y su fecha, y aplicarse solo una vez
  aunque se reintente. Si al llegar el tratamiento ya tiene eficacia o ha cambiado, MUST NOT sobrescribirse: el registro queda
  rechazado como en REQ-06 de la 001. Las demás correcciones, los conflictos, las marcas de «fuera de plazo» y los correos siguen en
  próximos pasos. *Fuente: RD 1311/2012, art. 16 y anexo III, sección B (j); implementa parte de REQ-07 y REQ-11 de la 001.*

**Evaluación** (transversal)

- **REQ-92**: MUST existir un conjunto versionado de tratamientos de referencia, revisado por el alumno, con los avisos esperados
  de cada uno (al menos dos por cada tipo de REQ-81 a REQ-85 y diez con condiciones de texto libre, cinco que afectan y cinco
  que no), y un procedimiento repetible que mida SC-801 a SC-804. *Apoyo: constitución, principio III; objetivo 3.*

### Correspondencia entre requisitos y escenarios

| Requisito | Escenarios |
| --- | --- |
| REQ-80 | H1: 1, 9, 10, 11 |
| REQ-81 | H1: 2 |
| REQ-82 | H1: 5 |
| REQ-83 | H1: 3, 4 |
| REQ-84 | H1: 6, 7 |
| REQ-85 | H1: 8 |
| REQ-86 | H1: 1 a 8 |
| REQ-87 | H2: 1, 2 |
| REQ-88 | H2: 3 a 6 |
| REQ-89 | H3: 1 a 3 |
| REQ-90 | H3: 4 a 6 |
| REQ-91 | H4: 1 a 5 |
| REQ-92 | H1: 1 a 8; H3: 1, 2 |
| REQ-93 | H1: 12, 13 |

### Entidades clave

- **Aviso** (se calcula, no se guarda como dato del cuaderno): tratamiento, tipo (falta, autorización, dosis, intervalo, «a
  revisar»), mensaje llano y fuente.
- **Fuente del aviso**: uso autorizado del listado con su fecha, o fragmento de una norma del corpus.
- **Revisión de condiciones**: resultado de la IA para un tratamiento y una versión del listado, para no repetirla.
- **Cultivo y plaga del listado**: código y nombre; se guardan en cada parcela tratada y en el tratamiento.
- **Tratamiento de referencia**: datos de un tratamiento, usos del listado que le aplican y avisos esperados.

## Criterios de éxito *(obligatorio)*

Umbrales iniciales, propuestos por el agente y pendientes de aprobación, sin fuente normativa. Se miden con el conjunto de
REQ-92.

- **SC-801**: el 100 % de los avisos de REQ-81 a REQ-85 coincide con los esperados en los tratamientos de referencia: ninguno
  de más y ninguno que falte.
- **SC-802**: la revisión de condiciones de texto libre marca al menos 4 de cada 5 condiciones que afectan, y no más de 1 de cada
  5 que no afectan.
- **SC-803**: el 100 % de los avisos muestra su fuente, y el 100 % de las fuentes coincide con el listado o con el corpus.
- **SC-804**: en las preguntas al asistente desde un aviso, ninguna petición enviada fuera del servidor contiene el nombre de la
  explotación, de una parcela o de una persona, ni el correo.
- **SC-805**: con conexión, los avisos de reglas se ven en menos de 2 segundos tras pulsar «Guardar», y los «a revisar» en menos de 15.
- **SC-806**: registrar eligiendo de las listas no lleva más tiempo que en la 001: comprobado en la demo con el escenario 1 de la
  historia 1 de la 001.
- **SC-807**: la evaluación y la demo de esta funcionalidad caben, junto con las de la 002, en el límite de gasto de la
  constitución.

## Supuestos

- **Depende de** la 001 (registro y dosis por hectárea, REQ-23), de la 002 (corpus, citas, asistente y la importación del
  listado del MAPA de su historia 4) y de la regla del plazo de un mes de REQ-07 de la 001, que se implementa aquí solo para el
  aviso.
- **Muestra de cada tipo de aviso** (decisión del alumno del 2026-12-01): falta de un dato (eficacia y plazo de un mes),
  autorización (producto, cultivo y plaga), dosis, historial (intervalo) y texto libre, más completar la eficacia (REQ-93) para
  poder resolver el primero. Pasan a próximos pasos: el correo y los demás avisos de plazo de la 001 (REQ-08 y REQ-09), el resto
  de correcciones y los conflictos (REQ-11 y R5 de la 001), el número máximo de aplicaciones, el plazo de seguridad hasta la cosecha (la
  003), los equipos y los carnés, y los avisos por correo o notificación del móvil.
- **Base legal de respetar las condiciones de uso**: los avisos del listado citan la fila del uso. El artículo del corpus que
  obliga a respetar lo autorizado se identifica y contrasta en el plan; si no está en el corpus, se dice y no se inventa.
- **Plazo de seguridad**: no se avisa de la fecha de cosecha (decisión de la 002, REQ-40); queda para la 003.
- **Avisos calculados al vuelo**: se recalculan con los datos y el listado vigentes, así que un aviso desaparece cuando se corrige
  su causa. El historial de avisos queda fuera.
- **Sin conexión**: el formulario tiene las listas, pero los avisos se calculan en el servidor al sincronizar, para tener una
  sola forma de calcularlos. Se dice en el formulario.
- **Usuario y ámbito**: los de la 001 y la 002; solo normativa europea aplicable, estatal y de Castilla-La Mancha.
- **Cambios en otras funcionalidades**: REQ-91 modifica REQ-01, REQ-05 y REQ-16 de la 001, y REQ-88 modifica REQ-35 y el supuesto
  «Sin datos del cuaderno» de la 002. Ya están cambiados en sus `spec.md` (principio I), el 2026-12-01.
