// 시장처럼 인터넷이 약한 곳에서도 열리도록: 페이지와 자료는 네트워크 우선, 실패하면 저장본.
// 라이브러리·글꼴은 저장본 우선. 지도 타일은 최근 본 것만 조금 저장.
const CORE = "core-v1", LIB = "lib-v1", TILES = "tiles-v1";
const CORE_FILES = ["./", "index.html", "data/records.json", "data/meta.json", "manifest.webmanifest", "icons/icon-192.png"];

self.addEventListener("install", e => {
  e.waitUntil(caches.open(CORE).then(c => c.addAll(CORE_FILES)).then(() => self.skipWaiting()));
});
self.addEventListener("activate", e => {
  e.waitUntil(caches.keys().then(keys => Promise.all(keys.filter(k => ![CORE, LIB, TILES].includes(k)).map(k => caches.delete(k))))
    .then(() => self.clients.claim()));
});

async function networkFirst(req) {
  const cache = await caches.open(CORE);
  try {
    const res = await fetch(req);
    if (res.ok) cache.put(req, res.clone());
    return res;
  } catch {
    return (await cache.match(req, { ignoreSearch: true })) || Response.error();
  }
}
async function cacheFirst(req, name, limit) {
  const cache = await caches.open(name);
  const hit = await cache.match(req);
  if (hit) return hit;
  const res = await fetch(req);
  if (res.ok || res.type === "opaque") {
    cache.put(req, res.clone());
    if (limit) cache.keys().then(keys => keys.length > limit && cache.delete(keys[0]));
  }
  return res;
}

self.addEventListener("fetch", e => {
  const url = new URL(e.request.url);
  if (e.request.method !== "GET") return;
  if (url.origin === location.origin) return e.respondWith(networkFirst(e.request));
  if (/cdnjs\.cloudflare\.com|fonts\.(googleapis|gstatic)\.com/.test(url.host)) return e.respondWith(cacheFirst(e.request, LIB));
  if (url.host === "tile.openstreetmap.org") return e.respondWith(cacheFirst(e.request, TILES, 400));
});
