#!/usr/bin/env python3
"""まとめ記事「サウナシュラン受賞サウナに寄れる山」（/articles/saunachelin-hiking/）を作る（2026-11-16。運営者の指示）

- 中身：data/saunachelin_hiking.json（受賞年・日帰り利用・位置・山と車の時間）と mountains.json（コース・難易度・地図ボタンの行き先）
- 地図：assets/js/sauna-map.js（Leaflet）。下絵は data/sauna_map/（build_sauna_map.py。施設・山を変えたら流す）。サウナと、山の登山口・駐車場（地図ボタンの行き先）を点線で結ぶ
- 施設の3D：data/spa3d/<key>.json がある施設だけ、カードの先頭に出す（spa3d.py）
- 見た目は冬の特集記事の部品（gen_winter_specials.py）。手で編集しない
  python3 scripts/gen_sauna_article.py          書く
  python3 scripts/gen_sauna_article.py --check  同じかを見る
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import gen_winter_specials as W  # noqa: E402
import spa3d  # noqa: E402
import ym_icons  # noqa: E402

SLUG = 'saunachelin-hiking'
UPDATED = '2027-01-02'
BANNER = 'hero_saunachelin_hiking.jpg?v=20261116b'
esc = W.esc
CSS_EXTRA = ('<style>'
             '.lead-box{padding:0;margin-bottom:16px;line-height:1.85;background:none;border:0;border-radius:0}'
             # サウナごとの白い囲いは付けない（2027-01-02 運営者の指示「表示幅が狭くなっている」）。スマホは画面の端まで使う
             '.mountain-card{scroll-margin-top:0;background:none;border:0;border-radius:0;margin-bottom:36px;box-shadow:none}.mountain-card:active{transform:none}.mountain-card-header{padding:14px 16px}.sc-body{padding:16px 16px 0}'
             '@media(max-width:791px){.mountain-card{margin-left:-16px;margin-right:-16px}}'
             '.smap{height:280px;border-radius:10px;margin:10px 0 4px;z-index:0}.smap.leaflet-container,.smap{background:#f8f6f0}'
             '.smap .leaflet-control-attribution{font-size:10px;background:rgba(255,255,255,.6)}'
             '.smap-no{position:absolute;left:-11px;top:-11px;width:22px;height:22px;box-sizing:border-box;border-radius:50%;background:#c8650a;border:2px solid #fff;color:#fff;font:700 12px/18px Outfit,sans-serif;text-align:center}'
             '.smap-no.smap-big{left:-14px;top:-14px;width:28px;height:28px;font-size:14px;line-height:24px}'
             '.smap-t{position:absolute;left:0;top:0;white-space:nowrap;line-height:1.35;text-shadow:0 0 3px #fff,0 0 3px #fff,0 0 3px #fff}'
             '.smap-s{font-size:12.5px;font-weight:700;color:#9a4a00}.smap-m{font-size:12.5px;font-weight:700;color:#3a4f28}.smap-c{font-size:10.5px;color:#9a9486}'
             '.sc-legend{font-size:12px;color:#666;margin:0 0 8px}'
             '.sc-dot{display:inline-block;width:10px;height:10px;border-radius:50%;margin:0 4px 0 8px;vertical-align:-1px}'
             '.sc-pick{display:grid;gap:8px;margin:0;padding:0;list-style:none}'
             '.sc-pick a{display:flex;gap:12px;align-items:center;background:#fff;border:1px solid #ddd8d0;border-radius:12px;overflow:hidden;color:inherit;text-decoration:none}'
             '.sc-pick img{flex:0 0 112px;width:112px;height:88px;object-fit:cover}'
             '.sc-pick b{display:block;font-size:14.5px;line-height:1.4;color:#2a3e2a}'
             '.sc-pick span{display:block;font-size:12px;line-height:1.5;color:#666;margin-top:2px}'
             '.sc-pick em{font-style:normal;color:#a0522d;font-weight:700}'
             '.sc-pick div{min-width:0;padding:8px 10px 8px 0}'
             '@media(min-width:640px){.sc-pick{grid-template-columns:1fr 1fr}}'
             '.sc-body>.spa3d{margin-top:-16px;margin-bottom:0}.sc-body .s3-note{margin:6px 0 12px;font-size:11.5px;color:#777}'
             '.sc-award{display:inline-block;color:#a0522d;font-size:12.5px;font-weight:700}'
             '.sc-text{margin:2px 0 10px;font-size:14.5px;line-height:1.8}'
             '.sc-h{font-size:15px;margin:14px 0 2px;color:#2a3e2a}'
             '.sc-mt{border-top:1px solid #dcd6c8;padding:9px 0}.sc-h+.sc-mt{border-top:0}'
             '.sc-top{display:flex;flex-wrap:wrap;gap:2px 10px;align-items:baseline}'
             '.sc-top a{font-weight:700;font-size:15px;color:#4a6038}.sc-time{font-size:13.5px;font-weight:700;color:#1a4a70}'
             '.sc-plan{font-size:12px;color:#5a4a2a;background:#e4dfd0;border-radius:6px;padding:1px 7px;margin-left:auto}'
             '.sc-sub{font-size:12.5px;line-height:1.6;color:#666;margin-top:2px}'
             '.sc-d{border-top:1px solid #dcd6c8}.sc-d>summary,.sc-q>summary{display:flex;align-items:center;justify-content:space-between;gap:10px;min-height:46px;cursor:pointer;font-size:14px;font-weight:700;color:#3a5a28;list-style:none}'
             '.sc-d>summary::-webkit-details-marker,.sc-q>summary::-webkit-details-marker{display:none}'
             '.sc-d>summary::after,.sc-q>summary::after{content:"＋";flex:0 0 auto;color:#8a9a78;font-weight:400}.sc-d[open]>summary::after,.sc-q[open]>summary::after{content:"−"}'
             '.sc-q{background:#fff;border:1px solid #ddd8d0;border-radius:12px;margin-bottom:8px;padding:0 16px}.sc-q>summary{padding:8px 0;line-height:1.6}.sc-q>div{padding:0 0 14px;font-size:14px;line-height:1.8}'
             '.sc-links{display:flex;gap:8px;border-top:1px solid #dcd6c8;padding-top:12px}'
             '.sc-links a{flex:1 1 0;display:flex;align-items:center;justify-content:center;gap:5px;min-height:44px;box-sizing:border-box;background:#fff;border:1px solid #c9d3bd;color:#3a5a28;font-weight:700;font-size:13px;line-height:1.3;text-align:center;border-radius:10px;padding:4px;text-decoration:none}'
             '.sc-links a{white-space:nowrap}.sc-links a:nth-child(2):nth-last-child(2){white-space:normal}'
             '.sc-links a:first-child{background:#4e6535;border-color:#4e6535;color:#fff}'
             '</style>')
SHORT = {'swave': 'THERMAL SPA S.WAVE', 'thesauna': 'The Sauna（LAMP野尻湖）', 'kingqueen': 'King&Queen'}     # 一覧・地図に出す短い名前


def links(s):
    """公式サイト・案内のページ・地図（Google マップ。施設の座標で開く）。運営者の指示・2026-11-16"""
    out = ['<a href="%s" target="_blank" rel="noopener">%s 公式サイト</a>' % (esc(s['home']), ym_icons.svg('link', style=ym_icons.ICON_STYLE))]
    if s.get('urlLabel') and s['url'] != s['home']:
        out.append('<a href="%s" target="_blank" rel="noopener">%s %s</a>' % (esc(s['url']), ym_icons.svg('clipboard-list', style=ym_icons.ICON_STYLE), esc(s['urlLabel'])))
    out.append('<a href="https://www.google.com/maps/search/?api=1&amp;query=%.6f%%2C%.6f" target="_blank" rel="noopener">%s Google マップ</a>' % (
        s['lat'], s['lng'], ym_icons.svg('map-pin', style=ym_icons.ICON_STYLE)))
    return ''.join(out)


def gm(m):
    g = re.search(r'(?:destination=|query=|q=|@)(-?\d+\.\d+)(?:,|%2C)(-?\d+\.\d+)', m.get('gmapUrl') or '')
    return float(g.group(1)), float(g.group(2))


def build():
    D = json.load(open(os.path.join(ROOT, 'data', 'saunachelin_hiking.json'), encoding='utf-8'))
    M = {m['id']: m for m in json.load(open(os.path.join(ROOT, 'data', 'mountains.json'), encoding='utf-8'))}
    cards, rows, allmap, picks = [], [], [], []
    for n, s in enumerate(D['saunas'], 1):
        mpts, mts = [], []
        for x in s['mountains']:
            m = M[x['id']]
            r = m['routes'][0]
            if x.get('lat'):
                la, lo, frm = x['lat'], x['lng'], x['from']
            else:
                la, lo = gm(m)
                frm = '登山口・駐車場（地図の行き先）'
            how = x.get('walk') or '車で約%d分' % x['car']
            mpts.append({'n': frm.split('（')[0] if x.get('lat') else m['name'], 'la': la, 'lo': lo, 't': how})
            plan, pnote = trip_plan(m, r, x)
            mts.append('<div class="sc-mt"><div class="sc-top"><a href="/mountains/%s/">%s</a><span class="sc-time">%s</span><span class="sc-plan">%s</span></div>'
                       '<div class="sc-sub">歩く時間 %s・%s｜%s%s</div></div>' % (
                           m['id'], esc(m['name']), esc(how), esc(plan), esc(r['time']), esc(m.get('difficulty') or ''), esc(r['name']), esc(pnote)))
            rows.append(['<a href="#s-%s" style="color:#4a6038;font-weight:700">%s</a>' % (s['key'], esc(m['name'])),
                         esc(s['name']), esc(how), esc('・'.join(s['awards']))])
        short = SHORT.get(s['key']) or s['name']
        pt = {'k': s['key'], 's': {'n': short, 'la': s['lat'], 'lo': s['lng']}, 'm': mpts}
        allmap.append(pt)
        names = [M[x['id']]['name'] for x in s['mountains']]
        poster = '/images/spa3d/%s/poster.webp' % s['key']
        picks.append('<li><a href="#s-%s"><img src="%s" width="112" height="88" loading="lazy" alt=""><div><b>%d. %s</b><span>%s</span><span><em>%s</em></span></div></a></li>' % (
            s['key'], poster, n, esc(short), esc(s['area']), esc('・'.join(names[:3]) + ('ほか' if len(names) > 3 else ''))))
        cards.append(
            '<div class="mountain-card" id="s-%s">\n  <div class="mountain-card-header">\n'
            '    <h2 class="mountain-card-title" style="margin:0;padding:0;border:none;font-size:18px;line-height:1.4">%d. %s</h2>\n'
            '    <div class="mountain-card-sub">%s・%s</div>\n  </div>\n  <div class="mountain-card-body sc-body">\n'
            '    %s<div class="sc-award">サウナシュラン %s受賞</div>\n    <p class="sc-text">%s</p>\n    %s\n'
            '    <h3 class="sc-h">近くの山</h3>\n    %s\n'
            '    <details class="sc-d"><summary>サウナと山の位置を地図で見る</summary>'
            '<div class="smap" data-base="%s" data-smap="%s" role="img" aria-label="%sと近くの山の登山口の位置"></div>'
            '<p class="sc-legend"><span class="sc-dot" style="background:#c8650a;margin-left:0"></span>サウナ<span class="sc-dot" style="background:#4e6535"></span>%s（点線は道のりではありません）</p></details>\n'
            '    <div class="sc-links">%s</div>\n  </div>\n</div>' % (
                s['key'], n, esc(s['name']), esc(s['area']), esc(s['kind']),
                spa3d.block(s['key']), esc('・'.join(s['awards'])),
                esc(s['text']), W.row('日帰り利用', esc(s['dayuse'])), ''.join(mts), s['key'],
                esc(json.dumps(dict(pt, no=n), ensure_ascii=False, separators=(',', ':'))), esc(s['name']),
                '山のコースの終わり' if s['mountains'][0].get('walk') else '山の登山口・駐車場', links(s)))
    nm = len(rows)
    body = '\n'.join([
        '<div class="lead-box">サウナシュランに選ばれたサウナのうち、登山口から車で30分ほどで行けて、日帰りで使える%d施設を集めました。中の様子は3Dで見回せます。</div>' % len(D['saunas']),
        '<h2 id="toc" style="margin-top:20px">サウナから選ぶ（%d施設）</h2>' % len(D['saunas']),
        '<ul class="sc-pick">%s</ul>' % ''.join(picks),
        '<h2 id="map">地図で見る</h2>',
        '<div class="smap" data-base="all" data-smap="%s" role="img" aria-label="サウナと近くの山の位置"></div>' % esc(json.dumps({'list': allmap}, ensure_ascii=False, separators=(',', ':'))),
        '<p class="sc-legend"><span class="sc-dot" style="background:#c8650a;margin-left:0"></span>サウナ（番号を押すと紹介へ）<span class="sc-dot" style="background:#4e6535"></span>山の登山口・駐車場</p>',
        '<details class="sc-q" id="list"><summary>山から探す（%d山の一覧）</summary><div>%s</div></details>' % (nm, W.table(['山', 'サウナ', '登山口から', 'サウナシュラン'], rows)),
        '<h2>サウナと近くの山</h2>',
        '\n'.join(cards),
        '<h2 id="about">出かける前に</h2>',
        '<div class="tips-card" style="padding:14px 18px;margin-bottom:8px;font-size:14px"><ul style="margin:0 0 0 18px;line-height:1.8">'
        '<li>予約制・水着で入る施設があります。料金・営業時間・予約は、各施設の公式サイトで確かめてください</li>'
        '<li>登山のあとは汗で水分が足りなくなりがちです。水分をとり、体調が落ち着いてからサウナに入りましょう</li></ul></div>',
        '<details class="sc-q"><summary>施設の選び方</summary><div>サウナシュランは、毎年11月11日に「今行くべき全国のサウナ施設」として11施設が発表される賞です（<a href="%s" target="_blank" rel="noopener" style="color:#4a6038">サウナシュラン公式サイト</a>）。受賞年は公式サイトの各年のページによります。<br>'
        '選んだのは、日帰りで使えると公式サイトで確かめられた施設だけです。泊まる人だけのサウナ・会員制の施設・日帰りでサウナを使えるか確かめられない施設は入れていません。</div></details>' % esc(D['chelinSource']),
        '<details class="sc-q"><summary>車の時間と「日帰り向け」などの目安</summary><div>車の時間は、山の地図ボタンの行き先（駐車場・登山口）から、道路の経路検索（OpenStreetMap の道路データ）で求めた目安です。渋滞や冬の通行止めは含みません。<br>'
        '「東京から日帰り向け・早朝出発・健脚向け・前泊・宿泊がおすすめ」は、新宿からの車の往復と代表コースの歩く時間、サウナの1時間を足した合計（12時間以内／15時間以内／それより長い）で分けた目安で、休憩や渋滞は入れていません。</div></details>',
        '<h2>あわせて読みたい</h2>',
        '<div class="tips-card" style="padding:14px 18px"><ul style="margin:0 0 0 18px;line-height:1.9">'
        '<li><a href="/articles/hiking-onsen-sauna/" style="color:#4a6038;font-weight:700">日帰り登山と温泉【関東】下山後に寄れる温泉がある山12選</a></li>'
        '<li><a href="/search/train-daytrip/" style="color:#4a6038;font-weight:700">電車で行ける日帰り登山20選</a></li></ul></div>',
        '<p style="font-size:12.5px;color:#777;margin-top:14px">※施設の情報は2026年11月16日に確かめたものです。地図：国土地理院ベクトルタイル提供実験を加工して作成。</p>',
    ])
    S = {s['key']: s for s in D['saunas']}
    faq = [
        ('サウナシュランに選ばれたサウナで、登山のあとに寄れるのはどこですか？',
         'この記事では、%sの%d施設を紹介しています。どれも Yamatch に載っている山の登山口から車で30分ほど（鎌倉アルプスは鎌倉駅から徒歩3分）で、日帰りで使えます。' % ('・'.join(s['name'] for s in D['saunas']), len(D['saunas']))),
        ('殿堂入りのサウナに寄れる山はありますか？',
         'The Sauna（LAMP野尻湖）は、サウナシュランを2019年・2022年・2023年に受賞し、殿堂入りしています。妙高山・黒姫山の登山口から車で約15分です（目安）。'),
        ('電車で行く登山のあとに寄れるサウナシュランのサウナは？',
         '鎌倉アルプスのコースの終わりの鎌倉駅から、御成桑拿 Onari Sauna（2026年受賞）が徒歩3分です。'),
        ('富士山が見えるサウナはありますか？',
         'CYCL（2024年受賞）は、富士山と山中湖を望む湖畔のサウナです。石割山の登山口から車で約15分です（目安）。'),
    ]
    W.UPDATED = UPDATED
    # 2026-11-26：「登山 サウナ 関東」「山 サウナ 関東」の検索に合わせて「登山とサウナ」を前に。前の題名「サウナシュラン受賞サウナに寄れる山14選｜登山口から車30分以内・日帰りOK【地図つき】」
    title = '登山とサウナ｜サウナシュラン受賞サウナに寄れる山%d選【関東・長野】日帰り・地図つき' % nm
    page = W.page(SLUG, title,
                  '登山のあとにサウナへ。サウナシュランに選ばれたサウナのうち、登山口から車で30分ほどで行けて日帰りで使える%d施設と、近くの%d山を地図で紹介（神奈川・山梨・千葉・埼玉・長野）。受賞年・車の時間の目安つき。' % (len(D['saunas']), nm),
                  '登山とサウナ<br>サウナシュラン受賞サウナに寄れる山%d選' % nm, 'サウナ', ['地図つき', '日帰り'], body, faq, 'サウナシュラン受賞サウナに寄れる山', BANNER)
    page = page.replace('</head>', CSS_EXTRA + '\n' + spa3d.CSS + '\n</head>', 1)
    page = page.replace('<script src="/assets/js/card-photo-credits.js?v=20261124" defer></script>',
                        '<script src="/assets/js/sauna-map.js?v=20270102" defer></script>\n' + spa3d.JS, 1)
    # よくある質問は、押すと開く形にする（文は同じ）
    page, c = re.subn(r'<div class="tips-card" style="padding:14px 18px;margin-bottom:12px"><div style="font-weight:700;color:#2a3e2a;margin-bottom:4px">Q\. (.*?)</div><div>(.*?)</div></div>',
                      r'<details class="sc-q"><summary>\1</summary><div>\2</div></details>', page)
    if c != len(faq):
        raise SystemExit('よくある質問の形が変わった %d/%d' % (c, len(faq)))
    return ym_icons.emoji_to_icons(page)


def walk_min(t):
    h = re.search(r'(\d+)時間', t or '')
    mi = re.search(r'(\d+)分', t or '')
    return (int(h.group(1)) if h else 0) * 60 + (int(mi.group(1)) if mi else 0)


def trip_plan(m, r, x):
    """東京から登山とサウナを1日でできるかの目安（2026-11-18。外部の監査の指摘「施設が日帰りで使えることと、東京から1日で回れることは別」）。
    新宿からの車の往復＋代表コースの歩く時間＋サウナ（1時間）の合計で分ける：12時間以内＝日帰り向け、15時間以内＝早朝出発・健脚向け、
    それより長い・山が日帰り不可＝前泊・宿泊がおすすめ。休憩・渋滞は入れていない"""
    w = walk_min(r.get('time'))
    drive = m.get('driveTimeShinjuku') or 0
    total = drive * 2 + w + 60
    if not m.get('daytrip') or total > 15 * 60:
        plan = '前泊・宿泊がおすすめ'
    elif total > 12 * 60:
        plan = '早朝出発・健脚向け'
    else:
        plan = '東京から日帰り向け'
    note = ''
    if r.get('courseType') == 'traverse' and not x.get('walk'):
        note = '。縦走コースなので、車で行くときは下山口から車へ戻る方法も考えておきましょう（車の時間は登山口・駐車場から）'
    return plan, note


def main():
    s = build()
    p = os.path.join(ROOT, 'articles', SLUG, 'index.html')
    old = open(p, encoding='utf-8').read() if os.path.exists(p) else None
    if '--check' in sys.argv:
        print('同じ' if old == s else '違う')
        sys.exit(0 if old == s else 1)
    if s.count('<div') != s.count('</div>') or not s.rstrip().endswith('</html>'):
        raise SystemExit('ページの形が壊れている')
    if old != s:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, 'w', encoding='utf-8').write(s)
        print('書きました', os.path.relpath(p, ROOT))
    else:
        print('変わらない')


if __name__ == '__main__':
    main()
