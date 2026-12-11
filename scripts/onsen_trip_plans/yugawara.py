"""湯河原温泉と幕山のプラン。"""

BUS = 'https://www.hakonenavi.jp/transportation/ticket_info/search/timetable/detail/?timetableNo=35101-003-001'
WALK_MAP = 'https://www.yugawara.or.jp/wp/wp-content/uploads/2023/03/20230306111918738.pdf'
PARK = 'https://www.town.yugawara.kanagawa.jp/soshiki/5/1423.html'
BEAR = 'https://www.pref.kanagawa.jp/docs/t4i/cnt/f3813/'
POLICE = 'https://www.police.pref.kanagawa.jp/kurashi/umi_yama_jiko/mesg0004.html'
UME = 'https://www.town.yugawara.kanagawa.jp/soshiki/8/6792.html'
TAXI = 'https://www.town.yugawara.kanagawa.jp/soshiki/8/1319.html'
ROMANCECAR = 'https://www.odakyu.jp/romancecar/navi/tickets/'
COMMONS = 'https://commons.wikimedia.org/wiki/File:'


def link(url, label):
    return f'<a href="{url}" target="_blank" rel="noopener">{label}</a>'


def map_url(pin):
    latitude, longitude = pin['p']
    return f'https://www.google.com/maps/search/?api=1&query={latitude}%2C{longitude}'


def bus_url(departure, arrival, line):
    return (
        'https://www.navitime.co.jp/bus/diagram/timelist'
        f'?departure={departure}&arrival={arrival}&line={line}'
    )


STATION = {'n': '湯河原駅', 'p': [35.145733, 139.102668], 'k': 'onsen', 't': '3番のりばから幕山公園へ'}
BRIDGE = {'n': '鍛冶屋橋（バス停）', 'p': [35.16326, 139.09661], 'k': 'bus', 't': '幕山公園の手前のバス停'}
OCHIAI = {'n': '落合橋（バス停）', 'p': [35.14557035, 139.07486135], 'k': 'bus', 't': '温泉街のバス停'}
PARK_STOP = {'n': '幕山公園（バス停）', 'p': [35.165636, 139.089956], 'k': 'bus', 't': 'ここでバスを降ります'}
START = {'n': '幕山登山口', 'p': [35.16697286, 139.08942502], 'k': 'start', 't': 'ここから山道へ'}
TOP = {'n': '幕山 山頂（626m）', 'p': [35.17324266, 139.09159530], 'k': 'top', 't': '来た道を戻ります'}

PLAN = {
    'output_file': 'proto_yugawara.html',
    'page_title': '湯河原温泉×幕山',
    'route_file': 'yugawara_walk.json',
    'cache_name': 'ym-offline-yugawara-v1',
    'wide_box': (11, 15, 35.179, 139.082, 35.140, 139.110),
    'PH': {
        'y5': ('/images/articles/onsen-yuru-tozan/yugawara-makuyama/yugawara_y5.webp', '藤木川沿いの湯河原温泉街', 'Quercus acuta', link('https://creativecommons.org/licenses/by-sa/4.0/', 'CC BY-SA 4.0') + '・縮小', COMMONS + 'Fujiki_river_-_Yugawara_onsen_02.jpg'),
        'y4': ('/images/articles/onsen-yuru-tozan/yugawara-makuyama/yugawara_y4.webp', '湯河原温泉の旅館の部屋', 'Daniel Rubio', link('https://creativecommons.org/licenses/by-sa/2.0/', 'CC BY-SA 2.0') + '・縮小', COMMONS + 'Yugawara_Onsen_01.jpg'),
        'y32': ('/images/articles/onsen-yuru-tozan/yugawara-makuyama/yugawara_y32.webp', '幕山の斜面に咲く梅', 'Guilhem Vellut', link('https://creativecommons.org/licenses/by/2.0/', 'CC BY 2.0') + '・縮小', COMMONS + 'Plum_Festival_%40_Makuyama_Park_%40_Yugawara_%2813099165135%29.jpg'),
        'y83': ('/images/articles/onsen-yuru-tozan/yugawara-makuyama/yugawara_y83.webp', '海が見える幕山の山頂', 'Guilhem Vellut', link('https://creativecommons.org/licenses/by/2.0/', 'CC BY 2.0') + '・縮小', COMMONS + 'Summit_of_Mount_Maku_%2813099175135%29.jpg'),
        'y151': ('/images/articles/onsen-yuru-tozan/yugawara-makuyama/yugawara_y151.webp', '幕山の山頂から見た山並み', 'Guilhem Vellut', link('https://creativecommons.org/licenses/by/2.0/', 'CC BY 2.0') + '・縮小', COMMONS + 'Summit_of_Mount_Maku_%2811167113966%29.jpg'),
        'onsen': ('/images/articles/onsen-yuru-tozan/yugawara-makuyama/yugawara_onsen.jpg', '藤木川沿いの湯河原温泉街', 'Quercus acuta', link('https://creativecommons.org/licenses/by-sa/4.0/', 'CC BY-SA 4.0') + '・縮小', COMMONS + 'Fujiki_river_-_Yugawara_onsen_02.jpg'),
        'grove': ('/images/articles/onsen-yuru-tozan/yugawara-makuyama/yugawara_makuyama.jpg', '幕山の斜面を彩る紅白の梅', '作者不明（FIND/47）', link('https://creativecommons.org/licenses/by/4.0/', 'CC BY 4.0') + '・縮小', COMMONS + 'Kanagawa-Yugawara_Plum_Grove-xl.jpg'),
        'plums': ('/images/articles/onsen-yuru-tozan/yugawara-makuyama/yugawara_plums.jpg', '水辺から見た幕山公園の梅', 'Guilhem Vellut', link('https://creativecommons.org/licenses/by/2.0/', 'CC BY 2.0') + '・縮小', COMMONS + 'Plum_Festival_%40_Makuyama_Park_%40_Yugawara_%2813099450344%29.jpg'),
    },
    'CAP': {'y5': '藤木川沿いの湯河原温泉街', 'y4': '湯河原温泉の旅館の部屋', 'y32': '3月、幕山の斜面に咲く梅', 'y83': '海が見える幕山の山頂（3月）', 'y151': '幕山の山頂から見た山並み（11月）', 'grove': '梅が咲くころの幕山のふもと', 'plums': '幕山公園の水辺に咲く紅白の梅'},
    'PINS': [BRIDGE, PARK_STOP, START, TOP, STATION, OCHIAI],
    'map_links': [
        ('map-pin', '幕山登山口を Google マップで開く', map_url(START)),
        ('bus', 'バス停「幕山公園」を Google マップで開く', map_url(PARK_STOP)),
        ('bus', 'バス停「鍛冶屋橋」を Google マップで開く', map_url(BRIDGE)),
        ('map-pin', '湯河原駅を Google マップで開く', map_url(STATION)),
        ('bus', 'バス停「落合橋」を Google マップで開く', map_url(OCHIAI)),
    ],
    'bus_links': [
        ('clock', 'バスの時刻表（湯河原駅 → 幕山公園）NAVITIME', bus_url('00121640', '00121757', '00028930')),
        ('clock', 'バスの時刻表（幕山公園 → 湯河原駅）NAVITIME', bus_url('00121757', '00121640', '00028930')),
        ('clock', 'バスの時刻表（湯河原駅 → 落合橋）NAVITIME', bus_url('00121640', '00121651', '00028921')),
        ('clock', 'バスの時刻表（落合橋 → 湯河原駅）NAVITIME', bus_url('00121651', '00121640', '00028921')),
    ],
    'WIDE': [STATION, PARK_STOP, TOP],

    'DAY1': [
        ('10:00', 'train-front', '新宿駅を出発', '小田急特急「スーパーはこね9号」で小田原へ。11:07に着いたら、11:22のJR東海道線・熱海行きに乗ります。' + link(ROMANCECAR, 'ロマンスカーの指定席の特急券') + 'は先に買っておきます。', '11:38 湯河原着・2,260円（特急料金1,000円を含む）'),
        ('12:00', 'bus', '湯河原駅から温泉街へ', '2番のりばから奥湯河原行き。「落合橋」で降ります。', '12:09 落合橋着・260円'),
        ('お昼', 'utensils', 'お昼と万葉公園の散歩', '温泉街にある万葉公園へ。川のほとりを歩きます。', 'チェックイン前に荷物を預けられるか、予約のときに宿に聞いておく'),
        ('15:00ごろ', 'mountain-hut', '宿にチェックイン', 'お風呂に入って、のんびり過ごします。', 'チェックインの時刻は宿に聞いておく'),
        ('夜', 'soup', '夕ごはんと温泉でゆっくり', 'あしたの天気を見ます。雨なら山はお休み。下の案内から紙の地図も用意します。', 'あしたは10時ごろ宿を出ます'),
    ],
    'DAY2': [
        ('朝', 'sun', '朝ごはん・朝風呂', 'お昼のおにぎりと飲み物を持っていきます。前の日に用意しておきましょう。', ''),
        ('午前', 'mountain-hut', 'チェックアウト・温泉街の散歩', '山へのバスは12:00発なので、午前はゆっくり。チェックアウトの時刻が早い宿は、荷物を預けて温泉街を歩きます。宿の最寄りのバス停と時刻は、前の晩に宿で聞いておきます。', ''),
        ('11:32', 'bus', '落合橋から湯河原駅へ', '落合橋の近くに泊まるなら、このバスで駅へ。駅で3番のりばに移ります。', '11:48 湯河原駅着（12月12日・土の例）'),
        ('12:00', 'bus', '湯河原駅から幕山公園へ', '箱根登山バスの「幕山公園」行きに乗り、終点で降ります。', '12:18 幕山公園着・330円'),
        ('12:20ごろ', 'utensils', 'お昼・トイレを済ませて山道へ', '公園でおにぎりを食べて、幕山公園のトイレに寄ってから、地図の「幕山登山口」へ。', '14:30になったら、山頂の手前でも引き返します'),
        ('14:20ごろ', 'utensils', '山頂に着いたらひと休み', '歩く速さによっては、山頂に着く前に戻ります。着けたら景色を見て、14:30までに来た道を下ります。', ''),
        ('16:25', 'bus', '幕山公園から帰りの最終バス', '行きに降りた「幕山公園」から湯河原駅行きへ。早く戻れたら15:20の便もあります。', '16:43 湯河原駅着・330円'),
        ('湯河原で', 'train-front', '湯河原駅から新宿へ', '荷物をすぐ持って帰れるなら、16:51発の電車が候補。宿に寄るなら、荷物を受け取ってから駅へ戻り、その時刻で電車を調べます。', '16:51発の例は下の「行き方のまとめ」'),
    ],

    'STEPS': [
        ('幕山公園のバス停で降りる', 'まず園内のトイレへ。地図の赤い線を山の方へたどり、「幕山登山口」まで歩きます。', ''),
        ('幕山登山口から梅林へ', '梅林を通って山の上を目指します。赤い線を見ながら山頂へ続く道を歩きます。', ''),
        ('幕山の山頂へ', '山頂は626m。登山道の途中で真鶴半島や相模湾が見える場所があります。14:30になったら、着く前でも引き返します。', '登山口から1時間21分'),
        ('同じ道を幕山公園へ戻る', '山頂からは、地図の赤い線に沿って来た道を戻ります。幕山公園のバス停まで戻ったら、湯河原駅行きに乗ります。', '登山口まで1時間1分'),
    ],
    'SEA': [
        ('spring', 'sprout', '春（3〜5月）', 'ふもとの幕山公園では桜も楽しめます。', '雨の日は山をお休みに。'),
        ('summer', 'sun', '夏（6〜8月）', 'ふもとの幕山公園にはアジサイが咲きます。', '足元を見て歩き、休みながらこまめに水を飲みます。'),
        ('autumn', 'leaf', '秋（9〜11月）', 'ふもとの幕山公園ではキンモクセイが香ります。', '足元が悪くて歩きにくいときは、来た道を戻ります。'),
        ('winter', 'snowflake', '冬（12〜2月）', '幕山公園にはサザンカが咲きます。' + link(UME, '2027年の湯河原梅林「梅の宴」') + 'は2月6日〜3月7日。入園料300円（15歳以上。中学生を除く）。', '道に雪や氷があって歩きにくければ引き返します。', 'grove'),
    ],
    'hero_photo': 'y5',
    'kicker': '温泉旅行のついでにゆる登山',
    'heading': '湯河原温泉に泊まって、<br>翌朝ゆっくり幕山へ',
    'lead': '1日目は温泉街で川沿いを散歩。2日目は朝ごはんのあと、幕山（626m）へ。ふもとの公園から山頂を目指し、来た道を戻ります。山道は往復約2時間半。はじめての人は3時間半以上みておきましょう。',
    'chips': [
        ('歩く時間', '山道だけで2時間22分'),
        ('山へのバス', '湯河原駅12:00発'),
        ('新宿から湯河原駅', '約1時間40分'),
    ],
    'trip_heading': 'こんな旅です',
    'trip_cards': [
        ('y4', '1日目', '温泉街を歩いて、温泉に泊まる', '川沿いの万葉公園へ。'),
        (['y32', 'y83', 'y151'], '2日目', '幕山公園から、幕山の山頂へ', '湯河原駅からバスで18分。梅林を通って山頂へ。'),
    ],
    'schedule_heading': 'モデルスケジュール',
    'schedule_intro': '12月12日（土）から1泊する例です。バスの時刻は通常ダイヤの例です。旅行前に' + link(BUS, '箱根登山バスの時刻表') + 'を見てください。「梅の宴」の時期のバスは、下の「行き方のまとめ」へ。',
    'return_heading': '幕山公園の帰りの最終バスは16:25',
    'return_note': '帰りは<b>16:25発</b>を目安に。<b>14:30になったら山頂の手前でも引き返します。</b> 早く戻れたら15:20発にも乗れます。山道を下りたあとも、バス停まで歩く時間を残しておきます。',
    'check_heading': '歩く前に',
    'check_intro': '出発前とふもとで、この4つを確かめます。',
    'checks': [
        ('map-pin', 'トイレ', link(PARK, '幕山公園のトイレ') + 'で、山道に入る前に済ませます。'),
        ('utensils', 'お昼と飲み物', 'おにぎり・おやつ・水を持っているか見ます。歩いている間もこまめに水を飲みます。'),
        ('bell', 'クマに出会わないように', link(BEAR, '神奈川県のツキノワグマ情報') + 'で出没状況を確認し、危険な場所には近づきません。朝夕や霧が出ているときは山に入らず、鈴・笛・ラジオなど音の出るもので人の存在を知らせます。'),
        ('notebook-pen', '登山届', '歩く場所と帰る予定の時刻を家族や友人に伝えます。' + link(POLICE, '神奈川県警の登山届の出し方') + 'を見て、出発前に届けます。'),
    ],
    'map_heading': '地図で見る',
    'map_intro': '赤い線が歩く道。行きも帰りも同じ線をたどります。青い点はバス停です。湯河原駅と落合橋は地図の下のリンクから開けます。',
    'map_tabs': ('歩く道', '湯河原駅からの位置'),
    'map_credit': '地図：国土地理院（地理院タイル）。赤い線は国土地理院の地図の道から作った目安です。',
    'save_heading': '山に入る前に地図を用意',
    'save_intro': '出発前に' + link(WALK_MAP, '観光協会の地図') + 'を印刷するか、スマホに保存して開けることを確かめます。このページの赤い線も画面の写真に残しましょう。',
    'save_label': 'この地図をスマホに保存',
    'steps_heading': '歩く道を順番に',
    'steps_intro': '山道は往復2.6km・登り421m。歩く時間はYAMAPのモデルコースの目安です。バス停から登山口までは別に歩きます。',
    'steps_note': '分かれ道では、国土地理院の地図をもとにした赤い線を見ます。現地の道しるべの文字は確かめていません。',
    'trouble_heading': '困ったときは',
    'trouble': [
        ('思ったより時間がかかる', '<b>14:30になったら引き返します。</b> 山頂からでも、下りの目安を1.5倍にした約92分に、バス停までの時間を足して最終バスに間に合わせるためです。'),
        ('道が分からなくなった', '立ち止まって地図を見ます。「現在地」が出るときは赤い線の近くにいるかを見ます。来た道が分かるなら、見覚えのある場所まで慎重に戻ります。'),
        ('けがをした・動けない', '110番（警察）か119番（救急）へ電話します。「湯河原町の幕山」と、地図で分かる近くの目印を伝えます。'),
        ('雨が降ってきた', '山頂の手前でも引き返します。足元を見ながら、ゆっくり下ります。'),
        ('最終バス（16:25）に乗り遅れた', link(TAXI, '湯河原町のタクシー案内') + 'にある湯河原タクシー（0465-63-4111）に電話します。「幕山公園のバス停まで来られますか」と伝えます。宿の電話番号も控えておきます。'),
    ],
    'season_heading': 'いつ行く？',
    'season_intro': '花の見どころは季節で変わります。足元の具合を見て、歩きにくい日は公園の散歩にします。',
    'bring_heading': '持っていくもの',
    'bring_intro': '歩く道と天気に合わせて用意します。',
    'bring': [
        ('backpack', '小さなリュック', ''),
        ('hiking-boot', '登山靴', '足に合う靴で'),
        ('shirt', '長ズボン・脱ぎ着できる上着', ''),
        ('rain-jacket', '雨具', ''),
        ('down-jacket', '手袋・帽子', ''),
        ('water-bottle', '飲み物', ''),
        ('utensils', 'お昼のおにぎり・おやつ', ''),
        ('bell', 'クマ鈴など音の出るもの', 'クマ鈴を持っていなければ、登山用品店か通販で前もって買っておきます'),
        ('smartphone', 'スマホと予備の電池', ''),
        ('map-pin', '紙の地図', ''),
        ('clipboard-list', 'ばんそうこう・頭に付けるライト', ''),
    ],
    'inn_heading': '泊まる宿',
    'inn_intro': '湯河原温泉街の宿。予約のときに、駅との行き来や荷物預かりについて聞いておきます。',
    'inn_note': '',
    'inn_link': '楽天トラベルで湯河原温泉の宿をもっと見る',
    'access_heading': '行き方のまとめ',
    'access': [
        ('行き', '新宿10:00 → 小田原11:07着・11:22発 → 湯河原11:38。特急料金を含め2,260円'),
        ('駅→温泉街', '湯河原駅2番のりば12:00 → 落合橋12:09（260円）'),
        ('駅→山', '湯河原駅3番のりば12:00 → 幕山公園12:18。10:00発 → 10:18着もあります。片道330円。'),
        ('山→駅', '幕山公園15:20 → 湯河原駅15:38、最終16:25 → 16:43。片道330円。'),
        ('梅の宴の時期', '箱根登山バスの通常時刻表には「梅の宴」の期間は鍛冶屋止まりと案内があります。2027年の対象便と臨時バスの時刻は確かめていません。出かける前に行きの便と帰りの最終便を' + link(UME, '梅の宴の公式案内') + 'で確かめます。'),
        ('帰り', '12月13日（日）の例。湯河原16:51 → 小田原17:08着・17:33発（特急はこね24号）→ 新宿18:45。山に行かず早めに帰る場合の例は湯河原15:06 → 小田原15:23着・15:31発（特急はこね18号）→ 新宿16:44。どちらも2,260円。'),
    ],
    'access_note': 'バスはNAVITIMEの通常ダイヤの例です。電車の料金は大人片道のきっぷ運賃と窓口購入の特急料金の合計です。',
    'mountain_url': '/mountains/makuyama/',
    'mountain_link': '幕山のページで詳しく見る',
    'faq_heading': 'よくある質問',
    'faq': [
        ('登山がはじめてでも大丈夫？', '山道は往復2時間22分が目安です。この旅でははじめての人のために、歩く時間を1.5倍で見ています。時刻を見て、14:30には来た道を戻ります。'),
        ('どんな靴で行けばいい？', '足に合う登山靴を用意します。雪や氷で歩きにくい日は引き返します。'),
        ('トイレはどこ？', '幕山公園にあります。山道に入る前に済ませておきます。'),
        ('山の中で電話はつながる？', '確かめていません。紙の地図も持っていきます。'),
        ('朝は何時に出ればいい？', '早起きは要りません。山へのバスは湯河原駅の3番のりばから12:00発。落合橋の近くの宿なら、11:32のバスで駅へ行けば間に合います。'),
    ],

    'summary': [
        ('walk', '山道を歩く時間', '2時間22分', 'バス停から登山口までは別'),  # chips と steps_intro
        ('leave', 'チェックアウト', '午前', ''),  # DAY2 の「チェックアウト・温泉街の散歩」
        ('ride', '山へのバス', '12:00', '湯河原駅発'),  # DAY2 の幕山公園行き
        ('turn', '引き返す時刻', '14:30', ''),  # trouble の「思ったより時間がかかる」
        ('last', '山からの最終バス', '16:25', '幕山公園発'),  # DAY2 と return_note
        ('gear', '持ち物の要点', '登山靴・雨具', ''),  # bring の靴・雨具
    ],
    'flow': [
        ('train-front', '電車'),
        ('bus', 'バス'),
        ('footprints', '万葉公園'),
        ('mountain-hut', '温泉の宿'),
        ('utensils', '朝ごはん'),
        ('bus', 'バス'),
        ('mountain', '幕山'),
        ('bus', 'バス'),
        ('train-front', '電車で帰る'),
    ],
    'schedule_highlight': ['11:32', '12:00', '16:25'],
    'access_icons': ['train-front', 'bus', 'bus', 'bus', 'bus', 'train-front'],
    'bring_optional': ('down-jacket', 'clipboard-list', 'sun'),
    'trip_point': '温泉街に泊まり、翌日は幕山公園の梅林を通って山頂へ。',
    'schedule_point': '湯河原駅12:00発のバスで幕山公園へ。',
    'check_point': '出発前とふもとで4つを確認。',
    'map_point': '行きも帰りも赤い線。青い点はバス停。',
    'steps_point': '山道は往復2.6km。バス停から登山口までは別。',
    'trouble_point': '山頂の手前でも14:30で引き返す。',
    'season_point': '足元が悪ければ公園の散歩に。',
    'bring_point': '足に合う登山靴と雨具を用意。',
    'inn_point': '予約時に駅との行き来と荷物預かりを確認。',
    'access_point': '電車で湯河原へ。駅から幕山公園へはバス。',
    'faq_point': '湯河原駅の3番のりばから12:00発のバスへ。',
}
