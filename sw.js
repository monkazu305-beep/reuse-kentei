// リユース検定演習帳 service worker
// 問題を更新したら VERSION の日付を変えてください（古いキャッシュが入れ替わります）。
const VERSION = 'kentei-2026-12-02';
const SHELL = ['./', './index.html', './questions.json', './manifest.webmanifest',
  './icons/icon-192.png', './icons/icon-512.png', './icons/apple-touch-icon.png'];

self.addEventListener('install', (e) => {
  e.waitUntil(caches.open(VERSION).then((c) => c.addAll(SHELL)).then(() => self.skipWaiting()));
});

self.addEventListener('activate', (e) => {
  e.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => !k.startsWith(VERSION)).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', (e) => {
  const req = e.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);

  // 同じサイトのファイル：まずネットから最新を取り、つながらなければ保存済みのものを使う
  if (url.origin === self.location.origin) {
    e.respondWith(
      fetch(req)
        .then((res) => {
          if (res.ok) { const copy = res.clone(); caches.open(VERSION).then((c) => c.put(req, copy)); }
          return res;
        })
        .catch(() => caches.match(req, { ignoreSearch: true }).then((r) => r || caches.match('./index.html')))
    );
    return;
  }

  // みんなの正答率（リポジトリ上の stats.json）：まずネットから、つながらなければ前回のもの
  if (url.hostname === 'raw.githubusercontent.com' && url.pathname.endsWith('/stats.json')) {
    e.respondWith(
      fetch(req)
        .then((res) => {
          if (res.ok) { const copy = res.clone(); caches.open(VERSION + '-stats').then((c) => c.put(url.href, copy)); }
          return res;
        })
        .catch(() => caches.match(url.href).then((r) => r || Response.error()))
    );
    return;
  }

  // フォント：一度読み込んだら保存して使い回す
  if (url.hostname === 'fonts.googleapis.com' || url.hostname === 'fonts.gstatic.com') {
    e.respondWith(
      caches.match(req).then((r) => r || fetch(req).then((res) => {
        const copy = res.clone();
        caches.open(VERSION + '-fonts').then((c) => c.put(req, copy));
        return res;
      }))
    );
  }
});
