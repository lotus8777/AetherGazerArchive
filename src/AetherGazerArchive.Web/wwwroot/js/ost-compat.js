// Fallback helpers for /music when a stale archive.js (pre-redesign) is still loaded
// because the user arrived via Blazor enhanced navigation from an older tab.

function readList(k) {
  try {
    const v = JSON.parse(localStorage.getItem(k) || '[]');
    return Array.isArray(v) ? v.map(String) : [];
  } catch (_) { return []; }
}

function writeList(k, arr) {
  try { localStorage.setItem(k, JSON.stringify(arr)); } catch (_) {}
}

function toggleIn(k, val) {
  const list = readList(k);
  const i = list.indexOf(val);
  if (i >= 0) list.splice(i, 1); else list.push(val);
  writeList(k, list);
}

function installFallbacks() {
  let meta = Object.create(null);
  let fallbackCover = '/images/music-covers/icon_cd_6.webp';
  let queue = null;

  const audio = () => document.getElementById('bgm-audio');
  const currentKey = () => {
    const a = audio();
    if (!a || !a.src) return '';
    const m = decodeURIComponent(a.src).match(/\/audio\/bgm\/([^/?#]+)\.mp3/i);
    return m ? m[1] : '';
  };
  const domQueue = () => Array.from(document.querySelectorAll('#mp-list .ost-tr-row.playable[data-key]'))
    .map((r) => r.getAttribute('data-key')).filter(Boolean);

  window.syncMusicFavs = function () {
    const favT = new Set(readList('aether_fav_tracks'));
    const favA = new Set(readList('aether_fav_albums'));
    document.querySelectorAll('.ost-fav-btn[data-key]').forEach((b) => b.classList.toggle('on', favT.has(b.getAttribute('data-key'))));
    const now = document.getElementById('mp-now-fav');
    if (now) now.classList.toggle('on', favT.has(currentKey()));
    const ab = document.getElementById('ost-fav-album-btn');
    if (ab) {
      const on = favA.has(String(ab.getAttribute('data-album-id') || ''));
      ab.classList.toggle('on', on);
      ab.textContent = on ? '\uD83D\uDD16 \u5DF2\u6536\u85CF\u4E13\u8F91' : '\u2661 \u6536\u85CF\u4E13\u8F91';
    }
    document.querySelectorAll('.ost-album-item[data-album-id]').forEach((it) => it.classList.toggle('is-fav', favA.has(String(it.getAttribute('data-album-id')))));
  };

  window.syncMusicDeck = function () {
    const a = audio();
    const key = currentKey();
    const m = meta[key];
    const dock = document.getElementById('ost-dock') || document.querySelector('.ost-dock');
    if (dock && a) dock.classList.toggle('is-playing', !a.paused);
    const cover = document.getElementById('mp-cover');
    if (cover) cover.src = m && m.cover ? '/' + String(m.cover).replace(/^\/+/, '') : fallbackCover;
    const play = document.getElementById('mp-play');
    if (play && a) {
      if (play.dataset && play.dataset.svgPlay === '1') {
        play.classList.toggle('is-playing', !a.paused);
        play.setAttribute('aria-pressed', !a.paused ? 'true' : 'false');
      } else {
        play.textContent = a.paused ? '\u25B6' : '\u23F8';
      }
    }
    const albumId = m && m.albumId != null ? String(m.albumId) : '';
    document.querySelectorAll('.ost-album-item[data-album-id]').forEach((it) => {
      const on = !!albumId && String(it.getAttribute('data-album-id')) === albumId;
      it.classList.toggle('is-playing', on);
      it.classList.toggle('is-paused', on && !!a && a.paused);
    });
    document.querySelectorAll('#mp-list .ost-tr-row').forEach((r) => {
      const on = r.getAttribute('data-key') === key;
      r.classList.toggle('playing', on);
      r.classList.toggle('is-paused', on && !!a && a.paused);
    });
    window.syncMusicFavs();
  };

  window.registerOstMeta = function (obj, cover) {
    if (cover) fallbackCover = cover;
    if (obj && typeof obj === 'object') Object.assign(meta, obj);
    window.syncMusicDeck();
  };

  const playKey = (key) => {
    if (typeof window.playBgmKey === 'function') window.playBgmKey(key);
    setTimeout(window.syncMusicDeck, 60);
  };

  window.playOstRow = function (row, ev) {
    if (ev && ev.target && ev.target.closest && ev.target.closest('.ost-credit-btn, .ost-tr-detail, .ost-fav-btn, .ost-dl-btn, a, button')) {
      return;
    }
    const key = row && row.getAttribute ? row.getAttribute('data-key') : '';
    if (!key) return;
    queue = domQueue();
    playKey(key);
  };
  window.playActiveAlbum = function () {
    queue = domQueue();
    if (queue.length) playKey(queue[0]);
  };
  window.toggleFavTrack = function (btn, ev) {
    if (ev && ev.stopPropagation) ev.stopPropagation();
    const k = btn && btn.getAttribute ? btn.getAttribute('data-key') : '';
    if (k) { toggleIn('aether_fav_tracks', k); window.syncMusicFavs(); }
  };
  window.toggleFavCurrentTrack = function () {
    const k = currentKey();
    if (k) { toggleIn('aether_fav_tracks', k); window.syncMusicFavs(); }
  };
  window.toggleFavAlbum = function (btn) {
    const id = btn && btn.getAttribute ? String(btn.getAttribute('data-album-id') || '') : '';
    if (id) { toggleIn('aether_fav_albums', id); window.syncMusicFavs(); }
  };
  window.getCurrentBgmKey = currentKey;
  window.scrollActiveAlbumIntoView = function () {
    const el = document.querySelector('.ost-album-item.on');
    if (el && el.scrollIntoView) el.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
  };

  const a = audio();
  if (a && !a.dataset.ostCompatBound) {
    a.dataset.ostCompatBound = '1';
    a.addEventListener('play', () => window.syncMusicDeck());
    a.addEventListener('pause', () => window.syncMusicDeck());
    a.addEventListener('ended', () => {
      try {
        if (a.loop || localStorage.getItem('aether_bgm_mode') === 'single') return;
      } catch (_) {}
      const k = currentKey();
      if (queue && queue.length) {
        const i = queue.indexOf(k);
        if (i >= 0) playKey(queue[(i + 1) % queue.length]);
      }
    });
  }
}

export function ensureOstHelpers(metaObj, fallbackCover) {
  if (typeof window.registerOstMeta !== 'function') {
    installFallbacks();
  }
  window.registerOstMeta(metaObj, fallbackCover);
}

export function syncDeck() {
  if (typeof window.syncMusicDeck === 'function') window.syncMusicDeck();
}
