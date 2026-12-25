/* Allotrope charts. Figures: the company's Vietnam 2026 overview, its May 2023 battery press release, a July 2026
   CEBA Academy training case (illustrative), and a list of dated event records. Colours come from visuals.css. */
window.AllotropeCharts = (function () {
  var K = window.Visuals.kit, svg = K.svg, text = K.text, rect = K.rect, path = K.path, dot = K.dot, arrow = K.arrow;
  function tip(body, s) { return '<g><title>' + s.replace(/&/g, '&amp;').replace(/</g, '&lt;') + '</title>' + body + '</g>'; }
  function num(t, v, digits) { var s = v.toFixed(digits); return t(s, s.replace('.', ',')); }

  function timeline(t) {
    var steps = [['2018', t('Entered Vietnam', 'Vào Việt Nam'), ''],
      ['2021', t('First local', 'Nhân sự'), t('full-time hires', 'toàn thời gian đầu tiên')],
      ['2023', t('Vietnam company', 'Lập công ty'), t('established', 'tại Việt Nam')],
      ['2026', t('6 full-time staff', '6 nhân sự'), t('Hanoi + HCMC', 'Hà Nội + TP.HCM')]];
    var b = path('M20 92H340', 'v-flow');
    steps.forEach(function (s, i) {
      var x = 48 + i * 88, up = i % 2 === 0, y = up ? 34 : 132;
      b += path('M' + x + ' 92V' + (up ? 68 : 116), 'v-grid') + dot(x, 92, 7, i === 3 ? 'v-accent-fill' : 'v-box-accent');
      b += text(x, y, s[0], 'v-accent', 'middle', 18) + text(x, y + 16, s[1], 'v-ink', 'middle', 9.5) + text(x, y + 28, s[2], 'v-muted', 'middle', 9.5);
    });
    return svg(360, 170, b, t('Vietnam timeline 2018 to 2026', 'Mốc thời gian tại Việt Nam 2018–2026'));
  }

  /* date, place: h Hanoi, s Ho Chi Minh City, o online; programme */
  var EVENTS = [['2022-07-21', 'o', 'GTB'], ['2023-07-06', 'o', 'GTB'], ['2023-11-07', 's', 'GTB'], ['2023-11-29', 'o', 'GTB'],
    ['2024-08-22', 'h', 'GTB'], ['2025-04-17', 'h', 'GTB'], ['2025-05-12', 'h', 'CEBA'], ['2025-06-23', 'h', 'CEBA'],
    ['2025-07-09', 'h', 'GTB'], ['2025-09-18', 's', 'CEBA'], ['2026-07-02', 's', 'CEBA'], ['2026-10-15', 'h', 'CEBA']];

  function mark(place, x, y) {
    if (place === 'h') return dot(x, y, 6, 'v-accent-fill');
    if (place === 's') return rect(x - 5.5, y - 5.5, 11, 11, 'v-amber-fill', 2);
    return dot(x, y, 5, 'v-hollow');
  }

  function events(t) {
    var place = { h: t('Hanoi', 'Hà Nội'), s: t('Ho Chi Minh City', 'TP.HCM'), o: t('Online', 'Trực tuyến') }, b = '';
    [1, 4, 7, 10].forEach(function (m) { b += text(52 + (m - 0.5) * 23, 12, t(['Jan', 'Apr', 'Jul', 'Oct'][(m - 1) / 3], 'Th' + m), 'v-muted', 'middle', 9.5); });
    for (var year = 2022; year <= 2026; year++) {
      var y = 32 + (year - 2022) * 25, count = 0;
      b += text(8, y + 4, String(year), 'v-ink', 'start', 11) + path('M48 ' + y + 'H330', 'v-grid');
      EVENTS.forEach(function (e) {
        if (Number(e[0].slice(0, 4)) !== year) return;
        count++;
        var x = 52 + (Number(e[0].slice(5, 7)) - 1 + (Number(e[0].slice(8)) - 1) / 31) * 23;
        b += tip(mark(e[1], x, y), e[0] + ' · ' + e[2] + ' · ' + place[e[1]]);
      });
      b += text(352, y + 4, String(count), 'v-muted', 'end', 11);
    }
    [['h', 70], ['s', 150], ['o', 276]].forEach(function (l) { b += mark(l[0], l[1], 166) + text(l[1] + 11, 170, place[l[0]], 'v-muted', 'start', 10); });
    return svg(360, 178, b, t('Events by year and city', 'Sự kiện theo năm và thành phố'));
  }

  function tiles(items, y) {
    return items.map(function (it, i) {
      var x = 6 + (i % 2) * 176, top = y + Math.floor(i / 2) * 66;
      return rect(x, top, 170, 60, 'v-box', 8) + text(x + 85, top + 30, it[0], 'v-accent', 'middle', 26) + text(x + 85, top + 48, it[1], 'v-ink', 'middle', 10);
    }).join('');
  }

  function rfp(t) {
    var b = tiles([['6', t('apparel brands', 'thương hiệu dệt may')], ['9', t('supply-chain partners', 'đối tác chuỗi cung ứng')],
      ['9', t('facility feasibility studies', 'nghiên cứu khả thi nhà máy')], ['4', t('tools in the toolkit', 'công cụ trong bộ tài liệu')]], 4);
    [t('Engage + study', 'Khảo sát'), t('RFP + bids', 'Mời thầu'), t('Knowledge tools', 'Bộ công cụ')].forEach(function (s, i) {
      b += rect(6 + i * 120, 144, 106, 28, i === 1 ? 'v-box-accent' : 'v-box', 6) + text(59 + i * 120, 162, s, 'v-ink', 'middle', 10.5);
      if (i < 2) b += arrow(114 + i * 120, 158, 124 + i * 120, 158);
    });
    return svg(360, 178, b, t('Group rooftop solar tender in figures', 'Đợt mời thầu điện mặt trời mái nhà gộp qua số liệu'));
  }

  function bessSpec(t) {
    var b = rect(6, 6, 170, 78, 'v-box-accent', 10) + text(91, 48, '224', 'v-accent', 'middle', 34) + text(91, 70, 'kWh', 'v-ink', 'middle', 12) +
      rect(184, 6, 170, 78, 'v-box', 10) + text(269, 48, '100', 'v-accent', 'middle', 34) + text(269, 70, 'kW', 'v-ink', 'middle', 12);
    b += text(180, 106, t('about 2.2 hours at full power', 'khoảng 2,2 giờ ở công suất tối đa'), 'v-muted', 'middle', 11);
    [t('Peak shaving', 'Cắt đỉnh'), t('Load shifting', 'Dịch chuyển tải'), t('Backup', 'Dự phòng')].forEach(function (s, i) {
      b += rect(6 + i * 118, 120, 112, 30, 'v-box', 6) + text(62 + i * 118, 139, s, 'v-ink', 'middle', 10.5);
    });
    return svg(360, 156, b, t('Battery size and uses', 'Quy mô và công dụng hệ pin'));
  }

  function cases(t) {
    return [[t('Solar only', 'Chỉ ĐMT'), t('new tariff', 'biểu giá mới')],[t('Solar + battery', 'ĐMT + pin'), t('current tariff', 'giá hiện hành')],
      [t('Solar + battery', 'ĐMT + pin'), t('new tariff', 'biểu giá mới')], [t('Solar + battery', 'ĐMT + pin'), t('two-part tariff', 'giá 2 thành phần')]];
  }

  /* Small multiples: one row per case, one column per measure, each column on its own scale. */
  function table(t, columns, label) {
    var b = '', width = 250 / columns.length;
    columns.forEach(function (c, j) { b += text(106 + j * width, 12, c.head, 'v-muted', 'start', 9.5); });
    cases(t).forEach(function (name, i) {
      var y = 24 + i * 36, cls = i === 0 ? 'v-track-strong' : 'v-accent-fill';
      b += text(4, y + 11, name[0], 'v-ink', 'start', 10) + text(4, y + 23, name[1], 'v-muted', 'start', 9);
      columns.forEach(function (c, j) {
        var x = 106 + j * width, w = Math.max(2, c.values[i] / Math.max.apply(null, c.values) * (width - 10));
        b += tip(rect(x, y + 3, w, 9, cls, 2) + text(x, y + 25, c.show(c.values[i]), 'v-ink', 'start', 10.5),
          name.join(', ') + ' · ' + c.head + ': ' + c.show(c.values[i]));
      });
    });
    return svg(360, 170, b, label);
  }

  function returns(t) {
    return table(t, [
      { head: t('Clean supply', 'Điện sạch'), values: [35.8, 59.5, 65.5, 65.8], show: function (v) { return num(t, v, 1) + '%'; } },
      { head: t('Savings/year', 'Tiết kiệm/năm'),values: [245, 531, 569, 494], show: function (v) { return '$' + v + 'k'; } },
      { head: t('Equity IRR', 'IRR vốn chủ'), values: [18.7, 18.2, 16.1, 12.4], show: function (v) { return num(t, v, 1) + '%'; } }
    ], t('Four cases: clean supply, savings and equity return', 'Bốn phương án: điện sạch, tiết kiệm và lợi suất'));
  }

  function finance(t) {
    return table(t, [
      { head: t('CapEx', 'Vốn đầu tư'), values: [1.66, 3.68, 4.27, 4.32], show: function (v) { return '$' + num(t, v, 2) + 'M'; } },
      { head: t('25-year NPV', 'NPV 25 năm'), values: [0.80, 1.65, 1.44, 0.59], show: function (v) { return '$' + num(t, v, 2) + 'M'; } },
      { head: t('Average DSCR', 'DSCR trung bình'), values: [1.33, 1.31, 1.21, 1.01], show: function (v) { return num(t, v, 2) + '×'; } }
    ], t('Four cases: investment, value and debt cover', 'Bốn phương án: vốn, giá trị và khả năng trả nợ'));
  }

  function stakeholders(t) {
    var b = '';
    for (var i = 0; i < 160; i++) b += dot(14 + (i % 20) * 17.5, 10 + Math.floor(i / 20) * 12, 4, 'v-accent-fill');
    b += text(180, 136, '160', 'v-ink', 'middle', 32) + text(180, 154, t('local market stakeholders since 2022', 'bên liên quan trong nước từ 2022'), 'v-muted', 'middle', 11);
    [t('Banks', 'Ngân hàng'), t('Developers', 'Chủ đầu tư'), t('Regulators', 'Cơ quan QL'), t('Civil society', 'Tổ chức XH')].forEach(function (s, i) {
      b += rect(4 + i * 89, 164, 85, 24, 'v-box', 6) + text(46.5 + i * 89, 180, s, 'v-ink', 'middle', 9.5);
    });
    return svg(360, 192, b, t('160 local stakeholders, and the four key stakeholder types', '160 bên liên quan trong nước và bốn nhóm chính'));
  }

  function suppliers(t) {
    var b = '';
    for (var i = 0; i < 100; i++) b += rect(12 + (i % 20) * 16.9, 6 + Math.floor(i / 20) * 15, 11, 11, 'v-accent-fill', 2);
    b += text(180, 122, '100+', 'v-ink', 'middle', 36) +
      text(180, 142, t('supply-chain manufacturers trained in person', 'nhà sản xuất được đào tạo trực tiếp'), 'v-muted', 'middle', 11);
    return svg(360, 150, b, t('More than 100 manufacturers trained', 'Hơn 100 nhà sản xuất được đào tạo'));
  }

  return { timeline: timeline, events: events, rfp: rfp, bessSpec: bessSpec, returns: returns, finance: finance,
    stakeholders: stakeholders, suppliers: suppliers };
})();
