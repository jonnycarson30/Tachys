/* ============================================================
   PACR — Service Worker
   Cache strategy: cache-first for static, network-first for API
   ============================================================ */

const CACHE_NAME = 'pacr-v1';
const STATIC_CACHE_NAME = 'pacr-static-v1';

// Shell assets to cache on install
const STATIC_ASSETS = [
  '/static/css/main.css',
  '/static/js/main.js',
  '/static/js/pwa.js',
  '/static/manifest.json',
  'https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@300;400;500;600;700&display=swap',
];

// ── Install: cache shell assets ──────────────────────────────
self.addEventListener('install', event => {
  event.waitUntil(
    caches.open(STATIC_CACHE_NAME).then(cache => {
      return cache.addAll(STATIC_ASSETS).catch(() => {
        // Silently fail on individual asset errors
      });
    })
  );
  self.skipWaiting();
});

// ── Activate: clean up old caches ───────────────────────────
self.addEventListener('activate', event => {
  event.waitUntil(
    caches.keys().then(cacheNames =>
      Promise.all(
        cacheNames
          .filter(name => name !== CACHE_NAME && name !== STATIC_CACHE_NAME)
          .map(name => caches.delete(name))
      )
    )
  );
  self.clients.claim();
});

// ── Fetch: routing strategy ──────────────────────────────────
self.addEventListener('fetch', event => {
  const url = new URL(event.request.url);

  // Skip non-GET requests
  if (event.request.method !== 'GET') return;

  // Skip cross-origin requests (except fonts)
  const isSameOrigin = url.origin === location.origin;
  const isGoogleFont = url.hostname === 'fonts.googleapis.com' || url.hostname === 'fonts.gstatic.com';
  if (!isSameOrigin && !isGoogleFont) return;

  // API routes — network first, no cache fallback
  if (url.pathname.startsWith('/api/')) {
    event.respondWith(
      fetch(event.request).catch(() => {
        return new Response(
          JSON.stringify({ error: 'You appear to be offline.' }),
          { headers: { 'Content-Type': 'application/json' }, status: 503 }
        );
      })
    );
    return;
  }

  // Static assets — cache first, then network
  if (
    url.pathname.startsWith('/static/') ||
    isGoogleFont ||
    url.pathname === '/static/manifest.json'
  ) {
    event.respondWith(
      caches.match(event.request).then(cached => {
        if (cached) return cached;
        return fetch(event.request).then(response => {
          if (!response || response.status !== 200) return response;
          const clone = response.clone();
          caches.open(STATIC_CACHE_NAME).then(cache => cache.put(event.request, clone));
          return response;
        });
      })
    );
    return;
  }

  // HTML pages — network first, offline fallback
  event.respondWith(
    fetch(event.request)
      .then(response => {
        // Cache successful HTML responses
        if (response.status === 200) {
          const clone = response.clone();
          caches.open(CACHE_NAME).then(cache => cache.put(event.request, clone));
        }
        return response;
      })
      .catch(() => {
        // Try cache on failure
        return caches.match(event.request).then(cached => {
          if (cached) return cached;
          // Last resort offline page
          return new Response(
            `<!DOCTYPE html>
<html><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Offline — PACR</title>
<style>
body{background:#0a0e1a;color:#f0f4ff;font-family:system-ui,sans-serif;
display:flex;align-items:center;justify-content:center;min-height:100vh;
flex-direction:column;gap:1rem;text-align:center;padding:2rem}
h1{font-size:2rem;color:#00d4ff}p{color:#8b95b5}
</style></head><body>
<h1>⚡ PACR</h1>
<h2>You're offline</h2>
<p>Check your connection and try again.</p>
</body></html>`,
            { headers: { 'Content-Type': 'text/html' }, status: 200 }
          );
        });
      })
  );
});
