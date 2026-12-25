/* Turns data-src and data-href on when an element comes near the screen.
   One shared observer for Reel items, content photos and Sidequest SVG images.
   Videos marked data-autoplay load here; Charts plays them only while in view. */
window.Lazy = (function () {
  var SEL = '[data-src], [data-href], [data-poster]';
  var seen = new WeakSet(), io = null;

  function phone() {
    return !!(window.matchMedia && window.matchMedia('(max-width: 640px)').matches &&
      document.querySelector('meta[name="site-build"]'));
  }
  function small(url) {
    return url && /\.(?:webp|jpe?g|png)(?:[?#].*)?$/i.test(url) ? url.replace(/\.(?:webp|jpe?g|png)(?:[?#].*)?$/i, '-640.webp') : url;
  }
  function pick(el, url) {
    var p = el.getAttribute('data-phone');
    if (p) return phone() ? p : url;
    return phone() ? small(url) : url;
  }

  function show(el) {
    if (el.hasAttribute('data-href')) {
      var href = pick(el, el.getAttribute('data-href'));
      el.setAttribute('href', href);
      el.removeAttribute('data-href');
    }
    if (el.tagName === 'VIDEO') {
      if (el.hasAttribute('data-poster')) {
        el.setAttribute('poster', pick(el, el.getAttribute('data-poster')));
        el.removeAttribute('data-poster');
      }
      if (el.hasAttribute('data-src')) { // preload="none": the clip itself waits for play
        el.setAttribute('src', el.getAttribute('data-src'));
        el.removeAttribute('data-src');
        if (el.hasAttribute('data-autoplay')) el.load();
      }
      return;
    }
    if (el.hasAttribute('data-src')) {
      el.setAttribute('src', pick(el, el.getAttribute('data-src')));
      el.removeAttribute('data-src');
    }
  }

  function watch(root) {
    if (!root) return;
    if (!io) {
      io = new IntersectionObserver(function (entries) {
        entries.forEach(function (e) {
          if (!e.isIntersecting) return;
          io.unobserve(e.target);
          show(e.target);
        });
      }, { rootMargin: '200px 0px', threshold: 0 });
    }
    var els = [];
    if (root.nodeType === 1 && root.matches(SEL)) els.push(root);
    if (root.querySelectorAll) Array.prototype.push.apply(els, root.querySelectorAll(SEL));
    els.forEach(function (el) {
      if (seen.has(el)) return;
      seen.add(el);
      io.observe(el);
    });
  }

  return { watch: watch };
})();
