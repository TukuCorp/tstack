/* SVG diagrams and charts for the panes. Colours come from the theme's CSS variables
   (classes v-* in visuals.css). `t(en, vi)` returns the string for the current language. */
window.Visuals = (function () {
  function esc(s) { return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;'); }
  function svg(w, h, body, label) {
    return '<svg viewBox="0 0 ' + w + ' ' + h + '" preserveAspectRatio="xMidYMid meet" role="img" aria-label="' + esc(label) + '">' + body + '</svg>';
  }
  function text(x, y, s, cls, anchor, size) {
    return '<text x="' + x + '" y="' + y + '" class="' + (cls || 'v-ink') + '" text-anchor="' + (anchor || 'middle') +
      '" font-size="' + (size || 11) + '">' + esc(s) + '</text>';
  }
  function rect(x, y, w, h, cls, r) {
    return '<rect x="' + x + '" y="' + y + '" width="' + w + '" height="' + h + '" rx="' + (r === undefined ? 6 : r) + '" class="' + cls + '"/>';
  }
  function path(d, cls) { return '<path d="' + d + '" class="' + cls + '"/>'; }
  function dot(x, y, r, cls) { return '<circle cx="' + x + '" cy="' + y + '" r="' + r + '" class="' + cls + '"/>'; }
  function arrow(x1, y1, x2, y2, cls) {
    var a = Math.atan2(y2 - y1, x2 - x1), s = 6;
    return path('M' + x1 + ' ' + y1 + 'L' + x2 + ' ' + y2 + 'M' + (x2 - s * Math.cos(a - 0.5)) + ' ' + (y2 - s * Math.sin(a - 0.5)) +
      'L' + x2 + ' ' + y2 + 'L' + (x2 - s * Math.cos(a + 0.5)) + ' ' + (y2 - s * Math.sin(a + 0.5)), cls || 'v-flow');
  }
  function box(x, y, w, h, lines, cls) {
    var out = rect(x, y, w, h, cls || 'v-box'), top = y + h / 2 - (lines.length - 1) * 6.5 + 4;
    lines.forEach(function (l, i) { out += text(x + w / 2, top + i * 13, l); });
    return out;
  }
  function factory(x, y) {
    return path('M' + x + ' ' + (y + 20) + 'V' + (y + 8) + 'l8 5v-5l8 5V' + (y + 2) + 'h6v18z', 'v-accent-fill');
  }
  function turbine(x, y, s) {
    return '<g transform="translate(' + x + ' ' + y + ') scale(' + (s || 1) + ')">' +
      path('M0 0V22M0 0L0-11M0 0L9.5 5.5M0 0L-9.5 5.5', 'v-ink-line') + dot(0, 0, 2, 'v-ink') + '</g>';
  }
  function panel(x, y, s) {
    return '<g transform="translate(' + x + ' ' + y + ') scale(' + (s || 1) + ')">' + path('M3 0h20l-3 13H0z', 'v-accent-fill') +
      path('M10 13v6M5 19h10', 'v-ink-line') + '</g>';
  }

  /* ---------------- Allotrope ---------------- */
  function aggregate(t) {
    var b = '';
    for (var i = 0; i < 9; i++) b += factory(12 + (i % 5) * 30, 18 + Math.floor(i / 5) * 32);
    b += text(85, 98, t('9 suppliers · 6 brands', '9 đối tác · 6 thương hiệu'), 'v-muted');
    b += arrow(165, 50, 192, 50) + box(196, 26, 74, 48, [t('One', 'Một đợt'), t('tender', 'đấu thầu')], 'v-box-accent');
    b += arrow(272, 50, 296, 50) + panel(302, 30, 1.6) + text(322, 80, t('suppliers', 'nhà cung cấp'), 'v-muted');
    b += path('M12 112H348', 'v-grid') + text(14, 128, 'DPPA', 'v-amber', 'start', 12);
    b += box(34, 140, 86, 34, [t('Generator', 'Bên phát điện')]) + box(240, 140, 86, 34, [t('Buyer', 'Bên mua')]);
    b += box(142, 172, 76, 30, [t('Grid', 'Lưới điện')]);
    b += arrow(124, 149, 236, 149, 'v-flow-dash') + text(180, 142, t('financial contract', 'hợp đồng tài chính'), 'v-muted', 'middle', 9.5);
    b += arrow(80, 176, 138, 190) + arrow(222, 190, 282, 178);
    return svg(360, 208, b, t('Aggregated procurement and DPPA structure', 'Mua sắm gộp và cấu trúc DPPA'));
  }

  function battery(t) {
    var X = function (h) { return 30 + h * 13; }, Y = function (v) { return 140 - v * 1.15; };
    var solar = '', load = '', i, v;
    for (i = 0; i <= 48; i++) {
      var h = i / 2;
      v = h > 6 && h < 18 ? 105 * Math.pow(Math.sin(Math.PI * (h - 6) / 12), 1.6) : 0;
      solar += (i ? 'L' : 'M') + X(h) + ' ' + Y(v);
      load += (i ? 'L' : 'M') + X(h) + ' ' + Y(h < 6 ? 28 : h < 8 ? 28 + (h - 6) * 16 : h < 19 ? 60 : h < 21 ? 60 - (h - 19) * 16 : 28);
    }
    var b = path('M30 140H342', 'v-grid');
    b += path('M' + X(9) + ' ' + Y(60) + 'C' + X(10.5) + ' ' + Y(112) + ' ' + X(13.5) + ' ' + Y(112) + ' ' + X(15) + ' ' + Y(60) + 'Z', 'v-done-area');
    b += rect(X(17), Y(60), X(20.5) - X(17), Y(28) - Y(60), 'v-amber-area', 3);
    b += path(solar, 'v-amber-line') + path(load, 'v-ink-line');
    [0, 6, 12, 18, 24].forEach(function (h) { b += text(X(h), 154, (h < 10 ? '0' : '') + h + 'h', 'v-muted', 'middle', 9.5); });
    b += text(X(12), Y(76), t('charge', 'sạc'), 'v-ink') + text(X(18.7), Y(66), t('discharge', 'xả'), 'v-ink');
    b += rect(30, 166, 12, 4, 'v-amber-fill', 1) + text(46, 171, t('solar', 'điện mặt trời'), 'v-muted', 'start', 10);
    b += rect(136, 166, 12, 4, 'v-ink', 1) + text(152, 171, t('factory load', 'phụ tải nhà máy'), 'v-muted', 'start', 10);
    b += text(342, 12, t('Schematic, not project data', 'Sơ đồ minh hoạ, không phải số liệu dự án'), 'v-muted', 'end', 9.5);
    return svg(360, 178, b, t('Battery shifting solar through the day', 'Pin lưu trữ dịch chuyển điện mặt trời trong ngày'));
  }

  function banks(t) {
    var b = '';
    [[60, 'Việt Nam', 'Vietnam'], [180, 'Philippines', 'Philippines'], [300, 'Indonesia', 'Indonesia']].forEach(function (c) {
      b += dot(c[0], 34, 20, 'v-box-accent') + path('M' + (c[0] - 9) + ' 42h18M' + (c[0] - 7) + ' 40v-10M' + c[0] + ' 40v-10M' + (c[0] + 7) + ' 40v-10M' + (c[0] - 11) + ' 29l11-7 11 7z', 'v-ink-line');
      b += text(c[0], 70, t(c[2], c[1])) + arrow(c[0], 78, 180 + (c[0] - 180) * 0.35, 100, 'v-flow');
    });
    b += box(92, 104, 176, 34, ['Greening the Banks'], 'v-box-accent');
    ['PACTA', 'TRISK', 'PCAF'].forEach(function (s, i) { b += box(92 + i * 61, 146, 54, 24, [s]); });
    b += text(180, 188, t('transition-risk training · developers ⇄ lenders', 'đào tạo rủi ro chuyển đổi · chủ đầu tư ⇄ ngân hàng'), 'v-muted', 'middle', 10);
    return svg(360, 196, b, t('Bank capacity building in three countries', 'Nâng cao năng lực ngân hàng tại ba nước'));
  }

  function funnel(t) {
    var steps = [[t('Facility prioritisation', 'Ưu tiên nhà máy'), 10, 292], [t('Technical verification', 'Thẩm định kỹ thuật'), 40, 232],
      [t('Financing pathway', 'Phương án tài trợ'), 70, 172]], b = '';
    steps.forEach(function (s, i) {
      var y = 14 + i * 50, x = s[1], w = s[2];
      b += path('M' + x + ' ' + y + 'h' + w + 'l-30 40h-' + (w - 60) + 'z', i === 2 ? 'v-box-accent' : 'v-box') + text(x + w / 2, y + 25, s[0]);
    });
    for (var k = 0; k < 4; k++) b += factory(308, 14 + k * 38);
    b += text(160, 176, t('Vietnam + Indonesia', 'Việt Nam + Indonesia'), 'v-muted');
    return svg(340, 184, b, t('Clean heat funnel', 'Phễu dự án nhiệt sạch'));
  }

  function converge(t) {
    var tools = ['GACMO', 'CURB', 'PyPSA', 'CIRIS', 'IPCC T1'], b = '';
    tools.forEach(function (s, i) {
      var y = 8 + i * 35;
      b += box(8, y, 78, 27, [s]) + arrow(90, y + 13, 168, 94 + (i - 2) * 9);
    });
    b += dot(226, 94, 54, 'v-box-accent') + text(226, 90, 'BAU', 'v-ink', 'middle', 18) + text(226, 109, '2026–2030', 'v-ink', 'middle', 12);
    b += path('M300 48h38v92h-38z', 'v-box') + path('M308 128v-30M319 128v-58M330 128v-44', 'v-accent-line');
    b += text(319, 156, t('inventory', 'kiểm kê'), 'v-muted', 'middle', 10) + text(226, 168, 'GPC BASIC+', 'v-muted');
    return svg(348, 184, b, t('Five tools cross-checked into one baseline', 'Năm công cụ đối chiếu thành một đường cơ sở'));
  }

  function tiles(t) {
    var items = [
      [t('Policy briefings', 'Bản tin chính sách'), 'M10 4h16l8 8v28H10zM26 4v8h8M15 20h14M15 26h14M15 32h9'],
      [t('RE-Fit / DPPA tools', 'Công cụ RE-Fit / DPPA'), 'M10 4h24v36H10zM15 10h14v7H15zM16 24h2M22 24h2M28 24h2M16 32h2M22 32h2M28 32h2'],
      [t('PV / BESS sizing', 'Định cỡ PV / BESS'), 'M6 14h28v18H6zM34 20h4v6h-4M13 18v10M19 18v10M25 18v10'],
      [t('Industrial EE decks', 'Tài liệu TKNL công nghiệp'), 'M6 8h32v22H6zM22 30v8M14 38h16M12 24l7-7 5 4 8-9']
    ], b = '';
    items.forEach(function (it, i) {
      var x = 6 + (i % 2) * 168, y = 6 + Math.floor(i / 2) * 90;
      b += rect(x, y, 160, 82, i === 1 ? 'v-box-accent' : 'v-box', 10);
      b += '<g transform="translate(' + (x + 58) + ' ' + (y + 8) + ')">' + path(it[1], 'v-ink-line') + '</g>' + text(x + 80, y + 70, it[0], 'v-ink', 'middle', 10.5);
    });
    return svg(340, 186, b, t('CEBA Vietnam outputs', 'Sản phẩm cho CEBA Việt Nam'));
  }

  /* ---------------- Shire Oak ---------------- */
  function bars(rows, max, label) {
    var b = '';
    rows.forEach(function (r, i) {
      var y = 8 + i * 46, w = Math.max(4, Math.sqrt(r.v / max) * 340);
      if (r.linear) w = Math.max(4, r.v / max * 340);
      b += text(10, y + 10, r.name, 'v-ink', 'start', 11.5) + text(350, y + 10, r.tag, 'v-muted', 'end', 10);
      b += rect(10, y + 17, 340, 17, 'v-track', 4) + rect(10, y + 17, w, 17, r.cls || 'v-accent-fill', 4);
    });
    return svg(360, 12 + rows.length * 46, b, label);
  }

  function portfolio(t) {
    var b = text(180, 56, '30 MW', 'v-accent', 'middle', 54) + text(180, 76, t('industrial rooftop solar portfolio', 'danh mục điện mặt trời mái nhà xưởng'), 'v-muted', 'middle', 11.5);
    for (var i = 0; i < 30; i++) b += panel(14 + (i % 10) * 34, 92 + Math.floor(i / 10) * 28, 1.1);
    b += text(180, 190, t('1 panel = 1 MW', '1 tấm = 1 MW'), 'v-muted', 'middle', 10);
    return svg(360, 198, b, '30 MW');
  }

  function clientProjects(t) {
    return bars([
      { name: t('Whole portfolio', 'Toàn danh mục'), tag: '30 MW', v: 30, linear: true, cls: 'v-track-strong' },
      { name: t('Beverage group', 'Tập đoàn đồ uống'), tag: '12 MW', v: 12, linear: true },
      { name: t('Industrial real estate owner', 'Chủ bất động sản công nghiệp'), tag: '10 MW', v: 10, linear: true, cls: 'v-done-fill' }
    ], 30, t('Client projects by capacity', 'Dự án khách hàng theo công suất'));
  }

  function stages(t) {
    var names = [t('Opportunity', 'Cơ hội'), t('Technical approval', 'Phê duyệt kỹ thuật'), t('Equipment procurement', 'Mua sắm thiết bị'),
      t('Construction monitoring', 'Giám sát thi công'), t('Operation', 'Vận hành')], b = '';
    names.forEach(function (n, i) {
      var y = 20 + i * 44;
      if (i < 4) b += path('M40 ' + (y + 15) + 'v14', 'v-flow-dash');
      b += dot(40, y, 14, i === 4 ? 'v-box-accent' : 'v-box') + text(40, y + 4, String(i + 1)) + rect(66, y - 15, 240, 30, i === 4 ? 'v-box-accent' : 'v-box') + text(80, y + 4, n, 'v-ink', 'start', 12);
    });
    return svg(320, 216, b, t('Delivery stages', 'Các giai đoạn triển khai'));
  }

  function clients(t) {
    var b = '';
    for (var i = 0; i < 30; i++) {
      var x = 36 + (i % 10) * 30, y = 22 + Math.floor(i / 10) * 40;
      b += dot(x, y, 6, 'v-accent-fill') + path('M' + (x - 10) + ' ' + (y + 20) + 'a10 10 0 0 1 20 0z', 'v-accent-fill');
    }
    b += text(335, 66, '+', 'v-accent', 'middle', 28);
    b += text(180, 154, '30+', 'v-ink', 'middle', 30) + text(180, 174, t('clients · bi-monthly progress reports', 'khách hàng · báo cáo tiến độ định kỳ'), 'v-muted');
    return svg(360, 184, b, t('More than thirty clients', 'Hơn ba mươi khách hàng'));
  }

  /* ---------------- ERM ---------------- */
  function dueDiligence(t) {
    return bars([
      { name: t('Gas power + offshore gas', 'Điện khí + mỏ khí ngoài khơi'), tag: '3,000 MW · ESIA · IFC', v: 3000, cls: 'v-amber-fill' },
      { name: t('Supercritical coal power', 'Nhiệt điện than'), tag: '1,320 MW · ' + t('gap analysis', 'phân tích khoảng cách'), v: 1320, cls: 'v-track-strong' },
      { name: t('Nearshore wind', 'Điện gió gần bờ'), tag: '78 MW · ' + t('red flag', 'rà soát rủi ro'), v: 78 },
      { name: t('Solar farm', 'Nhà máy điện mặt trời'), tag: '50 MW · ' + t('red flag', 'rà soát rủi ro'), v: 50, cls: 'v-done-fill' },
      { name: t('Floating solar', 'Điện mặt trời nổi'), tag: '47.5 MW · IESE · ADB', v: 47.5, cls: 'v-done-fill' }
    ], 3000, t('Selected due diligence by capacity (square-root scale)', 'Một số thẩm định theo công suất (thang căn bậc hai)'));
  }

  /* Invented geometry: these illustrate the map types and show no real site. */
  function maps(t) {
    function frame(x, y, title, body) {
      return rect(x, y, 148, 108, 'v-box', 8) + '<g transform="translate(' + x + ' ' + y + ')">' + body + '</g>' + text(x + 74, y + 122, title, 'v-muted', 'middle', 10);
    }
    var bio = path('M8 76C30 60 44 84 66 70S108 40 140 52V100H8Z', 'v-water') + path('M20 22c14-14 38-8 36 8s-20 12-30 20-18-14-6-28z', 'v-done-area') +
      path('M96 14c20-6 40 8 30 22s-28 2-34 14-14-28 4-36z', 'v-amber-area') + turbine(70, 66, 0.7) + turbine(90, 60, 0.7) + turbine(110, 52, 0.7);
    var prot = dot(78, 54, 44, 'v-ring') + dot(78, 54, 26, 'v-ring') + path('M14 18l26-8 14 16-12 20-24-6z', 'v-done-area') +
      path('M108 62l26 6-6 26-28-8z', 'v-done-area') + rect(70, 47, 16, 14, 'v-amber-fill', 2);
    var rec = path('M6 92C40 70 60 40 142 22', 'v-ink-line') + turbine(40, 44, 0.7) + turbine(62, 30, 0.7) + turbine(84, 22, 0.7);
    [[30, 84], [66, 64], [108, 52], [124, 82], [92, 88]].forEach(function (p, i) { rec += rect(p[0], p[1], 8, 8, i % 2 ? 'v-accent-fill' : 'v-amber-fill', 1) + dot(p[0] + 4, p[1] + 4, 11, 'v-ring'); });
    var b = frame(4, 4, t('Biodiversity screening', 'Sàng lọc đa dạng sinh học'), bio) + frame(164, 4, t('Protected-area buffers', 'Vùng đệm khu bảo tồn'), prot) +
      frame(84, 134, t('Sensitive receptors', 'Đối tượng nhạy cảm'), rec);
    b += text(280, 214, t('Schematic', 'Sơ đồ'), 'v-muted', 'middle', 10) + text(280, 228, t('no real site', 'giả định'), 'v-muted', 'middle', 9.5);
    return svg(320, 266, b, t('Schematic screening maps', 'Bản đồ sàng lọc minh hoạ'));
  }

  function scope(t) {
    var sectors = [t('Wind', 'Gió'), t('Solar', 'Mặt trời'), t('Floating', 'Nổi'), t('Coal', 'Than'), t('Oil & gas', 'Dầu khí'),
      t('Petrochem', 'Hoá dầu'), t('Hospital', 'Bệnh viện'), t('EV plant', 'Xe điện'), t('Cement', 'Xi măng')];
    var b = text(150, 36, '20+', 'v-accent', 'middle', 36) + text(150, 54, t('infrastructure projects', 'dự án hạ tầng'), 'v-muted');
    sectors.forEach(function (s, i) { b += box(6 + (i % 3) * 98, 66 + Math.floor(i / 3) * 30, 92, 24, [s]); });
    ['ESIA', 'ESMP', 'LRP', 'SEP', 'ESDD'].forEach(function (s, i) { b += box(6 + i * 58.5, 164, 54, 24, [s], 'v-box-accent'); });
    return svg(300, 194, b, t('Sectors and report types', 'Lĩnh vực và loại báo cáo'));
  }

  /* ---------------- Thesis ---------------- */
  function pipeline(t) {
    var steps = [[t('1,180', '1.180'), t('Read', 'Đọc'), t('screened literature', 'sàng lọc tài liệu')], ['15', t('Ask', 'Hỏi'), t('interviews', 'phỏng vấn')],
      ['217', t('Count', 'Đếm'), t('impact reports', 'báo cáo tác động')]], b = '';
    steps.forEach(function (s, i) {
      var y = 6 + i * 48;
      b += rect(10, y, 200, 40, 'v-box', 8) + text(38, y + 26, s[0], 'v-accent', 'middle', 15) + text(66, y + 17, s[1], 'v-ink', 'start', 12) +
        text(66, y + 31, s[2], 'v-muted', 'start', 10) + arrow(212, y + 20, 244, 76 + (i - 1) * 10);
    });
    b += dot(282, 76, 34, 'v-box-accent') + text(282, 76, '4', 'v-ink', 'middle', 24) + text(282, 93, t('themes', 'chủ đề'), 'v-ink', 'middle', 10);
    return svg(324, 148, b, t('Method: read, ask, count', 'Phương pháp: đọc, hỏi, đếm'));
  }

  function themeNames(t) {
    return [t('Safeguard implementation', 'Thực thi chính sách an toàn'), t('Social equity', 'Công bằng xã hội'),
      t('Climate', 'Khí hậu'), t('Life cycle + circularity', 'Vòng đời + tuần hoàn')];
  }
  var THEME_CLS = ['v-accent-fill', 'v-done-fill', 'v-amber-fill', 'v-track-strong'];

  function coverage(t, data) {
    var names = themeNames(t), verdict = [t('holds', 'đứng vững'), t('holds', 'đứng vững'), t('softened', 'giảm nhẹ'), t('holds', 'đứng vững')];
    return bars(data.map(function (d, i) {
      return { name: names[i], tag: Math.round(d.passages * 100) + '% · ' + verdict[i], v: d.passages, linear: true, cls: THEME_CLS[i] };
    }), 0.5, t('Share of passages per theme', 'Tỷ lệ đoạn văn theo chủ đề'));
  }

  var CODE_VI = {
    'Implementation Capacity': 'Năng lực thực thi', 'Climate Resilience': 'Chống chịu khí hậu', 'Cost Effectiveness': 'Hiệu quả chi phí',
    'Biodiversity Concern': 'Đa dạng sinh học', 'Land Acquisition': 'Thu hồi đất', 'Guidance Availability': 'Sẵn có hướng dẫn',
    'Circular Economy': 'Kinh tế tuần hoàn', 'Smart Infrastructure': 'Hạ tầng thông minh', 'Capacity Building': 'Nâng cao năng lực',
    'Carbon Intensity': 'Cường độ carbon', 'Offset Strategy': 'Chiến lược bù trừ', 'Technical Locality': 'Kỹ thuật địa phương',
    'Social Equity': 'Công bằng xã hội', 'Rural Development': 'Phát triển nông thôn', 'Project Integration': 'Tích hợp dự án',
    'Standards Alignment': 'Hài hoà tiêu chuẩn'
  };
  function codes(t, data) {
    var rows = data.slice().sort(function (a, b) { return b[2] - a[2]; }), b = '';
    rows.forEach(function (r, i) {
      var y = 4 + i * 15.5;
      b += text(150, y + 10, t(r[0], CODE_VI[r[0]] || r[0]), 'v-ink', 'end', 10) + rect(156, y + 1, r[2] / 5 * 132, 11, THEME_CLS[r[1]], 2) +
        text(160 + r[2] / 5 * 132, y + 10, r[2].toFixed(1), 'v-muted', 'start', 9);
    });
    return svg(320, 256, b, t('Mean score per interview code', 'Điểm trung bình theo mã phỏng vấn'));
  }

  function replication(t) {
    function col(x, year, time, lines, lang, cls) {
      return rect(x, 6, 142, 150, cls, 10) + text(x + 71, 30, year, 'v-muted', 'middle', 13) + text(x + 71, 70, time, 'v-ink', 'middle', 24) +
        text(x + 71, 112, lines, 'v-accent', 'middle', 28) + text(x + 71, 132, lang, 'v-muted', 'middle', 10.5);
    }
    var b = col(6, '2020', t('~6 months', '~6 tháng'), '116', t('lines of R, by hand', 'dòng R, viết tay'), 'v-box') +
      col(172, '2026', t('28 min', '28 phút'), '723', t('lines of Python, agent', 'dòng Python, tác tử'), 'v-box-accent') + arrow(150, 80, 168, 80);
    return svg(320, 162, b, t('2020 thesis versus 2026 replication', 'Luận văn 2020 so với tái lập 2026'));
  }

  return {
    aggregate: aggregate, battery: battery, banks: banks, funnel: funnel, converge: converge, tiles: tiles,
    portfolio: portfolio, clientProjects: clientProjects, stages: stages, clients: clients,
    dueDiligence: dueDiligence, maps: maps, scope: scope,
    pipeline: pipeline, coverage: coverage, codes: codes, replication: replication, themeNames: themeNames,
    kit: { svg: svg, text: text, rect: rect, path: path, dot: dot, arrow: arrow, box: box, factory: factory }
  };
})();
