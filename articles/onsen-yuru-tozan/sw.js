// この特集内のページが保存した地図をオフラインで開く。
self.addEventListener('install', function () { self.skipWaiting(); });
self.addEventListener('activate', function (event) { event.waitUntil(self.clients.claim()); });
self.addEventListener('fetch', function (event) {
  var request = event.request;
  if (request.method !== 'GET') return;
  if (request.mode === 'navigate') {
    event.respondWith(fetch(request).catch(function () {
      return caches.match(request, { ignoreSearch: true }).then(function (hit) {
        if (hit) return hit;
        var url = new URL(request.url);
        url.pathname = /\/index\.html$/.test(url.pathname)
          ? url.pathname.replace(/index\.html$/, '')
          : url.pathname.replace(/\/?$/, '/index.html');
        return caches.match(url.href, { ignoreSearch: true });
      }).then(function (hit) { return hit || Response.error(); });
    }));
    return;
  }
  if (/^https:\/\/(cyberjapandata\.gsi\.go\.jp\/xyz\/std\/|cdnjs\.cloudflare\.com\/ajax\/libs\/leaflet\/1\.9\.4\/)/.test(request.url)) {
    event.respondWith(caches.match(request).then(function (hit) { return hit || fetch(request); }));
  }
});
