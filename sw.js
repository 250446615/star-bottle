const CACHE = 'star-bottle-v18';
const API_CACHE = 'star-bottle-api';
const ASSETS = [
  './star-bottle.html',
  './manifest.json',
  './icon-192.png',
  './icon-512.png',
  './apple-touch-icon.png',
  './favicon.png',
  './bg-photo.jpg'
];

self.addEventListener('install', function(e) {
  e.waitUntil(
    caches.open(CACHE).then(function(c) {
      return c.addAll(ASSETS);
    }).then(function() {
      return self.skipWaiting();
    })
  );
});

self.addEventListener('activate', function(e) {
  e.waitUntil(
    caches.keys().then(function(keys) {
      return Promise.all(
        keys.filter(function(k) { return k !== CACHE && k !== API_CACHE; }).map(function(k) {
          return caches.delete(k);
        })
      );
    }).then(function() {
      return self.clients.claim();
    })
  );
});

self.addEventListener('fetch', function(e) {
  var url = e.request.url;

  // API 请求：网络优先，GET 离线时 fallback 缓存
  if (url.indexOf('/api/') !== -1) {
    if (e.request.method === 'GET') {
      e.respondWith(
        fetch(e.request).then(function(res) {
          var clone = res.clone();
          caches.open(API_CACHE).then(function(c) { c.put(e.request, clone); });
          return res;
        }).catch(function() {
          return caches.match(e.request);
        })
      );
    } else {
      // 写操作不走缓存
      e.respondWith(fetch(e.request));
    }
    return;
  }

  // 静态资源：cache-first
  e.respondWith(
    caches.match(e.request).then(function(r) {
      if (r) return r;
      return fetch(e.request).then(function(res) {
        if (!res || res.status !== 200 || res.type !== 'basic') return res;
        var clone = res.clone();
        caches.open(CACHE).then(function(c) { c.put(e.request, clone); });
        return res;
      }).catch(function() {
        return caches.match('./star-bottle.html');
      });
    })
  );
});
