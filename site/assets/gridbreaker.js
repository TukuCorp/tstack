/* Grid Breaker pane: title art, then a silent loop of the six eras (2 s each) with a brick per era that follows it.
   lazy.js loads and plays the clip only in view; with reduced motion the art stays until an era is picked. */
window.GridBreaker = (function () {
  var PLAY = 'https://tukucorp.github.io/grid-breaker/gridbreaker/', SOURCE = 'https://github.com/TukuCorp/grid-breaker';
  var STEP = 2; // seconds of the clip per era
  var ERAS = [
    ['NY', ['New York 1882', 'New York 1882']], ['NI', ['Niagara 1896', 'Niagara 1896']], ['DK', ['Denmark 1991', 'Đan Mạch 1991']],
    ['EU', ['Europe', 'Châu Âu']], ['VN', ['Vietnam 2020', 'Việt Nam 2020']], ['AS', ['Coal Dragon', 'Rồng Than']]
  ];

  function body(t) {
    var pick = function (pair) { return t(pair[0], pair[1]); };
    return '<div class="sq-src"><a href="' + SOURCE + '" target="_blank" rel="noopener">github.com/TukuCorp/grid-breaker ↗</a></div>' +
      '<div class="viz gb"><div class="gb-stage">' +
      '<img class="gb-art" data-src="media/sq-grid-title.webp" width="960" height="540" alt="' +
      t('Title art: an ink-wash coal dragon facing wind, sun, water and lightning', 'Tranh mở đầu: rồng than thủy mặc đối đầu gió, mặt trời, nước và tia sét') + '">' +
      '<video class="gb-clip" data-src="media/sq-grid-loop.mp4" data-autoplay muted loop playsinline preload="none" aria-label="' +
      t('Gameplay from the six eras, silent', 'Cảnh chơi qua sáu thời kỳ, không tiếng') + '"></video>' +
      '<a class="gb-play" href="' + PLAY + '" target="_blank" rel="noopener"><span aria-hidden="true">▶</span> ' + t('Play', 'Chơi') + '</a></div>' +
      '<div class="gb-eras" role="group" aria-label="' + t('Eras', 'Thời kỳ') + '">' + ERAS.map(function (e, i) {
        return '<button type="button" class="gb-era gb-e' + i + '" data-gb-era="' + i + '" aria-pressed="false" title="' + pick(e[1]) + '" aria-label="' + pick(e[1]) + '"><b>' + e[0] + '</b><span>' + pick(e[1]).replace(/ \d+$/, '') + '</span></button>';
      }).join('') + '</div></div>' +
      '<p class="viz-cap sq-cap">' + t('My brick breaker about the history of electricity: 1976 Breakout to real-time light in six eras, each with a fossil boss.',
        'Trò phá gạch của tôi về lịch sử ngành điện: từ Breakout 1976 đến ánh sáng thời gian thực qua sáu thời kỳ, mỗi thời kỳ có một trùm hóa thạch.') + '</p>';
  }

  function follow(video) {
    var now = Math.floor(video.currentTime / STEP) % ERAS.length;
    Array.prototype.forEach.call(video.closest('.gb').querySelectorAll('.gb-era'), function (b, i) {
      b.setAttribute('aria-pressed', i === now ? 'true' : 'false');
    });
  }
  function onClip(fn) { return function (e) { if (e.target.classList && e.target.classList.contains('gb-clip')) fn(e.target); }; }

  /* media events do not bubble, so listen while they are on their way down */
  document.addEventListener('timeupdate', onClip(follow), true);
  ['playing', 'seeked'].forEach(function (type) {
    document.addEventListener(type, onClip(function (v) { v.classList.add('on'); follow(v); }), true);
  });
  document.addEventListener('click', function (e) {
    var b = e.target.closest('[data-gb-era]');
    if (!b) return;
    var video = b.closest('.gb').querySelector('.gb-clip'), at = Number(b.dataset.gbEra) * STEP + 0.05;
    if (!video.getAttribute('src')) video.setAttribute('src', video.dataset.src);
    if (video.readyState) { video.currentTime = at; return; }
    video.addEventListener('loadedmetadata', function () { video.currentTime = at; }, { once: true });
    video.preload = 'auto';
    video.load();
  });

  return { id: 'sq-grid-breaker', title: ['Grid Breaker', 'Grid Breaker'], tag: '6 eras', weight: 1.6, body: body };
})();
