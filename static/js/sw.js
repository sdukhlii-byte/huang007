/* Service worker del área del comprador: abre como app y guarda los días ya vistos para leerlos sin conexión. */
var VERSION = 'bc-v1';
var CORE = ['/offline', '/static/css/app.css', '/static/icons/icon-192.png'];

self.addEventListener('install', function (e) {
  e.waitUntil(caches.open(VERSION).then(function (c) { return c.addAll(CORE); }).then(function () { return self.skipWaiting(); }));
});

self.addEventListener('activate', function (e) {
  e.waitUntil(caches.keys().then(function (keys) {
    return Promise.all(keys.filter(function (k) { return k !== VERSION; }).map(function (k) { return caches.delete(k); }));
  }).then(function () { return self.clients.claim(); }));
});

function isArea(url) { return url.pathname.indexOf('/mi-plan/') === 0; }
function cacheable(url) {
  // Páginas de lectura sí; compras, cancelaciones y PDF no (los PDF son pesados y cambian).
  return !/\/(comprar|comprar-retorno|pdf|club\/cancelar)(\/|$)/.test(url.pathname);
}

self.addEventListener('fetch', function (e) {
  var req = e.request, url = new URL(req.url);
  if (req.method !== 'GET' || url.origin !== location.origin) return;

  // Páginas del plan: primero la red; sin conexión, la copia guardada.
  if (req.mode === 'navigate' && isArea(url)) {
    e.respondWith(fetch(req).then(function (res) {
      if (res.ok && cacheable(url)) { var copy = res.clone(); caches.open(VERSION).then(function (c) { c.put(req, copy); }); }
      return res;
    }).catch(function () {
      return caches.match(req, { ignoreSearch: true }).then(function (hit) { return hit || caches.match('/offline'); });
    }));
    return;
  }

  // Estáticos: la copia guardada al instante y se actualiza por detrás.
  if (url.pathname.indexOf('/static/') === 0) {
    e.respondWith(caches.open(VERSION).then(function (c) {
      return c.match(req).then(function (hit) {
        var net = fetch(req).then(function (res) { if (res.ok) c.put(req, res.clone()); return res; }).catch(function () { return hit; });
        return hit || net;
      });
    }));
  }
});

// La página pide guardar por adelantado los próximos días.
self.addEventListener('message', function (e) {
  var d = e.data || {};
  if (d.type === 'prefetch' && Array.isArray(d.urls)) {
    caches.open(VERSION).then(function (c) {
      d.urls.forEach(function (u) {
        fetch(u, { credentials: 'same-origin' }).then(function (res) { if (res.ok) c.put(u, res); }).catch(function () {});
      });
    });
  }
});
