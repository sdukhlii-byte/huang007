/* Quiz de 27 pantallas. Las respuestas se guardan en `answers` y se envían a /api/lead. */
(function () {
  var SCREENS = [
    { id: 'genero', type: 'start', grid: true, pills: ['⏱ Test de 2 minutos', '📖 Plan de 90 días, en orden'],
      title: 'Entiende toda la Biblia, en orden, con un plan hecho para ti',
      sub: 'Responde el test y recibe tu plan bíblico personalizado.', legal: true,
      opts: [['h', '', 'Hombre', '/static/img/genero-h.webp'], ['m', '', 'Mujer', '/static/img/genero-m.webp']] },
    { id: 'bienvenida', type: 'info', round: 'tres-opciones', title: 'Qué bueno que estés aquí',
      body: ['Este camino es tuyo, y lo vamos a recorrer contigo. Estés donde estés en tu fe, estás en el lugar correcto.'], cta: 'Continuar' },
    { id: 'edad', title: '¿Cuál es tu edad?', grid: true, ages: true,
      opts: [['18-34', '', '18–34'], ['35-44', '', '35–44'], ['45-54', '', '45–54'], ['55+', '', '55 o más']] },
    { id: 'tradicion', title: '¿Cuál es tu tradición?', sub: 'Así usamos el orden y los libros de tu Biblia.',
      img: '/static/img/quiz-hero.webp', imgw: 1200, imgh: 800,
      opts: [['evangelico', '', ['Soy cristiano evangélico', 'Soy cristiana evangélica'], '/static/img/trad-evangelico.webp'], ['catolico', '', ['Soy católico', 'Soy católica'], '/static/img/trad-catolico.webp'],
             ['otra', '', 'Otra iglesia cristiana', '/static/img/trad-otra.webp']] },
    { id: 'frecuencia', sec: 'Tu vida de fe', title: '¿Con qué frecuencia lees la Biblia?',
      opts: [['diario', '📅', 'Cada día'], ['semana', '🗓️', 'Algunas veces por semana'],
             ['rara', '🕰️', 'Rara vez'], ['casi_nunca', '💤', 'Casi nunca']] },
    { id: 'entiendes', sec: 'Tu vida de fe', title: 'Cuando lees la Biblia, ¿entiendes lo que lees?',
      opts: [['si', '😊', 'Sí, casi todo'], ['partes', '🤔', 'Algunas partes'], ['no', '😕', 'No mucho'],
             ['cuesta', '😣', 'Me cuesta mucho']] },
    { id: 'duda', sec: 'Tu vida de fe', title: 'Cuando te surge una duda sobre la Biblia, ¿qué haces?',
      opts: [['pastor', '⛪', 'Le pregunto a mi pastor o sacerdote'], ['sola', '📖', 'La busco en la Biblia por mi cuenta'],
             ['google', '🔎', 'La busco en Google'], ['pasar', '🤷', 'Termino dejándola pasar']] },
    { id: 'explicar', sec: 'Tu vida de fe', title: '¿Podrías explicarle a alguien, ahora mismo, de qué trata la Biblia de principio a fin?',
      opts: [['si', '💪', 'Sí, con facilidad'], ['intentaria', '🤔', 'Lo intentaría'], ['poco', '😅', 'No mucho'], ['no', '🙈', 'No']] },
    { id: 'pregunta_dificil', sec: 'Tu vida de fe', title: '¿Alguna vez te hicieron una pregunta sobre la Biblia y no supiste qué responder?',
      opts: [['si', '😳', 'Sí, y fue incómodo'], ['alguna', '🙂', 'Una o dos veces'], ['preocupa', '😟', 'Todavía no, pero me preocupa'], ['no', '👍', 'No']] },
    { id: 'apoyo1', type: 'info', round: 'rutina-manana', title: ['Si te cuesta, no estás solo', 'Si te cuesta, no estás sola'],
      body: ['A la mayoría le pasa lo mismo cuando lee la Biblia por su cuenta.', 'No es falta de fe. Es que nadie le mostró el orden. Se aprende como se aprende un camino: paso a paso, con alguien que te muestre por dónde ir.'],
      cta: 'Continuar' },
    { id: 'barrera', sec: 'Desafíos', title: '¿Qué es lo que más te impide estudiar la Biblia?',
      opts: [['tiempo', '⏳', 'No tengo tiempo'], ['empezar', '🧭', 'No sé por dónde empezar'],
             ['dificil', '📚', 'Es difícil de entender'], ['constancia', '🔁', 'Empiezo y lo dejo']] },
    { id: 'dificultades', sec: 'Desafíos', multi: true, title: '¿Qué está más presente en tu vida en este momento?',
      sub: 'Selecciona todas las que correspondan',
      opts: [['estres', '😮‍💨', 'Estrés y prisas'], ['culpa', '💭', 'Preocupaciones y culpa'], ['soledad', '🫂', 'Soledad'],
             ['pantallas', '📱', 'Demasiado tiempo en el celular'], ['cansancio', '🔋', 'Cansancio'], ['dudas', '❓', 'Dudas de fe'],
             ['nada', '🙂', 'Nada de esto', '', true]] },
    { id: 'apoyo2', type: 'info', round: 'desbloquear-31-90', title: 'Una etapa difícil no significa que estés fracasando.',
      quote: ['«Los que esperan en el Señor tendrán nuevas fuerzas».', 'Isaías 40:31'],
      body: ['Reconocer lo que cuesta ya es un paso. Y es ahí donde la Palabra echa raíces.'],
      cta: 'Continuar' },
    { id: 'objetivo', sec: 'Tus metas', title: '¿Para qué quieres conocer mejor la Biblia?',
      opts: [['acercarme', '🙏', 'Para acercarme más a Dios'], ['familia', '👨‍👩‍👧', 'Para enseñar a mi familia'],
             ['liderar', '👥', 'Para liderar un grupo o célula'], ['responder', '💬', 'Para responder preguntas sobre mi fe']] },
    { id: 'ejemplo', sec: 'Tus metas', title: '¿Hay alguien para quien quieres ser un ejemplo de fe?',
      opts: [['hijos', '👧', 'Sí, mis hijos o nietos'], ['familia', '🏡', 'Sí, mi familia'],
             ['comunidad', '🤝', 'Sí, mi grupo o mi comunidad'], ['yo', '🌱', 'Por ahora, es algo para mí']] },
    { id: 'cambio', sec: 'Tus metas', multi: true, title: '¿Qué te gustaría que cambiara con tu plan?',
      sub: 'Selecciona todas las que correspondan',
      opts: [['historia', '🧩', 'Entender la historia completa'], ['orar', '🙏', 'Orar con más confianza'],
             ['responder', '💬', 'Saber responder preguntas'], ['constancia', '📅', 'Leer con constancia'],
             ['ensenar', '👥', 'Poder enseñar a otros'], ['paz', '🕊️', 'Sentir más paz']] },
    { id: 'q_libros', quiz: true, sec: 'Pregunta rápida 1 de 5', title: '¿Cuántos libros tiene tu Biblia?',
      opts: [['39', '', '39'], ['66', '', '66'], ['73', '', '73'], ['100', '', '100']] },
    { id: 'q_cartas', quiz: true, sec: 'Pregunta rápida 2 de 5', title: '¿Quién escribió la mayoría de las cartas del Nuevo Testamento?',
      opts: [['pedro', '', 'Pedro'], ['pablo', '', 'Pablo'], ['juan', '', 'Juan'], ['santiago', '', 'Santiago']] },
    { id: 'q_mar', quiz: true, sec: 'Pregunta rápida 3 de 5', title: '¿En qué libro cruza Moisés el Mar Rojo?',
      opts: [['genesis', '', 'Génesis'], ['exodo', '', 'Éxodo'], ['numeros', '', 'Números'], ['josue', '', 'Josué']] },
    { id: 'q_abraham', quiz: true, sec: 'Pregunta rápida 4 de 5', title: '¿Quién vivió primero?',
      opts: [['moises', '', 'Moisés'], ['david', '', 'El rey David'], ['abraham', '', 'Abraham'], ['daniel', '', 'El profeta Daniel']] },
    { id: 'q_david', quiz: true, sec: 'Pregunta rápida 5 de 5', title: '¿Quién vino antes: el rey David o el profeta Daniel?',
      opts: [['david', '', 'El rey David'], ['daniel', '', 'El profeta Daniel'], ['igual', '', 'Vivieron en la misma época']] },
    { id: 'info', type: 'info',
      title: 'La Biblia no está escrita en orden cronológico.',
      body: ['Por eso es tan fácil perderse al leerla de principio a fin. Tu plan ordena la historia por ti.'],
      img: '/static/img/infografia-orden.webp', cta: 'Entendido' },
    { id: 'formato', sec: 'Tu plan', title: '¿Cómo te gusta más pasar tiempo con la Palabra?',
      opts: [['leer', '', 'Leyendo en silencio'], ['escuchar', '', 'Escuchando audios'], ['mezcla', '', 'Un poco de las dos'], ['nose', '', ['No estoy seguro', 'No estoy segura']]] },
    { id: 'momento', sec: 'Tu plan', title: '¿En qué momento del día tienes un rato libre?',
      sub: 'A esa hora te llegará cada día la lectura a tu correo.',
      opts: [['manana', '', 'Por la mañana'], ['mediodia', '', 'Al mediodía'], ['noche', '', 'Por la noche'], ['traslado', '', 'En mis traslados']] },
    { id: 'minutos', sec: 'Tu plan', title: '¿Cuánto tiempo puedes dedicarle cada día?',
      opts: [['5', '⚡', '5 minutos'], ['10', '☕', '10 minutos'], ['15', '📖', '15 minutos'], ['20', '🕯️', '20 minutos o más']] },
    { id: 'loader', type: 'loader' },
    { id: 'perfil', type: 'profile' },
    { id: 'email', type: 'email' }
  ];
  var answers = {};
  // Texto según género: ['para hombre', 'para mujer'] o un texto fijo.
  function G(x) { return Array.isArray(x) ? x[answers.genero === 'm' ? 1 : 0] : x; }
  // Retratos por edad: los del género elegido cuando existen; si no, la serie mixta.
  var AGE_MIX = { '18-34': 'edad-18-34', '35-44': 'edad-35-44', '45-54': 'edad-45-54', '55+': 'edad-55' };
  var AGE_G = { h: { '35-44': 'edad-35-44', '55+': 'edad-55' }, m: { '18-34': 'edad-18-34', '45-54': 'edad-45-54' } };
  var AGE_READY = window.AGE_READY || [];  // p. ej. ['h', 'm'] cuando estén las 8 fotos
  // Foto con hombre o mujer según el primer paso, si existe esa versión.
  function gImg(base) {
    var g = answers.genero, ok = g && window.GIMG && (window.GIMG[g] || []).indexOf(base) >= 0;
    return '/static/img/' + base + (ok ? '-' + g : '') + '.webp';
  }
  function ageImg(v) {
    var g = answers.genero, ready = g && AGE_READY.indexOf(g) >= 0;
    return '/static/img/' + (ready ? 'edad-' + g + '-' + v.replace('+', '') : AGE_MIX[v]) + '.webp';
  }
  var idx = 0;
  var root = document.getElementById('screens');
  var prog = document.getElementById('prog');
  var back = document.getElementById('back');
  var started = false;

  function qs(name) { return new URLSearchParams(location.search).get(name); }
  function cookie(name) {
    var m = document.cookie.match(new RegExp('(?:^|; )' + name + '=([^;]*)'));
    return m ? decodeURIComponent(m[1]) : null;
  }
  function fbc() {
    var c = cookie('_fbc');
    if (c) return c;
    var id = qs('fbclid');
    return id ? 'fb.1.' + Date.now() + '.' + id : null;
  }
  function utm() {
    var o = {};
    ['utm_source', 'utm_medium', 'utm_campaign', 'utm_content', 'utm_term', 'fbclid'].forEach(function (k) {
      var v = qs(k); if (v) o[k] = v;
    });
    return o;
  }

  var VID = (function () {
    var k = 'bc_vid', v = null;
    try { v = localStorage.getItem(k); } catch (e) {}
    if (!v) { v = 'v' + Date.now().toString(36) + Math.random().toString(36).slice(2, 10); try { localStorage.setItem(k, v); } catch (e) {} }
    return v;
  })();
  function beacon(i, id) {  // drop-off by screen, anonymous
    var body = JSON.stringify({ v: VID, s: id, i: i });
    try {
      if (navigator.sendBeacon) navigator.sendBeacon('/api/q', new Blob([body], { type: 'application/json' }));
      else fetch('/api/q', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: body, keepalive: true });
    } catch (e) {}
  }

  function render() {
    var s = SCREENS[idx];
    document.body.setAttribute('data-step', idx);
    beacon(idx, s.id || s.type || ('s' + idx));
    prog.style.width = Math.round((idx / (SCREENS.length - 1)) * 100) + '%';
    back.style.visibility = (idx > 0 && s.type !== 'loader') ? 'visible' : 'hidden';
    root.innerHTML = '';
    var el = document.createElement('div');
    el.className = 'screen on';
    if (s.type === 'info') {
      el.className += ' info' + (s.round ? ' welcome' : '');
      el.innerHTML = (s.round ? '<img class="round-img" src="' + gImg(s.round) + '" alt="" width="300" height="300">' : '') +
        (s.img ? '' : '<h1>' + G(s.title) + '</h1>') + (s.img ? '<img class="quiz-img" src="' + s.img + '" alt="" width="840" height="1522">' : '') +
        (s.quote ? '<div class="quote big-quote">' + s.quote[0] + '<br><span class="small muted">' + s.quote[1] + '</span></div>' : '') + s.body.map(function (p) { return '<p>' + p + '</p>'; }).join('') +
        '<button class="btn" id="next">' + s.cta + '</button>';
      root.appendChild(el);
      document.getElementById('next').onclick = next;
      return;
    }
    if (s.type === 'loader') { root.appendChild(el); loader(el); return; }
    if (s.type === 'profile') { root.appendChild(el); profile(el); return; }
    if (s.type === 'email') {
      el.appendChild(document.getElementById('tpl-email').content.cloneNode(true));
      var ei = el.querySelector('.quiz-img'); if (ei) ei.src = gImg('email-plan');
      root.appendChild(el);
      bindEmail();
      return;
    }
    var html = (s.img ? '<img class="quiz-img hero" src="' + s.img + '" alt="" width="' + s.imgw + '" height="' + s.imgh + '" fetchpriority="high">' : '') +
      (s.pills ? '<div class="pills">' + s.pills.map(function (x) { return '<span>' + x + '</span>'; }).join('') + '</div>' : '') +
      (s.sec ? '<div class="sec-label">' + s.sec + '</div>' : '') +
      '<h1' + (s.type === 'start' ? ' class="start-h1"' : '') + '>' + G(s.title) + '</h1>' + (s.sub ? '<p class="muted">' + G(s.sub) + '</p>' : '') + '<div class="opts' + (s.grid ? ' grid' : '') + (s.multi ? ' multi' : '') + '">';
    s.opts.forEach(function (o) {
      var cur = answers[s.id];
      var sel = (s.multi ? (cur || []).indexOf(o[0]) >= 0 : cur === o[0]) ? ' sel' : '';
      if (s.grid) {
        html += '<button class="opt card-img' + sel + '" data-v="' + o[0] + '"><img src="' + (s.ages ? ageImg(o[0]) : o[3]) + '" alt="" width="540" height="720"><span>' + G(o[2]) + ' <b>›</b></span></button>';
      } else {
        html += '<button class="opt' + (o[3] ? ' with-thumb' : '') + sel + '" data-v="' + o[0] + '">' +
          (o[3] ? '<img src="' + o[3] + '" alt="" width="64" height="64">' : '') +
          (o[1] ? '<span class="emoji">' + o[1] + '</span>' : '') + '<span>' + G(o[2]) + '</span></button>';
      }
    });
    if (s.legal) html += '</div><p class="small muted center legal">Al continuar, aceptas nuestros <a href="/terminos" target="_blank">Términos</a> y la <a href="/privacidad" target="_blank">Política de privacidad</a>.</p><div>';
    el.innerHTML = html + '</div>' + (s.multi ? '<button class="btn" id="next" disabled>Continuar</button>' : '');
    root.appendChild(el);
    if (s.multi) {
      var nb = document.getElementById('next');
      var sync = function () { nb.disabled = !(answers[s.id] || []).length; };
      sync(); nb.onclick = next;
      el.querySelectorAll('.opt').forEach(function (b) {
        b.onclick = function () {
          var v = b.getAttribute('data-v'), only = s.opts.some(function (o) { return o[0] === v && o[4]; });
          var list = (answers[s.id] || []).slice(), k = list.indexOf(v);
          if (k >= 0) list.splice(k, 1);
          else if (only) list = [v];
          else { list = list.filter(function (x) { return !s.opts.some(function (o) { return o[0] === x && o[4]; }); }); list.push(v); }
          answers[s.id] = list;
          el.querySelectorAll('.opt').forEach(function (x) { x.classList.toggle('sel', list.indexOf(x.getAttribute('data-v')) >= 0); });
          sync();
        };
      });
      return;
    }
    el.querySelectorAll('.opt').forEach(function (b) {
      b.onclick = function () {
        answers[s.id] = b.getAttribute('data-v');
        try { answers.tz = Intl.DateTimeFormat().resolvedOptions().timeZone || ''; } catch (e) {}
        if (s.id === 'genero' && !started) { started = true; px('ViewContent', { content_name: 'quiz' }); }
        b.classList.add('sel');
        setTimeout(next, 180);
      };
    });
  }

  function next() { if (idx < SCREENS.length - 1) { idx++; render(); window.scrollTo(0, 0); } }
  back.onclick = function () { if (idx > 0) { idx--; if (SCREENS[idx].type === 'loader' && idx > 0) idx--; render(); } };

  var TIPS = [
    'La Biblia se escribió a lo largo de unos 1.500 años, por unos 40 autores.',
    'Leer 10 minutos al día durante 90 días es suficiente para recorrer toda la historia bíblica.',
    'Jesús enseñó con más de 30 parábolas: historias sencillas con un mensaje profundo.'
  ];

  function loader(el) {
    var rows = ['Analizando tus respuestas', 'Ajustando el nivel de tu plan', 'Ordenando la historia para ti'];
    el.innerHTML = '<img class="quiz-img loader-img" src="' + gImg('loader-reading') + '" alt="" width="700" height="700">' +
      '<h1>Estamos creando tu plan bíblico…</h1>' + rows.map(function (r, i) {
      return '<div class="loader-row"><div class="lbl"><span>' + r + '</span><span id="pct' + i + '">0%</span></div>' +
        '<div class="bar"><div id="bar' + i + '"></div></div></div>';
    }).join('') + '<div class="quote" id="tip"></div><div id="commit"></div>';
    var i = 0, p = 0, asked = false;
    document.getElementById('tip').textContent = '¿Sabías que…? ' + TIPS[0];
    var t = setInterval(function () {
      p += 4;
      if (p > 100) { p = 100; }
      document.getElementById('bar' + i).style.width = p + '%';
      document.getElementById('pct' + i).textContent = p + '%';
      if (p === 100) {
        i++; p = 0;
        if (i < rows.length) document.getElementById('tip').textContent = '¿Sabías que…? ' + TIPS[i];
        if (i === 2 && !asked) {
          asked = true; clearInterval(t);
          var c = document.getElementById('commit');
          c.className = 'sheet';
          c.innerHTML = '<div class="sheet-in"><b>Para continuar, cuéntanos:</b><p>¿Estás ' + G(['listo', 'lista']) + ' para dedicar ' +
            (answers.minutos || 10) + ' minutos al día a la Palabra?</p><div class="opts">' +
            '<button class="opt" data-v="si">Sí, estoy ' + G(['listo', 'lista']) + '</button><button class="opt" data-v="no">Lo intentaré</button></div></div>';
          c.querySelectorAll('.opt').forEach(function (b) {
            b.onclick = function () { answers.compromiso = b.getAttribute('data-v'); c.innerHTML = ''; c.className = ''; resume(); };
          });
        }
        if (i >= rows.length) { clearInterval(t); setTimeout(next, 400); }
      }
    }, 45);
    function resume() {
      t = setInterval(function () {
        p += 4; if (p > 100) p = 100;
        document.getElementById('bar' + i).style.width = p + '%';
        document.getElementById('pct' + i).textContent = p + '%';
        if (p === 100) { clearInterval(t); setTimeout(next, 400); }
      }, 45);
    }
  }


  var LABELS = {
    barrera: { tiempo: 'La falta de tiempo', empezar: 'No saber por dónde empezar', dificil: 'Que es difícil de entender', constancia: 'Empezar y dejarlo' },
    objetivo: { acercarme: 'Acercarte más a Dios', familia: 'Enseñar a tu familia', liderar: 'Liderar tu grupo', responder: 'Responder preguntas sobre tu fe' }
  };

  var MOMENTO = { manana: 'por la mañana', mediodia: 'al mediodía', noche: 'por la noche', traslado: 'por la mañana, para tus traslados' };
  function path() {
    var stops = [[1, 'La Creación'], [21, 'El éxodo'], [41, 'Los reyes'], [58, 'Los profetas'], [73, 'Jesús'], [90, 'Todo hecho nuevo']];
    var end = new Date(Date.now() + 89 * 864e5);
    var fecha = end.toLocaleDateString('es', { day: 'numeric', month: 'long' });
    return '<div class="card"><div class="pf-row"><span>Tu camino</span><b>90 días</b></div><ol class="route">' +
      stops.map(function (x, i) {
        return '<li' + (i === 0 ? ' class="here"' : '') + '><i></i><span>Día ' + x[0] + '</span><b>' + x[1] + '</b>' +
          (i === 0 ? '<em>Empiezas aquí</em>' : '') + '</li>';
      }).join('') + '</ol>' +
      '<p class="small" style="margin:8px 0 0">Si empiezas hoy, terminas la Biblia el <b>' + fecha + '</b>.' +
      (answers.momento ? ' Tu lectura llegará cada día ' + MOMENTO[answers.momento] + '.' : '') + '</p></div>';
  }

  function profile(el) {
    var cat = answers.tradicion === 'catolico';
    var checks = [
      [answers.q_libros === (cat ? '73' : '66'), cat ? 'Tu Biblia católica tiene 73 libros.' : 'Tu Biblia tiene 66 libros (73 en la Biblia católica).'],
      [answers.q_cartas === 'pablo', 'Pablo escribió la mayoría de las cartas del Nuevo Testamento.'],
      [answers.q_mar === 'exodo', 'Moisés cruza el Mar Rojo en el libro de Éxodo.'],
      [answers.q_abraham === 'abraham', 'Abraham vivió varios siglos antes que Moisés.'],
      [answers.q_david === 'david', 'El rey David vivió unos 400 años antes que el profeta Daniel.']
    ];
    var ok = checks.filter(function (c) { return c[0]; }).length;
    var score = ok + (answers.frecuencia === 'diario' ? 1 : 0);
    var lvl = score <= 2 ? 1 : (score <= 4 ? 2 : 3);
    var names = ['Principiante', 'Intermedio', 'Avanzado'];
    var texts = [
      'Conoces historias sueltas, pero todavía no el hilo que las une. Es el punto de partida más común, y el que más rápido avanza con un orden claro.',
      'Tienes buena base. Lo que te falta no es información: es ver cómo encaja todo, de la Creación al Apocalipsis.',
      'Conoces la Biblia mejor que la mayoría. Tu siguiente paso es unir las piezas y poder explicarlas.'
    ];
    var hard = answers.pregunta_dificil === 'si' || answers.pregunta_dificil === 'alguna';
    el.innerHTML = '<div class="sec-label">Tu resultado</div><h1>Tu perfil bíblico</h1>' +
      '<div class="card profile">' +
      '<div class="pf-row"><span>Nivel</span><b>' + names[lvl - 1] + '</b></div>' +
      '<div class="level">' + [1, 2, 3].map(function (i) { return '<span class="' + (i <= lvl ? 'on' : '') + '"></span>'; }).join('') + '</div>' +
      '<div class="pf-scale"><span>Principiante</span><span>Intermedio</span><span>Avanzado</span></div>' +
      '<p style="margin:14px 0 0">' + texts[lvl - 1] + '</p></div>' +
      '<div class="card"><div class="pf-row"><span>Preguntas rápidas</span><b>Acertaste ' + ok + ' de 5</b></div>' +
      '<div class="pf-avg" id="pf-avg"></div>' +
      checks.map(function (c) { return '<div class="pf-check ' + (c[0] ? 'ok' : 'ko') + '"><i>' + (c[0] ? '✓' : '✕') + '</i>' + c[1] + '</div>'; }).join('') +
      (ok < 5 ? '<p class="small muted" style="margin:10px 0 0">No es tu culpa: la Biblia no está escrita en orden, y así es fácil confundir los detalles.</p>' : '') + '</div>' +
      '<div class="card">' +
      '<div class="pf-row"><span>Lo que más te frena</span><b>' + (LABELS.barrera[answers.barrera] || '—') + '</b></div>' +
      '<div class="pf-row"><span>Tu meta</span><b>' + (LABELS.objetivo[answers.objetivo] || '—') + '</b></div>' +
      '<div class="pf-row"><span>Tiempo al día</span><b>' + (answers.minutos || 10) + ' minutos</b></div>' +
      (hard ? '<p class="small" style="margin:10px 0 0">Con tu plan, la próxima vez que te pregunten algo sobre la Biblia vas a saber dónde está y qué significa.</p>' : '') +
      '</div>' + path() + '<button class="btn" id="next">Recibir mi plan →</button>';
    document.getElementById('next').onclick = next;
    px('QuizProfile', {}, null, true);
    if (answers.edad) {
      fetch('/api/promedio?edad=' + encodeURIComponent(answers.edad)).then(function (r) { return r.json(); }).then(function (d) {
        var box = document.getElementById('pf-avg');
        if (box && d && d.n) box.innerHTML = 'Promedio de las ' + d.n + ' personas de ' + answers.edad.replace('-', ' a ') + ' años que hicieron el test: <b>' + String(d.avg).replace('.', ',') + ' de 5</b>';
      }).catch(function () {});
    }
  }

  var DOMAINS = ['gmail.com', 'hotmail.com', 'outlook.com', 'yahoo.com', 'icloud.com', 'live.com', 'hotmail.es', 'yahoo.es', 'outlook.es', 'yahoo.com.mx', 'hotmail.com.ar', 'msn.com', 'aol.com', 'protonmail.com'];
  function lev(a, b) {
    var m = [], i, j;
    for (i = 0; i <= a.length; i++) { m[i] = [i]; }
    for (j = 1; j <= b.length; j++) { m[0][j] = j; }
    for (i = 1; i <= a.length; i++) for (j = 1; j <= b.length; j++)
      m[i][j] = Math.min(m[i - 1][j] + 1, m[i][j - 1] + 1, m[i - 1][j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
    return m[a.length][b.length];
  }
  function suggest(email) {
    var at = email.lastIndexOf('@'); if (at < 1) return null;
    var d = email.slice(at + 1).toLowerCase(); if (!d || DOMAINS.indexOf(d) > -1) return null;
    var best = null, bd = 3;
    DOMAINS.forEach(function (x) { var k = lev(d, x); if (k < bd) { bd = k; best = x; } });
    return best ? email.slice(0, at + 1) + best : null;
  }

  function bindEmail() {
    var btn = document.getElementById('send');
    var input = document.getElementById('email');
    var typo = document.getElementById('typo');
    var tg = document.getElementById('wa-toggle');
    if (tg) tg.onclick = function () { document.getElementById('wa-box').hidden = false; tg.hidden = true; document.getElementById('whatsapp').focus(); };
    function check() {
      var sug = suggest(input.value.trim());
      if (!typo) return;
      if (sug) {
        typo.hidden = false; typo.innerHTML = '¿Quisiste decir <button type="button" id="fix"></button>?';
        var f = document.getElementById('fix'); f.textContent = sug;
        f.onclick = function () { input.value = sug; typo.hidden = true; };
      } else { typo.hidden = true; }
    }
    input.addEventListener('blur', check);
    input.addEventListener('keydown', function (e) { if (e.key === 'Enter') { e.preventDefault(); btn.click(); } });
    btn.onclick = function () {
      var email = document.getElementById('email').value.trim();
      var err = document.getElementById('err');
      if (!btn.dataset.checked && suggest(email)) { btn.dataset.checked = '1'; check(); return; }
      if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) { err.textContent = 'Escribe un correo válido.'; return; }
      btn.disabled = true; btn.textContent = 'Preparando tu resultado…';
      var eventId = uid('lead');
      fetch('/api/lead', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          answers: answers, email: email,
          whatsapp: document.getElementById('whatsapp').value.trim(),
          whatsapp_optin: document.getElementById('wa_optin').checked,
          club_optin: !!(document.getElementById('club_optin') && document.getElementById('club_optin').checked),
          utm: utm(), fbp: cookie('_fbp'), fbc: fbc(), event_id: eventId
        })
      }).then(function (r) { return r.json().then(function (j) { return { ok: r.ok, j: j }; }); })
        .then(function (res) {
          if (!res.ok) throw new Error(res.j.error || 'error');
          px('Lead', {}, eventId);
          location.href = res.j.redirect;
        }).catch(function () {
          err.textContent = 'No pudimos guardar tus datos. Revisa el correo e inténtalo de nuevo.';
          btn.disabled = false; btn.textContent = 'Ver mi resultado →';
        });
    };
  }

  render();
})();
