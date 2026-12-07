(function () {
  var currentBgUrl = '';

  function applyBodyBg() {
    if (!currentBgUrl) return;
    var isLight = document.documentElement.dataset.theme === 'light';
    var veil = isLight
      ? 'linear-gradient(rgba(242,239,231,.91),rgba(242,239,231,.96))'
      : 'linear-gradient(rgba(11,15,23,.89),rgba(11,15,23,.96))';
    document.body.style.backgroundImage = veil + ',url(' + currentBgUrl + ')';
  }

  function setRandomBg() {
    var idx = Math.floor(Math.random() * 55) + 1;
    var pad = String(idx).padStart(3, '0');
    currentBgUrl = '/images/cg/cg-cut-' + pad + '.webp';
    applyBodyBg();
  }

  var mqDark = window.matchMedia ? window.matchMedia('(prefers-color-scheme: dark)') : null;

  function resolveTheme(mode) {
    if (mode === 'light' || mode === 'dark') return mode;
    return (mqDark && mqDark.matches) ? 'dark' : 'light';
  }

  function syncThemeUi() {
    var mode = localStorage.getItem('aether_theme') || 'auto';
    var eff = resolveTheme(mode);
    var root = document.documentElement;
    if (root.dataset.themeMode !== mode) root.dataset.themeMode = mode;
    if (root.dataset.theme !== eff) root.dataset.theme = eff;
    document.querySelectorAll('#theme-switch button[data-theme-opt], .mnav-theme button[data-theme-opt]').forEach(function (btn) {
      btn.classList.toggle('on', btn.getAttribute('data-theme-opt') === mode);
    });
    applyBodyBg();
  }

  // Guard against Blazor enhanced navigation DOM morphing stripping data-theme or body style
  if (typeof MutationObserver !== 'undefined') {
    new MutationObserver(function () {
      var mode = localStorage.getItem('aether_theme') || 'auto';
      var eff = resolveTheme(mode);
      var root = document.documentElement;
      if (root.dataset.theme !== eff || root.dataset.themeMode !== mode) {
        syncThemeUi();
      }
    }).observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme', 'data-theme-mode'] });

    if (document.body) {
      new MutationObserver(function () {
        if (currentBgUrl && !document.body.style.backgroundImage) {
          applyBodyBg();
        }
      }).observe(document.body, { attributes: true, attributeFilter: ['style'] });
    }
  }

  window.toggleMobileNav = function () {
    var drawer = document.getElementById('mobile-nav-drawer');
    var btn = document.getElementById('mnav-toggle');
    if (!drawer) return;
    var open = !drawer.classList.contains('open');
    drawer.classList.toggle('open', open);
    drawer.setAttribute('aria-hidden', open ? 'false' : 'true');
    if (btn) btn.setAttribute('aria-expanded', open ? 'true' : 'false');
  };

  window.closeMobileNav = function () {
    var drawer = document.getElementById('mobile-nav-drawer');
    var btn = document.getElementById('mnav-toggle');
    if (drawer) {
      drawer.classList.remove('open');
      drawer.setAttribute('aria-hidden', 'true');
    }
    if (btn) btn.setAttribute('aria-expanded', 'false');
  };

  window.toggleShowcaseMenu = function () {
    var menu = document.getElementById('sc-mobile-menu');
    var btn = document.getElementById('sc-menu-toggle');
    if (!menu) return;
    var open = !menu.classList.contains('open');
    menu.classList.toggle('open', open);
    menu.setAttribute('aria-hidden', open ? 'false' : 'true');
    if (btn) btn.setAttribute('aria-expanded', open ? 'true' : 'false');
  };

  window.closeShowcaseMenu = function () {
    var menu = document.getElementById('sc-mobile-menu');
    var btn = document.getElementById('sc-menu-toggle');
    if (menu) {
      menu.classList.remove('open');
      menu.setAttribute('aria-hidden', 'true');
    }
    if (btn) btn.setAttribute('aria-expanded', 'false');
  };

  window.setThemeMode = function (mode) {
    if (mode !== 'auto' && mode !== 'dark' && mode !== 'light') mode = 'auto';
    localStorage.setItem('aether_theme', mode);
    syncThemeUi();
  };

  if (mqDark && mqDark.addEventListener) {
    mqDark.addEventListener('change', function () {
      if ((localStorage.getItem('aether_theme') || 'auto') === 'auto') syncThemeUi();
    });
  }

  window.archiveInitBg = setRandomBg;
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', function () { setRandomBg(); syncThemeUi(); });
  } else {
    setRandomBg();
    syncThemeUi();
  }

  // Multi-row Modifier Filters
  window.toggleModFilter = function (btn) {
    var key = btn.getAttribute('data-key');
    var wasOn = btn.classList.contains('on');
    document.querySelectorAll('#mod-filter-table .ft-btn[data-key="' + key + '"]').forEach(function (b) {
      b.classList.remove('on');
    });
    if (!wasOn) btn.classList.add('on');
    var resetBtn = document.getElementById('ft-reset');
    if (resetBtn) {
      var anyOn = document.querySelectorAll('#mod-filter-table .ft-btn[data-key].on').length > 0;
      resetBtn.classList.toggle('on', !anyOn);
    }
    applyModFilters();
  };

  window.resetModifierFilters = function () {
    document.querySelectorAll('#mod-filter-table .ft-btn[data-key]').forEach(function (b) {
      b.classList.remove('on');
    });
    var resetBtn = document.getElementById('ft-reset');
    if (resetBtn) resetBtn.classList.add('on');
    var qEl = document.getElementById('q');
    if (qEl) qEl.value = '';
    applyModFilters();
  };

  window.applyModFilters = function () {
    var active = {};
    document.querySelectorAll('#mod-filter-table .ft-btn[data-key].on').forEach(function (b) {
      active[b.getAttribute('data-key')] = b.getAttribute('data-val');
    });
    var qEl = document.getElementById('q');
    var q = qEl ? qEl.value.trim().toLowerCase() : '';
    var count = 0;
    document.querySelectorAll('#modifier-grid .card').forEach(function (card) {
      var ok = true;
      for (var k in active) {
        if (card.getAttribute('data-' + k) !== active[k]) { ok = false; break; }
      }
      if (ok && q) {
        var s = (card.getAttribute('data-search') || '').toLowerCase();
        if (s.indexOf(q) === -1) ok = false;
      }
      card.style.display = ok ? '' : 'none';
      if (ok) count++;
    });
    var cntEl = document.getElementById('count');
    if (cntEl) cntEl.textContent = '共 ' + count + ' 名修正者';
  };

  // Client-side tab switching for multi-panel pages + top-nav dropdown sync
  function syncNavDropdownHighlight(activeId) {
    var curPath = location.pathname.replace(/\/+$/, '').replace(/\.html$/i, '') || '/';
    document.querySelectorAll('.nav-dd-menu a').forEach(function (a) {
      var href = a.getAttribute('href') || '';
      var parts = href.split('#');
      var match = (parts[0] === curPath && parts[1] === activeId);
      a.classList.toggle('on', match);
    });
  }

  window.archiveTab = function (id, el) {
    document.querySelectorAll('.panel').forEach(function (p) { p.classList.remove('on'); });
    var target = document.getElementById(id);
    if (target) target.classList.add('on');
    document.querySelectorAll('.side a').forEach(function (a) { a.classList.remove('on'); });
    if (el) el.classList.add('on');
    syncNavDropdownHighlight(id);
    if (history.replaceState) {
      history.replaceState(null, '', '#' + id);
    }
    initPagination();
  };

  function syncTabFromHash() {
    var panels = document.querySelectorAll('.panel[id]');
    if (!panels || panels.length === 0) {
      syncNavDropdownHighlight('');
      return;
    }
    var raw = location.hash ? location.hash.slice(1) : '';
    var id = raw;
    try { id = decodeURIComponent(raw); } catch (e) {}
    var target = id ? document.getElementById(id) : null;
    if (!target || !target.classList.contains('panel')) {
      target = panels[0];
      id = target.id;
    }
    panels.forEach(function (p) { p.classList.remove('on'); });
    target.classList.add('on');
    syncNavDropdownHighlight(id);
    initPagination();
  }

  window.navTabClick = function (route, id, el) {
    if (el && el.blur) el.blur();
    var curPath = location.pathname.replace(/\/+$/, '').replace(/\.html$/i, '') || '/';
    if (curPath === route) {
      archiveTab(id);
      return false;
    }
    return true;
  };

  window.addEventListener('hashchange', syncTabFromHash);

  // Lightbox modal
  window.openLightbox = function (src, title) {
    var lb = document.getElementById('archive-lightbox');
    if (!lb) return;
    document.getElementById('lb-img').src = src;
    document.getElementById('lb-title').textContent = title || '';
    var dl = document.getElementById('lb-dl');
    dl.href = src;
    lb.classList.add('open');
  };

  window.closeLightbox = function () {
    var lb = document.getElementById('archive-lightbox');
    if (lb) lb.classList.remove('open');
  };

  // Global search modal
  var searchTimer = null;
  window.openGlobalSearch = function () {
    var modal = document.getElementById('gsearch-modal');
    if (!modal) return;
    modal.classList.add('open');
    var inp = document.getElementById('gsearch-input');
    if (inp) {
      inp.focus();
      inp.select();
    }
  };

  window.closeGlobalSearch = function () {
    var modal = document.getElementById('gsearch-modal');
    if (modal) modal.classList.remove('open');
  };

  window.runGlobalSearch = function (val) {
    clearTimeout(searchTimer);
    var box = document.getElementById('gsearch-results');
    if (!val || !val.trim()) {
      box.innerHTML = '<div class="gsearch-empty">检索档案 / 输入角色、章节、皮肤、权钥、刻印或设定关键词…</div>';
      return;
    }
    searchTimer = setTimeout(function () {
      fetch('/api/search?q=' + encodeURIComponent(val.trim()))
        .then(function (r) { return r.json(); })
        .then(function (items) {
          if (!items || items.length === 0) {
            box.innerHTML = '<div class="gsearch-empty">未找到匹配结果</div>';
            return;
          }
          box.innerHTML = items.map(function (it) {
            var img = it.image ? '<img src="' + it.image + '" alt="">' : '';
            return '<a class="gsearch-item" href="' + it.url + '" onclick="closeGlobalSearch()">' +
              img +
              '<div style="flex:1;min-width:0"><div style="font-weight:700">' + it.title + '</div>' +
              '<div style="font-size:12.5px;color:var(--muted);white-space:nowrap;overflow:hidden;text-overflow:ellipsis">' + it.subtitle + '</div></div>' +
              '<span class="gsearch-cat">' + it.category + '</span></a>';
          }).join('');
        });
    }, 120);
  };

  document.addEventListener('keydown', function (e) {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
      e.preventDefault();
      openGlobalSearch();
    } else if (e.key === 'Escape') {
      closeGlobalSearch();
      closeLightbox();
      closeMobileNav();
      closeShowcaseMenu();
      if (window.closePvModal) window.closePvModal();
    }
  });

  // Delegate image clicks on gallery/wpgrid/portrait for Lightbox
  document.addEventListener('click', function (e) {
    var img = e.target.closest('.wpgrid img, .gallery img, .skin-show img, .hero .portrait, .char-splash .portrait, .ag-portrait, .ag-keyfrom-img, .keyfrom-art-img, .ag-weapon-img, .functor-art-img, .wm-art-img');
    if (img) {
      var link = img.closest('a');
      if (link) e.preventDefault();
      openLightbox(img.getAttribute('src'), img.getAttribute('alt') || '');
    }
  });

  // Tribute counter
  window.sendTribute = function (slug) {
    fetch('/api/tribute/' + encodeURIComponent(slug), { method: 'POST' })
      .then(function (r) { return r.json(); })
      .then(function (d) {
        var el = document.getElementById('tribute-cnt');
        if (el && typeof d.count === 'number') el.textContent = d.count;
      });
  };

  // Global BGM Player
  var bgmTracks = [];
  var bgmIndex = 0;
  var bgmMode = (function () {
    try {
      var m = localStorage.getItem('aether_bgm_mode');
      return (m === 'single' || m === 'shuffle') ? m : 'order';
    } catch (_) { return 'order'; }
  })();
  var activeMusicCat = 'all';
  var bgmQueueKeys = null;
  var bgmLoadPromise = null;
  var ostMetaMap = Object.create(null);
  var defaultOstCover = '/images/music-covers/icon_cd_6.webp';

  function readFavList(storageKey) {
    try {
      var raw = localStorage.getItem(storageKey);
      var arr = raw ? JSON.parse(raw) : [];
      return Array.isArray(arr) ? arr.map(String) : [];
    } catch (_) { return []; }
  }

  function writeFavList(storageKey, arr) {
    try { localStorage.setItem(storageKey, JSON.stringify(arr)); } catch (_) {}
  }

  window.registerOstMeta = function (metaObj, fallbackCover) {
    if (fallbackCover) defaultOstCover = fallbackCover;
    if (metaObj && typeof metaObj === 'object') {
      for (var k in metaObj) {
        if (Object.prototype.hasOwnProperty.call(metaObj, k)) {
          ostMetaMap[k] = metaObj[k];
        }
      }
    }
    syncMusicDeck();
  };

  window.syncMusicFavs = function () {
    var favTracks = new Set(readFavList('aether_fav_tracks'));
    var favAlbums = new Set(readFavList('aether_fav_albums'));

    document.querySelectorAll('.ost-fav-btn[data-key]').forEach(function (btn) {
      var k = btn.getAttribute('data-key');
      var on = favTracks.has(k);
      btn.classList.toggle('on', on);
      btn.setAttribute('aria-pressed', on ? 'true' : 'false');
    });

    var t = bgmTracks[bgmIndex];
    var nowFav = document.getElementById('mp-now-fav');
    if (nowFav) {
      var isFav = !!(t && favTracks.has(t.key));
      nowFav.classList.toggle('on', isFav);
      nowFav.setAttribute('aria-pressed', isFav ? 'true' : 'false');
    }

    var albBtn = document.getElementById('ost-fav-album-btn');
    if (albBtn) {
      var aid = String(albBtn.getAttribute('data-album-id') || '');
      var aOn = favAlbums.has(aid);
      albBtn.classList.toggle('on', aOn);
      albBtn.textContent = aOn ? '🔖 已收藏专辑' : '♡ 收藏专辑';
    }

    document.querySelectorAll('.ost-album-item[data-album-id]').forEach(function (item) {
      var aid = String(item.getAttribute('data-album-id') || '');
      item.classList.toggle('is-fav', favAlbums.has(aid));
    });
  };

  window.toggleFavTrack = function (btn, ev) {
    if (ev && ev.stopPropagation) ev.stopPropagation();
    var k = btn && btn.getAttribute ? btn.getAttribute('data-key') : '';
    if (!k) return;
    var list = readFavList('aether_fav_tracks');
    var idx = list.indexOf(k);
    if (idx >= 0) list.splice(idx, 1);
    else list.push(k);
    writeFavList('aether_fav_tracks', list);
    window.syncMusicFavs();
  };

  window.toggleFavCurrentTrack = function () {
    var t = bgmTracks[bgmIndex];
    if (!t) return;
    var list = readFavList('aether_fav_tracks');
    var idx = list.indexOf(t.key);
    if (idx >= 0) list.splice(idx, 1);
    else list.push(t.key);
    writeFavList('aether_fav_tracks', list);
    window.syncMusicFavs();
  };

  window.toggleFavAlbum = function (btn) {
    var aid = btn && btn.getAttribute ? String(btn.getAttribute('data-album-id') || '') : '';
    if (!aid) return;
    var list = readFavList('aether_fav_albums');
    var idx = list.indexOf(aid);
    if (idx >= 0) list.splice(idx, 1);
    else list.push(aid);
    writeFavList('aether_fav_albums', list);
    window.syncMusicFavs();
  };

  function collectDomAlbumQueue() {
    var keys = [];
    document.querySelectorAll('#mp-list .ost-tr-row.playable[data-key]').forEach(function (row) {
      var k = row.getAttribute('data-key');
      if (k) keys.push(k);
    });
    return keys;
  }

  window.playOstRow = function (row, ev) {
    if (ev && ev.target && ev.target.closest && ev.target.closest('.ost-credit-btn, .ost-tr-detail, .ost-fav-btn, .ost-dl-btn, a, button')) {
      return;
    }
    if (!row || !row.getAttribute) return;
    var key = row.getAttribute('data-key');
    if (!key) return;
    var keys = collectDomAlbumQueue();
    if (keys.length) bgmQueueKeys = keys;
    window.playBgmKey(key);
  };

  window.playActiveAlbum = function () {
    var keys = collectDomAlbumQueue();
    if (!keys.length) return;
    bgmQueueKeys = keys;
    window.playBgmKey(keys[0]);
  };

  window.getCurrentBgmKey = function () {
    var t = bgmTracks[bgmIndex];
    return t ? t.key : '';
  };

  window.scrollActiveAlbumIntoView = function () {
    var el = document.querySelector('.ost-album-item.on');
    if (el && el.scrollIntoView) el.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
  };

  function fmtTime(sec) {
    if (!sec || isNaN(sec)) return '00:00';
    var m = Math.floor(sec / 60), s = Math.floor(sec % 60);
    return String(m).padStart(2, '0') + ':' + String(s).padStart(2, '0');
  }

  function updateTopPlayerVisibility() {
    var player = document.getElementById('player');
    if (!player || bgmTracks.length === 0) return;
    var path = location.pathname.replace(/\/+$/, '');
    player.style.display = (path === '/music') ? 'none' : 'flex';
  }

  function syncBgmModeUi() {
    var audio = document.getElementById('bgm-audio');
    if (audio) audio.loop = (bgmMode === 'single');
    var btn = document.getElementById('mp-mode');
    if (!btn) return;
    if (bgmMode === 'single') {
      btn.textContent = '↺ 单曲';
      btn.title = '当前：单曲循环（点击切换随机播放）';
      btn.classList.add('is-active');
    } else if (bgmMode === 'shuffle') {
      btn.textContent = '⇄ 随机';
      btn.title = '当前：随机播放（点击切换列表循环）';
      btn.classList.add('is-active');
    } else {
      btn.textContent = '↻ 顺序';
      btn.title = '当前：列表循环（点击切换单曲循环）';
      btn.classList.remove('is-active');
    }
  }

  function syncMusicDeck() {
    updateTopPlayerVisibility();
    syncBgmModeUi();
    var t = bgmTracks[bgmIndex];
    var audio = document.getElementById('bgm-audio');
    var masterState = document.getElementById('bgm-state');
    var masterBtn = document.getElementById('bgm-master-btn');
    var dock = document.getElementById('ost-dock') || document.querySelector('.ost-dock');
    var mpEyebrow = document.getElementById('mp-eyebrow');
    if (audio) {
      var playing = !audio.paused;
      if (dock) dock.classList.toggle('is-playing', playing);
      if (masterState) masterState.textContent = audio.paused ? '关' : '开';
      if (masterBtn) {
        masterBtn.style.borderColor = audio.paused ? 'var(--line)' : 'var(--gold)';
        masterBtn.setAttribute('aria-pressed', audio.paused ? 'false' : 'true');
      }
    }
    if (!t || !audio) {
      window.syncMusicFavs();
      return;
    }
    var meta = ostMetaMap[t.key] || null;
    var mpTitle = document.getElementById('mp-title');
    var mpCat = document.getElementById('mp-cat');
    var mpCover = document.getElementById('mp-cover');
    var mpDl = document.getElementById('mp-dl');
    var mpPlay = document.getElementById('mp-play');
    var mpVol = document.getElementById('mp-vol');
    var disc = document.getElementById('jb-disc');
    var miniDisc = document.getElementById('jb-mini-disc');
    var setBtn = document.getElementById('jb-set-bgm');
    if (mpEyebrow) mpEyebrow.textContent = 'ORIGINAL SOUNDTRACK · TRACK ' + String(bgmIndex + 1).padStart(3, '0');
    if (mpTitle) mpTitle.textContent = t.title;
    if (mpCat) {
      var sub = [];
      if (meta && meta.author) sub.push(meta.author);
      else if (t.category) sub.push(t.category);
      if (meta && meta.albumName) sub.push(meta.albumName);
      mpCat.textContent = sub.join(' · ') || t.key;
    }
    if (mpCover) {
      var targetCover = (meta && meta.cover) ? ('/' + meta.cover.replace(/^\/+/, '')) : defaultOstCover;
      if (mpCover.getAttribute('src') !== targetCover) mpCover.src = targetCover;
    }
    if (mpDl) mpDl.href = '/' + t.file;
    if (mpPlay) {
      if (mpPlay.dataset && mpPlay.dataset.svgPlay === '1') {
        mpPlay.classList.toggle('is-playing', !audio.paused);
        mpPlay.setAttribute('aria-pressed', !audio.paused ? 'true' : 'false');
      } else {
        mpPlay.textContent = audio.paused ? '▶' : '⏸';
      }
    }
    if (mpVol) mpVol.value = String(audio.volume);
    if (disc) disc.classList.toggle('spinning', !audio.paused);
    if (miniDisc) miniDisc.classList.toggle('spinning', !audio.paused);
    if (setBtn) {
      var saved = localStorage.getItem('aether_default_bgm');
      setBtn.textContent = (saved === t.key) ? '✓ 已设为背景音乐' : '设为背景音乐';
      setBtn.classList.toggle('is-default', saved === t.key);
    }

    var curAlbumId = meta && meta.albumId != null ? String(meta.albumId) : '';
    document.querySelectorAll('.ost-album-item[data-album-id]').forEach(function (item) {
      var isAlbPlaying = curAlbumId && String(item.getAttribute('data-album-id')) === curAlbumId;
      item.classList.toggle('is-playing', !!isAlbPlaying);
      item.classList.toggle('is-paused', !!isAlbPlaying && audio.paused);
    });

    document.querySelectorAll('#mp-list .music-row, #mp-list .jb-track-row, #mp-list .ost-tr-row').forEach(function (row) {
      var isCur = row.getAttribute('data-key') === t.key;
      row.classList.toggle('playing', isCur);
      row.classList.toggle('is-paused', isCur && audio.paused);
      var rp = row.querySelector('.mr-play');
      if (rp && row.classList.contains('playable')) rp.textContent = isCur && !audio.paused ? '♫' : '▶';
    });
    window.syncMusicFavs();
  }
  window.syncMusicDeck = syncMusicDeck;

  window.setDefaultBgm = function () {
    var t = bgmTracks[bgmIndex];
    if (!t) return;
    localStorage.setItem('aether_default_bgm', t.key);
    syncMusicDeck();
  };

  function bindBgmAudioEvents(audio) {
    if (!audio) return;
    audio.loop = (bgmMode === 'single');
    if (audio.dataset.bound === '1') return;
    audio.dataset.bound = '1';
    audio.addEventListener('play', function () {
      var btn = document.getElementById('pplay');
      if (btn) btn.textContent = '⏸';
      syncMusicDeck();
    });
    audio.addEventListener('pause', function () {
      var btn = document.getElementById('pplay');
      if (btn) btn.textContent = '▶';
      syncMusicDeck();
    });
    audio.addEventListener('loadedmetadata', function () {
      var dur = document.getElementById('mp-dur');
      if (dur && audio.duration) dur.textContent = fmtTime(audio.duration);
    });
    audio.addEventListener('timeupdate', function () {
      var tm = document.getElementById('ptime');
      var cur = document.getElementById('mp-cur');
      var dur = document.getElementById('mp-dur');
      var fill = document.getElementById('mp-fill');
      if (tm) tm.textContent = fmtTime(audio.currentTime);
      if (cur) cur.textContent = fmtTime(audio.currentTime);
      if (dur && audio.duration) dur.textContent = fmtTime(audio.duration);
      if (fill && audio.duration) fill.style.width = (audio.currentTime / audio.duration * 100) + '%';
    });
    audio.addEventListener('ended', function () {
      if (bgmMode === 'single') {
        audio.currentTime = 0;
        var p = audio.play();
        if (p && typeof p.catch === 'function') p.catch(function () {});
      } else {
        window.nextBgm();
      }
    });
    audio.addEventListener('error', function () { syncMusicDeck(); });
  }

  function ensureBgmTracks() {
    if (bgmTracks.length > 0) return Promise.resolve(bgmTracks);
    if (bgmLoadPromise) return bgmLoadPromise;
    bgmLoadPromise = fetch('/api/bgm')
      .then(function (r) { return r.json(); })
      .then(function (list) {
        if (!list || list.length === 0) return [];
        bgmTracks = list;
        var savedKey = localStorage.getItem('aether_default_bgm');
        var startIdx = 0;
        if (savedKey) {
          for (var k = 0; k < list.length; k++) {
            if (list[k].key === savedKey) { startIdx = k; break; }
          }
        }
        bgmIndex = startIdx;
        var audio = document.getElementById('bgm-audio');
        if (audio) {
          if (!audio.dataset.volInit) {
            audio.volume = 0.8;
            audio.dataset.volInit = '1';
          }
          if (!audio.getAttribute('src') && !audio.currentSrc) {
            audio.src = '/' + list[startIdx].file;
          }
        }
        syncMusicDeck();
        return bgmTracks;
      })
      .catch(function () {
        bgmLoadPromise = null;
        return [];
      });
    return bgmLoadPromise;
  }

  function initBgmPlayer() {
    var audio = document.getElementById('bgm-audio');
    if (!audio) return;
    bindBgmAudioEvents(audio);
    if (bgmTracks.length === 0) {
      ensureBgmTracks();
    } else {
      if (!audio.getAttribute('src') && !audio.currentSrc && bgmTracks[bgmIndex]) {
        audio.src = '/' + bgmTracks[bgmIndex].file;
      }
      syncMusicDeck();
    }
  }

  window.toggleBgm = function () {
    var audio = document.getElementById('bgm-audio');
    if (!audio) return;
    bindBgmAudioEvents(audio);
    if (!audio.paused) {
      audio.pause();
      syncMusicDeck();
      return;
    }
    function startPlayback() {
      var t = bgmTracks[bgmIndex];
      if (!audio.getAttribute('src') && t && t.file) {
        audio.src = '/' + t.file;
      }
      if (!audio.getAttribute('src')) return;
      var p = audio.play();
      if (p && typeof p.then === 'function') {
        p.then(function () { syncMusicDeck(); }).catch(function () { syncMusicDeck(); });
      }
      syncMusicDeck();
    }
    if (bgmTracks.length > 0) {
      startPlayback();
    } else {
      ensureBgmTracks().then(startPlayback);
    }
  };

  window.selectBgm = function (idx) {
    bgmIndex = Number(idx) || 0;
    var t = bgmTracks[bgmIndex];
    var audio = document.getElementById('bgm-audio');
    var sel = document.getElementById('pselect');
    if (!t || !audio) return;
    if (sel) sel.value = String(bgmIndex);
    audio.src = '/' + t.file;
    audio.play();
    syncMusicDeck();
  };

  window.prevBgm = function () {
    if (!bgmTracks.length) return;
    var cur = bgmTracks[bgmIndex];
    if (cur && Array.isArray(bgmQueueKeys) && bgmQueueKeys.length > 0) {
      var qi = bgmQueueKeys.indexOf(cur.key);
      if (qi >= 0) {
        window.playBgmKey(bgmQueueKeys[(qi - 1 + bgmQueueKeys.length) % bgmQueueKeys.length]);
        return;
      }
    }
    selectBgm((bgmIndex - 1 + bgmTracks.length) % bgmTracks.length);
  };

  window.nextBgm = function () {
    if (!bgmTracks.length) return;
    var cur = bgmTracks[bgmIndex];
    if (cur && Array.isArray(bgmQueueKeys) && bgmQueueKeys.length > 0) {
      var qi = bgmQueueKeys.indexOf(cur.key);
      if (qi >= 0) {
        var nextKey = (bgmMode === 'shuffle')
          ? bgmQueueKeys[Math.floor(Math.random() * bgmQueueKeys.length)]
          : bgmQueueKeys[(qi + 1) % bgmQueueKeys.length];
        window.playBgmKey(nextKey);
        return;
      }
    }
    if (bgmMode === 'shuffle') {
      selectBgm(Math.floor(Math.random() * bgmTracks.length));
    } else {
      selectBgm((bgmIndex + 1) % bgmTracks.length);
    }
  };

  window.toggleBgmMode = function () {
    bgmMode = (bgmMode === 'order') ? 'single' : (bgmMode === 'single' ? 'shuffle' : 'order');
    try { localStorage.setItem('aether_bgm_mode', bgmMode); } catch (_) {}
    syncBgmModeUi();
  };

  window.setBgmVolume = function (val) {
    var audio = document.getElementById('bgm-audio');
    if (audio) audio.volume = Number(val);
  };

  window.seekBgm = function (e) {
    var bar = e.currentTarget;
    var audio = document.getElementById('bgm-audio');
    if (!bar || !audio || !audio.duration) return;
    var rect = bar.getBoundingClientRect();
    var ratio = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width));
    audio.currentTime = ratio * audio.duration;
  };

  window.playBgmKey = function (key) {
    for (var i = 0; i < bgmTracks.length; i++) {
      if (bgmTracks[i].key === key) {
        selectBgm(i);
        return;
      }
    }
  };

  window.filterMusicCat = function (cat, btn) {
    activeMusicCat = cat;
    document.querySelectorAll('.music-toolbar .filters button').forEach(function (b) { b.classList.remove('on'); });
    if (btn) btn.classList.add('on');
    filterMusicList();
  };

  window.filterMusicList = function () {
    var qEl = document.getElementById('mp-search');
    var q = qEl ? qEl.value.trim().toLowerCase() : '';
    document.querySelectorAll('#mp-list .music-row').forEach(function (row) {
      var cat = row.getAttribute('data-cat') || '';
      var title = (row.getAttribute('data-title') || '').toLowerCase();
      var ok = (activeMusicCat === 'all' || cat === activeMusicCat) && (!q || title.indexOf(q) !== -1);
      row.style.display = ok ? '' : 'none';
    });
  };

  window.openPvModal = function () {
    var modal = document.getElementById('pv-modal');
    var video = document.getElementById('pv-video');
    if (!modal || !video) return;
    var bgm = document.getElementById('bgm-audio');
    if (bgm && !bgm.paused) bgm.pause();
    var bgVid = document.querySelector('.sc-bg-video');
    if (bgVid && !bgVid.paused) bgVid.pause();
    if (!video.getAttribute('src') && video.dataset && video.dataset.src) {
      video.src = video.dataset.src;
    }
    modal.classList.add('open');
    var p = video.play();
    if (p && typeof p.catch === 'function') p.catch(function () {});
  };

  window.closePvModal = function () {
    var modal = document.getElementById('pv-modal');
    var video = document.getElementById('pv-video');
    if (video) video.pause();
    if (modal) modal.classList.remove('open');
    var bgVid = document.querySelector('.sc-bg-video');
    if (bgVid && bgVid.paused) {
      var bp = bgVid.play();
      if (bp && typeof bp.catch === 'function') bp.catch(function () {});
    }
  };

  function updateShowcaseCounters() {
    var launchEl = document.getElementById('sc-launch-days');
    var compEl = document.getElementById('sc-companion-days');
    if (!launchEl && !compEl) return;
    var nowUtc8 = Date.now() + 8 * 3600 * 1000;
    var d = new Date(nowUtc8);
    var todayUtc = Date.UTC(d.getUTCFullYear(), d.getUTCMonth(), d.getUTCDate());
    var dayMs = 86400000;
    if (launchEl) {
      var launchDays = Math.max(1, Math.floor((todayUtc - Date.UTC(2022, 3, 22)) / dayMs) + 1);
      launchEl.textContent = String(launchDays);
    }
    if (compEl) {
      var compDays = Math.max(1, Math.floor((todayUtc - Date.UTC(2026, 8, 17)) / dayMs) + 1);
      compEl.textContent = String(compDays);
    }
  }

  window.agAuthGet = async function (url) {
    var res = await fetch(url, { credentials: 'same-origin' });
    var data = await res.json().catch(function () { return {}; });
    return { ok: res.ok, status: res.status, data: data };
  };

  window.agAuthPost = async function (url, payload) {
    var res = await fetch(url, {
      method: 'POST',
      credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload || {})
    });
    var data = await res.json().catch(function () { return {}; });
    return { ok: res.ok, status: res.status, data: data };
  };

  window.closeNavUserMenu = function () {
    document.querySelectorAll('.nav-user-menu.open').forEach(function (menu) {
      menu.classList.remove('open');
      var btn = menu.querySelector('.nav-user-pill');
      var dd = menu.querySelector('.nav-user-dropdown');
      if (btn) btn.setAttribute('aria-expanded', 'false');
      if (dd) dd.hidden = true;
    });
  };

  window.toggleNavUserMenu = function (btn) {
    var menu = btn && btn.closest('.nav-user-menu');
    if (!menu) return;
    var dd = menu.querySelector('.nav-user-dropdown');
    var willOpen = !menu.classList.contains('open');
    window.closeNavUserMenu();
    if (willOpen) {
      menu.classList.add('open');
      btn.setAttribute('aria-expanded', 'true');
      if (dd) dd.hidden = false;
    }
  };

  window.navLogout = async function () {
    window.closeNavUserMenu();
    try {
      await window.agAuthPost('/api/auth/logout', {});
    } catch (_) {}
    await window.refreshNavAuth();
    if (location.pathname === '/profile') {
      location.href = '/home';
    }
  };

  if (!window.__agNavMenuBound) {
    window.__agNavMenuBound = true;
    document.addEventListener('click', function (e) {
      if (!e.target.closest || !e.target.closest('.nav-user-menu')) {
        window.closeNavUserMenu();
      }
    });
    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape') {
        window.closeNavUserMenu();
      }
    });

    var lastActivityAt = Date.now();
    var touchActivity = function () { lastActivityAt = Date.now(); };
    ['pointerdown', 'keydown', 'scroll', 'touchstart'].forEach(function (evt) {
      document.addEventListener(evt, touchActivity, { passive: true });
    });
    setInterval(function () {
      if (Date.now() - lastActivityAt >= 30 * 60 * 1000 && document.querySelector('#nav-auth-slot .nav-user-menu')) {
        window.refreshNavAuth();
      }
    }, 60 * 1000);
  }

  window.refreshNavAuth = async function () {
    var slot = document.getElementById('nav-auth-slot');
    if (!slot) return;
    try {
      var res = await window.agAuthGet('/api/auth/me');
      if (!res.ok || !res.data) return;
      slot.textContent = '';
      if (res.data.authenticated && res.data.user) {
        var u = res.data.user;
        var displayName = u.username || '管理员';

        var menu = document.createElement('div');
        menu.className = 'nav-user-menu';

        var btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'nav-user-pill';
        btn.setAttribute('aria-haspopup', 'true');
        btn.setAttribute('aria-expanded', 'false');
        btn.title = '账号菜单';
        btn.onclick = function () { window.toggleNavUserMenu(btn); };

        if (u.avatar) {
          var img = document.createElement('img');
          img.src = '/' + String(u.avatar).replace(/^\/+/, '');
          img.alt = '';
          btn.appendChild(img);
        }
        var sp = document.createElement('span');
        sp.textContent = displayName;
        btn.appendChild(sp);

        var caret = document.createElement('span');
        caret.className = 'nav-user-caret';
        caret.setAttribute('aria-hidden', 'true');
        caret.textContent = '▾';
        btn.appendChild(caret);

        var dd = document.createElement('div');
        dd.className = 'nav-user-dropdown';
        dd.setAttribute('role', 'menu');
        dd.hidden = true;

        var head = document.createElement('div');
        head.className = 'nav-user-dd-head';
        head.textContent = displayName;
        dd.appendChild(head);

        var profileLink = document.createElement('a');
        profileLink.href = '/profile';
        profileLink.className = 'nav-user-dd-item';
        profileLink.setAttribute('role', 'menuitem');
        profileLink.textContent = '个人中心';
        profileLink.onclick = function () { window.closeNavUserMenu(); };
        dd.appendChild(profileLink);

        var ssoLink = document.createElement('a');
        ssoLink.href = 'https://auth.1x2y.uk/';
        ssoLink.className = 'nav-user-dd-item';
        ssoLink.setAttribute('role', 'menuitem');
        ssoLink.target = '_blank';
        ssoLink.rel = 'noopener';
        ssoLink.textContent = '统一账号中心';
        ssoLink.onclick = function () { window.closeNavUserMenu(); };
        dd.appendChild(ssoLink);

        var sep = document.createElement('div');
        sep.className = 'nav-user-dd-sep';
        sep.setAttribute('role', 'separator');
        dd.appendChild(sep);

        var logoutBtn = document.createElement('button');
        logoutBtn.type = 'button';
        logoutBtn.className = 'nav-user-dd-item danger';
        logoutBtn.setAttribute('role', 'menuitem');
        logoutBtn.textContent = '退出登录';
        logoutBtn.onclick = function () { window.navLogout(); };
        dd.appendChild(logoutBtn);

        menu.appendChild(btn);
        menu.appendChild(dd);
        slot.appendChild(menu);
      } else {
        var loginLink = document.createElement('a');
        loginLink.href = '/auth';
        loginLink.setAttribute('data-enhance-nav', 'false');
        loginLink.className = 'nav-auth-btn';
        loginLink.textContent = '登录';
        slot.appendChild(loginLink);
      }
    } catch (_) {}
  };

  // Universal lightweight pagination for data-paginate="<size>" containers
  function getPaginateItems(container) {
    if (container.tagName === 'TABLE') {
      return Array.from(container.querySelectorAll('tr:not(.hd)'));
    }
    return Array.from(container.children);
  }

  function renderPagination(container, reqPage, shouldScroll) {
    if (!container || !container.dataset || !container.dataset.paginate) return;
    var pageSize = parseInt(container.dataset.paginate, 10) || 24;
    var allItems = getPaginateItems(container);
    var visible = allItems.filter(function (el) { return el.dataset.filterHidden !== '1'; });
    var total = visible.length;
    var totalPages = Math.max(1, Math.ceil(total / pageSize));
    var page = Math.max(1, Math.min(reqPage || 1, totalPages));
    container.dataset.curPage = String(page);

    var start = (page - 1) * pageSize;
    var end = start + pageSize;
    var visIdx = 0;
    allItems.forEach(function (el) {
      if (el.dataset.filterHidden === '1') {
        el.classList.add('pg-hidden');
        return;
      }
      var show = visIdx >= start && visIdx < end;
      el.classList.toggle('pg-hidden', !show);
      visIdx++;
    });

    var existingBar = (container.nextElementSibling && container.nextElementSibling.classList.contains('pager-bar'))
      ? container.nextElementSibling
      : null;

    if (totalPages <= 1) {
      if (existingBar) existingBar.remove();
      return;
    }

    var bar = existingBar || document.createElement('div');
    bar.className = 'pager-bar';
    bar.setAttribute('aria-label', '分页导航');
    bar.textContent = '';

    function addBtn(label, targetPage, disabled, isActive) {
      var b = document.createElement('button');
      b.type = 'button';
      b.className = 'pg-btn' + (isActive ? ' on' : '');
      b.textContent = label;
      if (disabled) b.disabled = true;
      else b.addEventListener('click', function () { renderPagination(container, targetPage, true); });
      bar.appendChild(b);
    }

    addBtn('‹ 上一页', page - 1, page <= 1, false);

    var pages = [];
    for (var p = 1; p <= totalPages; p++) {
      if (p === 1 || p === totalPages || Math.abs(p - page) <= 2) {
        pages.push(p);
      } else if (pages[pages.length - 1] !== '...') {
        pages.push('...');
      }
    }
    pages.forEach(function (item) {
      if (item === '...') {
        var sp = document.createElement('span');
        sp.className = 'pg-ellipsis';
        sp.textContent = '…';
        bar.appendChild(sp);
      } else {
        addBtn(String(item), item, false, item === page);
      }
    });

    addBtn('下一页 ›', page + 1, page >= totalPages, false);

    var info = document.createElement('span');
    info.className = 'pg-info';
    info.textContent = '第 ' + page + ' / ' + totalPages + ' 页 · 共 ' + total + ' 项';
    bar.appendChild(info);

    if (!existingBar) container.insertAdjacentElement('afterend', bar);

    if (shouldScroll) {
      var top = container.getBoundingClientRect().top + window.scrollY - 84;
      window.scrollTo({ top: Math.max(0, top), behavior: 'smooth' });
    }
    if (window.agInitWeaponThumbs) window.agInitWeaponThumbs();
  }

  var w3dPromise = null;
  function loadWeapon3DMod() {
    if (!w3dPromise) w3dPromise = import('/js/weapon3d.js?v=2');
    return w3dPromise;
  }
  window.agInitWeaponThumbs = function () {
    if (!document.querySelector('[data-w3d-thumb]')) return Promise.resolve();
    return loadWeapon3DMod().then(function (m) { m.initWeapon3DThumbs(); });
  };
  window.agMountWeapon3D = function (id, url) {
    return loadWeapon3DMod().then(function (m) { m.mountWeapon3D(id, url); });
  };
  window.agUnmountWeapon3D = function (id) {
    if (!w3dPromise) return Promise.resolve();
    return w3dPromise.then(function (m) { m.unmountWeapon3D(id); });
  };
  window.openWeapon3DModal = function (url, title) {
    return loadWeapon3DMod().then(function (m) { m.openWeapon3DModal(url, title); });
  };
  window.closeWeapon3DModal = function () {
    if (!w3dPromise) return;
    w3dPromise.then(function (m) { m.closeWeapon3DModal(); });
  };

  window.openVideoModal = function (src, title) {
    var modal = document.getElementById('video-modal');
    var player = document.getElementById('video-modal-player');
    var titleEl = document.getElementById('video-modal-title');
    var dl = document.getElementById('video-modal-dl');
    if (!modal || !player || !src) return;
    var bgm = document.getElementById('bgm-audio');
    if (bgm && !bgm.paused) bgm.pause();
    if (titleEl) titleEl.textContent = title || '影像播放';
    if (dl) dl.href = src;
    player.src = src;
    modal.classList.add('open');
    var p = player.play();
    if (p && typeof p.catch === 'function') p.catch(function () {});
  };

  window.openVideoEl = function (el) {
    if (!el || !el.getAttribute) return;
    var src = el.getAttribute('data-video-src');
    var title = el.getAttribute('data-video-title');
    if (src) window.openVideoModal(src, title);
  };

  window.closeVideoModal = function () {
    var modal = document.getElementById('video-modal');
    var player = document.getElementById('video-modal-player');
    if (player) {
      player.pause();
      player.removeAttribute('src');
      player.load();
    }
    if (modal) modal.classList.remove('open');
  };

  window.filterVideoCards = function (val) {
    var q = (val || '').trim().toLowerCase();
    var activeGrid = document.querySelector('.panel.on .vid-grid') || document.querySelector('.vid-grid');
    if (!activeGrid) return;
    activeGrid.querySelectorAll('.vid-card').forEach(function (card) {
      var text = card.getAttribute('data-search') || '';
      var ok = !q || text.indexOf(q) !== -1;
      card.dataset.filterHidden = ok ? '0' : '1';
    });
    renderPagination(activeGrid, 1, false);
  };

  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape') {
      var vm = document.getElementById('video-modal');
      if (vm && vm.classList.contains('open')) window.closeVideoModal();
      var m = document.getElementById('weapon-3d-modal');
      if (m && m.classList.contains('open')) window.closeWeapon3DModal();
    }
  });

  window.initPagination = function () {
    document.querySelectorAll('[data-paginate]').forEach(function (el) {
      var cur = parseInt(el.dataset.curPage || '1', 10) || 1;
      renderPagination(el, cur, false);
    });
    window.agInitWeaponThumbs();
  };

  function onEnhancedLoad() {
    closeMobileNav();
    closeShowcaseMenu();
    syncThemeUi();
    initBgmPlayer();
    syncMusicDeck();
    updateShowcaseCounters();
    syncTabFromHash();
    initPagination();
    window.agInitWeaponThumbs();
    window.refreshNavAuth();
  }

  function hookBlazorEvents() {
    if (window.Blazor && typeof window.Blazor.addEventListener === 'function' && !window.__aetherBlazorHooked) {
      window.__aetherBlazorHooked = true;
      window.Blazor.addEventListener('enhancedload', onEnhancedLoad);
    }
  }

  document.addEventListener('blazor:enhancedload', onEnhancedLoad);
  hookBlazorEvents();

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', function () {
      hookBlazorEvents();
      initBgmPlayer();
      updateShowcaseCounters();
      syncThemeUi();
      syncTabFromHash();
      initPagination();
      window.refreshNavAuth();
    });
  } else {
    initBgmPlayer();
    updateShowcaseCounters();
    syncTabFromHash();
    initPagination();
    window.refreshNavAuth();
  }
})();
