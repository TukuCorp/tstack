/* The four career spaces and their panes. Each pane: short title, tag, one visual or reel, and a caption.
   Allotrope lives in allotrope.js. `tree` is the opening tiling: [direction, first child's share, first, second]. */
window.SPACES = (function () {
  var V = window.Visuals, D = window.SITE_DATA;

  function fig(t, html, en, vi, extra) {
    return '<div class="viz' + (extra ? ' ' + extra : '') + '">' + html + '</div><p class="viz-cap">' + t(en, vi) + '</p>';
  }
  function photo(t, name, en, vi) {
    return '<figure><img data-src="media/' + name + '.webp" alt="' + t(en, vi) + '"><figcaption>' + t(en, vi) + '</figcaption></figure>';
  }
  function legend(items) {
    return '<p class="viz-legend">' + items.map(function (i) { return '<span><i class="' + i[0] + '"></i>' + i[1] + '</span>'; }).join('') + '</p>';
  }
  function canvas(t, kind, en, vi) { return '<canvas data-chart="' + kind + '" role="img" aria-label="' + t(en, vi) + '"></canvas>'; }
  /* A pane whose body is one diagram from visuals.js */
  function chart(id, title, tag, draw, caption) {
    return { id: id, title: title, tag: tag, body: function (t) { return fig(t, draw(t), caption[0], caption[1]); } };
  }

  var soTree = ['right', 0.5, ['down', 0.5, 'so-portfolio', 'so-projects'], ['down', 0.5, 'so-delivery', 'so-clients']];
  var shireoak = {
    id: 'shireoak', name: ['Shire Oak', 'Shire Oak'], years: '2020–21', tree: soTree,
    heroes: D.soPhotos.length ? ['so-return', 'so-photos', 'so-portfolio', 'so-delivery'] : null,
    panes: [
      chart('so-portfolio', ['Portfolio', 'Danh mục'], '30 MW', V.portfolio,
        ['Senior Project Manager, Shire Oak International Vietnam: rooftop projects from opportunity to operation.',
          'Quản lý Dự án cấp cao, Shire Oak International Việt Nam: dự án mái nhà xưởng từ cơ hội đến vận hành.']),
      chart('so-delivery', ['Delivery', 'Triển khai'], 'EPC', V.stages,
        ['Technical approval, equipment procurement and construction monitoring.', 'Phê duyệt kỹ thuật, mua sắm thiết bị và giám sát thi công.']),
      chart('so-projects', ['Client projects', 'Dự án khách hàng'], '12 + 10 MW', V.clientProjects,
        ['Project management and financing: model review, commercial terms, permits, contract compliance.',
          'Quản lý dự án và tài trợ: rà soát mô hình, điều khoản thương mại, giấy phép, tuân thủ hợp đồng.']),
      chart('so-clients', ['Client interface', 'Làm việc với khách hàng'], 'post-sales', V.clients,
        ['Delivery schedule, design updates and EPC qualifications, reported to each client.',
          'Tiến độ bàn giao, cập nhật thiết kế và năng lực tổng thầu, báo cáo cho từng khách hàng.'])
    ]
  };
  if (D.soPhotos.length) {
    shireoak.panes.push({ id: 'so-photos', title: ['Rooftop sites', 'Công trình mái nhà'], tag: 'photo', weight: 1.6, body: function (t) {
      var credit = D.soPhotos.some(function (p) { return p.web; }) ? '<p class="viz-cap">' +
        t('Shire Oak International rooftop projects in Vietnam, commissioned 2020. Photos and figures: ', 'Dự án mái nhà của Shire Oak International tại Việt Nam, vận hành năm 2020. Ảnh và số liệu: ') +
        '<a href="https://shireoakinternational.asia/leap-portfolio-category/our-projects/" target="_blank" rel="noopener">' + t('company website', 'trang web công ty') + '</a></p>' : '';
      return '<div class="viz"><div class="gallery">' + D.soPhotos.map(function (p) { return photo(t, p.n, p.en, p.vi); }).join('') + '</div></div>' + credit;
    } });
    /* Own photos from a 2026 visit back to one Shire Oak site (no panels in frame, so no claim about them) */
    var back = [['ret-1', 'Factory roofs from the parapet', 'Mái nhà xưởng nhìn từ lan can'], ['ret-2', 'Roofs and water treatment', 'Mái xưởng và khu xử lý nước'],
      ['ret-3', 'Roofs towards the fields', 'Mái xưởng hướng ra cánh đồng'], ['ret-4', 'Between the plant buildings', 'Giữa các dãy nhà máy']];
    shireoak.tree = ['right', 0.444, 'so-photos', ['right', 0.5,
      ['down', 0.333, 'so-portfolio', ['down', 0.5, 'so-delivery', 'so-projects']], ['down', 0.5, 'so-clients', 'so-return']]];
    shireoak.panes.push({ id: 'so-return', title: ['Return visit', 'Thăm lại'], tag: '2026', weight: 1.1, body: function (t) {
      return window.Reel.html(t, 'so-return', t('Return visit', 'Thăm lại'), back.map(function (b) {
        return { kind: 'photo', name: b[0], cap: [b[1] + '. Return visit to a Shire Oak site, Tay Ninh, 2026.', b[2] + '. Thăm lại một công trình Shire Oak, Tây Ninh, 2026.'] };
      }));
    } });
  }

  var erm = {
    id: 'erm', name: ['ERM', 'ERM'], years: '2017–20', heroes: ['erm-field', 'erm-video', 'erm-dd', 'erm-maps'],
    tree: ['right', 0.444, 'erm-video', ['right', 0.5, ['down', 0.5, 'erm-field', 'erm-dd'], ['down', 0.5, 'erm-maps', 'erm-scope']]],
    panes: [
      { id: 'erm-video', title: ['At sea', 'Trên biển'], tag: 'video', body: function (t) {
        return fig(t, '<video data-src="media/erm-boat.mp4" data-poster="media/erm-boat.jpg" data-autoplay muted loop playsinline preload="metadata" aria-label="' + t('Boat heading out in rough seas', 'Thuyền ra khơi khi biển động') + '"></video>',
          'Marine survey in rough seas. Environmental, Social and Sustainability Consultant, ERM Vietnam.',
          'Khảo sát biển khi sóng lớn. Chuyên viên tư vấn Môi trường, Xã hội và Bền vững, ERM Việt Nam.');
      } },
      { id: 'erm-field', title: ['In the field', 'Đi hiện trường'], tag: 'photo', body: function (t) {
        return '<div class="viz"><div class="gallery">' + photo(t, 'erm-sea', 'Wind farm sea survey', 'Khảo sát biển cho điện gió') +
          photo(t, 'erm-wind', 'Nearshore wind, 2018', 'Điện gió gần bờ, 2018') + photo(t, 'erm-solar', 'Solar farm survey', 'Khảo sát nhà máy điện mặt trời') +
          photo(t, 'erm-field', 'Rural site visit', 'Thăm địa điểm nông thôn') + '</div></div>';
      } },
      chart('erm-dd', ['Due diligence', 'Thẩm định'], 'MW', V.dueDiligence,
        ['Selected projects under lender standards. Bar length uses a square-root scale.', 'Một số dự án theo tiêu chuẩn bên cho vay. Độ dài cột theo thang căn bậc hai.']),
      chart('erm-maps', ['Maps', 'Bản đồ'], 'GIS', V.maps,
        ['Desk screening: habitats, protected areas, receptors.', 'Sàng lọc tại bàn: sinh cảnh, khu bảo tồn, đối tượng nhạy cảm.']),
      chart('erm-scope', ['Scope', 'Phạm vi'], '2017–20', V.scope,
        ['Scoping, baselines, impact prediction, alternatives, monitoring.', 'Xác định phạm vi, hiện trạng nền, dự báo tác động, phương án thay thế, giám sát.'])
    ]
  };

  var thesis = {
    id: 'thesis', name: ['Master Thesis', 'Luận văn Thạc sĩ'], years: '2020', heroes: ['th-topics', 'th-screen', 'th-corpus', 'th-codes'],
    tree: ['right', 0.294, 'th-screen', ['right', 0.333, ['down', 0.333, 'th-question', ['down', 0.5, 'th-topics', 'th-figures']],
      ['right', 0.5, ['down', 0.5, 'th-corpus', 'th-themes'], ['down', 0.5, 'th-codes', 'th-replication']]]],
    panes: [
      chart('th-question', ['The question', 'Câu hỏi'], 'MSc', V.pipeline,
        ['Do development banks’ safeguard rules leave gaps that hold back sustainable infrastructure in Asia?',
          'Chính sách an toàn của các ngân hàng phát triển có khoảng trống cản trở hạ tầng bền vững ở châu Á không?']),
      { id: 'th-screen', title: ['Screening in 3D', 'Sàng lọc 3D'], tag: '1,180', body: function (t) {
        var s = D.screenSizes;
        return '<div class="viz">' + canvas(t, 'screen', '1,180 abstracts in three dimensions', '1.180 bản tóm tắt trong không gian ba chiều') + '</div>' +
          legend([['k-accent', 'EIA ' + s[0]], ['k-done', 'MDB ' + s[1]], ['k-amber', t('Sustainable infra ', 'Hạ tầng bền vững ') + s[4]], ['k-muted', t('Screened out ', 'Loại ') + (s[2] + s[3])]]) +
          '<p class="viz-cap">' + t('Drag to turn. 2026 rebuild of the literature screen.', 'Kéo để xoay. Dựng lại năm 2026 bước sàng lọc tài liệu.') + '</p>';
      } },
      { id: 'th-topics', title: ['Nine topics', 'Chín chủ đề'], tag: '3D', body: function (t) {
        return fig(t, canvas(t, 'topics', 'Top word weights for nine topics', 'Trọng số từ hàng đầu của chín chủ đề'),
          'Topic model on the impact reports: six top-word weights for each of nine topics (2026 rerun). Drag to turn.',
          'Mô hình chủ đề trên báo cáo tác động: trọng số sáu từ hàng đầu của mỗi chủ đề (chạy lại 2026). Kéo để xoay.');
      } },
      { id: 'th-figures', title: ['2020 figures', 'Hình năm 2020'], tag: 'R', weight: 1.3, body: function (t) {
        return '<div class="viz"><div class="gallery stack">' + photo(t, 'thesis-topics', 'Nine topics, thesis appendix', 'Chín chủ đề, phụ lục luận văn') +
          photo(t, 'thesis-revtools', 'Literature screen in revtools', 'Sàng lọc tài liệu bằng revtools') + '</div></div>';
      } },
      { id: 'th-corpus', title: ['Corpus map', 'Bản đồ ngữ liệu'], tag: String(D.corpus.length), body: function (t) {
        return '<div class="viz">' + canvas(t, 'corpus', 'Map of the impact reports by similarity', 'Bản đồ báo cáo tác động theo độ tương đồng') + '</div>' +
          legend([['k-muted', t('Monitoring', 'Giám sát')], ['k-accent', t('Construction', 'Thi công')], ['k-amber', t('Land + people', 'Đất + người dân')], ['k-done', t('Nature', 'Thiên nhiên')]]) +
          '<p class="viz-cap">' + t('Each dot is one report. No cluster formed around climate.', 'Mỗi chấm là một báo cáo. Không có cụm nào về khí hậu.') + '</p>';
      } },
      { id: 'th-themes', title: ['Four themes', 'Bốn chủ đề'], tag: '2026', body: function (t) {
        return fig(t, V.coverage(t, D.coverage), 'Share of report passages mentioning each theme, with the verdict on the 2020 finding.',
          'Tỷ lệ đoạn văn nhắc đến từng chủ đề, kèm đánh giá lại kết luận năm 2020.');
      } },
      { id: 'th-codes', title: ['Interviews', 'Phỏng vấn'], tag: 'n=' + D.interviews, weight: 1.45, body: function (t) {
        return fig(t, V.codes(t, D.codes), 'Mean score per code across surviving transcripts, scored out of five by a model in 2026.',
          'Điểm trung bình mỗi mã trên các bản ghi còn lại, mô hình chấm trên thang năm (2026).');
      } },
      chart('th-replication', ['Replicated', 'Tái lập'], '2026', V.replication,
        ['A coding agent redid the analysis from a one-page brief.', 'Một tác tử lập trình làm lại phân tích từ bản mô tả một trang.'])
    ]
  };

  return [window.ALLOTROPE, shireoak, erm, thesis, window.SIDEQUEST];
})();
