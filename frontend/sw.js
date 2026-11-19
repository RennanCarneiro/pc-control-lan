// PC Control LAN — PWA com cache restrito a arquivos públicos da interface.
// Nunca armazene /api/*, cookies, respostas autenticadas ou dados do computador.
const CACHE_NAME = 'pc-control-shell-v12';
const STATIC_ASSETS = [
  '/static/theme-init.js?v=1',
  '/static/style.css?v=15',
  '/static/app.js?v=15',
  '/static/tools.js?v=2',
  '/static/offline.html',
  '/static/offline.css?v=1',
  '/static/offline.js?v=1',
  '/static/icons/icon-192.png?v=2',
  '/static/icons/icon-512.png?v=2'
];
const allowedStaticUrls = new Set(STATIC_ASSETS.map(path => new URL(path, self.location.origin).href));

self.addEventListener('install', event => {
  event.waitUntil(
    caches.open(CACHE_NAME)
      .then(cache => cache.addAll(STATIC_ASSETS))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', event => {
  event.waitUntil(
    caches.keys()
      .then(names => Promise.all(
        names
          .filter(name => name.startsWith('pc-control-shell-') && name !== CACHE_NAME)
          .map(name => caches.delete(name))
      ))
      .then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', event => {
  const request = event.request;
  if (request.method !== 'GET') return;

  const url = new URL(request.url);
  if (url.origin !== self.location.origin || url.pathname.startsWith('/api/')) return;

  // A página do painel é sempre obtida da rede; offline, exiba uma tela neutra
  // sem ações, senhas ou dados sensíveis.
  if (request.mode === 'navigate') {
    event.respondWith(
      fetch(request).catch(async () => {
        const cache = await caches.open(CACHE_NAME);
        return (await cache.match('/static/offline.html')) ||
          new Response('O computador está indisponível.', {
            status: 503,
            headers: {'Content-Type': 'text/plain; charset=utf-8'}
          });
      })
    );
    return;
  }

  // Apenas os arquivos estáticos listados são servidos do cache.
  if (!allowedStaticUrls.has(url.href)) return;
  event.respondWith(
    caches.match(request).then(cached => cached || fetch(request))
  );
});
