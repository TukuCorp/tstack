/* Page logic: spaces, panes, layout/mode/theme, language, palette and keys. */
(function () {
  var STORE = 'tukucorp-site-v1';
  var SPACES = window.SPACES;
  var LAYOUTS = ['logging-glass', 'tuitrix', 'pokedev', 'vim98', 'diffablo'];
  var LAYOUT_THEME = { 'logging-glass': 'logging-glass', tuitrix: 'matrix', pokedev: 'pokedev', vim98: 'vim98', diffablo: 'diffablo' };
  /* The mode each layout's design suits best; a viewer's flip is remembered per layout */
  var LAYOUT_MODE = { 'logging-glass': 'dark', tuitrix: 'dark', pokedev: 'light', vim98: 'light', diffablo: 'dark' };
  /* Earlier layout names, so that old links and saved choices keep working */
  var RENAMED = { 'herdr-glass': 'logging-glass', tui: 'tuitrix', pokedex: 'pokedev', win98: 'vim98', codecraft: 'diffablo' };
  var DEFAULTS = { layout: 'logging-glass', modes: {}, lang: 'en', space: SPACES[0].id, spaces: {} };

  var I18N = {
    en: {
      name: 'Tung Ho', role: 'Country Director, Allotrope Vietnam', btnReshape: 'Reshape', mDark: 'Dark', mLight: 'Light', sideSpaces: 'Spaces',
      tRight: 'Split right (Ctrl Shift O)', tDown: 'Split down (Ctrl Shift E)', tZoom: 'Zoom (Ctrl Shift Z)', tUnzoom: 'Unzoom (Ctrl Shift Z)',
      tClose: 'Close pane (Ctrl Shift X)', tResize: 'Resize panes', footLoc: 'Tung Ho · Ho Chi Minh City', ccHudMeta: '5 spaces · 2017 → now',
      panes: 'panes'
    },
    vi: {
      name: 'Hồ Anh Tùng', role: 'Giám đốc Quốc gia, Allotrope Việt Nam', btnReshape: 'Đổi khung', mDark: 'Tối', mLight: 'Sáng', sideSpaces: 'Không gian',
      tRight: 'Chia sang phải (Ctrl Shift O)', tDown: 'Chia xuống dưới (Ctrl Shift E)', tZoom: 'Phóng to (Ctrl Shift Z)', tUnzoom: 'Thu lại (Ctrl Shift Z)',
      tClose: 'Đóng khung (Ctrl Shift X)', tResize: 'Chỉnh cỡ khung', footLoc: 'Hồ Anh Tùng · TP. Hồ Chí Minh', ccHudMeta: '5 không gian · 2017 → nay',
      panes: 'khung'
    }
  };

  function $(id) { return document.getElementById(id); }
  function each(sel, fn) { Array.prototype.forEach.call(document.querySelectorAll(sel), fn); }
  function spaceById(id) { return SPACES.filter(function (s) { return s.id === id; })[0]; }
  function ids(space) { return space.panes.map(function (p) { return p.id; }); }
  function loadState() {
    var s = JSON.parse(JSON.stringify(DEFAULTS));
    var hasSavedLayout = false;
    try {
      var saved = JSON.parse(localStorage.getItem(STORE));
      if (saved) {
        if (saved.layout !== undefined) hasSavedLayout = true;
        Object.keys(s).forEach(function (k) { if (saved[k] !== undefined) s[k] = saved[k]; });
      }
    } catch (e) {}
    if (!hasSavedLayout && window.matchMedia && window.matchMedia('(max-width: 919px)').matches) {
      s.layout = 'pokedev';
    }
    s.layout = RENAMED[s.layout] || s.layout;
    if (LAYOUTS.indexOf(s.layout) === -1) s.layout = DEFAULTS.layout;
    if (!s.modes || typeof s.modes !== 'object') s.modes = {};
    if (!s.spaces || typeof s.spaces !== 'object') s.spaces = {};
    Object.keys(RENAMED).forEach(function (old) { if (s.modes[old]) s.modes[RENAMED[old]] = s.modes[RENAMED[old]] || s.modes[old]; });
    s.space = DEFAULTS.space; // every visit opens on the first space, tiled
    Object.keys(s.spaces).forEach(function (id) { if (s.spaces[id]) s.spaces[id].zoom = false; });

    var q = new URLSearchParams(window.location.search);
    var lang = q.get('lang'), layout = (q.get('layout') || '').split(':');
    if (layout[1] === 'vi' || layout[1] === 'en') lang = layout[1];
    if (lang === 'vi' || lang === 'en') s.lang = lang;
    layout[0] = RENAMED[layout[0]] || layout[0];
    if (LAYOUTS.indexOf(layout[0]) !== -1) s.layout = layout[0];
    if (q.get('mode') === 'dark' || q.get('mode') === 'light') s.modes[s.layout] = q.get('mode');
    if (spaceById(q.get('space'))) s.space = q.get('space');
    return s;
  }

  var state = loadState();
  var root = document.documentElement, stage = $('stageGrid'), tiles = $('tiles');
  var narrow = window.matchMedia('(max-width: 919px)');
  var stacked = false;

  function save() { try { localStorage.setItem(STORE, JSON.stringify(state)); } catch (e) {} }
  function words() { return I18N[state.lang] || I18N.en; }
  function t(en, vi) { return state.lang === 'vi' ? vi : en; }
  function name(pair) { return t(pair[0], pair[1]); }
  function space() { return spaceById(state.space); }

  /* The current space's saved tiling, or its opening one when nothing usable is saved.
     `arr` is which of the space's arrangements is in use, `bag` the ones Reshape has still to show. */
  function view() {
    var sp = space(), v = state.spaces[sp.id], known = ids(sp).join() + JSON.stringify(sp.tree);
    /* a tiling saved before the space changed its panes or its opening tiling starts over */
    if (!v || v.known !== known || !Panes.valid(v.tree, ids(sp))) {
      v = state.spaces[sp.id] = { tree: Panes.fromSpec(sp.tree), focus: null, zoom: false, known: known, arr: 0, bag: [] };
    }
    var open = Panes.leaves(v.tree);
    if (open.indexOf(v.focus) === -1) v.focus = open[0];
    return v;
  }
  function currentMode() {
    var m = state.modes[state.layout];
    return (m === 'dark' || m === 'light') ? m : LAYOUT_MODE[state.layout];
  }
  function zoomedPane() { var v = view(); return v.zoom && Panes.leaves(v.tree).length > 1 ? v.focus : null; }

  /* ---------------- content ---------------- */
  function buildPanes() {
    SPACES.forEach(function (sp) {
      sp.panes.forEach(function (p) {
        var el = document.createElement('section');
        el.className = 'pane';
        el.id = 'pane-' + p.id;
        el.hidden = true;
        el.innerHTML = '<div class="pane-head"><span class="pane-title"></span><div class="pane-head-r"><span class="pane-tag"></span></div></div><div class="pane-body"></div>';
        el.addEventListener('pointerdown', function () { focusPane(p.id); });
        el.addEventListener('focusin', function (e) { if (!e.target.closest('.pane-tool')) focusPane(p.id); });
        tiles.appendChild(el);
      });
    });
    Panes.mountTools(tiles, paneAct);
  }

  /* A space's pane bodies are written the first time it opens (or its nav button is hovered or focused) */
  var built = {};

  /* Written once per language: titles, visuals and captions, then the sidebar and space picker */
  function writeSpace(sp) {
    sp.panes.forEach(function (p) {
      var el = $('pane-' + p.id);
      if (!el) return;
      var title = el.querySelector('.pane-title');
      title.textContent = title.title = name(p.title); // the tooltip covers titles cut short in narrow tiles
      el.querySelector('.pane-tag').textContent = p.tag;
      el.querySelector('.pane-body').innerHTML = p.body(t);
    });
    built[sp.id] = state.lang;
  }

  function mountContent() {
    window.Charts.mount(tiles);
    window.Reel.mount(tiles);
    if (window.Lazy) window.Lazy.watch(tiles);
  }

  function ensureSpace(sp) {
    if (!sp || built[sp.id] === state.lang) return;
    writeSpace(sp);
    mountContent();
  }

  function writeChrome() {
    $('spaceSelect').innerHTML = SPACES.map(function (sp, i) {
      return '<option value="' + sp.id + '">0' + (i + 1) + ' ' + name(sp.name) + '</option>';
    }).join('');
  }

  function renderNav() {
    $('spaceList').innerHTML = SPACES.map(function (sp, i) {
      var on = sp.id === state.space;
      var out = '<button class="nav-btn" type="button" data-space="' + sp.id + '" aria-current="' + on + '"><span>0' + (i + 1) + ' ' + name(sp.name) +
        '</span><span>' + sp.years + '</span></button>';
      if (on) out += '<div class="sub-list">' + sp.panes.map(function (p) {
        return '<button class="sub-btn" type="button" data-open-pane="' + p.id + '" aria-current="false">' + name(p.title) + '</button>';
      }).join('') + '</div>';
      return out;
    }).join('');
  }

  /* ---------------- panes ---------------- */
  function renderPanes() {
    var v = view(), zoom = zoomedPane(), open = Panes.leaves(v.tree);
    var weight = function (id) { return space().panes.filter(function (p) { return p.id === id; })[0].weight || 1; };
    stacked = narrow.matches || stage.clientWidth / Panes.span(v.tree, 'right') < 220;
    var units = open.reduce(function (n, id) { return n + weight(id); }, 0);
    var rects = Panes.geometry(v.tree, false).rects; // tall enough that the shortest tile still shows its picture
    var tallest = Object.keys(rects).reduce(function (n, id) { return Math.max(n, 250 / rects[id].h); }, 360);
    var min = zoom ? 360 : stacked ? Math.max(360, units * 270) : tallest;
    stage.style.setProperty('--stage-min', Math.round(min) + 'px');
    Panes.render(tiles, v.tree, { zoom: zoom, stacked: stacked, weight: weight, label: words().tResize, onResize: save });
    if (window.Lazy) window.Lazy.watch(tiles);
  }

  /* Everything that follows the tiling or the focus without rewriting pane content */
  function updateStatus() {
    var d = words(), sp = space(), v = view(), open = Panes.leaves(v.tree), zoom = zoomedPane();
    tiles.setAttribute('data-multi', open.length > 1 && !zoom ? 'true' : 'false');
    each('.pane', function (el) { el.classList.toggle('focused', el.id === 'pane-' + v.focus); });
    each('[data-open-pane]', function (b) {
      var id = b.getAttribute('data-open-pane');
      b.setAttribute('aria-current', id === v.focus ? 'true' : 'false');
      b.setAttribute('aria-pressed', id === zoom ? 'true' : 'false');
      b.classList.toggle('closed', open.indexOf(id) === -1);
    });
    each('.cc-slot[data-space], .dex-slot[data-space]', function (b) { b.setAttribute('aria-current', b.getAttribute('data-space') === sp.id ? 'true' : 'false'); });
    Panes.updateTools(tiles, open.length, sp.panes.length, !!zoom, { right: d.tRight, down: d.tDown, zoom: d.tZoom, unzoom: d.tUnzoom, close: d.tClose });
    each('[data-cc-act="split"], [data-dex-act="split"]', function (b) { b.disabled = open.length >= sp.panes.length; });
    $('stageStatus').textContent = name(sp.name) + ' · ' + state.layout + ' · ' + currentMode() + ' · ' + open.length + ' ' + d.panes;
    $('w98TaskLbl').textContent = name(sp.name);
    $('spaceSelect').value = sp.id;
    save();
  }

  function redraw() { renderPanes(); updateStatus(); }

  function focusPane(id) {
    var v = view();
    if (v.focus === id || Panes.leaves(v.tree).indexOf(id) === -1) return;
    v.focus = id;
    if (v.zoom) renderPanes();
    updateStatus();
  }

  function openSpace(id) {
    state.space = id;
    view().zoom = false;
    ensureSpace(space());
    setEncounter(DEX_PARTY[id] || 25, false);
    renderNav();
    redraw();
  }

  /* Every pane back, tiled as the arrangement in use */
  function restore(v) {
    v.tree = Panes.fromSpec(window.Arrange.all(space())[v.arr] || space().tree);
    v.zoom = false;
  }

  /* Reshape: the other arrangements in random order, none twice until all have shown */
  function reshape() {
    var v = view();
    if (!v.bag || !v.bag.length) {
      v.bag = window.Arrange.all(space()).map(function (a, i) { return i; }).filter(function (i) { return i !== v.arr; });
      for (var i = v.bag.length - 1; i > 0; i--) {
        var j = Math.floor(Math.random() * (i + 1)), held = v.bag[i];
        v.bag[i] = v.bag[j];
        v.bag[j] = held;
      }
    }
    v.arr = v.bag.shift();
    restore(v);
    v.focus = Panes.leaves(v.tree)[0];
    redraw();
  }

  /* From the sidebar: expand that pane (bringing every pane back first if it was closed); again to tile */
  function openPane(id) {
    var v = view(), closed = Panes.leaves(v.tree).indexOf(id) === -1, expanded = zoomedPane() === id;
    if (closed) restore(v);
    v.focus = id;
    v.zoom = !expanded;
    redraw();
  }

  function paneAct(id, act) {
    var v = view(), res;
    v.focus = id;
    if (act === 'zoom') {
      if (Panes.leaves(v.tree).length > 1) v.zoom = !v.zoom;
    } else if (act === 'close') {
      res = Panes.close(v.tree, id);
      if (res) { v.tree = res.tree; v.focus = res.focus; v.zoom = false; }
    } else {
      res = Panes.split(v.tree, id, act, ids(space()));
      if (res) {
        v.tree = res.tree; v.focus = res.added; v.zoom = false;
        if (Panes.leaves(v.tree).length === space().panes.length) restore(v); // all back: the clean arrangement
      }
    }
    redraw();
  }

  /* pane.go and pane.swap, as in Herdr */
  function paneGo(dir, swap) {
    var v = view(), to = Panes.neighbor(v.tree, v.focus, dir, stacked);
    if (!to) return;
    if (swap) v.tree = Panes.swap(v.tree, v.focus, to);
    else v.focus = to;
    redraw();
  }

  /* ---------------- chrome ---------------- */
  function apply() {
    root.setAttribute('data-layout', state.layout);
    root.setAttribute('data-theme', LAYOUT_THEME[state.layout]);
    root.setAttribute('data-mode', currentMode());
    root.setAttribute('lang', state.lang);
    each('[data-set-layout]', function (b) { b.setAttribute('aria-pressed', b.getAttribute('data-set-layout') === state.layout ? 'true' : 'false'); });
    each('[data-set-mode]', function (b) { b.setAttribute('aria-pressed', b.getAttribute('data-set-mode') === currentMode() ? 'true' : 'false'); });
    var d = words();
    each('[data-i18n]', function (el) { var k = el.getAttribute('data-i18n'); if (d[k] !== undefined) el.textContent = d[k]; });
    $('layoutSelect').value = state.layout;
    $('langBtn').textContent = state.lang === 'en' ? 'VI' : 'EN';
    redraw();
  }

  function setLayout(l) {
    if (LAYOUTS.indexOf(l) === -1) return;
    state.layout = l;
    apply();
  }
  function setMode(m) { state.modes[state.layout] = m; apply(); }
  function toggleLang() {
    state.lang = state.lang === 'en' ? 'vi' : 'en';
    SPACES.forEach(function (sp) { if (built[sp.id] !== undefined) writeSpace(sp); });
    writeChrome();
    mountContent();
    renderNav();
    apply();
  }
  function stepSpace(step) {
    var i = SPACES.indexOf(space());
    openSpace(SPACES[(i + step + SPACES.length) % SPACES.length].id);
  }

  /* ---------------- wiring ---------------- */
  function on(sel, fn) { each(sel, function (b) { b.addEventListener('click', function () { fn(b); }); }); }
  $('spaceList').addEventListener('click', function (e) {
    var b = e.target.closest('button');
    if (!b) return;
    if (b.hasAttribute('data-space')) openSpace(b.getAttribute('data-space'));
    else openPane(b.getAttribute('data-open-pane'));
  });
  $('spaceList').addEventListener('pointerover', function (e) {
    var b = e.target.closest('.nav-btn[data-space]');
    if (b) ensureSpace(spaceById(b.getAttribute('data-space')));
  });
  $('spaceList').addEventListener('focusin', function (e) {
    var b = e.target.closest('.nav-btn[data-space]');
    if (b) ensureSpace(spaceById(b.getAttribute('data-space')));
  });
  $('spaceSelect').addEventListener('change', function () { openSpace(this.value); });
  $('layoutSelect').addEventListener('change', function () { setLayout(this.value); });
  on('[data-set-layout]', function (b) { setLayout(b.getAttribute('data-set-layout')); });
  on('[data-set-mode]', function (b) { setMode(b.getAttribute('data-set-mode')); });
  on('button[data-space]', function (b) { openSpace(b.getAttribute('data-space')); });
  on('#reshapeBtn, #w98StartBtn, [data-dex-act="reshape"], [data-cc-act="reshape"]', function () {
    reshape();
    if (state.layout === 'pokedev') wildEncounter();
  });
  on('#langBtn', toggleLang);
  on('[data-dex-step]', function (b) { stepSpace(parseInt(b.getAttribute('data-dex-step'), 10)); });
  on('[data-dex-act="split"], [data-cc-act="split"]', function () {
    paneAct(view().focus, 'right');
    if (state.layout === 'pokedev') wildEncounter();
  });
  on('#dexEncounter', wildEncounter);

  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape') {
      if (zoomedPane()) paneAct(view().focus, 'zoom');
    } else if (!/^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName)) {
      /* Herdr's own pane and space keys */
      var act = e.ctrlKey && e.shiftKey && { KeyO: 'right', KeyE: 'down', KeyX: 'close', KeyZ: 'zoom' }[e.code];
      var plainAlt = e.altKey && !e.ctrlKey && !e.metaKey;
      var dir = plainAlt && { KeyH: 'left', KeyJ: 'down', KeyK: 'up', KeyL: 'right' }[e.code];
      var nth = plainAlt && /^Digit[1-9]$/.test(e.code) && SPACES[Number(e.code.slice(5)) - 1];
      if (act) { e.preventDefault(); paneAct(view().focus, act); }
      else if (dir) { e.preventDefault(); paneGo(dir, e.shiftKey); }
      else if (nth) { e.preventDefault(); openSpace(nth.id); }
    }
  });

  var pending = false;
  window.addEventListener('resize', function () {
    if (pending) return;
    pending = true;
    requestAnimationFrame(function () { pending = false; renderPanes(); });
  });

  function clock() {
    var d = new Date();
    $('w98Clock').textContent = String(d.getHours()).padStart(2, '0') + ':' + String(d.getMinutes()).padStart(2, '0');
  }
  clock();
  setInterval(clock, 30000);

  /* ---------------- pokedev sprites: five-sprite party sheet first, full 151 Gen-1 sheet on the first wild encounter ---------------- */
  var DEX_PARTY = { allotrope: 149, shireoak: 65, erm: 6, thesis: 130, sidequest: 143 };
  var PARTY = SPACES.map(function (sp) { return DEX_PARTY[sp.id] || 25; });
  var dexFull = false;
  var dexCurrent = DEX_PARTY[state.space] || 25;
  function spritePos(num) {
    if (dexFull) {
      var i = Math.max(1, Math.min(151, num)) - 1;
      return ((i % 16) / 15 * 100).toFixed(4) + '% ' + (Math.floor(i / 16) / 9 * 100).toFixed(4) + '%';
    }
    var k = PARTY.indexOf(num);
    return ((k < 0 ? 0 : k) / (PARTY.length - 1) * 100).toFixed(4) + '% 0%';
  }
  function paintSprite(el, num) {
    if (!el) return;
    el.dataset.dexNum = num;
    el.style.backgroundImage = 'url("media/' + (dexFull ? 'dex-sprites.webp' : 'dex-party.webp') + '")';
    el.style.backgroundSize = dexFull ? '1600% 1000%' : '500% 100%';
    el.style.backgroundPosition = spritePos(num);
  }
  function useFullSheet() {
    if (dexFull) return;
    dexFull = true;
    each('.dex-spr', function (el) { paintSprite(el, Number(el.dataset.dexNum)); });
  }
  function setEncounter(num, animate) {
    dexCurrent = num;
    var spr = $('dexEncSpr'), idEl = $('dexEncId'), btn = $('dexEncounter');
    if (spr) paintSprite(spr, num);
    if (idEl) idEl.textContent = '#' + String(num).padStart(3, '0');
    if (btn && animate) {
      btn.classList.remove('pop');
      void btn.offsetWidth;
      btn.classList.add('pop');
    }
  }
  function wildEncounter() {
    useFullSheet();
    var next = dexCurrent;
    while (next === dexCurrent) next = 1 + Math.floor(Math.random() * 151);
    setEncounter(next, true);
  }
  function buildDexParty() {
    var host = $('dexParty');
    if (!host) return;
    host.innerHTML = SPACES.map(function (sp) {
      var n = DEX_PARTY[sp.id] || 25;
      return '<button class="dex-slot" type="button" data-space="' + sp.id + '" title="' + name(sp.name) + ' · #' + String(n).padStart(3, '0') +
        '" aria-label="' + name(sp.name) + '"><span class="dex-spr" data-dex-num="' + n + '" aria-hidden="true"></span></button>';
    }).join('');
    host.addEventListener('click', function (e) {
      var b = e.target.closest('button[data-space]');
      if (b) openSpace(b.getAttribute('data-space'));
    });
    each('#dexParty .dex-spr', function (el) { paintSprite(el, Number(el.dataset.dexNum)); });
    setEncounter(DEX_PARTY[state.space] || 25, false);
  }

  buildPanes();
  buildDexParty();
  writeChrome();
  ensureSpace(space());
  renderNav();
  apply();
})();
