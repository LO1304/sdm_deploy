const CACHE_NAME = 'sdm-premium-v51';
const OFFLINE_PAGES_CACHE = 'sdm-offline-pages-v2';
const PRESERVED_CACHES = new Set([CACHE_NAME, OFFLINE_PAGES_CACHE, 'sdm-notif-state-v1']);
const SHELL_ASSETS = [
  '/',
  '/offline/',
  '/apprentissage/',
  '/coran/',
  '/dolli/',
  '/masaalik/',
  '/masaalik/audio/',
  '/masaalik/livre/',
  '/nahju/',
  '/nahju/livre/',
  '/tazawwud/',
  '/tazawwud/livre/',
  '/zikr-compteur/',
  '/calendrier/',
  '/telechargements/',
  '/static/css/sdm_theme.css?v=48',
  '/static/js/sdm_main.js?v=47',
  '/static/js/sdm_instant_nav.js?v=47',
  '/static/js/sdm_trilingual.js?v=48',
  '/static/js/sdm_notifications.js?v=44',
  '/static/js/sdm_offline_vault.js?v=49',
  '/static/js/sdm_audio_engine.js?v=50',
  '/static/js/sdm_search.js?v=44',
  '/static/js/sdm_dolli_stream.js?v=47',
  '/static/manifest.json',
  '/static/images/icons/icon-192x192.png',
  '/static/images/mosque_touba.png',
  '/static/images/khassida.png',
  '/static/images/serigne_touba_splash.jpg',
  '/static/images/serignes/serigne_fallou.jpg',
  '/static/images/serignes/serigne_abdou_ahad.jpg',
  '/static/images/serignes/serigne_mountakha.jpg',
  '/static/images/serignes/serigne_saliou.jpg',
  '/static/images/serigne_alioune_badara_ndiaye.jpg',
  '/static/images/sdm_rappels/thumbs/sdm_touba_emerald.jpg',
  '/static/images/sdm_rappels/thumbs/sdm_parchemin_royal.jpg',
  '/static/images/sdm_rappels/thumbs/sdm_nuit_medine.jpg',
  '/static/images/sdm_rappels/thumbs/sdm_kaaba_or.jpg',
  '/static/images/sdm_rappels/thumbs/sdm_firdaws_jade.jpg',
  '/static/images/sdm_rappels/thumbs/sdm_sufi_dawn.jpg',
  'https://cdnjs.cloudflare.com/ajax/libs/pdf.js/3.11.174/pdf.min.js',
  'https://cdnjs.cloudflare.com/ajax/libs/pdf.js/3.11.174/pdf.worker.min.js',
  'https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css',
  'https://cdn.tailwindcss.com'
];

const INSTANT_SHELL_PATHS = new Set([
  '/',
  '/apprentissage/',
  '/dolli/',
  '/masaalik/',
  '/masaalik/livre/',
  '/nahju/',
  '/nahju/livre/',
  '/tazawwud/',
  '/tazawwud/livre/',
  '/collection/son/',
  '/collection/khassida/',
  '/coran/',
  '/zikr-compteur/',
  '/calendrier/',
  '/telechargements/',
  '/offline/'
]);

function fetchWithTimeout(req, ms = 2500) {
  if (typeof self.navigator !== 'undefined' && self.navigator.onLine === false) {
    return Promise.reject(new Error('offline-fast-fallback'));
  }
  return new Promise((resolve, reject) => {
    const timer = setTimeout(() => reject(new Error('network-timeout')), ms);
    fetch(req).then((res) => {
      clearTimeout(timer);
      resolve(res);
    }).catch((err) => {
      clearTimeout(timer);
      reject(err);
    });
  });
}

async function matchAnyOfflineCache(req) {
  const exact = await caches.match(req);
  if (exact) return exact;
  const offCache = await caches.open(OFFLINE_PAGES_CACHE);
  const offExact = await offCache.match(req);
  if (offExact) return offExact;
  const loose = await caches.match(req, { ignoreSearch: true });
  if (loose) return loose;
  const offLoose = await offCache.match(req, { ignoreSearch: true });
  if (offLoose) return offLoose;
  return null;
}

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) =>
      Promise.allSettled(
        SHELL_ASSETS.map((url) =>
          fetch(url, { credentials: 'same-origin' })
            .then((res) => {
              if (res && (res.status === 200 || res.type === 'opaque')) {
                return cache.put(url, res);
              }
            })
            .catch(() => {})
        )
      )
    ).then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys()
      .then((names) => Promise.all(names.map((n) => (!PRESERVED_CACHES.has(n) ? caches.delete(n) : null))))
      .then(() => self.clients.claim())
      .then(() =>
        self.clients.matchAll({ type: 'window', includeUncontrolled: true }).then((winClients) => {
          winClients.forEach((c) => {
            try { c.postMessage({ type: 'SDM_SW_UPDATED', version: CACHE_NAME }); } catch (e) {}
          });
        }).catch(() => {})
      )
  );
});

self.addEventListener('fetch', (event) => {
  if (event.request.method !== 'GET') return;
  const url = event.request.url;

  // 1. Statiques, CDN (Tailwind, FontAwesome, Fonts) & Miniatures PDF : Cache-First (<5ms, 100% hors-ligne)
  if (
    url.includes('/thumb-pdf/') ||
    url.includes('/static/') ||
    url.includes('cdnjs.cloudflare.com') ||
    url.includes('cdn.tailwindcss.com') ||
    url.includes('fonts.googleapis.com') ||
    url.includes('fonts.gstatic.com')
  ) {
    event.respondWith(
      caches.match(event.request).then((cached) => {
        if (cached) return cached;
        return fetch(event.request).then((res) => {
          const isFallbackThumb = res && res.headers && res.headers.get('X-SDM-Thumb-Fallback') === '1';
          if (res && !isFallbackThumb && (res.status === 200 || res.type === 'opaque')) {
            const clone = res.clone();
            caches.open(CACHE_NAME).then((c) => c.put(event.request, clone));
          }
          return res;
        }).catch(() => caches.match(event.request, { ignoreSearch: true })
          .then((loose) => loose || new Response('', { status: 504 })));
      })
    );
    return;
  }

  // 2. Ne jamais intercepter les flux audio/PDF distants lourds, proxies ou APIs dynamiques
  if (
    url.includes('/media/') ||
    url.includes('/proxy-pdf/') ||
    url.includes('/proxy-audio/') ||
    url.includes('cloudinary.com') ||
    url.includes('archive.org') ||
    url.includes('mp3quran.net') ||
    url.includes('lepodcast.fr') ||
    url.includes('podcloud.fr') ||
    url.includes('mediamouride.org') ||
    url.includes('alquran.cloud') ||
    url.includes('islamic.network') ||
    url.includes('/api/') ||
    url.includes('/sons-api/') ||
    url.includes('/admin/') ||
    url.includes('/robots.txt') ||
    url.includes('/sitemap.xml') ||
    url.includes('/.well-known/') ||
    /\/google[a-zA-Z0-9_-]+\.html/.test(url) ||
    url.includes('/login') ||
    url.includes('/logout') ||
    url.includes('/register') ||
    url.includes('/abonnement') ||
    url.includes('/paiement') ||
    url.includes('/masaalik/debloquer') ||
    url.includes('/masaalik/examen') ||
    url.includes('/nahju/debloquer') ||
    url.includes('/nahju/examen') ||
    url.includes('/tazawwud/revision') ||
    url.includes('/tazawwud/dashboard')
  ) {
    return;
  }

  let parsedUrl = null;
  try { parsedUrl = new URL(url); } catch (e) {}

  // 3. Écrans principaux de l'app mobile : Network-First (4.5s) puis repli Cache Hors-Ligne
  if (parsedUrl && parsedUrl.origin === self.location.origin && INSTANT_SHELL_PATHS.has(parsedUrl.pathname)) {
    event.respondWith(
      caches.open(CACHE_NAME).then((cache) =>
        fetchWithTimeout(event.request, 4500)
          .then((networkRes) => {
            if (networkRes && networkRes.status === 200 && networkRes.type === 'basic') {
              cache.put(event.request, networkRes.clone());
            }
            return networkRes;
          })
          .catch(() =>
            matchAnyOfflineCache(event.request)
              .then((cached) => cached || cache.match('/') || cache.match('/telechargements/') || cache.match('/offline/'))
          )
      )
    );
    return;
  }

  // 4. Autres pages HTML (/tazawwud/, /quiz/, /lire/, /dolli/lire/, etc.) : Network (timeout 5s) puis Cache Hors-Ligne
  if (event.request.mode === 'navigate' || (event.request.headers.get('accept') || '').includes('text/html')) {
    event.respondWith(
      fetchWithTimeout(event.request, 5000)
        .then((networkRes) => {
          if (networkRes && networkRes.status === 200 && networkRes.type === 'basic') {
            const clone = networkRes.clone();
            caches.open(CACHE_NAME).then((c) => c.put(event.request, clone));
          }
          return networkRes;
        })
        .catch(() =>
          matchAnyOfflineCache(event.request)
            .then((r) => r || caches.match('/'))
            .then((r) => r || caches.match('/telechargements/'))
            .then((r) => r || caches.match('/offline/'))
        )
    );
    return;
  }
});

// ── MESSAGES DE L'APPLICATION (Notifications locales programmées via Service Worker) ──
self.addEventListener('message', (event) => {
  const data = event.data || {};
  if (data.type === 'SHOW_NOTIFICATION') {
    const title = data.title || 'SDM Mouride';
    const silent = Boolean(data.silent);
    const options = {
      body: data.body || '',
      icon: '/static/images/icons/icon-192x192.png',
      badge: '/static/images/icons/icon-192x192.png',
      tag: data.tag || ('sdm-reminder-' + Date.now()),
      renotify: true,
      silent: silent,
      data: { url: data.url || '/' }
    };
    if (!silent) options.vibrate = [180, 90, 180];
    event.waitUntil(self.registration.showNotification(title, options));
  }
});

// ── VÉRIFICATION EN ARRIÈRE-PLAN (Periodic Background Sync sur Android PWA même app fermée) ──
async function runSwBackgroundNotificationCheck() {
  try {
    const stateCache = await caches.open('sdm-notif-state-v1');
    const stateRes = await stateCache.match('/__sdm_notif_state__');
    const state = stateRes ? await stateRes.json() : {};
    const prefs = state.prefs || { enabled: true, prayerEnabled: true, wirdEnabled: true, sonEnabled: true, khassidaEnabled: true };
    if (!prefs.enabled) return;

    const firedRes = await stateCache.match('/__sdm_sw_fired__');
    const fired = firedRes ? await firedRes.json() : {};

    const feedRes = await fetch('/api/notifications/sync-feed/', { credentials: 'same-origin' });
    if (!feedRes.ok) return;
    const feed = await feedRes.json();

    const now = new Date();
    const nowMin = now.getHours() * 60 + now.getMinutes();
    const today = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}-${String(now.getDate()).padStart(2, '0')}`;
    const toMin = (hhmm) => {
      if (!hhmm || !String(hhmm).includes(':')) return -1;
      const [h, m] = String(hhmm).slice(0, 5).split(':').map(Number);
      return (isNaN(h) || isNaN(m)) ? -1 : h * 60 + m;
    };

    let changed = false;
    const silent = (prefs.soundMode === 'silent');

    // 1. Nouveau Son publié
    if (prefs.sonEnabled && feed.latest_son && feed.latest_son.id) {
      const sid = String(feed.latest_son.id);
      if (fired.last_son_id && fired.last_son_id !== sid) {
        fired.last_son_id = sid;
        changed = true;
        const o1 = {
          body: `${feed.latest_son.auteur || 'Kourel Mouride'} vient d'être ajouté sur SDM Mouride.`,
          icon: '/static/images/icons/icon-192x192.png',
          badge: '/static/images/icons/icon-192x192.png',
          tag: `sdm-son-${sid}`,
          renotify: true,
          silent: silent,
          data: { url: `/collection/son/?autoplay=${sid}` }
        };
        if (!silent) o1.vibrate = [160, 80, 160];
        await self.registration.showNotification(`🎧 Nouveau Son : ${feed.latest_son.titre}`, o1);
      } else if (!fired.last_son_id) {
        fired.last_son_id = sid;
        changed = true;
      }
    }

    // 2. Prières du jour
    if (prefs.prayerEnabled) {
      const prayers = state.prayers || feed.prayers || [];
      const lead = parseInt(prefs.prayerLeadMin || 5, 10);
      const pSilent = (prefs.prayerSoundMode === 'silent');
      for (const p of prayers) {
        const pm = toMin(p.time);
        const k = `sw_prayer_${today}_${p.name}`;
        if (pm >= 0 && !fired[k] && nowMin >= (pm - lead) && nowMin <= (pm + 25)) {
          fired[k] = Date.now();
          changed = true;
          const o2 = {
            body: `La prière de ${p.name} est prévue à ${p.time}.`,
            icon: '/static/images/icons/icon-192x192.png',
            badge: '/static/images/icons/icon-192x192.png',
            tag: k,
            renotify: true,
            silent: pSilent,
            data: { url: '/' }
          };
          if (!pSilent) o2.vibrate = [180, 90, 180];
          await self.registration.showNotification(`🕌 Heure de la Prière : ${p.name}`, o2);
          break;
        }
      }
    }

    // 3. Wird Mahuz (06h30 Suba / 17h00 Takussan)
    if (prefs.wirdEnabled) {
      const wm = toMin(prefs.wirdMorningTime || '06:30');
      const we = toMin(prefs.wirdEveningTime || '17:00');
      const wUrl = feed.wird_url || '/wird/mahuz-al-khafif/';
      const kM = `sw_wird_m_${today}`;
      if (wm >= 0 && !fired[kM] && nowMin >= wm && nowMin <= wm + 180) {
        fired[kM] = Date.now();
        changed = true;
        const o3 = {
          body: 'Ouvrez le compteur sacré pour accomplir votre Wird du matin après Suba.',
          icon: '/static/images/icons/icon-192x192.png',
          badge: '/static/images/icons/icon-192x192.png',
          tag: kM,
          renotify: true,
          silent: silent,
          data: { url: wUrl }
        };
        if (!silent) o3.vibrate = [160, 80, 160];
        await self.registration.showNotification('📿 Rappel Wird Mahuz du Matin (06h30)', o3);
      }
      const kE = `sw_wird_e_${today}`;
      if (we >= 0 && !fired[kE] && nowMin >= we && nowMin <= we + 180) {
        fired[kE] = Date.now();
        changed = true;
        const o4 = {
          body: 'N\'oubliez pas votre Wird Mahuz du soir après Takussan !',
          icon: '/static/images/icons/icon-192x192.png',
          badge: '/static/images/icons/icon-192x192.png',
          tag: kE,
          renotify: true,
          silent: silent,
          data: { url: wUrl }
        };
        if (!silent) o4.vibrate = [160, 80, 160];
        await self.registration.showNotification('📿 Rappel Wird Mahuz du Soir (17h00)', o4);
      }
    }

    if (changed) {
      await stateCache.put('/__sdm_sw_fired__', new Response(JSON.stringify(fired), {
        headers: { 'Content-Type': 'application/json' }
      }));
    }
  } catch (e) {}
}

self.addEventListener('periodicsync', (event) => {
  if (event.tag === 'sdm-smart-notifs') {
    event.waitUntil(runSwBackgroundNotificationCheck());
  }
});

// ── PUSH NOTIFICATIONS SERVEUR (FONCTIONNE MÊME APPLICATION COMPLÈTEMENT FERMÉE !) ──
self.addEventListener('push', (event) => {
  let data = {};
  if (event.data) {
    try { data = event.data.json(); }
    catch (e) { data = { title: 'SDM Mouride', body: event.data.text() }; }
  }
  const title = data.notification?.title || data.title || 'Rappel SDM Mouride';
  const body = data.notification?.body || data.body || '';
  const url = (data.data && data.data.url) || data.url || '/';
  const silent = Boolean(data.silent);
  const options = {
    body: body,
    icon: '/static/images/icons/icon-192x192.png',
    badge: '/static/images/icons/icon-192x192.png',
    tag: data.tag || ('sdm-push-' + Date.now()),
    renotify: true,
    requireInteraction: !silent && (data.kind === 'prayer' || data.kind === 'wird'),
    silent: silent,
    data: { url: url, kind: data.kind || 'general', soundUrl: data.soundUrl || '' }
  };
  if (!silent) {
    options.vibrate = [200, 100, 200];
  }
  event.waitUntil(
    Promise.all([
      self.registration.showNotification(title, options),
      clients.matchAll({ type: 'window', includeUncontrolled: true }).then((winClients) => {
        winClients.forEach((client) => {
          try {
            client.postMessage({
              type: 'SDM_PUSH_RECEIVED',
              title: title,
              body: body,
              url: url,
              kind: data.kind || 'general',
              soundUrl: data.soundUrl || '',
              silent: silent
            });
          } catch (e) {}
        });
      }).catch(() => {})
    ])
  );
});

self.addEventListener('notificationclick', (event) => {
  event.notification.close();
  const rawUrl = (event.notification.data && event.notification.data.url) || '/';
  const targetUrl = new URL(rawUrl, self.location.origin).href;
  event.waitUntil(
    clients.matchAll({ type: 'window', includeUncontrolled: true }).then((windowClients) => {
      for (let i = 0; i < windowClients.length; i++) {
        const client = windowClients[i];
        if (client.url.startsWith(self.location.origin)) {
          if ('navigate' in client) {
            return client.navigate(targetUrl).then((navClient) => (navClient && 'focus' in navClient ? navClient.focus() : null)).catch(() => client.focus());
          }
          if ('focus' in client) return client.focus();
        }
      }
      if (clients.openWindow) return clients.openWindow(targetUrl);
    })
  );
});
