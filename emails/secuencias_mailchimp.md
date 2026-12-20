# Secuencias de correo (Mailchimp Customer Journeys)

La app etiqueta a cada contacto automáticamente. Con estas etiquetas se construyen los journeys en
Mailchimp (Automations → Customer Journeys). Merge tags disponibles:
`*|PLANURL|*` (página de oferta de esa persona), `*|ACCESO|*` (área del comprador), `*|NIVEL|*`,
`*|OBJETIVO|*`, `*|MINUTOS|*`, `*|CANON|*`.

| Etiqueta | Cuándo la pone la app |
|---|---|
| `quiz_completado` | Al dejar el correo en el quiz |
| `canon_evangelico` / `canon_catolico` | Según la respuesta 1 del quiz |
| `objetivo_*`, `nivel_*` | Según respuestas |
| `checkout_iniciado` | Al pulsar «Quiero mi plan» (se quita al comprar) |
| `comprador` | Compra del plan de 90 días |
| `compro_<producto>` | Por cada producto comprado (parabolas, oraciones, kit_lider, ninos, kit_lider_lite, ninos_lite, audio) |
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

Si alguna vez empezaste a leer la Biblia de principio a fin y lo dejaste en Levítico, no eres el único.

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
**Asunto:** Último recordatorio sobre tu plan
**Preheader:** Después de este correo no te volveremos a insistir

Hola:

Este es el último correo sobre tu plan personalizado. No queremos llenar tu bandeja.

Si en algún momento quieres empezar, tu plan sigue aquí:
[Ver mi plan →](*|PLANURL|*)

Y si no es el momento, está bien. Que Dios te bendiga en tu camino con Él.

> Después de A4: mover el contacto a la audiencia general (boletín semanal con un devocional).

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

---

## Journey C · Compradores: venta cruzada (inicio: etiqueta `comprador`)

Cada paso lleva una condición: enviar solo si el contacto NO tiene la etiqueta del producto ofrecido.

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
**Preheader:** Los 90 días en audio

Hola:

¿Hay días en que no encuentras un momento para sentarte a leer?

Con **tu plan en audio** puedes escuchar cada día en el carro, en la cocina o caminando. Contexto, explicación, aplicación y oración, narrados.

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
