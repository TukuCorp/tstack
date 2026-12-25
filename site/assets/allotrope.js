/* The Allotrope space: project reels and the company deck. `tree` is [direction, first share, first, second]. */
window.ALLOTROPE = (function () {
  var V = window.Visuals, C = window.AllotropeCharts, R = window.Reel;

  function photo(name, en, vi) { return { kind: 'photo', name: name, cap: [en, vi] }; }
  function chart(draw, en, vi) { return { kind: 'chart', draw: draw, cap: [en, vi] }; }
  function film(name, vid, en, vi) { return { kind: 'youtube', name: name, vid: vid, cap: [en, vi] }; }
  function slide(n, en, vi) { return { kind: 'slide', name: 'slide-' + n, cap: [en, vi] }; }
  function reel(id, title, tag, items) {
    return { id: id, title: title, tag: tag, weight: 1.15, body: function (t) { return R.html(t, id, t(title[0], title[1]), items); } };
  }

  var proc = reel('proc', ['Procurement + DPPA', 'Mua sắm điện + DPPA'], 'RFP', [
    photo('al-dppa-panel-hcm', 'DPPA panel moderated by Tung Ho, Ho Chi Minh City, July 2026.', 'Tọa đàm DPPA do Hồ Anh Tùng điều phối, TP.HCM, tháng 7/2026.'),
    chart(C.rfp, 'Vietnam’s largest group request for proposals for rooftop solar.', 'Đợt mời thầu điện mặt trời mái nhà theo nhóm lớn nhất Việt Nam.'),
    chart(V.aggregate, 'Group rooftop-solar tender, with private-sector input on the DPPA pilot.', 'Mời thầu điện mặt trời mái nhà theo nhóm, góp ý khu vực tư nhân cho thí điểm DPPA.'),
    photo('al-dppa-tables', 'DPPA workshop for manufacturers, Hanoi, October 2026.', 'Hội thảo DPPA cho nhà sản xuất, Hà Nội, tháng 10/2026.'),
    photo('al-dppa-room', 'Deal-room exercise: one table’s DPPA steps, eligibility to registration, October 2026.', 'Bài tập đàm phán: các bước DPPA từ điều kiện tham gia đến đăng ký, tháng 10/2026.'),
    photo('al-dppa-curves-2025', 'DPPA negotiation scenario with hourly curves, Hanoi, June 2025.', 'Tình huống đàm phán DPPA với đồ thị theo giờ, Hà Nội, tháng 6/2025.')
  ]);

  var bess = reel('bess', ['Battery pilot', 'Thí điểm pin lưu trữ'], 'BESS', [
    { kind: 'video', name: 'al-bess', cap: ['Clips from the pilot film: one of Vietnam’s first behind-the-meter industrial batteries.',
      'Trích phim dự án: một trong những hệ pin sau công tơ đầu tiên cho công nghiệp tại Việt Nam.'] },
    chart(C.bessSpec, 'Installed in Saigon Hi-Tech Park, announced May 2023.', 'Lắp đặt tại Khu Công nghệ cao TP.HCM, công bố tháng 5/2023.'),
    photo('al-bess-visit', 'Site visit at the battery cabinets, Ho Chi Minh City.', 'Thăm tủ pin tại công trường, TP.HCM.'),
    chart(V.battery, 'How storage moves midday solar into the evening.', 'Pin dịch chuyển điện mặt trời buổi trưa sang buổi tối.'),
    chart(C.returns, 'Illustrative factory case from CEBA Academy training, July 2026. Not an offer.', 'Phương án minh hoạ cho một nhà máy, tập huấn CEBA tháng 7/2026. Không phải chào giá.'),
    chart(C.finance, 'Same illustrative case: investment, value and debt cover.', 'Cùng phương án minh hoạ: vốn đầu tư, giá trị và khả năng trả nợ.'),
    film('yt-bess', 'gI9ALtRTujQ', 'Full pilot film, 6 minutes, on YouTube.', 'Phim dự án đầy đủ, 6 phút, trên YouTube.')
  ]);

  var banks = reel('banks', ['Greening the Banks', 'Greening the Banks'], 'VN · PH · ID', [
    photo('al-bank-launch-2023', 'Closed-door matchmaking of banks and corporates, Ho Chi Minh City, November 2023.', 'Kết nối kín giữa ngân hàng và doanh nghiệp, TP.HCM, tháng 11/2023.'),
    photo('al-bank-2025', 'Green finance workshop for banks, Hanoi, April 2025.', 'Hội thảo tài chính xanh cho ngân hàng, Hà Nội, tháng 4/2025.'),
    chart(C.stakeholders, 'Network built in Vietnam: banks, investors, regulators and government partners.', 'Mạng lưới tại Việt Nam: ngân hàng, nhà đầu tư, cơ quan quản lý và đối tác chính phủ.'),
    chart(V.banks, 'Capacity building for lenders, with transition-risk stress testing and PCAF sector mapping.', 'Nâng cao năng lực cho ngân hàng, gồm kiểm tra sức chịu đựng rủi ro chuyển đổi và ánh xạ ngành PCAF.'),
    photo('al-bank-talk-2023', 'Table discussion at the 2023 matchmaking.', 'Thảo luận nhóm tại buổi kết nối 2023.'),
    photo('al-bank-match-2023', 'One-to-one matchmaking table, 2023.', 'Bàn kết nối trực tiếp, 2023.'),
    film('yt-banks-launch', 'SXz30fQ4IsU', 'Vietnam launch webinar, 2022, on YouTube.', 'Hội thảo ra mắt tại Việt Nam, 2022, trên YouTube.'),
    film('yt-banks-bess', 'ZlvQo5gAW18', 'Battery storage session for lenders, Philippines, November 2024.', 'Phiên pin lưu trữ cho bên cho vay, Philippines, tháng 11/2024.')
  ]);

  /* A pane that is one diagram and its caption */
  function single(id, title, tag, draw, en, vi) {
    return { id: id, title: title, tag: tag, body: function (t) { return '<div class="viz">' + draw(t) + '</div><p class="viz-cap">' + t(en, vi) + '</p>'; } };
  }

  var heat = single('heat', ['Clean heat + EE', 'Nhiệt sạch + TKNL'], 'VN · ID', V.funnel,
    'Apparel supplier decarbonisation: pick facilities, verify technically, find financing.',
    'Giảm phát thải nhà cung cấp dệt may: chọn nhà máy, thẩm định kỹ thuật, tìm nguồn vốn.');

  var haiphong = single('haiphong', ['Hai Phong GHG + BAU', 'KNK + BAU Hải Phòng'], 'city', V.converge,
    'City greenhouse-gas inventory and 2026–2030 business-as-usual benchmarks.',
    'Kiểm kê khí nhà kính thành phố và kịch bản phát triển thông thường 2026–2030.');

  var ceba = reel('ceba', ['CEBA Vietnam', 'CEBA Việt Nam'], 'academy', [
    photo('al-ceba-group-hn', 'Clean Energy Procurement Academy, Hanoi, October 2026.', 'Học viện Thu mua Năng lượng Sạch, Hà Nội, tháng 10/2026.'),
    photo('al-ceba-panel-hn', 'Off-site solutions panel moderated by Tung Ho, Hanoi, October 2026.', 'Tọa đàm giải pháp ngoài cơ sở do Hồ Anh Tùng điều phối, Hà Nội, tháng 10/2026.'),
    photo('al-ceba-banners-hcm', 'At the door, Ho Chi Minh City, 2–3 July 2026.', 'Trước phòng họp, TP.HCM, 2–3/7/2026.'),
    photo('al-ceba-tables-hcm', 'Table exercise, Ho Chi Minh City, July 2026.', 'Bài tập nhóm, TP.HCM, tháng 7/2026.'),
    photo('al-ceba-room-hn', 'Training session, Hanoi, October 2026.', 'Phiên đào tạo, Hà Nội, tháng 10/2026.'),
    photo('al-ceba-hands-hn', 'From the stage, Hanoi, October 2026.', 'Nhìn từ sân khấu, Hà Nội, tháng 10/2026.'),
    photo('al-ceba-group-2025', 'Academy class, Hanoi, June 2025.', 'Lớp học của Học viện, Hà Nội, tháng 6/2025.'),
    chart(C.suppliers, 'Training led by the Allotrope Vietnam team as CEBA’s local partner.', 'Đội ngũ Allotrope Việt Nam dẫn dắt đào tạo với vai trò đối tác địa phương của CEBA.'),
    chart(V.tiles, 'Policy briefings and hands-on sessions for corporate energy buyers.', 'Bản tin chính sách và buổi thực hành cho doanh nghiệp mua điện.'),
    film('yt-ceba', 'JYZRyce3rlM', 'CEBA film on the Academy across Asia, 2026.', 'Phim của CEBA về Học viện tại châu Á, 2026.')
  ]);

  var vn = reel('vn', ['Vietnam since 2018', 'Việt Nam từ 2018'], '2018–', [
    chart(C.timeline, 'Allotrope in Vietnam: programme, team, company.', 'Allotrope tại Việt Nam: chương trình, đội ngũ, công ty.'),
    chart(C.events, 'Selected Vietnam events from dated records, 2021–2026.', 'Một số sự kiện tại Việt Nam theo hồ sơ có ngày, 2021–2026.'),
    photo('al-vn-training-2022', 'Rooftop solar training workshop, 2022.', 'Tập huấn điện mặt trời mái nhà, 2022.'),
    photo('al-vn-tables-2025', 'Working group at the May 2025 academy, Hanoi.', 'Làm việc nhóm tại Học viện tháng 5/2025, Hà Nội.')
  ]);

  var slides = reel('slides', ['Company deck', 'Bản giới thiệu'], '2026', [
    slide(1, 'Allotrope Vietnam portfolio overview, 2026.', 'Tổng quan danh mục Allotrope Việt Nam, 2026.'),
    slide(2, 'What Allotrope Partners does.', 'Allotrope Partners làm gì.'),
    slide(8, 'Industrial decarbonisation across Vietnam’s industrial parks.', 'Giảm phát thải công nghiệp tại các khu công nghiệp Việt Nam.'),
    slide(12, 'Contact page.', 'Trang liên hệ.')
  ]);

  return {
    id: 'allotrope', name: ['Allotrope', 'Allotrope'], years: '2021–', heroes: ['ceba', 'bess', 'banks', 'proc'],
    tree: ['right', 0.4, ['down', 0.54, 'banks', 'proc'], ['right', 0.5,
      ['down', 0.333, 'bess', ['down', 0.5, 'heat', 'haiphong']], ['down', 0.333, 'ceba', ['down', 0.5, 'vn', 'slides']]]],
    panes: [proc, bess, banks, heat, haiphong, ceba, vn, slides]
  };
})();
