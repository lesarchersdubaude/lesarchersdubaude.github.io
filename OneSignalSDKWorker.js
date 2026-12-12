// Fichier technique unique de l'appli : notifications du club (OneSignal) + mode hors connexion.
// OneSignal exige ce nom et cet emplacement (racine du site).
importScripts("https://cdn.onesignal.com/sdks/web/v16/OneSignalSDK.sw.js");
// Appli des Archers du Baude : fonctionne hors connexion avec la dernière version vue.
// Pages et données : réseau d'abord (toujours à jour), copie locale si pas de réseau.
// Images : copie locale d'abord (rapide), mise en cache au fil de la navigation.
const CACHE = 'baude-v3';
const BASE = ['./', 'index.html', 'manifest.webmanifest', 'img/logo-club.png', 'img/site-club.jpg', 'img/blason-robion.svg', 'img/icon-192.png'];
self.addEventListener('install', e => { e.waitUntil(caches.open(CACHE).then(c => c.addAll(BASE)).then(() => self.skipWaiting())); });
self.addEventListener('activate', e => { e.waitUntil(caches.keys().then(k => Promise.all(k.filter(n => n !== CACHE).map(n => caches.delete(n)))).then(() => self.clients.claim())); });
self.addEventListener('fetch', e => {
  const u = new URL(e.request.url);
  if (e.request.method !== 'GET' || u.origin !== location.origin) return;
  const image = /\.(jpe?g|png|svg|webp|gif)$/i.test(u.pathname);
  if (image) {
    e.respondWith(caches.match(e.request).then(r => r || fetch(e.request).then(res => { const c = res.clone(); caches.open(CACHE).then(x => x.put(e.request, c)); return res; })));
  } else {
    e.respondWith(fetch(e.request).then(res => { const c = res.clone(); caches.open(CACHE).then(x => x.put(e.request, c)); return res; })
      .catch(() => caches.match(e.request, { ignoreSearch: true }).then(r => r || caches.match('index.html'))));
  }
});
