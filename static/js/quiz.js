/* Quiz de 13 pantallas. Las respuestas se guardan en `answers` y se envían a /api/lead. */
(function () {
  var SCREENS = [
    { id: 'tradicion', type: 'start',
      title: '¿Cuánto entiendes realmente la Biblia?',
      sub: 'Haz el test de 1 minuto y recibe tu plan bíblico personalizado. Para empezar, ¿cuál es tu tradición?',
      img: '/static/img/quiz-hero.webp', imgw: 1200, imgh: 800,
      opts: [['evangelico', '', 'Soy cristiano/a evangélico/a', '/static/img/trad-evangelico.webp'], ['catolico', '', 'Soy católico/a', '/static/img/trad-catolico.webp'],
             ['otra', '', 'Otra iglesia cristiana', '/static/img/trad-otra.webp']] },
    { id: 'edad', title: '¿Cuál es tu edad?', grid: true,
      opts: [['18-34', '', '18–34', '/static/img/edad-18-34.webp'], ['35-44', '', '35–44', '/static/img/edad-35-44.webp'],
             ['45-54', '', '45–54', '/static/img/edad-45-54.webp'], ['55+', '', '55 o más', '/static/img/edad-55.webp']] },
    { id: 'frecuencia', title: '¿Con qué frecuencia lees la Biblia?',
      opts: [['diario', '📅', 'Cada día'], ['semana', '🗓️', 'Algunas veces por semana'],
             ['rara', '🕰️', 'Rara vez'], ['casi_nunca', '💤', 'Casi nunca']] },
    { id: 'entiendes', title: 'Cuando lees la Biblia, ¿entiendes lo que lees?',
      opts: [['si', '😊', 'Sí, casi todo'], ['partes', '🤔', 'Algunas partes'], ['no', '😕', 'No mucho'],
             ['cuesta', '😣', 'Me cuesta mucho']] },
    { id: 'barrera', title: '¿Qué es lo que más te impide estudiar la Biblia?',
      opts: [['tiempo', '⏳', 'No tengo tiempo'], ['empezar', '🧭', 'No sé por dónde empezar'],
             ['dificil', '📚', 'Es difícil de entender'], ['constancia', '🔁', 'Empiezo y lo dejo']] },
    { id: 'objetivo', title: '¿Para qué quieres conocer mejor la Biblia?',
      opts: [['acercarme', '🙏', 'Para acercarme más a Dios'], ['familia', '👨‍👩‍👧', 'Para enseñar a mi familia'],
             ['liderar', '👥', 'Para liderar un grupo o célula'], ['responder', '💬', 'Para responder preguntas sobre mi fe']] },
    { id: 'q_libros', quiz: true, title: 'Pregunta rápida 1 de 3: ¿Cuántos libros tiene tu Biblia?',
      opts: [['39', '', '39'], ['66', '', '66'], ['73', '', '73'], ['100', '', '100']] },
    { id: 'q_cartas', quiz: true, title: 'Pregunta 2 de 3: ¿Quién escribió la mayoría de las cartas del Nuevo Testamento?',
      opts: [['pedro', '', 'Pedro'], ['pablo', '', 'Pablo'], ['juan', '', 'Juan'], ['santiago', '', 'Santiago']] },
    { id: 'q_mar', quiz: true, title: 'Pregunta 3 de 3: ¿En qué libro cruza Moisés el Mar Rojo?',
      opts: [['genesis', '', 'Génesis'], ['exodo', '', 'Éxodo'], ['numeros', '', 'Números'], ['josue', '', 'Josué']] },
    { id: 'info', type: 'info',
      title: 'La Biblia no está escrita en orden cronológico.',
      body: ['Por eso es tan fácil perderse al leerla de principio a fin. Tu plan ordena la historia por ti.'],
      img: '/static/img/infografia-orden.webp', cta: 'Entendido' },
    { id: 'minutos', title: '¿Cuánto tiempo puedes dedicarle cada día?',
      opts: [['5', '⚡', '5 minutos'], ['10', '☕', '10 minutos'], ['15', '📖', '15 minutos'], ['20', '🕯️', '20 minutos o más']] },
    { id: 'loader', type: 'loader' },
    { id: 'email', type: 'email' }
  ];

  var answers = {};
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

  function render() {
    var s = SCREENS[idx];
    prog.style.width = Math.round((idx / (SCREENS.length - 1)) * 100) + '%';
    back.style.visibility = (idx > 0 && s.type !== 'loader') ? 'visible' : 'hidden';
    root.innerHTML = '';
    var el = document.createElement('div');
    el.className = 'screen on';
    if (s.type === 'info') {
      el.innerHTML = (s.img ? '' : '<h1>' + s.title + '</h1>') + (s.img ? '<img class="quiz-img" src="' + s.img + '" alt="" width="840" height="1522">' : '') + s.body.map(function (p) { return '<p>' + p + '</p>'; }).join('') +
        '<button class="btn" id="next">' + s.cta + '</button>';
      root.appendChild(el);
      document.getElementById('next').onclick = next;
      return;
    }
    if (s.type === 'loader') { root.appendChild(el); loader(el); return; }
    if (s.type === 'email') {
      el.appendChild(document.getElementById('tpl-email').content.cloneNode(true));
      root.appendChild(el);
      bindEmail();
      return;
    }
    var html = (s.img ? '<img class="quiz-img hero" src="' + s.img + '" alt="" width="' + s.imgw + '" height="' + s.imgh + '" fetchpriority="high">' : '') +
      '<h1>' + s.title + '</h1>' + (s.sub ? '<p class="muted">' + s.sub + '</p>' : '') + '<div class="opts' + (s.grid ? ' grid' : '') + '">';
    s.opts.forEach(function (o) {
      var sel = answers[s.id] === o[0] ? ' sel' : '';
      if (s.grid) {
        html += '<button class="opt card-img' + sel + '" data-v="' + o[0] + '"><img src="' + o[3] + '" alt="" width="540" height="720"><span>' + o[2] + ' <b>›</b></span></button>';
      } else {
        html += '<button class="opt' + (o[3] ? ' with-thumb' : '') + sel + '" data-v="' + o[0] + '">' +
          (o[3] ? '<img src="' + o[3] + '" alt="" width="64" height="64">' : '') +
          (o[1] ? '<span class="emoji">' + o[1] + '</span>' : '') + '<span>' + o[2] + '</span></button>';
      }
    });
    el.innerHTML = html + '</div>';
    root.appendChild(el);
    el.querySelectorAll('.opt').forEach(function (b) {
      b.onclick = function () {
        answers[s.id] = b.getAttribute('data-v');
        if (s.id === 'tradicion' && !started) { started = true; px('ViewContent', { content_name: 'quiz' }); }
        b.classList.add('sel');
        setTimeout(next, 180);
      };
    });
  }

  function next() { if (idx < SCREENS.length - 1) { idx++; render(); window.scrollTo(0, 0); } }
  back.onclick = function () { if (idx > 0) { idx--; render(); } };

  var TIPS = [
    'La Biblia se escribió a lo largo de unos 1.500 años, por unos 40 autores.',
    'Leer 10 minutos al día durante 90 días es suficiente para recorrer toda la historia bíblica.',
    'Jesús enseñó con más de 30 parábolas: historias sencillas con un mensaje profundo.'
  ];

  function loader(el) {
    var rows = ['Analizando tus respuestas', 'Ajustando el nivel de tu plan', 'Ordenando la historia para ti'];
    el.innerHTML = '<img class="quiz-img" src="/static/img/loader-reading.webp" alt="" width="700" height="700" style="max-height:220px;object-fit:cover">' +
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
          c.innerHTML = '<div class="card"><b>Para continuar, cuéntanos:</b><p>¿Estás listo/a para dedicar ' +
            (answers.minutos || 10) + ' minutos al día a la Palabra?</p><div class="opts">' +
            '<button class="opt" data-v="si">Sí, estoy listo/a</button><button class="opt" data-v="no">Lo intentaré</button></div></div>';
          c.querySelectorAll('.opt').forEach(function (b) {
            b.onclick = function () { answers.compromiso = b.getAttribute('data-v'); c.innerHTML = ''; resume(); };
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

  function bindEmail() {
    var btn = document.getElementById('send');
    btn.onclick = function () {
      var email = document.getElementById('email').value.trim();
      var err = document.getElementById('err');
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
