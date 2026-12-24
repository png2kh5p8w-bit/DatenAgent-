/* Service Worker: Netzwerk zuerst, Offline aus dem Cache.
   Cached: gleiche Origin + cdnjs + Google Fonts.
   Nicht cached: Gemini/Groq-APIs, POST, nicht-GET. */
const CACHE = "daten-agent-v5";
const PRECACHE = [
  "./",
  "./index.html",
  "./sw.js",
  "./manifest.webmanifest",
  "./icons/icon-192.png",
  "./icons/icon-512.png",
  "./fonts/fonts.css",
  "./libs/chart.umd.min.js",
  "./libs/papaparse.min.js",
  "./libs/xlsx.full.min.js"
];

self.addEventListener("install", event => {
  event.waitUntil(
    caches.open(CACHE)
      .then(c => Promise.all(PRECACHE.map(u => c.add(u).catch(() => {}))))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", event => {
  event.waitUntil(
    caches.keys()
      .then(keys => Promise.all(
        keys.filter(k => k !== CACHE).map(k => caches.delete(k))
      ))
      .then(() => clients.claim())
  );
});

self.addEventListener("fetch", event => {
  const req = event.request;
  if (req.method !== "GET") return;

  let url;
  try { url = new URL(req.url); } catch (_) { return; }

  const sameOrigin = url.origin === self.location.origin;
  const lib =
    url.hostname === "cdnjs.cloudflare.com" ||
    /^fonts\.(googleapis|gstatic)\.com$/.test(url.hostname);

  if (!sameOrigin && !lib) return;

  event.respondWith(
    fetch(req)
      .then(res => {
        // Nur erfolgreiche, vollständige Antworten cachen (kein 206, kein opaque-Fehler)
        if ((res.ok || res.type === "opaque") && res.type !== "error") {
          const clone = res.clone();
          caches.open(CACHE).then(c => c.put(req, clone)).catch(() => {});
        }
        return res;
      })
      .catch(() =>
        caches.match(req, { ignoreSearch: true }).then(cached => {
          if (cached) return cached;
          // Fallback: HTML-Shell, wenn Navigation offline ist
          if (req.mode === "navigate") {
            return caches.match("./index.html", { ignoreSearch: true })
              .then(h => h || caches.match("./", { ignoreSearch: true }));
          }
          return undefined;
        })
      )
  );
});
