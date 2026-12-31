#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""「山を3Dで見る（β版）」/3d/ を作る（手で編集しない）。

元は .claude/prototypes/mountain3d/real.html（build_real.py が m3d/index.html と m3d/data/<山ID>.json を作る）。
このスクリプトは、それに公開用の部分（計測・はじめの画面・出典の欄・戻る）を足して /3d/ に置く。
はじめの画面で「3Dで見る」を押すまで、3D の部品（CesiumJS）と地図のデータは読み込まない。
"""
import glob, json, os, re, shutil, subprocess, sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(R, '.claude', 'prototypes', 'mountain3d')
O = os.path.join(R, '3d')

HEAD = '''<meta name="robots" content="noindex">
<title>山を3Dで見る（β版）｜Yamatch</title>
<!-- generated: scripts/gen_3d_page.py -->
<script async src="https://www.googletagmanager.com/gtag/js?id=G-TMTVVTEEGF"></script>
<script>
  window.dataLayer = window.dataLayer || [];
  function gtag(){dataLayer.push(arguments);}
  gtag('js', new Date());
  gtag('config', 'G-TMTVVTEEGF');
</script>
<script defer src="/assets/js/ym-track.js?v=20261103b"></script>
<meta name="description" content="行ってみたい山を3Dで見られます（β版）。山の形や登る道のようす、山頂からの眺めを、国土地理院の標高と航空写真から組み立てます。">
<meta property="og:title" content="山を3Dで見る（β版）｜Yamatch">
<meta property="og:description" content="山の形や山頂からの眺めを3Dで。行ってみたい山を選ぶ前に。">
<meta property="og:url" content="https://tozan-navi.com/3d/">
<meta property="og:type" content="website">
<meta property="og:image" content="https://tozan-navi.com/ogp.png">
<link rel="icon" href="/favicon.ico">'''

CSS = '''
.cesium-viewer,.cesium-viewer-cesiumWidgetContainer{width:100%;height:100%;position:relative;overflow:hidden}.cesium-widget,.cesium-widget canvas{width:100%;height:100%;touch-action:none}.cesium-widget{display:block;position:relative;overflow:hidden}
.cesium-widget-errorPanel{position:absolute;inset:0;background:rgba(0,0,0,.7);color:#fff;z-index:99;padding:20vh 24px;overflow:auto}
.cesium-widget-credits,.cesium-viewer-bottom{display:none!important}
#src{position:fixed;right:max(8px,env(safe-area-inset-right));top:max(10px,env(safe-area-inset-top));z-index:8;min-width:44px;min-height:44px;border:0;background:none;padding:0;font:inherit;cursor:pointer;display:none}
#src span{display:inline-block;font-size:11px;color:#fff;opacity:.72;text-shadow:0 1px 3px rgba(0,0,0,.8);border-bottom:1px solid rgba(255,255,255,.5)}
.top .back{pointer-events:auto;color:#fff;text-decoration:none;font-size:13px;font-weight:700;display:inline-flex;align-items:center;min-height:44px;margin-right:10px}
#srcp{position:fixed;inset:0;z-index:20;background:rgba(10,16,8,.6);display:none;align-items:center;justify-content:center;padding:16px}
#srcp>div{background:#f0ede5;border-radius:16px;max-width:560px;max-height:82vh;overflow:auto;padding:18px 20px;font-size:13px;line-height:1.8}
#srcp h2,#in h2{font-size:16px;margin:0 0 6px;color:#2c331f}#srcp ul{margin:0;padding-left:1.2em;overflow-wrap:anywhere}#srcp button{margin-top:12px;min-height:44px;padding:0 20px;border:0;border-radius:22px;background:#4e6535;color:#fff;font:inherit;font-weight:700}
#in{position:fixed;inset:0;z-index:15;overflow:auto;background:#f0ede5;color:#2c331f}
#in header{background:#4e6535;padding:12px 16px;padding-top:max(12px,env(safe-area-inset-top))}#in header a{display:inline-flex;align-items:center;gap:8px;text-decoration:none}
#in main{max-width:560px;margin:0 auto;padding:22px 18px 40px}
#in h1{font-size:24px;line-height:1.4;margin:0 0 8px}#in h1 small{font-size:12px;font-weight:700;color:#fff;background:#4e6535;border-radius:10px;padding:2px 10px;margin-left:8px;vertical-align:middle}
#in p{margin:0 0 14px;font-size:14px;line-height:1.85}
#in label{display:block;font-size:13px;font-weight:700;margin:0 0 4px}#in .pkb{width:100%;font-size:16px;min-height:54px;padding:6px 14px;border:2px solid #4e6535;background:#fff}#in .pkn{flex:1}
#go{display:block;width:100%;margin:14px 0 8px;min-height:54px;border:0;border-radius:27px;background:#4e6535;color:#fff;font:inherit;font-size:17px;font-weight:700;cursor:pointer}
#go2{display:block;width:100%;margin:0 0 8px;min-height:50px;border:2px solid #4e6535;border-radius:25px;background:#fff;color:#4e6535;font:inherit;font-size:16px;font-weight:700;cursor:pointer}#go:disabled,#go2:disabled{opacity:.6}#in .net{font-size:12.5px;color:#5a6148;text-align:center;margin:0 0 20px}
#in .box{background:#fff;border:1px solid #e0dbd4;border-radius:14px;padding:14px 16px;font-size:13px;line-height:1.8}#in .box ul{margin:0;padding-left:1.2em}#in .box a{color:#4e6535}
'''

SRC = '''<ul>
<li>地形・写真・湖や沢：国土地理院（<a href="https://maps.gsi.go.jp/development/ichiran.html" target="_blank" rel="noopener">地理院タイル</a>の標高・写真をもとに作成、国土地理院ベクトルタイル提供実験のデータを加工）。写真のデータソース：Landsat8画像（GSI,TSIC,GEO Grid/AIST）, Landsat8画像（courtesy of the U.S. Geological Survey）, 海底地形（GEBCO）</li>
<li>遠くの写真：Images on 世界衛星モザイク画像 obtained from site https://lpdaac.usgs.gov/data_access maintained by the NASA Land Processes Distributed Active Archive Center (LP DAAC), USGS/Earth Resources Observation and Science (EROS) Center, Sioux Falls, South Dakota, (Year). Source of image data product.</li>
<li>木の種類：環境省「1/25,000 現存植生図（2024年）」を加工（<a href="https://creativecommons.org/licenses/by/4.0/deed.ja" target="_blank" rel="noopener">CC BY 4.0</a>）</li>
<li>山小屋・神社などの位置と形、滝の位置：© <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap contributors</a>（ODbL）</li>
<li>噴火警報：<a href="https://www.jma.go.jp/bosai/volcano/" target="_blank" rel="noopener">気象庁</a>（ページを開いたときの発表）</li>
<li>3Dの表示：<a href="https://cesium.com/platform/cesiumjs/" target="_blank" rel="noopener">CesiumJS</a></li>
</ul>'''

NOTE = '''<h2>ご利用の前に</h2><ul>
<li>山の形・写真・山の見える方角は、実際のデータから作っています。木や花、岩、階段、建物の細かい形と、雲・天気はイメージです。</li>
<li><b>どの山も夏の姿で表示しています。</b>今の雪や、いま登れるかどうかを示すものではありません。写真は撮影した日や季節が場所ごとに違い、今の道のようすとも異なります。道をたどる・危険な場所を判断するためには使わないでください。</li>
<li>試験中の機能です。端末によっては重い・表示されないことがあります。</li></ul>'''

INTRO = '''<div id="in"><header><a href="/"><svg width="24" height="24" viewBox="0 0 36 36"><polygon points="18,4 34,30 2,30" fill="#405830"/><polygon points="18,10 30,30 6,30" fill="#789858"/><polygon points="10,30 17,17 24,30" fill="#2c4020"/></svg><span style="font-family:Georgia,serif;font-size:20px;font-weight:700;color:#fff;line-height:1">Yamatch</span></a></header>
<main><h1>山を3Dで見る<small>β版</small></h1>
<p>どんな山を登るのか、山頂から何が見えるのか。行く前に、空から、山頂から、のぞいてみてください。</p>
<label id="inlb">山を選ぶ</label><select id="insel"></select>
<button id="go">3Dで見る</button><button id="go2">いろんな山を次々に見る</button><p class="net">夏の姿で表示します。今の雪や、登れるかどうかではありません<br>1つの山で6〜8MBほど通信します（Wi-Fi がおすすめ）</p>
<div class="box">__NOTE__</div><div class="box" style="margin-top:12px"><h2>出典</h2>__SRC__</div></main></div>
<button id="src" aria-label="出典を見る"><span>出典</span></button><div id="srcp" role="dialog" aria-label="出典"><div><h2>出典</h2>__SRC__<button>閉じる</button></div></div>'''

BOOT = '''<script>
(function () {
  var $ = function (i) { return document.getElementById(i); }, q = new URLSearchParams(location.search), s = $('insel');
  window.MTS.forEach(function (m) { var o = document.createElement('option'); o.value = m.id; o.textContent = m.n + (m.e ? '　' + m.e + 'm' : ''); s.appendChild(o); });
  window.YMPick.attach(s);
  s.value = q.get('m') && window.MTS.some(function (m) { return m.id === q.get('m'); }) ? q.get('m') : 'tsubakurodake';
  function ev(n, id) { if (window.gtag) { gtag('event', n, { mountain_id: id }); } }
  var b = $('go'), b2 = $('go2');
  b2.onclick = function () { window.M3D_REEL = 1; b.onclick(); b2.disabled = true; };
  b.onclick = function () {
    var t = document.createElement('canvas'); if (!t.getContext('webgl2')) { alert('お使いの端末・ブラウザでは3Dを表示できません。ブラウザを新しくして開き直してください。'); return; }
    b.disabled = true; b.textContent = '準備しています…'; ev(window.M3D_REEL ? 'm3d_start_reel' : 'm3d_start', s.value);
    var u = new URL(location.href); u.searchParams.set('m', s.value); history.replaceState(null, '', u);
    var v = document.createElement('script'); v.src = '/assets/js/volcano-status.js?v=20261010a'; document.head.appendChild(v); // 噴火警報（気象庁）
    window.CESIUM_BASE_URL = 'https://cdn.jsdelivr.net/npm/cesium@1.147.0/Build/Cesium/'; // 裏側のスレッドの部品の置き場所
    var c = document.createElement('script'), full = 0; c.src = '__CZ__'; // 使う部品だけにまとめた版（圧縮後 約0.5MB。元は約1.7MB。.claude/prototypes/mountain3d/cesium_slim）
    var up = function () { if (!window.Cesium || !window.Cesium.Viewer) { c.onerror(); return; } $('in').style.display = 'none'; $('src').style.display = 'block'; var a = document.createElement('script'); a.textContent = $('app').textContent; document.body.appendChild(a); };
    c.onload = up;
    c.onerror = function () { if (!full) { full = 1; var c2 = document.createElement('script'); c2.src = window.CESIUM_BASE_URL + 'Cesium.js'; c2.onload = up; c2.onerror = c.onerror; document.head.appendChild(c2); return; } /* まとめた版が読めないときは元の版 */ b.disabled = false; b2.disabled = false; window.M3D_REEL = 0; b.textContent = '3Dで見る'; alert('3Dの部品を読み込めませんでした。通信を確かめて、もう一度押してください。'); };
    document.head.appendChild(c);
  };
  $('b-tour').addEventListener('click', function () { ev('m3d_tour', $('sel').value); });
  var p = $('srcp'); $('src').onclick = function () { p.style.display = 'flex'; }; p.onclick = function (e) { if (e.target === p || e.target.tagName === 'BUTTON') { p.style.display = 'none'; } };
})();
</script>'''


def slim(s):
    """プログラム本体から余白と注釈だけを外す（転送量を約25%減らす。2026-12-31）。
    名前は変えない：裏側のスレッドに関数の文字列を渡していて、名前が変わると動かなくなるため。
    esbuild は npx の置き場にあるものを使う。無ければそのまま出す"""
    es = sorted(glob.glob(os.path.expanduser('~/.npm/_npx/*/node_modules/esbuild/bin/esbuild')))
    if not es:
        print('注意：esbuild が無いので、プログラムを縮めずに出しました')
        return s
    m = re.search(r'(<script type="text/plain" id="app">)(.*?)(</script>)', s, re.S)
    p = subprocess.run([es[0], '--loader=js', '--charset=utf8', '--minify-whitespace'], input=m.group(2).encode(), stdout=subprocess.PIPE, check=True)
    js = p.stdout.decode()
    assert '</script' not in js and len(js) > len(m.group(2)) * 0.5
    return s[:m.start(2)] + js + s[m.end(2):]


def main():
    if '--no-build' not in sys.argv:
        subprocess.check_call([sys.executable, os.path.join(P, 'build_real.py')])
    s = open(os.path.join(P, 'm3d', 'index.html'), encoding='utf-8').read()

    def rep(pat, new):
        nonlocal s
        s, n = re.subn(pat, lambda m: new, s, flags=re.S)
        assert n == 1, (n, pat)

    rep(r'<meta name="robots" content="noindex">\s*<title>.*?</title>', HEAD)
    rep(r'</style></head><body>', CSS + '</style></head><body>')
    rep(r'<div class="top"><select', '<div class="top"><a class="back" href="/">‹ 戻る</a><select')
    rep(r'<div id="msg">', INTRO.replace('__NOTE__', NOTE).replace('__SRC__', SRC) + '<div id="msg">')
    rep(r'<script src="https://cdn\.jsdelivr\.net/npm/cesium@[\d.]+/Build/Cesium/Cesium\.js"></script>\n', '')
    rep(r'<link href="https://cdn\.jsdelivr\.net/npm/cesium@[\d.]+/Build/Cesium/Widgets/widgets\.css" rel="stylesheet">', '')
    rep(r'<script>\n\(function \(\) \{\n  \'use strict\';', '<script type="text/plain" id="app">\n(function () {\n  \'use strict\';')
    rep(r'</script></body></html>', '</script>\n' + BOOT.replace('__CZ__', '/3d/lib/' + open(os.path.join(P, 'cesium_slim', 'file.txt')).read().strip()) + '</body></html>')
    assert s.count('"app"') == 1
    s = slim(s)
    os.makedirs(os.path.join(O, 'data'), exist_ok=True)
    for f in glob.glob(os.path.join(P, 'm3d', 'data', '*.json')):
        shutil.copyfile(f, os.path.join(O, 'data', os.path.basename(f)))
    os.makedirs(os.path.join(O, 'data', 'near'), exist_ok=True)
    for f in glob.glob(os.path.join(P, 'near', '*.bin')):  # 山の近くの街（near_town.py）
        shutil.copyfile(f, os.path.join(O, 'data', 'near', os.path.basename(f)))
    shutil.copyfile(os.path.join(P, 'm3d', 'data', 'veg-far.png'), os.path.join(O, 'data', 'veg-far.png'))  # ほかの山から見たときの岩肌と森の色
    open(os.path.join(O, 'index.html'), 'w', encoding='utf-8').write(s)
    ids = set(m['id'] for m in json.loads(re.search(r'window\.MTS=(\[.*?\]);window\.', s, re.S).group(1)))
    have = set(os.path.basename(f)[:-5] for f in glob.glob(os.path.join(O, 'data', '*.json')))
    print('3d/index.html', len(s), '山', len(ids), 'データなし', sorted(ids - have), '余分', sorted(x for x in have - ids if x != 'skyline-city'))


main()
