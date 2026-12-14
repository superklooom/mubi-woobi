// Offline support for the home-screen app. Network first (always the freshest catalogue),
// falling back to the last copy when there is no connection.
const CACHE = "mubi-woobi-v1";
const SHELL = ["./", "index.html", "style.css", "app.js", "sloth.svg", "manifest.webmanifest", "data/catalog.json"];

self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll(SHELL).catch(() => {})));
  self.skipWaiting();
});
self.addEventListener("activate", (e) => {
  e.waitUntil(caches.keys().then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k)))));
  self.clients.claim();
});
self.addEventListener("fetch", (e) => {
  const url = new URL(e.request.url);
  if (e.request.method !== "GET" || url.origin !== location.origin) return;   // posters, trailers, fonts: browser as usual
  e.respondWith(
    fetch(e.request)
      .then((res) => {
        if (res.ok && !url.pathname.endsWith("version.txt")) {
          const copy = res.clone();
          caches.open(CACHE).then((c) => c.put(e.request.url.split("?")[0], copy));
        }
        return res;
      })
      .catch(() => caches.match(e.request.url.split("?")[0]).then((r) => r || caches.match("./")))
  );
});
