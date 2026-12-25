/* A pane that flips through photos, charts, a clip, video links and slides, one at a time.
   Media loads only when its item is first shown. Step with the buttons, arrow keys or a swipe. */
window.Reel = (function () {
  var at = {}; // reel id -> place, kept when the language rewrites the panes
  var wired = false, swiped = false;

  function attr(s) { return String(s).replace(/&/g, '&amp;').replace(/"/g, '&quot;').replace(/</g, '&lt;'); }

  /* item: {kind, cap: [en, vi], name (media file), draw (chart), vid (YouTube id)} */
  function body(t, item, cap) {
    var src = 'media/' + item.name;
    if (item.kind === 'chart') return item.draw(t);
    if (item.kind === 'video') {
      return '<video data-src="' + src + '.mp4" data-poster="' + src + '-poster.webp" muted loop playsinline preload="none" controls aria-label="' + attr(cap) + '"></video>';
    }
    var img = '<img data-src="' + src + '.webp" alt="' + attr(cap) + '" draggable="false">';
    if (item.kind !== 'youtube') return img;
    return '<a href="https://www.youtube.com/watch?v=' + item.vid + '" target="_blank" rel="noopener" aria-label="' +
      attr(t('Watch on YouTube: ', 'Xem trên YouTube: ') + cap) + '">' + img + '<span class="reel-play" aria-hidden="true"></span></a>';
  }

  function html(t, id, label, items) {
    return '<div class="viz reel" data-reel="' + id + '" tabindex="0" role="group" aria-label="' + attr(label) + '"><div class="reel-view">' +
      items.map(function (item) {
        var cap = t(item.cap[0], item.cap[1]);
        return '<div class="reel-item" data-kind="' + item.kind + '" data-cap="' + attr(cap) + '" hidden>' + body(t, item, cap) + '</div>';
      }).join('') + '</div><div class="reel-foot"><div class="reel-nav">' +
      '<button type="button" class="reel-btn" data-reel-step="-1" aria-label="' + t('Previous', 'Trước') + '">‹</button><span class="reel-count"></span>' +
      '<button type="button" class="reel-btn" data-reel-step="1" aria-label="' + t('Next', 'Sau') + '">›</button></div>' +
      '<p class="viz-cap reel-cap" aria-live="polite"></p></div></div>';
  }

  function playVideo(video) {
    if (!video.getAttribute('src')) {
      var src = video.getAttribute('data-src');
      if (!src) return;
      video.setAttribute('src', src);
    }
    var p = video.play();
    if (p) p.catch(function () {}); // autoplay refused: the controls are there
  }

  function load(item) {
    var img = item.querySelector('img'), video = item.querySelector('video');
    if (img && !img.getAttribute('src') && !img.hasAttribute('data-src')) return;
    if (img && !img._reelLoad) {
      img._reelLoad = true;
      img.addEventListener('load', function () { img.classList.toggle('tall', img.naturalHeight > img.naturalWidth); });
    }
    if (video && !video._reelClick) {
      video._reelClick = true;
      video.addEventListener('click', function () { playVideo(video); });
    }
    if (window.Lazy) window.Lazy.watch(item);
  }

  function show(reel, i) {
    var items = reel.querySelectorAll('.reel-item'), n = items.length;
    i = (i % n + n) % n;
    at[reel.dataset.reel] = i;
    Array.prototype.forEach.call(items, function (item, k) {
      item.hidden = k !== i;
      var video = item.querySelector('video');
      if (video && k !== i) video.pause();
    });
    load(items[i]);
    reel.querySelector('.reel-cap').textContent = items[i].dataset.cap;
    reel.querySelector('.reel-count').textContent = (i + 1) + '/' + n;
  }

  function step(reel, by) { show(reel, (at[reel.dataset.reel] || 0) + by); }

  function wire(host) {
    var start = null;
    host.addEventListener('click', function (e) {
      var btn = e.target.closest('[data-reel-step]');
      if (btn) step(btn.closest('.reel'), Number(btn.dataset.reelStep));
      else if (swiped && e.target.closest('.reel-view')) e.preventDefault(); // a swipe is not a tap on a link
      swiped = false;
    });
    host.addEventListener('keydown', function (e) {
      var reel = e.target.closest('.reel'), by = { ArrowLeft: -1, ArrowRight: 1 }[e.key];
      if (!reel || !by || e.altKey || e.ctrlKey || e.metaKey || e.target.tagName === 'VIDEO') return;
      e.preventDefault();
      step(reel, by);
    });
    host.addEventListener('pointerdown', function (e) {
      var view = e.target.closest('.reel-view');
      swiped = false;
      start = view && e.target.tagName !== 'VIDEO' ? { x: e.clientX, y: e.clientY, reel: view.parentNode } : null;
    });
    host.addEventListener('pointerup', function (e) {
      if (!start) return;
      var dx = e.clientX - start.x;
      if (Math.abs(dx) > 40 && Math.abs(dx) > Math.abs(e.clientY - start.y)) { swiped = true; step(start.reel, dx < 0 ? 1 : -1); }
      start = null;
    });
  }

  function mount(host) {
    if (!wired) { wire(host); wired = true; }
    Array.prototype.forEach.call(host.querySelectorAll('.reel'), function (reel) {
      if (reel._mounted) return;
      reel._mounted = true;
      show(reel, at[reel.dataset.reel] || 0);
    });
  }

  return { html: html, mount: mount };
})();
