/* Herdr-style pane tiling: a binary split tree, absolutely placed tiles and draggable borders.
   A node is {p: 'work'} or {d: 'right'|'down', r: first child's share, a: node, b: node}. */
window.Panes = (function () {
  var MIN = { right: 180, down: 120 }; // smallest pane a drag may leave, px
  var ICONS = {
    right: '<rect x="2" y="3" width="12" height="10" rx="1.5"/><path d="M8 3v10"/>',
    down: '<rect x="2" y="3" width="12" height="10" rx="1.5"/><path d="M2 8h12"/>',
    zoom: '<path d="M9.5 2.5h4v4M6.5 13.5h-4v-4M13.5 2.5 9 7M2.5 13.5 7 9"/>',
    unzoom: '<path d="M13.5 6.5h-4v-4M2.5 9.5h4v4M9.5 6.5 14 2M6.5 9.5 2 14"/>',
    close: '<path d="M4 4l8 8M12 4l-8 8"/>'
  };

  /* ---- tree ---- */
  function leaves(n) { return n.p ? [n.p] : leaves(n.a).concat(leaves(n.b)); }

  /* A usable saved tree: known panes only, none twice. */
  function valid(n, keys, seen) {
    seen = seen || {};
    if (!n || typeof n !== 'object') return false;
    if (n.p !== undefined) {
      if (keys.indexOf(n.p) === -1 || seen[n.p]) return false;
      seen[n.p] = true;
      return true;
    }
    return (n.d === 'right' || n.d === 'down') && n.r > 0 && n.r < 1 && valid(n.a, keys, seen) && valid(n.b, keys, seen);
  }

  /* ['right', share, a, b] or a pane id, as written in content.js */
  function fromSpec(s) {
    return typeof s === 'string' ? { p: s } : { d: s[0], r: s[1], a: fromSpec(s[2]), b: fromSpec(s[3]) };
  }

  function map(n, leaf) {
    if (n.p) return leaf(n.p);
    return { d: n.d, r: n.r, a: map(n.a, leaf), b: map(n.b, leaf) };
  }

  function insert(tree, key, dir, added) {
    return map(tree, function (p) { return p === key ? { d: dir, r: 0.5, a: { p: p }, b: { p: added } } : { p: p }; });
  }

  /* Splitting reopens the first closed pane after `key`; null when the whole space is open. */
  function split(tree, key, dir, keys) {
    var on = leaves(tree), from = keys.indexOf(key), added = null;
    for (var s = 1; s < keys.length && !added; s++) {
      var k = keys[(from + s) % keys.length];
      if (on.indexOf(k) === -1) added = k;
    }
    return added ? { added: added, tree: insert(tree, key, dir, added) } : null;
  }

  /* The closed pane's sibling takes its space. */
  function close(n, key) {
    if (n.p) return null;
    if (n.a.p === key) return { tree: n.b, focus: leaves(n.b)[0] };
    if (n.b.p === key) return { tree: n.a, focus: leaves(n.a)[0] };
    var a = close(n.a, key);
    if (a) return { tree: { d: n.d, r: n.r, a: a.tree, b: n.b }, focus: a.focus };
    var b = close(n.b, key);
    return b ? { tree: { d: n.d, r: n.r, a: n.a, b: b.tree }, focus: b.focus } : null;
  }

  function swap(tree, x, y) { return map(tree, function (p) { return { p: p === x ? y : p === y ? x : p }; }); }

  function describe(n, nested) {
    if (n.p) return n.p;
    var s = describe(n.a, true) + (n.d === 'right' ? ' | ' : ' / ') + describe(n.b, true);
    return nested ? '(' + s + ')' : s;
  }

  /* How many panes lie along one axis of a subtree. */
  function span(n, dir) {
    if (n.p) return 1;
    return n.d === dir ? span(n.a, dir) + span(n.b, dir) : Math.max(span(n.a, dir), span(n.b, dir));
  }

  /* ---- geometry, as fractions of the stage ---- */
  function geometry(tree, stacked, weight) {
    var rects = {}, borders = [];
    if (stacked) { // narrow screens: every pane full width, top to bottom, short panes taking less
      var all = leaves(tree), sum = 0, y = 0;
      all.forEach(function (k) { sum += weight ? weight(k) : 1; });
      all.forEach(function (k) {
        var h = (weight ? weight(k) : 1) / sum;
        rects[k] = { x: 0, y: y, w: 1, h: h };
        y += h;
      });
      return { rects: rects, borders: borders };
    }
    (function walk(n, box, id) {
      if (n.p) { rects[n.p] = box; return; }
      borders.push({ id: id, node: n, box: box });
      var wide = n.d === 'right', first = (wide ? box.w : box.h) * n.r;
      walk(n.a, wide ? { x: box.x, y: box.y, w: first, h: box.h } : { x: box.x, y: box.y, w: box.w, h: first }, id + 'a');
      walk(n.b, wide ? { x: box.x + first, y: box.y, w: box.w - first, h: box.h }
        : { x: box.x, y: box.y + first, w: box.w, h: box.h - first }, id + 'b');
    })(tree, { x: 0, y: 0, w: 1, h: 1 }, 'n');
    return { rects: rects, borders: borders };
  }

  /* The pane next to `key` on one side: nearest first, then the longest shared edge. */
  function neighbor(tree, key, dir, stacked) {
    var rects = geometry(tree, stacked).rects, c = rects[key], best = null, bestScore = Infinity, e = 0.001;
    var horiz = dir === 'left' || dir === 'right';
    Object.keys(rects).forEach(function (k) {
      if (k === key) return;
      var o = rects[k];
      var gap = dir === 'left' ? c.x - o.x - o.w : dir === 'right' ? o.x - c.x - c.w
        : dir === 'up' ? c.y - o.y - o.h : o.y - c.y - c.h;
      var shared = horiz ? Math.min(c.y + c.h, o.y + o.h) - Math.max(c.y, o.y)
        : Math.min(c.x + c.w, o.x + o.w) - Math.max(c.x, o.x);
      if (gap < -e || shared <= e) return;
      var score = gap * 10 - shared;
      if (score < bestScore) { best = k; bestScore = score; }
    });
    return best;
  }

  /* ---- DOM ---- */
  function place(el, box) {
    [['left', 'width', box.x, box.w], ['top', 'height', box.y, box.h]].forEach(function (axis) {
      var start = axis[2], size = axis[3];
      var before = start > 0.001 ? 0.5 : 0, after = start + size < 0.999 ? 0.5 : 0;
      el.style[axis[0]] = 'calc(' + (start * 100) + '% + var(--gap) * ' + before + ')';
      el.style[axis[1]] = 'calc(' + (size * 100) + '% - var(--gap) * ' + (before + after) + ')';
    });
  }

  function resize(el, host, share) {
    var b = el.border, n = b.node, rect = host.getBoundingClientRect();
    var size = n.d === 'right' ? b.box.w * rect.width : b.box.h * rect.height;
    var lo = span(n.a, n.d) * MIN[n.d] / size, hi = 1 - span(n.b, n.d) * MIN[n.d] / size;
    n.r = lo > hi ? lo / (lo + 1 - hi) : Math.min(hi, Math.max(lo, share));
    el.changed();
  }

  function newDivider(host) {
    var el = document.createElement('div');
    el.className = 'pane-divider';
    el.tabIndex = 0;
    el.setAttribute('role', 'separator');
    el.addEventListener('pointerdown', function (e) {
      e.preventDefault();
      el.setPointerCapture(e.pointerId);
      el.classList.add('dragging');
    });
    el.addEventListener('pointermove', function (e) {
      if (!el.hasPointerCapture(e.pointerId)) return;
      var b = el.border, rect = host.getBoundingClientRect();
      var share = b.node.d === 'right'
        ? (e.clientX - rect.left - b.box.x * rect.width) / (b.box.w * rect.width)
        : (e.clientY - rect.top - b.box.y * rect.height) / (b.box.h * rect.height);
      resize(el, host, share);
    });
    ['pointerup', 'pointercancel'].forEach(function (t) {
      el.addEventListener(t, function () { el.classList.remove('dragging'); });
    });
    el.addEventListener('keydown', function (e) {
      var keys = el.border.node.d === 'right' ? ['ArrowLeft', 'ArrowRight'] : ['ArrowUp', 'ArrowDown'];
      var i = keys.indexOf(e.key);
      if (i === -1 || e.altKey) return;
      e.preventDefault();
      resize(el, host, el.border.node.r + (i ? 0.03 : -0.03));
    });
    return el;
  }

  /* opts: {zoom: key|null, stacked: bool, weight: fn, label: string, onResize: fn} */
  function render(host, tree, opts) {
    var g = opts.zoom ? { rects: {}, borders: [] } : geometry(tree, opts.stacked, opts.weight);
    if (opts.zoom) g.rects[opts.zoom] = { x: 0, y: 0, w: 1, h: 1 };
    host.querySelectorAll('.pane').forEach(function (el) {
      var box = g.rects[el.id.slice(5)];
      el.hidden = !box;
      if (box) place(el, box);
    });
    var old = {};
    host.querySelectorAll('.pane-divider').forEach(function (d) { old[d.dataset.id] = d; });
    g.borders.forEach(function (b) {
      var el = old[b.id] || host.appendChild(newDivider(host));
      delete old[b.id];
      var wide = b.node.d === 'right';
      el.dataset.id = b.id;
      el.border = b;
      el.changed = function () { render(host, tree, opts); opts.onResize(); };
      el.setAttribute('aria-orientation', wide ? 'vertical' : 'horizontal');
      el.setAttribute('aria-label', opts.label);
      el.setAttribute('aria-valuenow', Math.round(b.node.r * 100));
      // 12px grab strip, stopped 6px short at each end so crossing borders never cover each other
      el.style.left = 'calc(' + ((b.box.x + (wide ? b.box.w * b.node.r : 0)) * 100) + '% + ' + (wide ? -6 : 6) + 'px)';
      el.style.top = 'calc(' + ((b.box.y + (wide ? 0 : b.box.h * b.node.r)) * 100) + '% + ' + (wide ? 6 : -6) + 'px)';
      el.style.width = wide ? '12px' : 'calc(' + (b.box.w * 100) + '% - 12px)';
      el.style.height = wide ? 'calc(' + (b.box.h * 100) + '% - 12px)' : '12px';
    });
    Object.keys(old).forEach(function (id) { old[id].remove(); });
  }

  function icon(name) {
    return '<svg viewBox="0 0 16 16" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.4" ' +
      'stroke-linecap="round" aria-hidden="true">' + ICONS[name] + '</svg>';
  }

  /* Adds split right, split down, zoom and close to every pane header. */
  function mountTools(host, onAct) {
    host.querySelectorAll('.pane').forEach(function (el) {
      var k = el.id.slice(5), tools = document.createElement('span');
      tools.className = 'pane-tools';
      ['right', 'down', 'zoom', 'close'].forEach(function (act) {
        var b = document.createElement('button');
        b.type = 'button';
        b.className = 'pane-tool';
        b.dataset.paneAct = act;
        b.innerHTML = icon(act);
        b.addEventListener('click', function () { onAct(k, act); });
        tools.appendChild(b);
      });
      el.querySelector('.pane-head-r').appendChild(tools);
    });
  }

  /* titles: {right, down, zoom, unzoom, close} in the page's language */
  function updateTools(host, open, total, zoomed, titles) {
    host.querySelectorAll('.pane-tool').forEach(function (b) {
      var act = b.dataset.paneAct;
      b.disabled = act === 'right' || act === 'down' ? open >= total : open < 2;
      var name = act === 'zoom' && zoomed ? 'unzoom' : act;
      if (b.dataset.icon !== name) { b.innerHTML = icon(name); b.dataset.icon = name; }
      b.title = titles[name];
      b.setAttribute('aria-label', titles[name]);
    });
  }

  return {
    leaves: leaves, valid: valid, fromSpec: fromSpec, insert: insert, split: split, close: close, swap: swap,
    span: span, geometry: geometry, neighbor: neighbor, render: render, mountTools: mountTools, updateTools: updateTools
  };
})();
