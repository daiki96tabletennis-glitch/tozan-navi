/* 温泉旅行の記事を開いたときに周辺の温泉宿を読み込む。取得した情報は保存しない。 */
(function () {
  'use strict';
  var list = document.getElementById('onsen-inns');
  if (!list || !window.fetch) { return; }
  var APP_ID = '8587e8eb-2e6b-4c5b-a252-bda1d325993e';
  var ACCESS_KEY = 'pk_S4w9CvEjuXKkawN67JPoz8TB39xxAZIXNyoYoLB9EBF';
  var AFF_ID = '57384242.53497bb8.57384243.366083eb';
  var API = 'https://openapi.rakuten.co.jp/engine/api/Travel/SimpleHotelSearch/20260731';

  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }

  function info(h) {
    // formatVersion=2 では hotels[i] が [ {hotelBasicInfo}, ... ] の配列
    var arr = Array.isArray(h) ? h : (h && h.hotel) || [];
    for (var i = 0; i < arr.length; i++) { if (arr[i] && arr[i].hotelBasicInfo) { return arr[i].hotelBasicInfo; } }
    return null;
  }

  function aff(u) {
    if (!u) { return ''; }
    if (u.indexOf('hb.afl.rakuten.co.jp') >= 0) { return u; }
    var q = encodeURIComponent(u);
    return 'https://hb.afl.rakuten.co.jp/hgc/' + AFF_ID + '/?pc=' + q + '&m=' + q;
  }

  function httpsUrl(value) {
    return typeof value === 'string' && /^https:\/\//i.test(value);
  }

  function sortHotels(a, b) {
    var aReviewed = Number(a.reviewCount) >= 10;
    var bReviewed = Number(b.reviewCount) >= 10;
    return Number(bReviewed) - Number(aReviewed) ||
      (Number(b.reviewAverage) || 0) - (Number(a.reviewAverage) || 0);
  }

  function card(hotel) {
    var href = esc(aff(hotel.hotelInformationUrl));
    var link = '<a href="' + href + '" target="_blank" rel="sponsored noopener"';
    var name = esc(hotel.hotelName);
    var photo = httpsUrl(hotel.hotelThumbnailUrl)
      ? link + ' tabindex="-1" aria-hidden="true"><img loading="lazy" src="' +
        esc(hotel.hotelThumbnailUrl) + '" alt=""></a>'
      : '';
    var rating = hotel.reviewAverage && hotel.reviewCount
      ? '評価 ' + esc(hotel.reviewAverage) + '（' + esc(hotel.reviewCount) + '件）'
      : '評価なし';
    var amount = Number(hotel.hotelMinCharge);
    var price = amount > 0 ? '最安料金 ' + amount.toLocaleString('ja-JP') + '円〜' : '最安料金の掲載なし';
    return '<div class="inn">' + photo + '<div><b>' + link + '>' + name + '</a></b><span>' +
      rating + '・' + price + '</span></div></div>';
  }

  var url = API + '?applicationId=' + encodeURIComponent(APP_ID) + '&accessKey=' + encodeURIComponent(ACCESS_KEY)
    + '&affiliateId=' + encodeURIComponent(AFF_ID) + '&format=json&formatVersion=2&datumType=1'
    + '&latitude=' + list.dataset.lat + '&longitude=' + list.dataset.lng + '&searchRadius=' + list.dataset.radius
    + '&hits=30&squeezeCondition=onsen';
  window.fetch(url, { credentials: 'omit', cache: 'no-store' }).then(function (response) {
    return response.ok ? response.json() : null;
  }).then(function (data) {
    if (!data || !Array.isArray(data.hotels)) { return; }
    var hotels = data.hotels.map(info).filter(function (hotel) {
      return hotel && hotel.hotelName && httpsUrl(hotel.hotelInformationUrl);
    });
    if (!hotels.length) { return; }
    list.innerHTML = hotels.sort(sortHotels).slice(0, 3).map(card).join('');
    list.hidden = false;
    document.getElementById('st-credit').hidden = false;
  }).catch(function () {
    // 通信できない場合は楽天トラベルへのボタンだけを残す。
  });
})();
