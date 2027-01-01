/* 記事「サウナシュラン受賞サウナに寄れる山」の地図（2026-11-16）
   [data-smap] の枠に、data-smap の JSON（{s:{n,la,lo}, m:[{n,la,lo,t}]}）を描く。サウナは橙、山の登山口・駐車場は緑、間を点線で結ぶ。
   地図の部品（Leaflet）は、地図が画面に入るまで読み込まない。下絵は data/sauna_map/（build_sauna_map.py。海・湖・主な道路・鉄道だけ） */
(function () {
  'use strict';
  var CSS = 'https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.css';
  var JS = 'https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.js';
  var els = document.querySelectorAll('[data-smap]');
  if (!els.length) { return; }
  var loading = null;
  function esc(s) { return String(s == null ? '' : s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;'); }
  function load() {
    if (window.L) { return Promise.resolve(); }
    if (loading) { return loading; }
    loading = new Promise(function (ok, ng) {
      var l = document.createElement('link'); l.rel = 'stylesheet'; l.href = CSS; document.head.appendChild(l);
      var s = document.createElement('script'); s.src = JS; s.onload = ok; s.onerror = ng; document.head.appendChild(s);
    });
    return loading;
  }
  function num(n, big) {
    return window.L.divIcon({ className: '', iconSize: [0, 0], html: '<span class="smap-no' + (big ? ' smap-big' : '') + '">' + esc(n) + '</span>' });
  }
  function draw(el, B) {
    if (el.getAttribute('data-done')) { return; }
    el.setAttribute('data-done', '1');
    var d; try { d = JSON.parse(el.getAttribute('data-smap')); } catch (e) { return; }
    var L = window.L, pts = [], all = !!d.list;
    var bb = L.latLngBounds([B.b[0], B.b[1]], [B.b[2], B.b[3]]);
    var map = L.map(el, { scrollWheelZoom: false, preferCanvas: true, maxZoom: 15, zoomSnap: 0.25, maxBounds: bb, maxBoundsViscosity: 1, attributionControl: false });
    L.control.attribution({ prefix: false }).addAttribution('<a href="https://maps.gsi.go.jp/development/vt_expt.html" target="_blank" rel="noopener">国土地理院ベクトルタイル提供実験</a>を加工').addTo(map);
    function line(P, c, w, o) { if (P && P.length) { L.polyline(P, { color: c, weight: w, opacity: o || 1, interactive: false }).addTo(map); } }
    (B.w || []).forEach(function (r) { L.polygon(r, { color: '#cfe2ec', weight: 1, fillColor: '#cfe2ec', fillOpacity: 1, interactive: false }).addTo(map); });
    line(B.p, '#e6e0d2', 2.5); line(B.n, '#e2dbca', all ? 2 : 3.5); line(B.r, '#b9b4a8', 1.5); line(B.m, all ? '#e2dbca' : '#efd49a', all ? 2 : 4.5);
    (d.list || [d]).forEach(function (g) {
      pts.push([g.s.la, g.s.lo]);
      (g.m || []).forEach(function (m) {
        pts.push([m.la, m.lo]);
        if (!all) { L.polyline([[m.la, m.lo], [g.s.la, g.s.lo]], { color: '#4e6535', weight: 2, dashArray: '4 6', opacity: 0.8, interactive: false }).addTo(map); }
      });
    });
    map.fitBounds(pts, { padding: all ? [26, 26] : [44, 44], maxZoom: 15 });
    map.setMinZoom(map.getZoom());
    // 文字：施設・山を先に置き、市町村・県の名前は重ならないものだけ出す
    var tags = [];
    function text(p, t, cls, r) {
      var e = L.marker(p, { icon: L.divIcon({ className: '', iconSize: [0, 0], html: '<span class="smap-t ' + cls + '">' + esc(t) + '</span>' }), interactive: false, keyboard: false }).addTo(map);
      tags.push({ p: p, e: e.getElement().firstChild, r: r });
    }
    (d.list || [d]).forEach(function (g, i) {
      (g.m || []).forEach(function (m) {
        L.circleMarker([m.la, m.lo], { radius: all ? 4 : 6, color: '#fff', weight: 1.5, fillColor: '#4e6535', fillOpacity: 1, interactive: false }).addTo(map);
      });
      var k = L.marker([g.s.la, g.s.lo], { icon: num(d.no || i + 1, !all), interactive: all, keyboard: all, title: g.s.n, alt: g.s.n, zIndexOffset: 500 }).addTo(map);
      if (all) { k.on('click', function () { var c = document.getElementById('s-' + g.k); if (c) { c.scrollIntoView({ behavior: 'smooth' }); } }); }
    });
    if (!all) {
      (d.m || []).forEach(function (m) { text([m.la, m.lo], m.n, 'smap-m', 9); });
      text([d.s.la, d.s.lo], d.s.n, 'smap-s', 17);
    }
    (B.t || []).forEach(function (t) { text([t[1], t[2]], t[0], 'smap-c', 0); });
    function place() {
      var used = [], size = map.getSize();
      (d.list || [d]).forEach(function (g) {
        [[g.s, all ? 12 : 15]].concat((g.m || []).map(function (m) { return [m, 6]; })).forEach(function (q) {
          var c = map.latLngToContainerPoint([q[0].la, q[0].lo]); used.push([c.x - q[1], c.y - q[1], c.x + q[1], c.y + q[1]]);
        });
      });
      tags.forEach(function (g) {
        var c = map.latLngToContainerPoint(g.p), w = g.e.offsetWidth, h = g.e.offsetHeight, r = g.r, x, y, k, ok = false;
        var s = r ? [[-w / 2, r], [-w / 2, -r - h], [r, -h / 2], [-r - w, -h / 2], [r - 4, r - 6], [-r - w + 4, r - 6], [r - 4, 4 - r - h], [-r - w + 4, 4 - r - h], [-w / 2, r + 12], [-w / 2, -r - 12 - h], [-w - 2, r + 10], [2, r + 10], [2, -r - 10 - h], [-w - 2, -r - 10 - h]] : [[-w / 2, -h / 2]];
        for (k = 0; k < s.length && !ok; k++) {
          x = c.x + s[k][0]; y = c.y + s[k][1];
          ok = x > 2 && y > 2 && x + w < size.x - 2 && y + h < size.y - 14 && !used.some(function (q) { return x < q[2] + 2 && x + w > q[0] - 2 && y < q[3] && y + h > q[1]; });
          if (ok) { g.e.style.transform = 'translate(' + Math.round(s[k][0]) + 'px,' + Math.round(s[k][1]) + 'px)'; used.push([x, y, x + w, y + h]); }
        }
        g.e.style.visibility = ok ? 'visible' : 'hidden';
      });
    }
    place();
    map.on('moveend zoomend resize', place);
  }
  function go(el) {
    Promise.all([load(), fetch('/data/sauna_map/' + el.getAttribute('data-base') + '.json?v=20270102').then(function (r) { return r.json(); })])
      .then(function (r) { draw(el, r[1]); }).catch(function () {});
  }
  if ('IntersectionObserver' in window) {
    var io = new IntersectionObserver(function (es) {
      es.forEach(function (e) { if (e.isIntersecting) { io.unobserve(e.target); go(e.target); } });
    }, { rootMargin: '300px' });
    Array.prototype.forEach.call(els, function (el) { io.observe(el); });
  } else {
    Array.prototype.forEach.call(els, go);
  }
})();
