(function () {
  function setRandomBg() {
    var idx = Math.floor(Math.random() * 55) + 1;
    var pad = String(idx).padStart(3, '0');
    var url = '/images/cg/cg-cut-' + pad + '.webp';
    document.body.style.backgroundImage =
      'linear-gradient(rgba(7,11,22,.85),rgba(7,11,22,.93)),url(' + url + ')';
  }

  window.archiveInitBg = setRandomBg;
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', setRandomBg);
  } else {
    setRandomBg();
  }

  // Client-side instant filter for Modifiers page
  window.archiveFilterModifiers = function (faction, btn) {
    if (btn) {
      document.querySelectorAll('.side a[data-faction]').forEach(function (el) {
        el.classList.remove('on');
      });
      btn.classList.add('on');
      window.__archiveFaction = faction;
    }
    var activeFaction = window.__archiveFaction || '全部';
    var qEl = document.getElementById('q');
    var q = qEl ? qEl.value.trim().toLowerCase() : '';
    var count = 0;
    document.querySelectorAll('#modifier-grid .card').forEach(function (card) {
      var f = card.getAttribute('data-faction') || '';
      var s = (card.getAttribute('data-search') || '').toLowerCase();
      var ok = (activeFaction === '全部' || f === activeFaction) && (!q || s.indexOf(q) !== -1);
      card.style.display = ok ? '' : 'none';
      if (ok) count++;
    });
    var cntEl = document.getElementById('count');
    if (cntEl) cntEl.textContent = '共 ' + count + ' 名修正者';
  };

  // Client-side tab switching for multi-panel pages
  window.archiveTab = function (id, el) {
    document.querySelectorAll('.panel').forEach(function (p) { p.classList.remove('on'); });
    var target = document.getElementById(id);
    if (target) target.classList.add('on');
    document.querySelectorAll('.side a').forEach(function (a) { a.classList.remove('on'); });
    if (el) el.classList.add('on');
    if (history.replaceState) {
      history.replaceState(null, '', '#' + id);
    }
  };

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
      box.innerHTML = '<div class="gsearch-empty">输入修正者、皮肤、权钥、刻印或设定关键词…</div>';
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
    }
  });

  // Delegate image clicks on gallery/wpgrid/portrait for Lightbox
  document.addEventListener('click', function (e) {
    var img = e.target.closest('.wpgrid img, .gallery img, .hero .portrait');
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
  function fmtTime(sec) {
    if (!sec || isNaN(sec)) return '00:00';
    var m = Math.floor(sec / 60), s = Math.floor(sec % 60);
    return String(m).padStart(2, '0') + ':' + String(s).padStart(2, '0');
  }
  function initBgmPlayer() {
    var player = document.getElementById('player');
    var sel = document.getElementById('pselect');
    var audio = document.getElementById('bgm-audio');
    if (!player || !sel || !audio) return;
    fetch('/api/bgm')
      .then(function (r) { return r.json(); })
      .then(function (list) {
        if (!list || list.length === 0) return;
        bgmTracks = list;
        sel.innerHTML = list.map(function (t, i) {
          return '<option value="' + i + '">' + (i + 1) + '. ' + t.title + '</option>';
        }).join('');
        audio.src = '/' + list[0].file;
        player.style.display = 'flex';
      });
    audio.addEventListener('play', function () {
      var btn = document.getElementById('pplay');
      if (btn) btn.textContent = '⏸';
    });
    audio.addEventListener('pause', function () {
      var btn = document.getElementById('pplay');
      if (btn) btn.textContent = '▶';
    });
    audio.addEventListener('timeupdate', function () {
      var fill = document.getElementById('pfill');
      var tm = document.getElementById('ptime');
      if (fill && audio.duration) fill.style.width = (audio.currentTime / audio.duration * 100) + '%';
      if (tm) tm.textContent = fmtTime(audio.currentTime);
    });
    audio.addEventListener('ended', function () { window.nextBgm(); });
  }

  window.toggleBgm = function () {
    var audio = document.getElementById('bgm-audio');
    if (!audio) return;
    if (audio.paused) audio.play();
    else audio.pause();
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
  };

  window.prevBgm = function () {
    if (!bgmTracks.length) return;
    selectBgm((bgmIndex - 1 + bgmTracks.length) % bgmTracks.length);
  };

  window.nextBgm = function () {
    if (!bgmTracks.length) return;
    selectBgm((bgmIndex + 1) % bgmTracks.length);
  };

  window.seekBgm = function (e) {
    var bar = document.getElementById('pbar');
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

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initBgmPlayer);
  } else {
    initBgmPlayer();
  }
})();
