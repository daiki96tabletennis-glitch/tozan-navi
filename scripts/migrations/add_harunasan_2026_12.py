#!/usr/bin/env python3
"""榛名山（最高峰 掃部ヶ岳）を data/mountains.json に足す（2026-12-09。運営者の指示「榛名山から始める」。旧構造）。

冬の記事「温泉旅行のついでにゆる登山」（榛名山×伊香保温泉）の前に、山ページを作る。

出典と判断
- 山：YAMAP の山のページ（mountains/23。1,449m）の紹介文（山と溪谷社）。山頂の座標は気象庁の火山の一覧の榛名山（304）と
  YAMAP の掃部ヶ岳の山頂。全国の山の一覧（peak_lists.json）では二百名山・百低山。
- コース：YAMAP のモデルコース（7323・21336・4633。2026-12-09 に各ページの __NEXT_DATA__ で確認）。
  1番目は掃部ヶ岳の往復（榛名湖の市営無料駐車場のそば）、3番目は伊香保温泉に近い二ッ岳の周回（伊香保森林公園管理棟前登山口）。
- 電車：Yahoo!乗換案内（2026-12-12(土)朝・きっぷの運賃）。新宿 6:58 発の JR 湘南新宿ライン快速 高崎行（高崎 8:51 着・113分・2,090円）、
  大宮 7:30 発の同じ列車（81分・1,410円）、横浜 6:26 発の同じ系統（145分・2,420円）。
- バス：群馬バス「高崎榛名湖線」高崎駅西口〜榛名湖 85分・1,420円（群馬バスの経路検索＝transfer-internal.navitime.biz/gunbus。
  榛名湖発は1日6本・最終16:40）。群馬バスは「一年中かわらず…毎日走り続け」（公式の路線バスのページ）。
- 車：Googleマップの経路検索（車）。出発を 2026-12-10 3:00 にしたときの値。行き先は Google マップの「榛名湖高崎市営無料駐車場」
  （36.47545,138.86029。OpenStreetMap で約70m の所に駐車場。標高 1,104m＝国土地理院の標高API）。
- 装備の時期：ヤマレコの冬の記録（GEAR の上の説明）。
- 火山：気象庁の活火山 榛名山（304。火山の位置＝掃部ヶ岳）。

  python3 scripts/migrations/add_harunasan_2026_12.py
"""
import copy
import json
import os
import sys
from urllib.parse import quote

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
from render_transit_routes import render_ts_section  # noqa: E402
from build_derived import ranges  # noqa: E402

PATH = os.path.join(ROOT, 'data', 'mountains.json')
TODAY = '2026-12-09'
D = json.load(open(PATH, encoding='utf-8'))
BY = {m['id']: m for m in D}
MID = 'harunasan'
if MID in BY:
    sys.exit('すでにあります')
TPL = BY['tsubakurodake']
REL = BY['dodairasan']
CHECK = ('<svg class="rec-check" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" '
         'stroke-linecap="round" stroke-linejoin="round"><polyline points="20 6 9 17 4 12"/></svg>')
FIELDS = [('driveTimeShinjuku', 'driveShinjuku'), ('driveTimeOmiya', 'driveOmiya'), ('driveTimeYokohama', 'driveYokohama'),
          ('driveOfuna', 'driveTime'), ('driveTimeTachikawa', 'driveTachikawa')]
DEPS = (('shinjuku', 'Shinjuku'), ('omiya', 'Omiya'), ('yokohama', 'Yokohama'))
BUS_PAGE = 'https://www.gunbus.co.jp/routebus/'
YAMAP_M = 'https://yamap.com/mountains/23'

# 装備の時期（12か月。1月から）。根拠はヤマレコの掃部ヶ岳（榛名山 ptid=130）の記録（2021〜2026年の11〜4月。月ごとに最後の4件）。
#   1月：2022・2023・2024 にチェーンスパイクを使った・要る（2025・2026 は不要）→ 5年のうち3年
#   2月：2021・2022・2023・2025 に使った・要る、2024 は積雪50cm（トレースあり）、2026 は不要 → 6年のうち5年
#   3月：月末（29〜31日）の記録で 2024・2025 に硯岩直下などで使った → 2年だけ。2月の月末まで続くので20日までを軽アイゼン等とした
#   12月：月末（28〜31日）の記録で 2021（使った人と使わない人）・2022（滑り止めがあれば安心）→ 2年だけで、区分は変えない
#   11月・4月：滑り止めの要る記録なし（2021-11 に下りで使った人が1人）
SPLIT_MAR = {'split': True, 'before': 'light_crampons', 'after': 'no_crampons', 'changeDate': 21}
GEAR = ['light_crampons', 'light_crampons', SPLIT_MAR] + ['no_crampons'] * 9


def leg(st, icon=None, line=None, mins=None):
    d = {'station': st}
    if icon:
        d['method'] = {'icon': icon, 'line': line}
        d['durationMin'] = mins
        d['fareYen'] = None
    return d


def fmt(v):
    h, mi = divmod(v, 60)
    if not h:
        return '%d分' % mi
    return '%d時間%d分' % (h, mi) if mi else '%d時間' % h


def arrow(legs):
    out = ''
    for x in legs:
        out += x['station']
        if x.get('method'):
            out += '→%s約%s→' % (x['method']['line'], fmt(x['durationMin']))
    return out


def route(name, time, dist, up, down, wp, th, cid):
    return {'name': name, 'time': time, 'distance': dist, 'elevation': '+%dm' % up, 'descent': '-%dm' % down, 'waypoints': wp,
            'trailheadName': th, 'source': 'YAMAPモデルコース（model-courses/%s）' % cid,
            'sourceUrl': 'https://yamap.com/model-courses/%s' % cid, 'lastVerified': TODAY}


BUS = [leg('高崎駅', 'bus', '群馬バス「高崎榛名湖線」', 85), leg('榛名湖')]
LEGS = {'shinjuku': [leg('新宿駅', 'train', 'JR湘南新宿ライン快速', 113)] + copy.deepcopy(BUS),
        'omiya': [leg('大宮駅', 'train', 'JR湘南新宿ライン快速', 81)] + copy.deepcopy(BUS),
        'yokohama': [leg('横浜駅', 'train', 'JR湘南新宿ライン快速', 145)] + copy.deepcopy(BUS)}
FARES = {'shinjuku': 2090 + 1420, 'omiya': 1410 + 1420, 'yokohama': 2420 + 1420}

ROUTES = [
    route('掃部ヶ岳登山口〜硯岩〜掃部ヶ岳（往復）', '2時間9分', '2.7km', 373, 373,
          '掃部ヶ岳登山口 → 硯岩分岐 → 硯岩 → 硯岩分岐 → 掃部ヶ岳 → 掃部ヶ岳登山口',
          '掃部ヶ岳登山口（榛名湖）', '7323'),
    route('掃部ヶ岳〜耳岩〜杖ノ神峠（周回）', '3時間45分', '6.3km', 547, 549,
          '掃部ヶ岳登山口 → 硯岩 → 掃部ヶ岳 → 耳岩 → 杖ノ神峠 → 榛名湖高崎市営無料駐車場 → 吾妻荘前バス停',
          '掃部ヶ岳登山口（榛名湖）', '21336'),
    route('伊香保森林公園から二ッ岳（雄岳・雌岳）（周回）', '2時間59分', '3.4km', 472, 473,
          '伊香保森林公園管理棟前登山口 → 二ッ岳（雄岳） → 二ッ岳（雌岳） → 伊香保森林公園管理棟前登山口',
          '伊香保森林公園管理棟前登山口', '4633'),
]

m = {'id': MID, 'name': '榛名山', 'kana': 'はるなさん', 'elevation': 1449, 'area': '群馬県', 'category': '二百名山',
     'difficulty': '初級', 'daytrip': True, 'lat': 36.477387, 'lng': 138.850853,
     'yamapUrl': YAMAP_M, 'yamapName': '榛名山',
     'trailhead': '掃部ヶ岳登山口（榛名湖）',
     'parking': '榛名湖高崎市営無料駐車場（掃部ヶ岳登山口のそば）',
     'address': '群馬県高崎市榛名湖町',
     'nearby': ['akagi', 'myogisan', 'arafune'], 'vibes': ['volcano', 'forest', 'accessible'], 'types': ['casual', 'easy'],
     'season': '通年（冬は凍結注意）', 'seasonOk': ['spring', 'summer', 'fall'],
     'volcanoCodes': ['304'], 'volcanoScope': 'summit',
     'description': ('群馬県の中西部にある活火山で、妙義山・赤城山とともに「上毛三山」と呼ばれる。榛名山は総称で、カルデラの中央の榛名富士と'
                     '榛名湖を囲んで、最高峰の掃部ヶ岳（かもんがたけ）や天目山・相馬山などの外輪山が並ぶ。山全体が落葉広葉樹の自然林に包まれ、'
                     '新緑と紅葉の時期がおすすめ。榛名富士にはロープウェイで登れ、湖畔には日帰り入浴のできる天然温泉、近くには榛名神社もある。'),
     'recommendReason': '榛名湖のそばから最高峰の掃部ヶ岳へ2時間ほど。伊香保温泉に近い二ッ岳の周回も選べる',
     'coordSource': '気象庁の火山の一覧（榛名山）・YAMAP（掃部ヶ岳の山頂）',
     'metaDescriptionManual': '榛名山（最高峰 掃部ヶ岳1,449m）は上毛三山の一つ。榛名湖からの掃部ヶ岳の往復、耳岩の周回、伊香保に近い二ッ岳、高崎駅からのバスを解説。',
     'metaAuto': True}
g = 'https://www.google.com/maps/search/?api=1&query=36.47545%2C138.86029'
a = 'https://maps.apple.com/?ll=36.47545,138.86029&q=%s' % quote('榛名湖高崎市営無料駐車場')
m['gmapUrl'], m['amapUrl'] = g, a
m['mapBtnsHtml'] = ('<div class="map-btns"><a href="%s" target="_blank" class="map-btn-link">Googleマップ</a>\n'
                    '<a href="%s" target="_blank" class="map-btn-link">Apple Maps</a>\n</div>' % (g, a))
DRIVE = [140, 130, 170, 170, 140]
for (x, y), v in zip(FIELDS, DRIVE):
    m[x] = m[y] = v
m['driveCheckedAt'] = TODAY
m['trainRoutes'] = {'badge': {'type': 'year', 'style': None, 'icon': 'check', 'label': '年中運行'},
                    'lineName': 'JR湘南新宿ライン・群馬バス「高崎榛名湖線」',
                    'routes': {dep: {'legs': LEGS[dep]} for dep, _ in DEPS},
                    'note': '榛名湖から高崎駅へのバスは1日6本で、最終は16時40分ごろ',
                    'summaryNote': None,
                    'links': [{'type': 'yahoo', 'label': '乗換案内で検索', 'url': 'https://transit.yahoo.co.jp/search/result?from=新宿&to=高崎&type=1'},
                              {'type': 'bus', 'label': '路線バス 時刻・運賃（群馬バス）', 'url': BUS_PAGE}]}
for dep, key in DEPS:
    legs_ = LEGS[dep]
    m['trainTime' + key] = sum(x.get('durationMin') or 0 for x in legs_)
    m['fare' + key] = FARES[dep]
    m['transfers' + key] = len([x for x in legs_ if x.get('method')]) - 1
m['trainAccess'] = arrow(LEGS['shinjuku'])
m['trainAccessOmiya'] = arrow(LEGS['omiya'])
m['trainAccessYokohama'] = arrow(LEGS['yokohama'])
m['busLinks'] = [m['trainRoutes']['links'][0]['url']]
m['busScheduleLinks'] = [BUS_PAGE]
m['lines'] = []
m['fareCheckedAt'] = TODAY
m['annualItems'] = []
m['status'] = None
m['warnBanner'] = None
from gear_calendar import CLS  # noqa: E402
NAMES = {'no_crampons': 'アイゼン不要', 'light_crampons': '軽アイゼン等', 'winter_gear': '冬山装備'}
BASE = [x['before'] if isinstance(x, dict) else x for x in GEAR]   # 古い欄は月の前半の区分（丹沢山と同じ）
m['gearCalendar'] = copy.deepcopy(GEAR)
m['seasonCalendar'] = [CLS[x] for x in BASE]
m['calLegend'] = [NAMES[k] for k in NAMES if k in BASE]
m['seasonNoGear'] = ranges([i + 1 for i, x in enumerate(BASE) if x == 'no_crampons'])
m['season6Crampons'] = ranges([i + 1 for i, x in enumerate(BASE) if x != 'no_crampons'])
m['routes'] = ROUTES
m['vibePoints'] = [{'who': '湖と山を一緒に楽しみたい人', 'why': '榛名湖のそばの登山口から、最高峰の掃部ヶ岳まで2時間ほどで往復できる'},
                   {'who': '温泉旅行のついでに歩きたい人', 'why': '湖畔に日帰り入浴のできる天然温泉があり、伊香保温泉に近い二ッ岳のコースもある'},
                   {'who': '新緑・紅葉の森を歩きたい人', 'why': '山全体が落葉広葉樹の自然林に包まれている'}]
m['featurePoints'] = [{'tag': 'volcano', 'label': 'カルデラと榛名湖', 'text': 'カルデラの中央に溶岩ドームの榛名富士とカルデラ湖の榛名湖があり、掃部ヶ岳・天目山・相馬山などの外輪山が囲む'},
                      {'tag': 'forest', 'label': '落葉広葉樹の森', 'text': '山全体が落葉広葉樹の自然林に包まれ、ヤマツツジなどが咲く新緑の時期と紅葉の時期がおすすめ'},
                      {'tag': 'flower', 'label': 'ゆうすげ園', 'text': '榛名富士の南東に木道の敷かれたゆうすげ園が広がり、7月の夕方と朝にユウスゲの黄色い花が咲く'},
                      {'tag': 'casual', 'label': '榛名富士ロープウェイ', 'text': '榛名富士にはロープウェイで登れる'},
                      {'tag': 'historic', 'label': '榛名神社と温泉', 'text': '榛名湖畔に日帰り入浴のできる天然温泉があり、パワースポットとして知られる榛名神社もある'}]
m['featureSources'] = [YAMAP_M]
m['featureCheckedAt'] = TODAY
m['dlReasonsHtml'] = ('<ul class="dl-reasons">\n    <li>代表コースは榛名湖のそばの登山口から掃部ヶ岳への往復で、2時間ほど・登り373m</li>\n'
                      '    <li>伊香保側の二ッ岳の周回も3時間ほどで歩ける</li>\n'
                      '    <li class="minus">杖ノ神峠へ回る周回は4時間近く歩く</li>\n  </ul>')
m['dlReasonsSources'] = ['https://yamap.com/model-courses/7323', 'https://yamap.com/model-courses/21336', 'https://yamap.com/model-courses/4633']
m['dlReasonsCheckedAt'] = TODAY
t = {dep: m['trainTime' + key] for dep, key in DEPS}
faq3 = ('JR高崎駅の西口から群馬バス「高崎榛名湖線」で終点の榛名湖まで約85分です。新宿から約%s、大宮から約%s、横浜から約%sが目安で、'
        '運賃は新宿から{:,}円、大宮から{:,}円、横浜から{:,}円です（乗り換えの待ち時間は別）。榛名湖から高崎駅へのバスは1日6本で、最終は16時40分ごろです。'
        % (fmt(t['shinjuku']), fmt(t['omiya']), fmt(t['yokohama']))).format(FARES['shinjuku'], FARES['omiya'], FARES['yokohama'])
m['faq'] = [
    {'question': '榛名山は初心者でも登れますか？難易度とコース定数を解説',
     'answer': ('榛名山の難易度は初級、コース定数0です。最高峰の掃部ヶ岳へは、榛名湖のそばの登山口から往復2時間ほどです。'
                '代表的な%sは0・0・標高差0が目安。' % ROUTES[0]['name'])},
    {'question': '榛名山の所要時間は？日帰りできますか？', 'answer': ''},
    {'question': '榛名山へのアクセス方法は？新宿・横浜からの行き方', 'answer': faq3},
    {'question': '榛名山の登山シーズンはいつですか？おすすめの時期',
     'answer': ('榛名山は一年を通して登れます。新緑と紅葉の時期がおすすめで、7月にはゆうすげ園でユウスゲが咲きます。'
                '1月〜3月20日ごろは登山道に雪や凍結が出やすく、チェーンスパイクなどの軽アイゼンを持っていくと安心です。'
                '冬は榛名湖へ上がる道も凍結するので、車は冬用タイヤが要ります。')},
]
m['introHtml'] = TPL['introHtml'].split('<p class="intro-text">')[0] + '<p class="intro-text">' + m['description'] + \
    '初級レベルでコース定数0、日帰りでの登山が可能。代表コース（x）は所要x/x/標高差x。</p></div>'
head = TPL['vibesHtml'].split('<div class="rec-list">')[0]
items = ''.join('      <div class="rec-item">%s<span><strong>%s</strong>——%s</span></div>\n' % (CHECK, v['who'], v['why']) for v in m['vibePoints'])
m['vibesHtml'] = head + '<div class="rec-list">\n' + items + '    </div>\n  </div>'
m['relatedLinksHtml'] = REL['relatedLinksHtml'].replace('堂平山', m['name'])
m['gearLinks'] = copy.deepcopy(TPL['gearLinks'])
m['climbedBtnStyle'] = TPL.get('climbedBtnStyle')
m['hasWeatherWidget'] = False
m['hasHeroPhotoScript'] = False
m['photos'] = []
m['ogUpdatedTime'] = None
m['mountainUpdated'] = TODAY
m['trainAccessHtml'] = render_ts_section(m['trainRoutes'], m)
D.append(m)
json.dump(D, open(PATH, 'w', encoding='utf-8'), ensure_ascii=False, indent=2)

rec_path = os.path.join(ROOT, 'scripts', 'migrations', 'drive_times_myoho_hamaishi_numazu_2026_11.json')
rec = json.load(open(rec_path, encoding='utf-8'))
rec['data'][MID] = DRIVE
rec['targets'][MID] = [36.47545, 138.86029, '榛名湖高崎市営無料駐車場']
json.dump(rec, open(rec_path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

pl_path = os.path.join(ROOT, 'data', 'peak_lists.json')
P = json.load(open(pl_path, encoding='utf-8'))
peaks = P['peaks'] if isinstance(P, dict) and 'peaks' in P else P
n = 0
for p in peaks:
    if p.get('name') == '榛名山' and p.get('prefs') == ['群馬県']:
        p['siteId'] = MID
        n += 1
assert n == 1, n
json.dump(P, open(pl_path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('追加しました：', MID, '（%d山）' % len(D))
