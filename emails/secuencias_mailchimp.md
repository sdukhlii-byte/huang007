# Secuencias de correo (Mailchimp Customer Journeys)

La app etiqueta a cada contacto automáticamente. Con estas etiquetas se construyen los journeys en
Mailchimp (Automations → Customer Journeys). Merge tags disponibles:
`*|PLANURL|*` (página de oferta de esa persona), `*|OFERTA|*` (oferta de entrada: primeros 30 días por $7; el plazo de 48 horas de cada persona empieza cuando abre el enlace), `*|ACCESO|*` (área del comprador), `*|NIVEL|*`,
`*|OBJETIVO|*`, `*|MINUTOS|*`, `*|CANON|*`.

| Etiqueta | Cuándo la pone la app |
|---|---|
| `quiz_completado` | Al dejar el correo en el quiz |
| `canon_evangelico` / `canon_catolico` | Según la respuesta 1 del quiz |
| `objetivo_*`, `nivel_*` | Según respuestas |
| `checkout_iniciado` | Al pulsar «Quiero mi plan» (se quita al comprar) |
| `comprador` | Compra del plan de 90 días o de los primeros 30 días |
| `compro_plan30` / `compro_plan_resto` | Compró solo 30 días / completó los días 31 a 90 |
| `compro_<producto>` | Por cada producto comprado (parabolas, oraciones, kit_lider, ninos, kit_lider_lite, ninos_lite, audio) |
| `compro_club` / `club_baja` | Suscripción al Club activa / terminada |
| `reembolso` | Reembolso procesado |

> El acceso al producto y la lectura diaria los envía la propia app por SMTP. Mailchimp se usa para
> recuperar no compradores y para la venta cruzada.

---

## Journey A · No compró (inicio: etiqueta `quiz_completado`; salida: etiqueta `comprador`)

### A1 · 1 hora después
**Asunto:** Tu resultado: nivel *|NIVEL|*
**Preheader:** Y el plan que preparamos para ti

Hola:

Gracias por hacer el test. Tu resultado fue **nivel *|NIVEL|***.

No es una nota, es un punto de partida. La mayoría de los cristianos que hacen el test están en el mismo lugar: conocen historias sueltas, pero les cuesta ver cómo se conecta todo.

Con eso en mente, preparamos tu **Plan Bíblico Personalizado de 90 días**: toda la historia de la Biblia, en orden, en *|MINUTOS|* minutos al día.

[Ver mi plan →](*|PLANURL|*)

Bendiciones,
El equipo de Biblia Clara

### A2 · Día 1
**Asunto:** «Empecé Génesis cinco veces…»
**Preheader:** Por qué casi todos abandonan en Levítico

Hola:

Si alguna vez empezaste a leer la Biblia de principio a fin y lo dejaste en Levítico, no eres la única persona: le pasa a muchísima gente.

El problema no es la falta de fe ni de voluntad. Es que la Biblia **no está escrita en orden cronológico**: los profetas aparecen después de los reyes, los salmos de David están lejos de su historia, y es muy fácil perderse.

Tu plan de 90 días ordena la historia por ti. Cada día sabes exactamente qué leer, con una explicación sencilla, el contexto y una oración.

Hoy puedes empezar por el Día 1: «La Creación».

[Empezar mi plan →](*|PLANURL|*)

### A3 · Día 2
**Asunto:** Una pregunta sincera
**Preheader:** Y una garantía de 30 días

Hola:

¿Qué es lo que te frena?

Si es el precio: es un pago único de $15, sin suscripciones. Menos de lo que cuesta un almuerzo, por 90 días de acompañamiento.

Si es la duda de si te va a servir: tienes **30 días de garantía**. Si no te ayuda, nos escribes y te devolvemos el dinero.

Si es el tiempo: el plan está pensado para *|MINUTOS|* minutos al día. Puedes leerlo con el café de la mañana.

[Ver mi plan →](*|PLANURL|*)

### A4 · Día 4
**Asunto:** ¿$15 era mucho para empezar?
**Preheader:** Entonces empieza con 30 días por $7

Hola:

Hiciste el test, viste tu plan y no lo pediste.

Puede que 90 días te sonaran a demasiado. O que $15 no fuera el número de esta semana.

Así que te lo pongo más fácil: **los primeros 30 días del plan por $7.**

De la Creación a la salida de Egipto: Génesis, Job y el Éxodo, en orden, con la explicación de cada día. *|MINUTOS|* minutos diarios.

[Quiero mis primeros 30 días →](*|OFERTA|*)

Un detalle: es una oferta de entrada. Desde que abras el enlace tienes 48 horas; después la página se cierra y solo queda el plan completo.

### A5 · Día 5
**Asunto:** Lo que vas a leer en tus primeros 30 días
**Preheader:** Día 1: la Creación. Día 30: los doce espías

Hola:

Esto es lo que hay dentro de los 30 días por $7:

- Día 1. La Creación
- Día 7. Job: cuando todo se pierde
- Día 13. Isaac en el monte Moriah
- Día 20. José perdona a sus hermanos
- Día 25. El paso del Mar Rojo
- Día 30. Doce espías y una decisión

Cada día: qué leer, el contexto, el versículo clave, qué significa, cómo vivirlo, una pregunta y una oración.

Pago único de $7. Garantía de 30 días.

[Empezar hoy →](*|OFERTA|*)

### A6 · Día 6
**Asunto:** Se cierra tu oferta de $7
**Preheader:** Último correo sobre esto

Hola:

Último aviso. La oferta de los primeros 30 días por $7 se cierra 48 horas después de que la abriste. Si aún no la abriste, este es el momento:

[Ver mi oferta →](*|OFERTA|*)

Después de esto solo queda el plan completo por $15.

> Después de A6: mover el contacto a la audiencia general (boletín semanal con un devocional).
> Cada boletín termina con el enlace *|PLANURL|* al plan completo.

---

## Journey B · Checkout abandonado (inicio: etiqueta `checkout_iniciado`; espera 1 hora; condición: NO tiene `comprador`)

### B1 · 1 hora después
**Asunto:** ¿Se quedó algo a medias?
**Preheader:** Tu plan te está esperando

Hola:

Vimos que empezaste a pedir tu Plan Bíblico de 90 días, pero el pago no se completó.

Si tuviste algún problema con la tarjeta o con la página, responde a este correo y te ayudamos.

Si solo te distrajiste, aquí puedes terminar:
[Terminar mi pedido →](*|PLANURL|*)

### B2 · 24 horas después (si sigue sin `comprador`)
**Asunto:** Tu plan sigue reservado
**Preheader:** Pago único · Garantía de 30 días

Hola:

Tu plan personalizado sigue disponible: 90 días para recorrer toda la Biblia en orden, en *|MINUTOS|* minutos al día.

Pago único de $15 y garantía de 30 días.

[Terminar mi pedido →](*|PLANURL|*)

### B3 · 48 horas después (si sigue sin `comprador`)
**Asunto:** ¿Te frenó el precio?
**Preheader:** Empieza con 30 días por $7

Hola:

Llegaste hasta el pago y no lo terminaste. Si fue por el precio, hay otra forma de empezar:

**Los primeros 30 días del plan por $7.** De la Creación al Éxodo, con la explicación de cada día.

[Empezar con 30 días →](*|OFERTA|*)

La oferta dura 48 horas desde que abras el enlace.

---

## Journey C · Compradores: venta cruzada (inicio: etiqueta `comprador`)

Cada paso lleva una condición: enviar solo si el contacto NO tiene la etiqueta del producto ofrecido.

> Quien compró solo los 30 días recibe además, desde la propia app (no desde Mailchimp), seis correos con la
> oferta de los días 31 a 90 por $9: los días 22, 27, 30, 31, 34 y 40 de su plan.

### C1 · Día 3 · si NO tiene `compro_parabolas`
**Asunto:** ¿Qué quiso decir Jesús con esa parábola?
**Preheader:** Las 40 parábolas, explicadas una por una

Hola:

Ya llevas tres días de tu plan. ¡Bien hecho!

Muchas personas nos dicen que lo que más les cuesta del Nuevo Testamento son las parábolas: el sembrador, los talentos, las diez vírgenes… ¿Qué quiso decir Jesús exactamente?

Preparamos **Las 40 parábolas de Jesús explicadas**: el contexto, el significado y cómo aplicar cada una hoy. $7, pago único.

[Agregarlo a mi plan →](*|ACCESO|*)

### C2 · Día 7 · si objetivo es liderar o responder y NO tiene `compro_kit_lider`
**Asunto:** Para quien prepara el estudio el sábado por la noche
**Preheader:** 52 estudios bíblicos listos para tu grupo

Hola:

Si diriges una célula, un grupo o enseñas en tu iglesia, sabes lo que cuesta preparar un estudio cada semana.

El **Kit del Líder** trae 52 estudios completos (uno por semana): rompehielos, lectura, enseñanza en tres puntos, preguntas para el grupo y oración. Siguen el mismo recorrido que tu plan.

[Ver el Kit del Líder →](*|ACCESO|*)

### C2-bis · Día 7 · si objetivo es familia o acercarme y NO tiene `compro_ninos`
**Asunto:** Mientras tú lees, ellos también pueden
**Preheader:** 100 historias de la Biblia para niños

Hola:

¿Tienes hijos o nietos? Mientras tú recorres la Biblia, ellos pueden hacerlo a su medida.

**Biblia para niños**: 100 historias contadas para niños de 4 a 10 años, cada una con una pregunta, una actividad sencilla y un versículo para memorizar.

[Ver la Biblia para niños →](*|ACCESO|*)

### C3 · Día 14 · si NO tiene `compro_audio`
**Asunto:** Tu plan, mientras manejas
**Preheader:** La guía de cada día, en audio

Hola:

¿Hay días en que no encuentras un momento para sentarte a leer?

Con **tu plan en audio** puedes escuchar la guía de cada día en el carro, en la cocina o caminando: el contexto, el versículo clave, la explicación, la aplicación y la oración, narrados en un par de minutos.

[Agregar el audio →](*|ACCESO|*)

### C4 · Día 30 · a todos los compradores
**Asunto:** ¿Cómo te está yendo?
**Preheader:** Nos ayudaría mucho tu respuesta

Hola:

Ya llevas un mes con tu Plan Bíblico. ¿Cómo te está yendo?

Responde a este correo con una o dos frases: qué te ha ayudado, qué te ha costado, qué cambiarías. Leemos todas las respuestas.

Y si el plan te está ayudando, ¿nos das permiso para compartir tu comentario (con tu nombre de pila) en nuestra página?

Gracias por dejarnos acompañarte.

> Usa SOLO testimonios reales recibidos así, con permiso por escrito, en anuncios y páginas.


---

## Journey D · Club para compradores (inicio: etiqueta `comprador`; condición en cada paso: NO tiene `compro_club`)

### D1 · Día 45
**Asunto:** ¿Qué vas a leer cuando termines?
**Preheader:** El día 91 llega antes de lo que parece

Hola:

Vas por la mitad de tu plan. Dentro de unas semanas llega el día 90, y después, la pregunta de siempre: ¿y ahora qué leo?

Para eso está el Club: cada mes se abre en tu área un plan nuevo de 30 días, con el mismo formato. Este mes, los Salmos.

$4.99 al mes. Lo cancelas cuando quieras, con un clic.

[Ver el Club →](*|ACCESO|*/comprar/club)

### D2 · Día 80
**Asunto:** Te quedan 10 días
**Preheader:** No pierdas el hábito que construiste

Hola:

En diez días terminas tu recorrido por la Biblia, de la Creación al Apocalipsis. Leer cada día ya es parte de tu rutina; lo difícil fue llegar hasta aquí.

No lo sueltes el día 91. Con el Club tienes un plan nuevo cada mes.

[Quiero seguir →](*|ACCESO|*/comprar/club)

### D3 · Día 91
**Asunto:** Terminaste. ¿Seguimos?
**Preheader:** Tu siguiente plan: los Salmos

Hola:

Noventa días. Lo lograste.

Mañana no tienes lectura… a menos que quieras. El plan de este mes en el Club: «Salmos: 30 días para aprender a orar».

[Empezar mañana →](*|ACCESO|*/comprar/club)
