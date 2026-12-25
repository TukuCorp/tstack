/* Canvas charts for the thesis panes: a rotating 3D literature cloud, 3D topic bars and the corpus map.
   One animation loop draws whichever canvases are on screen; videos pause when their pane is hidden. */
window.Charts = (function () {
  var still = window.matchMedia('(prefers-reduced-motion: reduce)');
  var live = [];

  function colours(el) {
    var s = getComputedStyle(el);
    function v(n) { return s.getPropertyValue(n).trim(); }
    return { ink: v('--ink'), muted: v('--muted'), accent: v('--accent'), done: v('--done'), amber: v('--amber'), line: v('--line') };
  }

  function projector(w, h, yaw, pitch, scale) {
    var cy = Math.cos(yaw), sy = Math.sin(yaw), cx = Math.cos(pitch), sx = Math.sin(pitch), s = Math.min(w * 1.15, h * 1.35) * scale;
    return function (X, Y, Z) {
      var x = X * cy + Z * sy, z = -X * sy + Z * cy, y = Y * cx + z * sx, depth = z * cx - Y * sx, f = 2.6 / (2.6 + depth);
      return [w / 2 + x * s * f, h / 2 - y * s * f, depth, f];
    };
  }

  function cube(g, P, c) {
    g.strokeStyle = c.line;
    g.lineWidth = 1;
    [-0.5, 0.5].forEach(function (a) {
      [-0.5, 0.5].forEach(function (b) {
        [[[a, b, -0.5], [a, b, 0.5]], [[a, -0.5, b], [a, 0.5, b]], [[-0.5, a, b], [0.5, a, b]]].forEach(function (e) {
          var p = P.apply(null, e[0]), q = P.apply(null, e[1]);
          g.beginPath(); g.moveTo(p[0], p[1]); g.lineTo(q[0], q[1]); g.stroke();
        });
      });
    });
  }

  var draw = {
    /* points [x, y, z, topic]; topics 0, 1 and 4 were kept */
    screen: function (g, w, h, c, view, data) {
      var P = projector(w, h, view.yaw, view.pitch, 0.62), tone = [c.accent, c.done, c.muted, c.muted, c.amber];
      cube(g, P, c);
      data.screen.map(function (p) { var q = P(p[0] / 999 - 0.5, p[1] / 999 - 0.5, p[2] / 999 - 0.5); q.push(p[3]); return q; })
        .sort(function (a, b) { return b[2] - a[2]; })
        .forEach(function (q) {
          var kept = q[4] !== 2 && q[4] !== 3;
          g.globalAlpha = kept ? 0.9 : 0.28;
          g.fillStyle = tone[q[4]];
          g.beginPath(); g.arc(q[0], q[1], (kept ? 2.5 : 1.8) * q[3], 0, 6.2832); g.fill();
        });
      g.globalAlpha = 1;
    },
    /* topics[k] = [[term, weight] x 6] */
    topics: function (g, w, h, c, view, data) {
      var P = projector(w, h, view.yaw, view.pitch, 0.6), top = 0, bars = [];
      data.topics.forEach(function (t) { t.forEach(function (x) { top = Math.max(top, x[1]); }); });
      data.topics.forEach(function (t, k) {
        t.forEach(function (term, r) { bars.push({ x: -0.55 + k * 0.125, z: -0.42 + r * 0.15, h: term[1] / top * 0.62, k: k }); });
      });
      bars.forEach(function (b) { b.depth = P(b.x + 0.04, -0.3, b.z + 0.04)[2]; });
      bars.sort(function (a, b) { return b.depth - a.depth; });
      var tone = [c.accent, c.done, c.amber];
      bars.forEach(function (b) {
        var d = 0.08, y0 = -0.3, y1 = y0 + b.h;
        function face(pts, alpha) {
          g.globalAlpha = alpha; g.beginPath();
          pts.forEach(function (p, i) { var q = P(p[0], p[1], p[2]); if (i) g.lineTo(q[0], q[1]); else g.moveTo(q[0], q[1]); });
          g.closePath(); g.fill();
        }
        g.fillStyle = tone[b.k % 3];
        var x0 = b.x, x1 = b.x + d, z0 = b.z, z1 = b.z + d, side = Math.sin(view.yaw) > 0 ? x1 : x0;
        face([[side, y0, z0], [side, y0, z1], [side, y1, z1], [side, y1, z0]], 0.5);
        face([[x0, y0, z0], [x1, y0, z0], [x1, y1, z0], [x0, y1, z0]], 0.72);
        face([[x0, y1, z0], [x1, y1, z0], [x1, y1, z1], [x0, y1, z1]], 1);
      });
      g.globalAlpha = 1; g.fillStyle = c.muted; g.font = '10px ui-monospace, monospace'; g.textAlign = 'center';
      data.topics.forEach(function (t, k) { var q = P(-0.51 + k * 0.125, -0.37, -0.5); g.fillText(String(k + 1), q[0], q[1]); });
    },
    /* points [x, y, family]: lines run from each report to its family's centre */
    corpus: function (g, w, h, c, view, data) {
      var tone = [c.muted, c.accent, c.amber, c.done], pad = 14, sum = [[0, 0, 0], [0, 0, 0], [0, 0, 0], [0, 0, 0]];
      var X = function (v) { return pad + v / 999 * (w - 2 * pad); }, Y = function (v) { return pad + (1 - v / 999) * (h - 2 * pad); };
      data.corpus.forEach(function (p) { sum[p[2]][0] += p[0]; sum[p[2]][1] += p[1]; sum[p[2]][2]++; });
      data.corpus.forEach(function (p, i) {
        var m = sum[p[2]], pulse = 1 + 0.25 * Math.sin(view.time / 700 + i);
        g.strokeStyle = g.fillStyle = tone[p[2]];
        g.globalAlpha = 0.14; g.beginPath(); g.moveTo(X(m[0] / m[2]), Y(m[1] / m[2])); g.lineTo(X(p[0]), Y(p[1])); g.stroke();
        g.globalAlpha = 0.2; g.beginPath(); g.arc(X(p[0]), Y(p[1]), 7 * pulse, 0, 6.2832); g.fill();
        g.globalAlpha = 0.95; g.beginPath(); g.arc(X(p[0]), Y(p[1]), 3, 0, 6.2832); g.fill();
      });
      g.globalAlpha = 1;
    }
  };

  var drawn = 0, palette = null, skin = '';

  function frame(time) {
    requestAnimationFrame(frame);
    if (time - drawn < 32) return; // about 30 fps is plenty, and each repaint re-blurs the glass behind it
    drawn = time;
    var root = document.documentElement;
    var look = root.getAttribute('data-theme') + root.getAttribute('data-mode') + root.getAttribute('data-layout');
    if (look !== skin) { skin = look; palette = null; }
    live.forEach(function (v) {
      var el = v.el, w = el.clientWidth, h = el.clientHeight;
      if (!w || !h) return;
      var box = el.getBoundingClientRect();
      if (box.bottom < 0 || box.top > window.innerHeight) return;
      var r = window.devicePixelRatio || 1, calm = still.matches;
      if (!v.held && !calm) v.drift += v.last ? Math.min(time - v.last, 100) : 0;
      v.last = time;
      v.time = calm ? 0 : time;
      v.yaw = v.kind === 'topics' ? v.turn + Math.sin(v.drift / 2600) * 0.35 : v.turn + v.drift * 0.00022;
      var key = [w, h, r, look, v.yaw, v.pitch].join();
      if (calm && key === v.key) return; // a still picture is painted once
      v.key = key;
      if (el.width !== Math.round(w * r) || el.height !== Math.round(h * r)) { el.width = Math.round(w * r); el.height = Math.round(h * r); }
      var g = el.getContext('2d');
      g.setTransform(r, 0, 0, r, 0, 0);
      g.clearRect(0, 0, w, h);
      palette = palette || colours(el);
      draw[v.kind](g, w, h, palette, v, window.SITE_DATA);
    });
    document.querySelectorAll('video[data-autoplay]').forEach(function (m) {
      if (!m.getAttribute('src')) return;
      var box = m.getBoundingClientRect();
      var inView = !still.matches && m.offsetParent && box.bottom > 0 && box.top < innerHeight && box.right > 0 && box.left < innerWidth;
      if (!inView) { if (!m.paused) m.pause(); }
      else if (m.paused) { var p = m.play(); if (p) p.catch(function () {}); }
    });
  }

  function drag(v) {
    var from = null;
    v.el.addEventListener('pointerdown', function (e) { from = [e.clientX, e.clientY, v.turn, v.pitch]; v.held = true; v.el.setPointerCapture(e.pointerId); });
    v.el.addEventListener('pointermove', function (e) {
      if (!from) return;
      v.turn = from[2] + (e.clientX - from[0]) * 0.01;
      v.pitch = Math.max(-0.2, Math.min(1.1, from[3] + (e.clientY - from[1]) * 0.008));
    });
    ['pointerup', 'pointercancel'].forEach(function (n) { v.el.addEventListener(n, function () { from = null; v.held = false; }); });
  }

  /* Call after pane content is (re)written. */
  function mount(root) {
    live = Array.prototype.map.call(root.querySelectorAll('canvas[data-chart]'), function (el) {
      if (el._chartV) return el._chartV;
      var kind = el.getAttribute('data-chart');
      var v = { el: el, kind: kind, turn: kind === 'topics' ? 0.55 : 0.6, pitch: kind === 'topics' ? 0.7 : 0.35, drift: 0, held: false };
      if (kind !== 'corpus') drag(v);
      el._chartV = v;
      return v;
    });
    if (still.matches) root.querySelectorAll('video').forEach(function (m) {
      m.controls = true; m.removeAttribute('autoplay'); if (!m.paused) m.pause();
    });
  }

  requestAnimationFrame(frame);
  return { mount: mount };
})();
