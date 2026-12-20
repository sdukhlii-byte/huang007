/* Botón «Instalar como app»: Android/Chrome con el aviso nativo, iPhone con instrucciones,
   y dentro de Facebook/Instagram pide abrir el enlace en el navegador. */
(function () {
  var box = document.getElementById('install'); if (!box) return;
  var act = document.getElementById('inst-act'), txt = document.getElementById('inst-txt');
  var ua = navigator.userAgent || '';
  var standalone = window.matchMedia('(display-mode: standalone)').matches || navigator.standalone === true;
  if (standalone) return;
  try { if (localStorage.getItem('bc_install_hide') === '1') return; } catch (e) {}
  var inApp = /FBAN|FBAV|FB_IAB|Instagram|Messenger/i.test(ua);
  var ios = /iPhone|iPad|iPod/i.test(ua) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
  function later() {
    var a = document.createElement('a'); a.href = '#'; a.className = 'small muted'; a.textContent = 'Ahora no';
    a.style.marginLeft = '12px';
    a.onclick = function (e) { e.preventDefault(); try { localStorage.setItem('bc_install_hide', '1'); } catch (x) {} box.classList.remove('show'); };
    act.appendChild(a);
  }
  var SHARE = '<svg class="share-ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3v12M8 7l4-4 4 4"/><path d="M5 12v7a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2v-7"/></svg>';

  if (inApp) {
    txt.textContent = 'Para instalarla, abre esta página en ' + (ios ? 'Safari' : 'Chrome') + ': toca ⋯ arriba y elige «Abrir en el navegador». Este enlace es tu acceso personal.';
    var b = document.createElement('button'); b.className = 'btn'; b.textContent = 'Copiar mi enlace';
    b.onclick = function () {
      var u = location.origin + location.pathname;
      (navigator.clipboard ? navigator.clipboard.writeText(u) : Promise.reject()).then(function () { b.textContent = 'Enlace copiado ✓'; })
        .catch(function () { window.prompt('Copia tu enlace:', u); });
    };
    act.appendChild(b); later(); box.classList.add('show'); return;
  }
  if (ios) {
    act.innerHTML = '<ol class="ios-steps"><li>Toca ' + SHARE + ' <b>Compartir</b> en la barra de Safari.</li>' +
      '<li>Elige <b>«Agregar a pantalla de inicio»</b>.</li><li>Toca <b>Agregar</b>. Listo: tu plan queda como una app.</li></ol>';
    later(); box.classList.add('show'); return;
  }
  var deferred = null;
  window.addEventListener('beforeinstallprompt', function (e) {
    e.preventDefault(); deferred = e;
    var b = document.createElement('button'); b.className = 'btn'; b.textContent = 'Instalar app';
    b.onclick = function () {
      deferred.prompt();
      deferred.userChoice.then(function (r) { if (r.outcome === 'accepted') box.classList.remove('show'); });
    };
    act.innerHTML = ''; act.appendChild(b); later(); box.classList.add('show');
  });
  window.addEventListener('appinstalled', function () { box.classList.remove('show'); });
})();
