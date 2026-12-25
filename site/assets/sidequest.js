/* Sidequest: one tah-allotrope contribution calendar and five visual repo panes.
   Calendar data in repos.js; scripts/update_contributions.py refreshes it in the same file. */
window.SIDEQUEST = (function () {
  var T = window.TAH;
  var MONTH = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

  function esc(s) {
    return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  }
  function num(n) { return String(n).replace(/\B(?=(\d{3})+(?!\d))/g, ','); }

  /* ---------------- tah-allotrope: GitHub-style contribution calendar ---------------- */
  function dayISO(weekStart, row) {
    var d = new Date(weekStart + 'T00:00:00Z');
    d.setUTCDate(d.getUTCDate() + row);
    return d.toISOString().slice(0, 10);
  }
  function level(n) { return n === 0 ? 0 : n === 1 ? 1 : n === 2 ? 2 : n <= 5 ? 3 : 4; }

  function calendar(t) {
    /* A full year is up to 53 columns; shrink the step so they all fit the 302-wide box */
    var X = 22, PAD = Math.min(5.58, (302 - X) / T.weeks.length), CELL = PAD * 0.86, TOP = 13;
    var cells = '', months = '', prevMonth = '', prevX = null;
    T.weeks.forEach(function (w, i) {
      var first = dayISO(w[0], 0), inside = false, monthKey = null;
      w[1].forEach(function (c, r) {
        var iso = dayISO(w[0], r), out = iso < T.start || iso > T.end;
        if (!out) inside = true;
        if (!out && iso.slice(8) === '01') monthKey = iso.slice(0, 7);
        if (out) return;
        var lv = level(c), x = X + i * PAD, y = TOP + r * PAD;
        cells += '<rect class="sq-cell sq-lv' + lv + '" x="' + x.toFixed(2) + '" y="' + y.toFixed(2) +
          '" width="' + CELL.toFixed(2) + '" height="' + CELL.toFixed(2) + '" rx="1"' +
          (c ? '><title>' + esc(iso + ': ' + c + ' ' + t('contribution', 'đóng góp') + (c === 1 ? '' : 's')) + '</title></rect>' : '/>');
      });
      if (!inside) return;
      if (i === 0) monthKey = first.slice(0, 7);
      if (monthKey && monthKey !== prevMonth) {
        var label = MONTH[Number(monthKey.slice(5, 7)) - 1];
        var xm = X + i * PAD, anchor = 'start';
        if (xm > 288) { anchor = 'end'; } /* a label is about 13 wide */
        if (prevX === null || xm - (anchor === 'end' ? 13 : 0) - prevX >= PAD * 3.6) {
          months += '<text class="sq-month" x="' + xm.toFixed(2) + '" y="8" text-anchor="' + anchor + '">' + label + '</text>';
          prevMonth = monthKey;
          prevX = xm;
        }
      }
    });
    var weekdays = '';
    [[1, 'Mon'], [3, 'Wed'], [5, 'Fri']].forEach(function (w) {
      weekdays += '<text class="sq-wd" x="0.8" y="' + (TOP + w[0] * PAD + 4.1).toFixed(2) + '">' + w[1] + '</text>';
    });
    var legend = '<text class="sq-wd" x="248" y="66" text-anchor="end">' + t('Less', 'Ít') + '</text>';
    for (var i = 0; i < 5; i++) {
      legend += '<rect class="sq-leg sq-cell sq-lv' + i + '" x="' + (252 + i * 5.9).toFixed(2) + '" y="61.6" width="4.8" height="4.8" rx="1"/>';
    }
    legend += '<text class="sq-wd" x="283" y="66">' + t('More', 'Nhiều') + '</text>';

    var aria = t('tah-allotrope contributions: ' + num(T.total) + ' over ' + T.spanDays + ' days, busiest day ' + T.maxDay,
      'Đóng góp của tah-allotrope: ' + num(T.total) + ' trong ' + T.spanDays + ' ngày, ngày cao nhất ' + T.maxDay);
    return '<svg class="sq-heat" viewBox="0 0 302 74" preserveAspectRatio="xMidYMid meet" role="img" aria-label="' + esc(aria) + '">' +
      months + weekdays + cells + legend + '</svg>';
  }

  /* '2026-12-02' as '2 Dec 2026' or '2/12/2026' */
  function dayName(t, iso) {
    var p = iso.split('-').map(Number);
    return t(p[2] + ' ' + MONTH[p[1] - 1] + ' ' + p[0], p[2] + '/' + p[1] + '/' + p[0]);
  }

  /* Monthly totals, computed from the embedded daily counts */
  function monthly() {
    var m = {}, order = [];
    T.weeks.forEach(function (w) {
      w[1].forEach(function (c, r) {
        var iso = dayISO(w[0], r);
        if (iso < T.start || iso > T.end) return;
        var k = iso.slice(0, 7);
        if (!(k in m)) { m[k] = 0; order.push(k); }
        m[k] += c;
      });
    });
    return order.map(function (k) { return { key: k, n: m[k] }; });
  }

  function monthBars(t) {
    var rows = monthly(), max = Math.max.apply(null, rows.map(function (r) { return r.n; }).concat([1]));
    var W = 302, slot = W / rows.length, base = 40, top = 12, scale = base - top, out = '';
    rows.forEach(function (r, i) {
      var h = Math.max(r.n / max * scale, r.n ? 1.2 : 0), bw = slot * 0.52;
      var x = i * slot + (slot - bw) / 2, y = base - h;
      var hot = r.n === max && r.n > 0;
      out += '<rect class="sq-bar' + (hot ? ' sq-bar-hot' : '') + '" x="' + x.toFixed(2) + '" y="' + y.toFixed(2) +
        '" width="' + bw.toFixed(2) + '" height="' + h.toFixed(2) + '" rx="1"/>';
      if (r.n) out += '<text class="sq-val' + (hot ? ' sq-val-hot' : '') + '" x="' + (x + bw / 2).toFixed(2) + '" y="' + (y - 2.2).toFixed(2) + '" text-anchor="middle">' + r.n + '</text>';
      var mon = MONTH[Number(r.key.slice(5, 7)) - 1];
      var lab = i === 0 || i === rows.length - 1 ? mon + ' ' + r.key.slice(2, 4) : mon;
      out += '<text class="sq-mname" x="' + (x + bw / 2).toFixed(2) + '" y="52" text-anchor="middle">' + lab + '</text>';
    });
    out += '<line class="sq-axis" x1="0" y1="' + base + '" x2="' + W + '" y2="' + base + '"/>';
    return '<svg class="sq-months" viewBox="0 0 302 56" preserveAspectRatio="xMidYMid meet" role="img" aria-label="' +
      esc(t('Contributions per month, ', 'Đóng góp theo tháng, ') + dayName(t, T.start) + ' → ' + dayName(t, T.end)) + '">' + out + '</svg>';
  }

  function tahPane(t) {
    var range = dayName(t, T.start) + ' → ' + dayName(t, T.end);
    return '<div class="sq-heat-top">' +
      '<div class="sq-heat-kpi"><b>' + num(T.total) + '</b><span>' + esc(t('contributions', 'đóng góp')) + '</span></div>' +
      '<div class="sq-heat-kpi"><b>' + T.activeDays + '</b><span>' + esc(t('active days', 'ngày có đóng góp')) + '</span></div>' +
      '<div class="sq-heat-kpi"><b>' + T.streak + '</b><span>' + esc(t('day streak', 'ngày liên tiếp')) + '</span></div></div>' +
      '<div class="sq-heat-wrap">' + calendar(t) + '</div>' +
      '<div class="sq-month-wrap">' + monthBars(t) + '</div>' +
      '<p class="sq-heat-foot">' + esc(range) + ' · ' + T.publicCommits + ' ' + esc(t('public commits', 'commit công khai')) +
      ' · <a href="' + esc(T.url) + '" target="_blank" rel="noopener">github.com/' + esc(T.user) + ' ↗</a></p>' +
      '<p class="viz-cap sq-cap">' + t('Each square is a day, darker for more contributions; the calendar was fetched on ',
        'Mỗi ô là một ngày, càng đậm càng nhiều đóng góp; lịch lấy ngày ') + dayName(t, T.fetched) + '.' + '</p>';
  }

  /* ---------------- shared bits for the three repo panes ---------------- */
  function src(url, label) {
    return '<div class="sq-src"><a href="' + esc(url) + '" target="_blank" rel="noopener">' + esc(label) + ' ↗</a></div>';
  }
  function stats(rows) {
    return '<div class="sq-stats">' + rows.map(function (r) {
      return '<span class="sq-stat"><b>' + esc(r[0]) + '</b><span>' + esc(r[1]) + '</span></span>';
    }).join('') + '</div>';
  }
  function caption(t, en, vi) { return '<p class="viz-cap sq-cap">' + t(en, vi) + '</p>'; }

  /* tstack: the mirror pipeline above, custom skill bars below */
  function tstack(t) {
    var bars = [['claude', 18], ['codex', 21], ['opencode', 21], ['hermes', 16], ['agy', 21]];
    var rows = '', y = 134;
    bars.forEach(function (b) {
      var w = b[1] / 24 * 190, fill = b[0] === 'hermes' ? 'v-amber-fill' : 'v-accent-fill';
      rows += '<text class="sq-lbl" x="8" y="' + (y + 8) + '">' + b[0] + '</text>' +
        '<rect class="v-track" x="58" y="' + y + '" width="190" height="10" rx="2"/>' +
        '<rect class="' + fill + '" x="58" y="' + y + '" width="' + w.toFixed(1) + '" height="10" rx="2"/>' +
        '<text class="sq-num" x="330" y="' + (y + 8) + '" text-anchor="end">' + b[1] + '</text>';
      y += 14;
    });
    return src('https://github.com/TukuCorp/tstack', 'github.com/TukuCorp/tstack') +
      '<div class="viz sq-viz"><svg viewBox="0 0 360 208" preserveAspectRatio="xMidYMid meet" role="img" aria-label="' +
      esc(t('tstack mirror pipeline and custom skill counts across five harnesses', 'Quy trình sao lưu tstack và số kỹ năng tự viết của năm công cụ')) + '">' +
      '<defs><marker id="sq-t-ar" markerWidth="6" markerHeight="6" refX="5" refY="3" orient="auto"><path class="v-accent-fill" d="M0 0L6 3L0 6z"/></marker></defs>' +
      '<rect class="v-box" x="6" y="14" width="98" height="80" rx="7"/>' +
      '<text class="sq-eyebrow" x="14" y="27">LIVE MACHINE</text>' +
      ['.claude', '.codex', 'opencode/', '.hermes', '.gemini (agy)'].map(function (s, i) {
        return '<text class="sq-txt" x="14" y="' + (41 + i * 12) + '">' + esc(s) + '</text>';
      }).join('') +
      '<path class="sq-rule" d="M104 54H117" marker-end="url(#sq-t-ar)"/>' +
      '<rect class="v-box-accent" x="120" y="18" width="94" height="23" rx="5"/>' +
      '<text class="sq-txt" x="167" y="29" text-anchor="middle">sync.py</text>' +
      '<text class="sq-sub" x="167" y="36.5" text-anchor="middle">copy + redact</text>' +
      '<path class="sq-rule" d="M167 41V47" marker-end="url(#sq-t-ar)"/>' +
      '<rect class="v-box" x="120" y="47" width="94" height="17" rx="4"/>' +
      '<text class="sq-txt" x="167" y="58" text-anchor="middle">sanitize configs</text>' +
      '<path class="sq-rule" d="M167 64V70" marker-end="url(#sq-t-ar)"/>' +
      '<rect class="v-box" x="120" y="70" width="94" height="17" rx="4"/>' +
      '<text class="sq-txt" x="167" y="81" text-anchor="middle">secret scan</text>' +
      '<path class="sq-rule" d="M214 54H227" marker-end="url(#sq-t-ar)"/>' +
      '<rect class="v-box" x="230" y="14" width="124" height="80" rx="7"/>' +
      '<text class="sq-eyebrow" x="238" y="27">PUBLIC REPO</text>' +
      '<text class="sq-big" x="238" y="46">1,365</text>' +
      '<text class="sq-sub" x="287" y="46">' + esc(t('entries', 'mục')) + '</text>' +
      '<text class="sq-sub" x="238" y="59">535 .md · 228 .py</text>' +
      '<text class="sq-sub" x="238" y="71">9 test files</text>' +
      '<text class="sq-hot" x="238" y="83">' + esc(t('push only if clean', 'sạch mới đẩy lên')) + '</text>' +
      '<path class="v-flow-dash" d="M292 100H56" marker-end="url(#sq-t-ar)"/>' +
      '<text class="sq-sub" x="174" y="108" text-anchor="middle">restore.py · bootstrap.ps1</text>' +
      '<text class="sq-eyebrow" x="8" y="124">24 CUSTOM SKILLS · MIRRORED TO 5 HARNESSES</text>' + rows +
      '</svg></div>' +
      stats([['5', t('harnesses', 'công cụ')], ['24', t('custom skills', 'kỹ năng tự viết')], ['1,365', t('entries', 'mục')], ['112', t('commits', 'commit')]]) +
      caption(t, 'One sanitized mirror of five coding agents: 24 custom skills, secret-scanned before every push.',
        'Một bản sao đã khử thông tin mật của năm agent lập trình: 24 kỹ năng tự viết, quét khoá bí mật trước mỗi lần đẩy mã.');
  }

  /* dss-grid: visual feeder schematic on the left, real voltage-vs-distance chart on the right */
  function dssGrid(t) {
    return src('https://github.com/TukuCorp/dss-grid', 'github.com/TukuCorp/dss-grid') +
      '<div class="viz sq-viz"><svg viewBox="0 0 360 208" preserveAspectRatio="xMidYMid meet" role="img" aria-label="' +
      esc(t('dss-grid: 22 kV feeder schematic and bus voltage profile across distance from source',
        'dss-grid: sơ đồ tuyến dây 22 kV và biểu đồ điện áp theo khoảng cách từ nguồn')) + '">' +
      '<defs><clipPath id="sq-d-clip"><rect x="116" y="14" width="238" height="142" rx="8"/></clipPath>' +
      '<marker id="sq-d-ar" markerWidth="6" markerHeight="6" refX="5" refY="3" orient="auto"><path class="v-accent-fill" d="M0 0L6 3L0 6z"/></marker></defs>' +
      '<text class="sq-eyebrow" x="6" y="11">22 kV FEEDER</text>' +
      '<rect class="v-box-accent" x="14" y="20" width="26" height="18" rx="3"/>' +
      '<text class="sq-pipe" x="27" y="31.5" text-anchor="middle">SUB</text>' +
      '<path class="sq-rule" d="M27 38V146"/>' +
      '<path class="sq-rule" d="M27 60H76M27 98H88M27 134H68"/>' +
      '<circle class="v-done-fill" cx="27" cy="60" r="3.2"/><circle class="v-done-fill" cx="52" cy="60" r="3.2"/><circle class="v-amber-fill" cx="76" cy="60" r="3.6"/>' +
      '<circle class="v-done-fill" cx="27" cy="98" r="3.2"/><circle class="v-amber-fill" cx="58" cy="98" r="3.4"/><circle class="v-accent-fill" cx="88" cy="98" r="3.8"/>' +
      '<circle class="v-done-fill" cx="27" cy="134" r="3.2"/><circle class="v-amber-fill" cx="68" cy="134" r="3.6"/>' +
      '<text class="sq-sub" x="83" y="62.5">PV</text>' +
      '<text class="sq-sub" x="95" y="100.5">PV</text>' +
      '<text class="sq-sub" x="75" y="136.5">BESS</text>' +
      '<line x1="8" y1="154" x2="104" y2="154" stroke="#d9534f" stroke-width="1.2" stroke-dasharray="3 2"/>' +
      '<text class="sq-sub" x="8" y="164">0.95 p.u. limit</text>' +
      '<image data-href="media/sq-dss-voltage.webp" x="116" y="14" width="238" height="142" preserveAspectRatio="xMidYMid slice" clip-path="url(#sq-d-clip)"/>' +
      '<rect x="116" y="14" width="238" height="142" rx="8" fill="none" stroke="var(--line)"/>' +
      '<rect x="116" y="136" width="238" height="20" fill="#08131f" opacity="0.78" clip-path="url(#sq-d-clip)"/>' +
      '<text class="sq-chip" x="124" y="149.5">voltage_profile · OpenDSS HCA</text>' +
      '<rect class="v-box" x="6" y="176" width="56" height="14" rx="2"/><text class="sq-pipe" x="34" y="185.5" text-anchor="middle">Master.dss</text>' +
      '<path class="sq-rule" d="M63 183H71" marker-end="url(#sq-d-ar)"/>' +
      '<rect class="v-box" x="73" y="176" width="54" height="14" rx="2"/><text class="sq-pipe" x="100" y="185.5" text-anchor="middle">OpenDSS</text>' +
      '<path class="sq-rule" d="M128 183H136" marker-end="url(#sq-d-ar)"/>' +
      '<rect class="v-box" x="138" y="176" width="60" height="14" rx="2"/><text class="sq-pipe" x="168" y="185.5" text-anchor="middle">5 HCA checks</text>' +
      '<path class="sq-rule" d="M199 183H207" marker-end="url(#sq-d-ar)"/>' +
      '<rect class="v-box-accent" x="209" y="176" width="76" height="14" rx="2"/><text class="sq-pipe" x="247" y="185.5" text-anchor="middle">HTML + PPTX</text>' +
      '</svg></div>' +
      stats([['20', t('CLI cmds', 'lệnh CLI')], ['15', t('sections', 'mục báo cáo')], ['5', t('criteria', 'tiêu chí')], ['20', t('MCP tools', 'công cụ MCP')]]) +
      caption(t, 'OpenDSS hosting-capacity studies: feeder power flow to interactive report and deck.',
        'Phân tích khả năng tiếp nhận điện mặt trời trên OpenDSS: từ lưới phân phối đến báo cáo và slide.');
  }

  /* reopt-pysam: DealConfig & Vietnam layer on the left, real strike-sweep chart on the right */
  function reopt(t) {
    return src('https://github.com/TukuCorp/reopt-pysam', 'github.com/TukuCorp/reopt-pysam') +
      '<div class="viz sq-viz"><svg viewBox="0 0 360 208" preserveAspectRatio="xMidYMid meet" role="img" aria-label="' +
      esc(t('reopt-pysam: DealConfig feeding onsite and offsite DPPA analysis, with a real strike-sweep chart',
        'reopt-pysam: DealConfig dẫn tới phân tích tại chỗ và DPPA ngoài cơ sở, kèm biểu đồ quét giá thực hiện')) + '">' +
      '<defs><clipPath id="sq-r-clip"><rect x="132" y="16" width="222" height="132" rx="8"/></clipPath>' +
      '<marker id="sq-r-ar" markerWidth="6" markerHeight="6" refX="5" refY="3" orient="auto"><path class="v-accent-fill" d="M0 0L6 3L0 6z"/></marker></defs>' +
      '<text class="sq-eyebrow" x="6" y="11">DEALCONFIG · 2 MODES</text>' +
      '<rect class="v-box-accent" x="6" y="18" width="116" height="28" rx="5"/>' +
      '<text class="sq-txt" x="64" y="30" text-anchor="middle">DealConfig</text>' +
      '<text class="sq-sub" x="64" y="40" text-anchor="middle">' + esc(t('one descriptor', 'một cấu hình')) + '</text>' +
      '<path class="sq-rule" d="M64 46V53" marker-end="url(#sq-r-ar)"/>' +
      '<rect class="v-box" x="6" y="55" width="116" height="30" rx="5"/>' +
      '<text class="sq-hot" x="14" y="67">ONSITE · BTM</text>' +
      '<text class="sq-sub" x="14" y="78">REopt PV+BESS vs TOU</text>' +
      '<rect class="v-box" x="6" y="91" width="116" height="30" rx="5"/>' +
      '<text class="sq-hot" x="14" y="103">OFFSITE · DPPA</text>' +
      '<text class="sq-sub" x="14" y="114">PySAM + CfD strike</text>' +
      '<text class="sq-eyebrow" x="6" y="135">VIETNAM LAYER</text>' +
      '<text class="sq-sub" x="6" y="147">8,760-h EVN TOU · 20% cap</text>' +
      '<text class="sq-sub" x="6" y="158">0.681 tCO2e/MWh · CIT 20%</text>' +
      '<image data-href="media/sq-reopt-strike.webp" x="132" y="16" width="222" height="132" preserveAspectRatio="xMidYMid meet" clip-path="url(#sq-r-clip)"/>' +
      '<rect x="132" y="16" width="222" height="132" rx="8" fill="none" stroke="var(--line)"/>' +
      '<rect x="132" y="128" width="222" height="20" fill="#08131f" opacity="0.78" clip-path="url(#sq-r-clip)"/>' +
      '<text class="sq-chip" x="140" y="141.5">strike_sweep · PySAM + CfD</text>' +
      '<text class="sq-eyebrow" x="132" y="162">' + esc(t('STRIKE SWEEP · BUYER VS DEVELOPER', 'QUÉT GIÁ THỰC HIỆN · MUA VS PHÁT TRIỂN')) + '</text>' +
      '<rect class="v-box" x="6" y="176" width="54" height="14" rx="2"/><text class="sq-pipe" x="33" y="185.5" text-anchor="middle">DealConfig</text>' +
      '<path class="sq-rule" d="M61 183H69" marker-end="url(#sq-r-ar)"/>' +
      '<rect class="v-box" x="71" y="176" width="66" height="14" rx="2"/><text class="sq-pipe" x="104" y="185.5" text-anchor="middle">REopt / PySAM</text>' +
      '<path class="sq-rule" d="M138 183H146" marker-end="url(#sq-r-ar)"/>' +
      '<rect class="v-box" x="148" y="176" width="60" height="14" rx="2"/><text class="sq-pipe" x="178" y="185.5" text-anchor="middle">EVN + CfD</text>' +
      '<path class="sq-rule" d="M209 183H217" marker-end="url(#sq-r-ar)"/>' +
      '<rect class="v-box-accent" x="219" y="176" width="84" height="14" rx="2"/><text class="sq-pipe" x="261" y="185.5" text-anchor="middle">Dispatch + NPV</text>' +
      '</svg></div>' +
      stats([['2', t('modes', 'chế độ')], ['4', t('templates', 'mẫu')], ['4-layer', t('tests', 'kiểm thử')], ['244', t('commits', 'commit')]]) +
      caption(t, 'Two deal modes from one descriptor: onsite PV+BESS sizing, or offsite DPPA finance and strike search.',
        'Hai chế độ phân tích từ một cấu hình: định cỡ PV+BESS tại chỗ, hoặc tài chính DPPA và tìm giá thực hiện cho dự án ngoài cơ sở.');
  }

  /* gta-2050: hub schematic (agent -> 7 MCP tools -> engines) over a real onsite-PPA example run and the evidence chain */
  function gta(t) {
    var tools = ['list_parts', 'start_run', 'get_run_result', 'render_report', '+ 3 more'];
    var toolRows = tools.map(function (n, i) {
      return '<text class="sq-pipe" x="94" y="' + (51 + i * 9.4).toFixed(1) + '">' + n + '</text>';
    }).join('');
    var built = [['pysam', 'finance', 41], ['reopt-api', 'sizing', 53], ['opendss-hca', 'feeder', 65]].map(function (r) {
      return '<circle class="v-done-fill" cx="236" cy="' + (r[2] - 2.6) + '" r="2.8"/>' +
        '<text class="sq-txt" x="244" y="' + r[2] + '">' + r[0] + '</text>' +
        '<text class="sq-sub" x="346" y="' + r[2] + '" text-anchor="end">' + esc(t(r[1], r[1] === 'finance' ? 'tài chính' : r[1] === 'sizing' ? 'định cỡ' : 'lưới')) + '</text>';
    }).join('');
    function bar(y, label, pct, cls, txt) {
      return '<text class="sq-lbl" x="14" y="' + (y + 7.5) + '">' + esc(label) + '</text>' +
        '<rect class="v-track" x="84" y="' + y + '" width="200" height="9" rx="2"/>' +
        '<rect class="' + cls + '" x="84" y="' + y + '" width="' + (pct / 10 * 200).toFixed(1) + '" height="9" rx="2"/>' +
        '<text class="sq-num" x="346" y="' + (y + 7.5) + '" text-anchor="end">' + txt + '</text>';
    }
    return src('https://github.com/TukuCorp/gta-2050', 'github.com/TukuCorp/gta-2050') +
      '<div class="viz sq-viz"><svg viewBox="0 0 360 208" preserveAspectRatio="xMidYMid meet" role="img" aria-label="' +
      esc(t('gta-2050: an AI agent calls seven MCP tools that run PySAM, REopt and OpenDSS, with an onsite solar PPA example and the evidence chain behind every run',
        'gta-2050: agent AI gọi bảy công cụ MCP để chạy PySAM, REopt và OpenDSS, kèm ví dụ PPA điện mặt trời tại chỗ và chuỗi bằng chứng của mỗi lần chạy')) + '">' +
      '<defs><marker id="sq-g-ar" markerWidth="6" markerHeight="6" refX="5" refY="3" orient="auto"><path class="v-accent-fill" d="M0 0L6 3L0 6z"/></marker></defs>' +
      '<rect class="v-box" x="6" y="18" width="62" height="84" rx="7"/>' +
      '<text class="sq-eyebrow" x="14" y="29">MCP CLIENT</text>' +
      '<text class="sq-txt" x="14" y="43">' + esc(t('AI agent', 'Agent AI')) + '</text>' +
      '<text class="sq-sub" x="14" y="56">' + esc(t('reads a', 'đọc một')) + '</text>' +
      '<text class="sq-sub" x="14" y="66">' + esc(t('playbook,', 'playbook,')) + '</text>' +
      '<text class="sq-sub" x="14" y="76">' + esc(t('chains runs', 'xâu chuỗi')) + '</text>' +
      '<path class="sq-rule" d="M68 60H83" marker-end="url(#sq-g-ar)"/>' +
      '<rect class="v-box-accent" x="86" y="18" width="112" height="84" rx="7"/>' +
      '<text class="sq-txt" x="94" y="30">gta serve</text>' +
      '<text class="sq-eyebrow" x="94" y="40">7 MCP TOOLS</text>' + toolRows +
      '<path class="sq-rule" d="M198 60H211" marker-end="url(#sq-g-ar)"/>' +
      '<rect class="v-box" x="214" y="18" width="140" height="84" rx="7"/>' +
      '<text class="sq-eyebrow" x="222" y="29">BUILT-IN · NO DOCKER</text>' + built +
      '<text class="sq-eyebrow" x="222" y="80">EXPERIMENTAL · v0.2</text>' +
      '<circle class="v-amber-fill" cx="236" cy="90" r="2.8"/>' +
      '<text class="sq-txt" x="244" y="92.6">pacta · trisk</text>' +
      '<text class="sq-sub" x="346" y="92.6" text-anchor="end">Docker</text>' +
      '<rect class="v-box" x="6" y="112" width="348" height="54" rx="6"/>' +
      '<text class="sq-eyebrow" x="14" y="124">ONSITE-PPA RUN · SYNTHETIC INPUTS</text>' +
      bar(130, 'PySAM IRR', 6.9, 'v-accent-fill', '6.9%') +
      bar(146, t('8% target', 'mục tiêu 8%'), 8, 'v-amber-fill', '8.0%') +
            '<rect class="v-box" x="6" y="176" width="50" height="14" rx="2"/><text class="sq-pipe" x="31" y="185.5" text-anchor="middle">run folder</text>' +
      '<path class="sq-rule" d="M57 183H65" marker-end="url(#sq-g-ar)"/>' +
      '<rect class="v-box" x="67" y="176" width="62" height="14" rx="2"/><text class="sq-pipe" x="98" y="185.5" text-anchor="middle">evidence.json</text>' +
      '<path class="sq-rule" d="M130 183H138" marker-end="url(#sq-g-ar)"/>' +
      '<rect class="v-box" x="140" y="176" width="48" height="14" rx="2"/><text class="sq-pipe" x="164" y="185.5" text-anchor="middle">RO-Crate</text>' +
      '<path class="sq-rule" d="M189 183H197" marker-end="url(#sq-g-ar)"/>' +
      '<rect class="v-box-accent" x="199" y="176" width="58" height="14" rx="2"/><text class="sq-pipe" x="228" y="185.5" text-anchor="middle">report.html</text>' +
      '</svg></div>' +
      stats([['7', t('MCP tools', 'công cụ MCP')], ['3', t('engines', 'công cụ tính')], ['3', t('playbooks', 'playbook')], ['27', t('ADRs', 'ADR')]]) +
      caption(t, 'One MCP hub lets agents run PySAM, REopt and OpenDSS, leaving evidence for every run.',
        'Một máy chủ MCP cho agent chạy PySAM, REopt và OpenDSS, mỗi lần chạy đều để lại bằng chứng.');
  }

  var dg = { id: 'sq-dss-grid', title: ['dss-grid', 'dss-grid'], tag: '20 cmds', weight: 1.5, body: dssGrid };
  var tah = { id: 'sq-tah-allotrope', title: ['tah-allotrope', 'tah-allotrope'], tag: num(T.total), weight: 1.35, body: tahPane };
  var ts = { id: 'sq-tstack', title: ['tstack', 'tstack'], tag: '24 ' + 'skills', weight: 1.35, body: tstack };
  var gb = window.GridBreaker;
  var re = { id: 'sq-reopt-pysam', title: ['reopt-pysam', 'reopt-pysam'], tag: '2 ' + 'modes', weight: 1.4, body: reopt };
  var gt = { id: 'sq-gta-2050', title: ['gta-2050', 'gta-2050'], tag: '7 tools', weight: 1.5, body: gta };

  /* Five tilings of six panes; the heatmap and the repo panes keep a wide slot wherever they sit */
  var D = 'sq-dss-grid', A = 'sq-tah-allotrope', S = 'sq-tstack', M = 'sq-grid-breaker', R = 'sq-reopt-pysam', G = 'sq-gta-2050';
  var tilings = [
    ['right', 0.42, ['down', 0.56, M, A], ['right', 0.5, ['down', 0.5, D, S], ['down', 0.5, R, G]]],
    ['down', 0.6, ['right', 0.28, D, ['right', 0.62, A, S]], ['right', 0.33, G, ['right', 0.5, M, R]]],
    ['right', 0.46, ['down', 0.55, A, ['down', 0.5, S, G]], ['down', 0.34, D, ['down', 0.5, M, R]]],
    ['right', 0.5, ['down', 0.34, D, ['down', 0.5, M, R]], ['down', 0.55, A, ['right', 0.5, S, G]]],
    ['down', 0.6, ['right', 0.28, S, ['right', 0.58, A, D]], ['right', 0.34, M, ['right', 0.5, R, G]]]
  ];

  return {
    id: 'sidequest', name: ['Sidequest', 'Sidequest'], years: '2026',
    heroes: [D, A, S, M], tree: tilings[0], tilings: tilings,
    panes: [dg, tah, ts, gb, re, gt]
  };
})();
