// 아이랑 {{name}} - 오프라인 지원
{{#if yongin}}
const CACHE = "edu-app-v88";
const SHELL = ["./", "./index.html", "./manifest.webmanifest"];
{{#elif suwon}}
const CACHE = "{{key}}-app-v51";
const SHELL = ["./", "./index.html", "./manifest.webmanifest", "./icon-192.png", "./icon-512.png"];
{{#else}}
const CACHE = "{{key}}-app-v24";   /* 287 v2: 검문 상태 저장본 금지 · 이전 v22:  277 되돌림(날씨 다시 닫음) v22 · 이전 277: 날씨 화면(최고·최저·발표 시각, 미세먼지 숨김) — 예전 저장본 교체. 이전: 202 B안 */
const SHELL = ["./", "./index.html", "./manifest.webmanifest", "./icon-192.png", "./icon-512.png"];
{{/if}}

self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll(SHELL)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (e) => {
  e.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

// 인터넷 먼저, 안 되면 마지막 저장본
function networkFirst(req) {
  return fetch(req)
    .then((res) => {
      if (res.ok) { const copy = res.clone(); caches.open(CACHE).then((c) => c.put(req, copy)); }
      return res;
    })
    .catch(() => caches.match(req, { ignoreSearch: true }));
}

self.addEventListener("fetch", (e) => {
  const url = new URL(e.request.url);
  if (e.request.method !== "GET") return;
  // 287 v2: 검문 상태(_status.json)는 저장본을 쓰지 않음 — 오래된 공개 상태로 보류 자료가 열리지 않게
  if (url.pathname.endsWith("/_status.json")) { e.respondWith(fetch(e.request, { cache: "no-store" })); return; }
  // 수집 데이터 (이 사이트 data/ 폴더 또는 GitHub 원본)
{{#if yongin}}
  if (url.hostname === "raw.githubusercontent.com" || url.pathname.includes("/data/")) {
{{#else}}
  if (url.hostname === "raw.githubusercontent.com" || (url.origin === self.location.origin && url.pathname.includes("/data/"))) {
{{/if}}
    e.respondWith(networkFirst(e.request));
    return;
  }
  // 앱 첫 화면(index.html): 인터넷 먼저 → 새 버전이 바로 보이게
  if (url.origin === self.location.origin && (e.request.mode === "navigate" || url.pathname.endsWith("/") || url.pathname.endsWith("index.html"))) {
    e.respondWith(networkFirst(e.request));
    return;
  }
  // 그 밖의 앱 파일(아이콘 등): 저장본 먼저, 뒤에서 새로 받아 두기
  if (url.origin === self.location.origin) {
    e.respondWith(
      caches.match(e.request).then((hit) => {
        const net = fetch(e.request)
          .then((res) => {
            if (res.ok) { const copy = res.clone(); caches.open(CACHE).then((c) => c.put(e.request, copy)); }
            return res;
          })
          .catch(() => hit);
        return hit || net;
      })
    );
  }
});
