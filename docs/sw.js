const CACHE = 'denza-shell-v6-static-only';
const SHELL = ['./', './styles.css', './app.js', './manifest.webmanifest', './assets/icon-192.png'];

self.addEventListener('install', (e) => {
  self.skipWaiting();
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll(SHELL)));
});

self.addEventListener('activate', (e) => {
  e.waitUntil(
    caches.keys().then((keys) => Promise.all(keys.filter((k) => k.startsWith('denza-shell-') && k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', (e) => {
  const url = new URL(e.request.url);
  if (e.request.method !== 'GET' || url.origin !== location.origin) return;
  if (e.request.headers && (e.request.headers.has('Authorization') || e.request.headers.has('Cookie') || e.request.headers.has('Range'))) return;
  // Never cache authenticated API/media responses: they may contain account-private content.
  if (url.pathname.startsWith('/api/')) return;
  // Network-first for the app shell and live JSON so updates are not hidden by stale cached code.
  const isAppShell = /\/(?:app\.js|styles\.css)$/.test(url.pathname);
  if (e.request.mode === 'navigate' || url.pathname.includes('/data/') || isAppShell) {
    e.respondWith(fetch(e.request).catch(() => caches.match(e.request).then((cached) => cached || (e.request.mode === 'navigate' ? caches.match('./') : Response.error()))));
    return;
  }
  // Cache only immutable-style static assets; unknown same-origin routes may be user-specific.
  const isStaticAsset = /\.(?:css|js|mjs|png|jpe?g|webp|gif|svg|ico|woff2?|ttf)$/i.test(url.pathname);
  if (!isStaticAsset) return;
  e.respondWith(
    caches.match(e.request).then((cached) => cached || fetch(e.request).then((res) => {
      const cacheControl = res.headers.get('Cache-Control') || '';
      const vary = res.headers.get('Vary') || '';
      const cacheable = res.ok && res.status !== 206 && res.type !== 'opaque' && !/\b(?:no-store|no-cache|private|must-revalidate|proxy-revalidate)\b/i.test(cacheControl) && !/\bmax-age\s*=\s*0\b/i.test(cacheControl) && vary.trim() !== '*' && !/\b(?:authorization|cookie)\b/i.test(vary);
      if (cacheable) {
        const copy = res.clone();
        e.waitUntil(caches.open(CACHE).then((c) => c.put(e.request, copy)));
      }
      return res;
    }))
  );
});
