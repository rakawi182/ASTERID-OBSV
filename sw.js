/* Service worker — ASTERID
 *
 * Strategi: "cache saja bila sudah ada". Berkas yang sudah tersimpan TIDAK diperiksa ulang ke server,
 * jadi membuka aplikasi tidak memakai data (kecuali pemeriksaan kecil sw.js oleh browser).
 *
 * SAAT MENGUNGGAH VERSI BARU:
 *  - ASTERID.html berubah : naikkan APP_VERSION.
 *  - data_live.js berubah : naikkan LIVE_VERSION (ASTERID.html tidak diunduh ulang).
 *  - berkas .bin berubah  : beri nama baru (mis. gpt3_2.bin) dan ubah di DATA serta di aplikasi.
 *  - nama berkas HTML berubah : ubah APP_FILE di sini dan di index.html.
 * Jangan ubah nama CACHE: itu membuat semua berkas diunduh ulang.
 */
const APP_FILE = 'ASTERID.html';
const APP_VERSION = '4';       // naikkan setiap kali ASTERID.html diperbarui
const LIVE_VERSION = '202612171227';      // naikkan setiap kali data_live.js (EOP, ESMGFZ) diperbarui
const LIVE_FILE = 'data_live.js';
const PREFIX = 'asterid-';          // hanya cache berawalan ini yang dikelola/dihapus oleh SW ini
const CACHE = PREFIX + 'v1';
const DATA = ['gpt3_1.bin', 'opole_0p5.bin', 'otl_fes2014b_1.bin', 'apl_rp_1.bin', 'vsop2013_mercury.bin', 'vsop2013_venus.bin', 'vsop2013_mars.bin', 'vsop2013_jupiter.bin', 'vsop2013_saturn.bin', 'vsop2013_uranus.bin', 'vsop2013_neptune.bin'];   // data yang dimuat aplikasi sesuai kebutuhan (grid GPT3 global, koefisien ocean pole tide global, grid ocean tide loading FES2014b, grid atmospheric pressure loading Ray & Ponte, deret VSOP2013 penuh untuk Merkurius, Venus, Mars, Jupiter, Saturn, Uranus, dan Neptunus; di luar 500–2498 CE ketujuhnya wajib karena tidak ada cadangan IPS2000); ikut disimpan agar tetap bisa offline
const CORE = [            // berkas kecil: dipasang saat install agar service worker cepat aktif
  'manifest.webmanifest',
  'icon-192.png',
  'icon-512.png',
  'maskable-512.png',
  'apple-touch-icon.png',
  'favicon.svg'
];

// Bila salinan yang tersimpan berasal dari versi lama, ambil yang baru.
// Semua diunduh dulu, baru disimpan; bila gagal, install dibatalkan dan salinan lama tetap dipakai.
function updateApp(cache) {
  var list = [[APP_FILE, APP_VERSION, 'asterid-app-version'], [LIVE_FILE, LIVE_VERSION, 'asterid-live-version']];
  return cache.match(APP_FILE).then(function (installed) {
    return Promise.all(list.map(function (x) {
      if (!installed) return;          // pemasangan baru: ditangani precacheApp()
      return Promise.all([cache.match(x[0]), cache.match(x[2]).then(function (m) { return m ? m.text() : ''; })]).then(function (r) {
        if (r[0] && r[1] === x[1]) return;
        return fetch(new Request(x[0]), { cache: 'no-cache' }).then(function (res) {
          if (res.status !== 200) throw new Error('gagal memperbarui ' + x[0]);
          return [x[0], res];
        });
      });
    })).then(function (got) {
      return Promise.all(got.filter(Boolean).map(function (g) { return cache.put(g[0], g[1]); }));
    }).then(function () {
      return Promise.all(list.map(function (x) { return cache.put(x[2], new Response(x[1])); }));
    });
  });
}

self.addEventListener('install', function (e) {
  e.waitUntil(
    caches.open(CACHE).then(function (c) {
      return Promise.all(CORE.map(function (u) { return c.add(new Request(u, { cache: 'reload' })).catch(function () {}); }))
        .then(function () { return updateApp(c); });
    }).then(function () { return self.skipWaiting(); })
  );
});

self.addEventListener('activate', function (e) {
  e.waitUntil(
    caches.keys().then(function (keys) {
      return Promise.all(keys.filter(function (k) { return k.indexOf(PREFIX) === 0 && k !== CACHE; }).map(function (k) { return caches.delete(k); }));
    }).then(function () { return self.clients.claim(); })
  );
  precacheApp();                      // berkas aplikasi (besar) diunduh di latar belakang, tidak menahan aktivasi
});

function refresh(cache, req) {
  return fetch(req, { cache: 'no-cache' }).then(function (res) {
    if (res && res.status === 200) { return cache.put(req, res.clone()).then(function () { return res; }); }
    return res;
  });
}

var pending = null;
function precacheApp() {
  if (pending) return pending;
  pending = caches.open(CACHE).then(function (cache) {
    return cache.match(APP_FILE).then(function (hit) {
      return hit || refresh(cache, new Request(APP_FILE));
    }).then(function () {
      return Promise.all([LIVE_FILE].concat(DATA).map(function (u) {
        return cache.match(u).then(function (hit) { return hit || refresh(cache, new Request(u)); }).catch(function () {});
      }));
    });
  }).catch(function () {}).then(function () { pending = null; });
  return pending;
}

self.addEventListener('fetch', function (e) {
  var req = e.request;
  if (req.method !== 'GET') return;
  var url = new URL(req.url);
  if (url.origin !== self.location.origin) return;

  var key = req;
  if (req.mode === 'navigate' && /(\/|\/index\.html)$/.test(url.pathname)) {
    key = new Request(APP_FILE);            // "./" dan index.html langsung menyajikan aplikasi
  }
  if (url.pathname.indexOf(APP_FILE) === -1 && req.mode !== 'navigate') {
    e.waitUntil(precacheApp());             // permintaan kecil lain menjaga SW tetap hidup sampai berkas aplikasi tersimpan
  }

  e.respondWith(
    caches.open(CACHE).then(function (cache) {
      return cache.match(key).then(function (hit) {
        return hit || refresh(cache, key);   // tidak ada pemeriksaan ulang di latar belakang
      });
    }).catch(function () { return fetch(req); })
  );
});
