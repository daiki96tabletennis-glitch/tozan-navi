"""月次更新（2026-12-15）。公式の出典を開いて確かめた分だけを反映する。何度流しても同じ結果

- 御前山：奥多摩ビジターセンターの「登山道・道路状況一覧」（2026-12-11 更新）で、奥多摩湖〜山頂は「通行注意・ダム堰堤付近が崩落の恐れ・2026年9月11日から」。
  通行止めではなくなっていたので、「登れない」の注意を直した（https://okutamavc.ces-net.jp/info/52）
- 入笠山：ウインターシーズンの開始が 12/12 → 12/19 に延期（富士見パノラマリゾート 2026-12-08。送迎バスは「冬季オープン中毎日運行」）
- 立山・剱岳：立山黒部アルペンルートの2027年の営業予定 4/15〜11/30（2026-12-01 のお知らせ）。時刻表はまだ出ていない
- 八ヶ岳（赤岳）・天狗岳：アルピコ交通 美濃戸口線・奥蓼科渋の湯線の冬の時刻表（2026/10/26〜2027/4/30。土日祝と12/29〜1/4だけ・1日2便）。
  前は10/25で「終了」と出し、冬は電車・バスで行けない扱いにしていた
- 唐松岳：12/12 8:08 の運行状況で、ゴンドラとアルペンクワッドは運行、グラートクワッドは「営業期間外」。12/11 のお知らせで、スキー場は雪不足で休止中だが
  観光のゴンドラ・アルペンクワッドは通常どおり
- 五竜岳：12/12 からの営業時間（2026-12-11 のお知らせ）。前の出典（news/12199）はページが無くなった
- 谷川岳：観光・登山の人が観光リフトに乗れるのは 3/10〜4/4 だけ、ロープウェイは12月から日で変わる料金（2026-12-05 のお知らせ）
- 長野県の冬期通行止め一覧：PDF の名前が更新のたびに変わる（r8tokiheisa.pdf → r8tokiheisa1204.pdf）ので、一覧を載せている県のページへリンクする。
  12/4 現在の版と日付を照らし、サイトの値と違いは無かった

先に流すもの（値を直した前のスクリプトの中身を使う）：なし。このあと add_route_winter_2026_11.py → build_bus_link_seasons_2026_11.py →
build_derived.py → build_access_tier.py --write → build_winter_find.py → gen_find_winter.py → gen_winter_specials.py → gen_mountain_pages.py --all → check_pages.py
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
from render_transit_routes import render_ts_section  # noqa: E402

DAY = '2026-12-15'
HERE = os.path.dirname(os.path.abspath(__file__))
NAGANO_OLD = 'https://www.pref.nagano.lg.jp/michikanri/infra/doro/joho/hiroba/documents/r8tokiheisa.pdf'
NAGANO = 'https://www.pref.nagano.lg.jp/michikanri/infra/doro/joho/hiroba/index.html'

mp = os.path.join(ROOT, 'data', 'mountains.json')
ap = os.path.join(ROOT, 'data', 'accesses.json')
wp = os.path.join(ROOT, 'data', 'winter_specials.json')
raw = open(mp, encoding='utf-8').read().replace(NAGANO_OLD, NAGANO)
M = json.loads(raw)
by = {m['id']: m for m in M}
araw = open(ap, encoding='utf-8').read()
A = json.loads(araw)
touched = set()


def item(mid, label):
    return next(a for a in by[mid]['annualItems'] if a['label'] == label)


def put(mid, new):
    ls = by[mid].get('annualItems') or []
    by[mid]['annualItems'] = [a for a in ls if a['label'] != new['label']] + [new]


def season(mid, key):
    return next(s for s in by[mid]['transitSeasons'] if s['key'] == key)


# 御前山
m = by['gozenyama']
OK_SRC = 'https://okutamavc.ces-net.jp/info/52'
m['status'] = {'level': 'caution', 'summary': '奥多摩湖〜御前山の道は、小河内ダムの堰堤付近に崩落のおそれがあり通行注意（2026年9月11日から）。通行止めではない。',
               'checkedAt': DAY, 'sourceUrl': OK_SRC}
m['warnBanner'] = {'type': 'yellow', 'title': '奥多摩湖〜御前山は通行注意（ダムの堰堤付近）',
                   'text': '奥多摩湖から山頂への道は、ダムの堰堤付近に崩落のおそれがあり、2026年9月11日から「通行注意」です。出かける前に最新の状況を確かめてください。',
                   'url': OK_SRC, 'linkText': '奥多摩ビジターセンターの登山道情報'}
touched.add('gozenyama')

# 入笠山
m = by['nyukasayama']
for a in m['annualItems']:
    if a['validTo'] == '2027-04-04':
        a['validFrom'] = '2026-12-19'
        a['lastVerified'] = DAY
w = season('nyukasayama', 'winter')
w['from'] = '2026-12-19'
w['lastVerified'] = DAY
for f in m['faq']:
    f['answer'] = f['answer'].replace('2026年12月12日', '2026年12月19日').replace('11月中旬〜12月上旬はゴンドラ', '11月中旬〜12月中旬はゴンドラ')
W = json.loads(open(wp, encoding='utf-8').read())
for it in W['views']['mountains']:
    if it['id'] == 'nyukasayama':
        it['winterAccess'] = it['winterAccess'].replace('2026年12月12日', '2026年12月19日')
        it['winterShort'] = it['winterShort'].replace('12/12〜', '12/19〜')
wraw = open(wp, encoding='utf-8').read()
open(wp, 'w', encoding='utf-8').write(json.dumps(W, ensure_ascii=False, indent=2) + ('\n' if wraw.endswith('\n') else ''))
touched.add('nyukasayama')

# 立山・剱岳
for mid in ('tateyama', 'tsurugi'):
    m = by[mid]
    item(mid, '立山黒部アルペンルート').update({
        'validFrom': '2027-04-15', 'validTo': '2027-11-30', 'seasonYear': 2027, 'sourceUrl': 'https://www.alpen-route.com/_wp/information/154483',
        'lastVerified': DAY, 'note': '2027年の営業予定。それまでは冬期休業で室堂へ行けない'})
    tr = m['trainRoutes']
    tr['note'] = re.sub(r'アルペンルートは202\d年は4月15日〜11月30日(の予定)?（冬は全面運休）', 'アルペンルートは2027年は4月15日〜11月30日の予定（冬は全面運休）', tr['note'])
    assert '2027年' in tr['note']
    m['trainAccessHtml'] = render_ts_section(tr, m)
    touched.add(mid)

# 八ヶ岳（赤岳）・天狗岳の冬のバス
SUWA = 'https://www.alpico.co.jp/traffic/local/suwa/'
PDF = 'https://www.alpico.co.jp/traffic/datas/files/2026/10/06/'
for mid, name, page, pdf, goal, go, back, summer in (
        ('yatsugatake', '美濃戸口線', SUWA + 'minotoguchi/', PDF + 'b3e4f5aece994270839c42fe75d2d3efad7e74ff.pdf', '美濃戸口', '9:40・14:10', '10:40・15:15',
         '茅野駅〜美濃戸口のバス：5月2日〜10月25日'),
        ('tengudake', '奥蓼科渋の湯線', SUWA + 'shibunoyu/', PDF + 'bc358a5ab95b93fab4038da11b362a6124e2b456.pdf', '渋の湯', '9:40・13:35', '11:05・15:05',
         '茅野駅〜渋の湯のバス：5月2日〜10月25日の土日祝と8月1日〜30日だけ、1日2便')):
    m = by[mid]
    tt = {'label': 'アルピコ交通 %s 冬の時刻表' % name, 'url': pdf}
    m['transitSeasons'] = [
        {'key': 'summer', 'label': '夏ダイヤ', 'from': '2026-05-02', 'to': '2026-10-25', 'lines': [summer],
         'links': [{'label': 'アルピコ交通 %s' % name, 'url': page}], 'timetable': {'label': 'アルピコ交通 %s' % name, 'url': page}, 'lastVerified': DAY},
        {'key': 'winter', 'label': '冬ダイヤ', 'from': '2026-10-26', 'to': '2027-04-30',
         'lines': ['茅野駅〜%sのバスは土日祝と12月29日〜1月4日だけ、1日2便' % goal, '茅野駅発 %s／%s発 %s' % (go, goal, back)],
         'links': [tt, {'label': 'アルピコ交通 %s' % name, 'url': page}], 'timetable': tt, 'lastVerified': DAY}]
    m['transitSeasonsName'] = '茅野駅〜%sのバス' % goal
    put(mid, {'kind': 'transport', 'label': '茅野駅〜%sのバス（%s・冬ダイヤ）' % (goal, name), 'validFrom': '2026-10-26', 'validTo': '2027-04-30',
              'seasonYear': '2026〜27', 'sourceUrl': page, 'lastVerified': DAY, 'note': '土日祝と12月29日〜1月4日だけ、1日2便。春夏のダイヤは4月初旬に発表の予定'})
    touched.add(mid)
t = by['tengudake']
t['trainRoutes']['note'] = '渋の湯へのバスは土日祝・8月・年末年始だけ、1日2便。運行の無い日は茅野駅からタクシー'
t['trainAccessHtml'] = render_ts_section(t['trainRoutes'], t)
for f in t['faq']:
    f['answer'] = f['answer'].replace('バスは2026年は5月2日〜10月25日の土日祝と8月1日〜30日だけの運行です。',
                                      'バスは、5月2日〜10月25日が土日祝と8月1日〜30日だけ、冬（2026年10月26日〜2027年4月30日）が土日祝と12月29日〜1月4日だけの運行です。')
mi = A['minotoguchi']['trainRoutes']
mi['note'] = '美濃戸口線は、冬（10月26日〜4月30日）は土日祝と12月29日〜1月4日だけ。車内の両替は1,000円札だけ'
mi['badge']['label'] = '⚠️ バスは季節で本数が変わる（期間は上の案内）'

# 唐松岳・五竜岳
H = 'ゴンドラとアルペンクワッドは動いています（12月12日時点）。八方池山荘へ上がる最後のグラートクワッドは、まだ動いていません'
G = 'テレキャビンは8:15〜15:30、下りの最終16:00（12月12日からの予定）'
for mid, line, label, src in (('karamatsu', H, '八方尾根のゴンドラ・リフト（スキーシーズン）', 'https://www.happo-one.jp/gelande/lift'),
                              ('goryudake', G, '五竜テレキャビン（スキーシーズン）', 'https://www.hakubagoryu.jp/information/news/12638/')):
    w = season(mid, 'winter')
    w['lines'][0] = line
    w['lastVerified'] = DAY
    item(mid, label).update({'note': line, 'sourceUrl': src, 'lastVerified': DAY})
    touched.add(mid)

# 谷川岳
w = season('tanigawa', 'winter')
LIFT = '観光リフトに登山者が乗れるのは3月10日〜4月4日だけ。ロープウェイの料金は日によって変わる'
w['lines'] = [x for x in w['lines'] if x != LIFT] + [LIFT]
w['lastVerified'] = DAY
item('tanigawa', '谷川岳ヨッホ（ウィンターシーズン）')['lastVerified'] = DAY
touched.add('tanigawa')

# 出典を開いて、変わっていないことを確かめた項目（確認日だけ。ページの最終更新日は進めない）
SAME = {'azuma': 'tengendai', 'kitayokodake': 'kitayatu', 'mitakesan': 'mitaketozan', 'otake': 'mitaketozan', 'hinodesaan': 'mitaketozan',
        'kisokoma': 'chuo-alps', 'akagi': 'kan-etsu', 'bandai': 'pref.fukushima', 'echigokoma': 'pref.niigata', 'nasu': 'pref.tochigi',
        'utsukushigahara': 'pref.nagano', 'arasawadake': 'city.uonuma', 'nokogiriyama_chiba': 'futtsu', 'sukai': 'city.numata', 'hijiridade': 'tohyamago'}
for mid, key in SAME.items():
    hit = [a for a in by[mid]['annualItems'] if key in (a.get('sourceUrl') or '') and (a.get('validTo') or '9999') >= DAY]
    assert hit, mid
    for a in hit:
        a['lastVerified'] = DAY

for mid in touched:
    by[mid]['mountainUpdated'] = max(by[mid].get('mountainUpdated') or '', DAY)
json.dump(M, open(mp, 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
open(ap, 'w', encoding='utf-8').write(json.dumps(A, ensure_ascii=False, indent=2) + ('\n' if araw.endswith('\n') else ''))
print('ok', sorted(touched))
