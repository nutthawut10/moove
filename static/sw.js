const CACHE_NAME = 'moove-cache-v1';
const ASSETS_TO_CACHE = [
  '/',
  '/static/css/moove.css',
  '/static/js/app.js',
  '/static/manifest.json',
  'https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/css/bootstrap.min.css',
  'https://cdn.jsdelivr.net/npm/bootstrap-icons@1.11.3/font/bootstrap-icons.css',
  'https://fonts.googleapis.com/css2?family=Prompt:wght@300;400;500;600;700&display=swap'
];

self.addEventListener('install', event => {
  event.waitUntil(
    caches.open(CACHE_NAME)
      .then(cache => cache.addAll(ASSETS_TO_CACHE))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', event => {
  event.waitUntil(
    caches.keys().then(keys => {
      return Promise.all(
        keys.filter(key => key !== CACHE_NAME)
            .map(key => caches.delete(key))
      );
    }).then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', event => {
  // Try network first, then cache (for dynamic pages).
  // For static assets, we could do cache first.
  if (event.request.method !== 'GET') return;
  
  const url = new URL(event.request.url);
  // Cache first for static assets
  if (url.pathname.startsWith('/static/') || url.hostname.includes('cdn')) {
      event.respondWith(
          caches.match(event.request).then(response => {
              return response || fetch(event.request).then(fetchRes => {
                  return caches.open(CACHE_NAME).then(cache => {
                      cache.put(event.request, fetchRes.clone());
                      return fetchRes;
                  });
              });
          })
      );
  } else {
      // Network first for HTML/API
      event.respondWith(
          fetch(event.request).catch(() => caches.match(event.request))
      );
  }
});
