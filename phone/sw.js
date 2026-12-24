/* Keeps the whole game on the device, so that it opens without internet. The build fills in the version. */
const NAME = 'ai-chess-VERSION', FILES = FILE_LIST;
addEventListener('install', (e) => e.waitUntil(caches.open(NAME).then((c) => c.addAll(FILES)).then(() => skipWaiting())));
addEventListener('activate', (e) => e.waitUntil(caches.keys().then((k) => Promise.all(k.filter((x) => x.startsWith('ai-chess-') && x != NAME).map((x) => caches.delete(x)))).then(() => clients.claim())));
addEventListener('fetch', (e) => { if (e.request.method == 'GET' && new URL(e.request.url).origin == location.origin) e.respondWith(caches.match(e.request, { ignoreSearch: true }).then((r) => r || fetch(e.request))); });
