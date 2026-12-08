#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
gen_mountain_pages.py

mountains.json (+ data/gear-data.json) を正本データとして、
mountains/<id>/index.html を自動生成するスクリプト。

使い方:
    python scripts/gen_mountain_pages.py --id takao
    python scripts/gen_mountain_pages.py --all
    python scripts/gen_mountain_pages.py --all --dry-run

設計方針:
- 既存の mountains/<id>/index.html を「入力」として読み込む必要はない
  （正本データ = data/mountains.json + data/gear-data.json + 本スクリプトの
  生成ロジック + scripts/_base_mountain_style.css + scripts/_weather_widget_block.html
  だけで全156山を再生成できる）。
- 一部の項目（アクセス説明文・関連リンク・地図ボタン等）は、山ごとに長期間
  手修正された編集的コンテンツのため、生成ロジックで再現せず
  mountains.json 側にHTMLスニペットとして正本化した「不透明フィールド」
  （vibesHtml / introHtml / dlNoteHtml / dlReasonsHtml / trainAccessHtml /
  relatedLinksHtml / mapBtnsHtml / metaTitle / metaDescription）をそのまま
  出力する。これらは extract_opaque_fields.py 等で mountains.json に
  書き込み済みで、本スクリプトはそれを読むだけで、既存HTMLファイルには
  一切アクセスしない。
- 出力は書き込み前に一時ファイルに書いてから置換し、生成結果が既存と
  同一なら書き換えを行わない（べき等性）。
- 必須データが欠けている場合は例外を送出し、そのファイルの上書きをしない。
"""

import argparse
import datetime
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_recommend_gear  # noqa: E402  (診断用月別装備JSONの生成。gear-data.json変更時に同時更新するため)
from render_transit_routes import render_ts_section  # noqa: E402  (trainRoutes構造化データからのHTML生成。2026-09-23移行)
from render_transit_routes import ICON_SVG as TRANSIT_ICON_SVG, render_link as render_transit_link  # noqa: E402  (帰り方のカードも行きと同じ形にする)
from ym_icons import svg as ym_icon  # noqa: E402  (線画のアイコン。鎖場の印など)

SITE_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_PATH = os.path.join(SITE_ROOT, "data", "mountains.json")
GEAR_DATA_PATH = os.path.join(SITE_ROOT, "data", "gear-data.json")
import gear_calendar

BASE_CSS_PATH = os.path.join(SITE_ROOT, "scripts", "_base_mountain_style.css")
WEATHER_BLOCK_PATH = os.path.join(SITE_ROOT, "scripts", "_weather_widget_block.html")
HERO_PHOTO_SCRIPT_PATH = os.path.join(SITE_ROOT, "scripts", "_hero_photo_script.html")

# id を持たない例外ページ（mountains/ 配下だが mountains.json に存在しない、
# または独自の役割を持つ特殊ページ）。gen_mountain_pages.py は一切触れない。
EXCLUDED_DIRS = {"daibosatsurei", "nikko_nantai", "shirane_nikko", "takao-hiking"}

# mountains.json には存在するが、head部のJSON-LD形式（@graph/TouristAttraction）や
# ページ構造そのものが他の155山と根本的に異なる特殊構造ページ。
# 安全に自動生成できると確認できるまでは対象外とし、既存HTMLを保持する。
EXCLUDED_IDS = set()

# 共通JS/CSSの版番号。assets/js・assets/css を変更したら更新する（ホーム画面に追加したアプリ等で古いJSが使われ続けるのを防ぐ）
ASSET_VER = "20261124b"
_AMENITIES = None

DEP_ORDER = [
    ("大船駅", "driveOfuna", "ofuna"),
    ("新宿駅", "driveShinjuku", "shinjuku"),
    ("横浜駅", "driveYokohama", "yokohama"),
    ("大宮駅", "driveOmiya", "omiya"),
    ("立川駅", "driveTachikawa", "tachikawa"),
]
# ai-a グリッドは 大船/横浜/新宿/大宮/立川 の順で表示される
AIA_ORDER = [
    ("大船駅", "driveOfuna"),
    ("横浜駅", "driveYokohama"),
    ("新宿駅", "driveShinjuku"),
    ("大宮駅", "driveOmiya"),
    ("立川駅", "driveTachikawa"),
]

DIFF_SCORE = {"初級": 2, "初〜中級": 4, "中級": 6, "中〜上級": 8, "上級": 10, "初〜上級": 6}
DIFF_BADGE_COLOR = {
    "初級": ("#edf4e8", "#3a5a3a"),
    "初〜中級": ("#edf4e8", "#3a5a3a"),
    "中級": ("#f8f0e0", "#7a6020"),
    "中〜上級": ("#fde8d8", "#8a5010"),
    "上級": ("#fde8e8", "#8a2020"),
    "初〜上級": ("#f8f0e0", "#7a6020"),
}
CAR_ACCESS_MAX_MIN = 360  # 6時間 = バーの100%


class GenError(Exception):
    pass


def require(mt, field):
    v = mt.get(field)
    if v is None or v == "":
        raise GenError(f"{mt.get('id')}: 必須フィールド {field} が欠損しています")
    return v


def esc(s):
    if s is None:
        return ""
    return (
        str(s)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def fmt_min(minutes):
    """分 -> 'N時間M分' / 'N時間' 形式"""
    minutes = int(round(minutes))
    h = minutes // 60
    m = minutes % 60
    if h == 0:
        return f"{m}分"
    if m == 0:
        return f"{h}時間"
    return f"{h}時間{m}分"


def fmt_elevation(elevation):
    return f"{elevation:,}"


def fmt_hero_time(minutes):
    """ymFormatHeroTime() (mountain-engine.js) と同じロジックで
    hero-time の初期表示値・単位を計算する。"""
    if minutes is None:
        return "-", "時間〜"
    minutes = int(minutes)
    if minutes < 60:
        return str(minutes), "分〜"
    hrs = minutes / 60
    s = f"{hrs:.1f}"
    if s.endswith(".0"):
        s = s[:-2]
    return s, "時間〜"


_CSS_CACHE = {}


def load_static_assets():
    if "css" not in _CSS_CACHE:
        with open(BASE_CSS_PATH, encoding="utf-8") as f:
            _CSS_CACHE["css"] = f.read()
        with open(WEATHER_BLOCK_PATH, encoding="utf-8") as f:
            _CSS_CACHE["weather"] = f.read()
        with open(HERO_PHOTO_SCRIPT_PATH, encoding="utf-8") as f:
            _CSS_CACHE["hero_photo"] = f.read()
    return _CSS_CACHE["css"], _CSS_CACHE["weather"]


def load_hero_photo_script():
    load_static_assets()
    return _CSS_CACHE["hero_photo"]


FONT_STYLE_TAG = (
    '<style>h1,h2,h3,.ym-logo,.type-name,.mountain-name,.sec-title,'
    '.header-title{font-family:"Zen Kaku Gothic New",-apple-system,sans-serif;}</style>'
)

GTAG_BLOCK = (
    '<!-- Google tag (gtag.js) -->\n'
    '<script async src="https://www.googletagmanager.com/gtag/js?id=G-TMTVVTEEGF"></script>\n'
    '<script>\n'
    '  window.dataLayer = window.dataLayer || [];\n'
    '  function gtag(){dataLayer.push(arguments);}\n'
    "  gtag('js', new Date());\n"
    "  gtag('config', 'G-TMTVVTEEGF');\n"
    '</script>\n'
    '<script defer src="/assets/js/ym-track.js?v=20261103b"></script>\n'
    '<link rel="apple-touch-icon" sizes="180x180" href="/icon-180.png">\n'
    '<link rel="icon" type="image/png" sizes="192x192" href="/icon-192.png">\n'
    '<link rel="icon" type="image/png" sizes="32x32" href="/favicon.ico">\n'
    '<link rel="manifest" href="/manifest.json">\n'
)

FONTS_LINK = (
    '<link href="https://fonts.googleapis.com/css2?family=Zen+Kaku+Gothic+New:wght@700;900'
    '&family=Outfit:wght@400;500;600;700;800&display=swap" rel="stylesheet">\n'
)

HEADER_BLOCK = (
    '<header>\n'
    '  <div class="header-inner">\n'
    '    <a href="/" style="display:flex;align-items:center;gap:6px;text-decoration:none;'
    'flex:1;min-width:0;"><svg width="24" height="24" viewBox="0 0 36 36" '
    'style="flex-shrink:0" aria-hidden="true"><polygon points="18,4 34,30 2,30" fill="#405830"/>'
    '<polygon points="18,10 30,30 6,30" fill="#789858"/>'
    '<polygon points="10,30 17,17 24,30" fill="#2c4020"/></svg>\n'
    '      <div class="header-title" style="color:white;font-size:20px;font-weight:700;'
    'font-family:Georgia,serif;line-height:1;">Yamatch</div>\n'
    '    </a>\n'
    '    <a href="/" class="back-btn">← 一覧に戻る</a>\n'
    '  </div>\n'
    '  <div class="dep-row" id="dep-row">\n'
    "    <button class=\"dep-btn-m\" onclick=\"changeDep('大船')\">大船駅</button>\n"
    "    <button class=\"dep-btn-m\" onclick=\"changeDep('新宿')\">新宿駅</button>\n"
    "    <button class=\"dep-btn-m\" onclick=\"changeDep('横浜')\">横浜駅</button>\n"
    "    <button class=\"dep-btn-m\" onclick=\"changeDep('大宮')\">大宮駅</button>\n"
    "    <button class=\"dep-btn-m\" onclick=\"changeDep('立川')\">立川駅</button>\n"
    '  </div>\n'
    '</header>\n'
)

GEAR_NOTE = (
    '<div class="gear-note">※価格・在庫は変動します。最新情報は各リンク先でご確認ください。'
    '当サイトはAmazonアソシエイト・楽天アフィリエイトを利用しています。</div>'
)

NOTE_BLOCK = (
    '  <div class="note">\n'
    '    <strong>⚠ ご注意</strong><br>\n'
    '    所要時間は高速道路利用時の目安です。交通状況や季節により大きく変動します。'
    '登山前は必ず最新の道路状況・登山道情報・天気予報をご確認ください。\n'
    '  </div>\n'
)

FEEDBACK_LINK_BLOCK = (
    '  <div style="text-align:center;margin-bottom:16px;">\n'
    '    <a href="https://forms.gle/qsXvFTcj6H1TM7ra7" target="_blank" '
    'style="font-size:11px;color:#a09888;text-decoration:underline;'
    'text-underline-offset:3px;">情報の誤り・改善提案はこちら</a>\n'
    '  </div>\n'
)

FOOTER_BLOCK = (
    '<footer style="text-align:center;padding:20px 16px;font-size:12px;color:#a09888;'
    'border-top:1px solid #e8e4dc;margin-top:8px">\n'
    '  <p>Yamatch（やまっち） — 出発地から登る山を探せる登山サーチ</p>\n'
    '  <p style="margin-top:6px">\n'
    '    <a href="/terms/" style="color:#6a8055">利用規約</a>\n'
    '    <span style="margin:0 8px;opacity:0.4">|</span>\n'
    '    <a href="/privacy/" style="color:#6a8055">プライバシーポリシー</a>\n'
    '    <span style="margin:0 8px;opacity:0.4">|</span>\n'
    '    <a href="/listing/" style="color:#6a8055">お店の掲載</a>\n'
    '    <span style="margin:0 8px;opacity:0.4">|</span>\n'
    '    <a href="/about/" style="color:#6a8055">運営者</a>\n'
    '  </p>\n'
    '  <p style="margin-top:8px;opacity:0.6;">© 2026 Yamatch. All rights reserved.</p>\n'
    '</footer>\n'
)

NEARBY_STICKY_SCRIPT = (
    '<div class="nearby-sticky" id="nearby-sticky-bar" style="display:none">\n'
    '  <div class="nearby-sticky-heading">近くて似た山</div>\n'
    '  <div class="nearby-sticky-row" id="nearby-sticky-items"></div>\n'
    '</div>\n'
    '\n'
    '\n'
    '<a href="#" class="nearby-sticky" id="nearby-sticky-bar" style="display:none">\n'
    '  <span><span class="nearby-sticky-label">近くて似た山</span>'
    '<span class="nearby-sticky-name" id="nearby-sticky-name"></span></span>\n'
    '  <span class="nearby-sticky-arrow">→</span>\n'
    '</a>\n'
    '<script>\n'
    '(function(){\n'
    "  var firstCard = document.querySelector('.rg .rc');\n"
    '  if(!firstCard) return;\n'
    "  var bar = document.getElementById('nearby-sticky-bar');\n"
    "  var nameEl = document.getElementById('nearby-sticky-name');\n"
    "  var nameSrc = firstCard.querySelector('.rn');\n"
    '  if(!nameSrc) return;\n'
    "  bar.href = firstCard.getAttribute('href');\n"
    '  nameEl.textContent = nameSrc.textContent;\n'
    "  var relSection = document.querySelector('.rw');\n"
    '  var shown = false;\n'
    "  window.addEventListener('scroll', function(){\n"
    '    var scrollY = window.scrollY || document.documentElement.scrollTop;\n'
    '    var pastThreshold = scrollY > 700;\n'
    '    var pastSection = relSection ? (relSection.getBoundingClientRect().top < '
    'window.innerHeight * 0.3) : false;\n'
    '    var shouldShow = pastThreshold && !pastSection;\n'
    "    if(shouldShow && !shown){ bar.style.display='flex'; "
    "requestAnimationFrame(function(){bar.classList.add('visible');}); shown = true; }\n"
    "    else if(!shouldShow && shown){ bar.classList.remove('visible'); shown = false; }\n"
    '  }, {passive:true});\n'
    '})();\n'
    '</script>\n'
)


def render_head(mt):
    title = esc(require(mt, "metaTitle"))
    desc = esc(require(mt, "metaDescription"))
    og_title = esc(mt.get("ogTitle") or mt["metaTitle"])
    og_desc = esc(mt.get("ogDescription") or mt["metaDescription"])
    mid = mt["id"]
    url = f"https://tozan-navi.com/mountains/{mid}/"
    # 更新日は、実際にデータを直した日（mountainUpdated）。検索結果に日付が出ると、新しい情報だと伝わる
    updated = (mt["mountainUpdated"] + "T00:00:00+09:00") if mt.get("mountainUpdated") else (mt.get("ogUpdatedTime") or "2026-01-01T00:00:00+09:00")
    og_image = og_image_url(mt)
    css, _ = load_static_assets()

    parts = []
    parts.append("<!DOCTYPE html>")
    parts.append('<html lang="ja">')
    parts.append("<head>")
    parts.append('<meta charset="UTF-8">')
    parts.append('<meta name="viewport" content="width=device-width,initial-scale=1.0">')
    parts.append(f"<title>{title}</title>")
    parts.append(f'<meta name="description" content="{desc}">')
    parts.append(f'<meta property="og:title" content="{og_title}">')
    parts.append(f'<meta property="og:description" content="{og_desc}">')
    parts.append(f'<meta property="og:image" content="{og_image}">')
    parts.append('<meta name="robots" content="index,follow,max-snippet:-1,max-image-preview:large">')
    parts.append(f'<meta property="og:url" content="{url}">')
    parts.append('<meta property="og:type" content="article">')
    parts.append('<meta name="twitter:card" content="summary_large_image">')
    parts.append(f'<meta property="og:updated_time" content="{updated}">')
    parts.append(f'<meta property="article:modified_time" content="{updated}">')
    parts.append(f'<link rel="canonical" href="{url}">')
    parts.append(
        '<meta name="google-site-verification" '
        'content="dJ2byH9b8xF8S5lqAyWV-DqRwPGLEjWXs_-Un9oXGHs" />'
    )
    parts.append('<link rel="stylesheet" href="../../assets/css/mountain.css?v=' + ASSET_VER + '">')
    parts.append(f"<style>{css}</style>")
    parts.append(GTAG_BLOCK.rstrip("\n"))
    parts.append(render_jsonld(mt))
    parts.append(FONTS_LINK.rstrip("\n"))
    parts.append(FONT_STYLE_TAG)
    if mt.get("photos"):
        # 写真のクレジット（Wikimedia Commons の CC BY / CC BY-SA は作者とライセンスの表示が必須）。2026-08 から作り直しで消えていたのを戻した
        parts.append('<script defer src="/scripts/photo-credits.js?v=' + ASSET_VER + '"></script>')
    parts.append("</head>")
    return "\n".join(parts)


def og_jpeg(mid, src):
    """WebP の写真は、共有の画像に使えないアプリ（LINE など）があるので、JPEG の写しを作ってそちらを使う（2026-11-05〜）。
    写しは /images/ogp/mountains/<山ID>.jpg（元の写真が新しくなったら作り直す）"""
    from PIL import Image
    a = os.path.join(SITE_ROOT, src.lstrip("/"))
    rel = "/images/ogp/mountains/%s.jpg" % mid
    b = os.path.join(SITE_ROOT, rel.lstrip("/"))
    if not os.path.exists(a):
        return None
    if not os.path.exists(b) or os.path.getmtime(b) < os.path.getmtime(a):
        os.makedirs(os.path.dirname(b), exist_ok=True)
        im = Image.open(a).convert("RGB")
        im.thumbnail((1200, 1200))
        im.save(b, "JPEG", quality=85, optimize=True, progressive=True)
    return rel


def og_image_url(mt):
    """共有・検索結果の画像：その山の写真があれば1枚目、無ければサイト共通の画像"""
    for ph in mt.get("photos") or []:
        src = ph.get("src") if isinstance(ph, dict) else ph
        if isinstance(src, str) and src.startswith("/") and src.lower().endswith(".webp"):
            rel = og_jpeg(mt["id"], src)
            if rel:
                return "https://tozan-navi.com" + rel
        if isinstance(src, str) and src.startswith("/"):
            return "https://tozan-navi.com" + src
        if isinstance(src, str) and src.startswith("https://tozan-navi.com/"):
            return src
    return "https://tozan-navi.com/ogp.png"


# ---- 「◯◯山 温泉」「◯◯ 冬」の検索に答えるよくある質問（2026-11-26。運営者の指示「サウナ記事・温泉記事・冬絶景記事のSEO改善」）----
# データから作るので、温泉（mountain_amenities.json・onsen_sauna.json）や冬の行き方（winter_specials.json）を直すと追従する
_EXTRA_FAQ_DATA = None
_GEAR_JA = {"no_crampons": "アイゼン不要", "light_crampons": "軽アイゼン等（チェーンスパイク・6本爪アイゼンなど）",
            "winter_gear": "冬山装備（12本爪アイゼン・ピッケルなど）", "closed": "入山不可"}


def _extra_faq_data():
    global _EXTRA_FAQ_DATA
    if _EXTRA_FAQ_DATA is None:
        rd = lambda n: json.load(open(os.path.join(SITE_ROOT, "data", n), encoding="utf-8"))
        plans = {p["id"]: p for p in rd("onsen_sauna.json").get("plans", [])}
        views = {v["id"]: v for v in rd("winter_specials.json").get("views", {}).get("mountains", [])}
        _EXTRA_FAQ_DATA = (rd("mountain_amenities.json")["mountains"], plans, views)
    return _EXTRA_FAQ_DATA


def _month_gear(mt, mo):
    cal = mt.get("gearCalendar") or []
    if len(cal) != 12:
        return None
    e = cal[mo - 1]
    if isinstance(e, dict):
        order = ["no_crampons", "light_crampons", "winter_gear", "closed"]
        e = e["before"] if order.index(e["before"]) > order.index(e["after"]) else e["after"]
    g = _GEAR_JA.get(e)
    if g and mo in (mt.get("snowshoeMonths") or []):
        g += "＋スノーシュー"
    return g


def extra_faq(mt):
    amen, plans, views = _extra_faq_data()
    out = []
    name = mt["name"]
    have = " ".join(x.get("question", "") for x in (mt.get("faq") or []))
    a = amen.get(mt["id"]) or {}
    o = a.get("onsen")
    if o and "温泉" not in have:
        q = f"{name}の下山後に寄れる温泉は？"
        if o.get("checked"):
            plan = plans.get(mt["id"]) or next((p for p in plans.values() if mt["id"] in (p.get("ids") or [])), None)
            fac = next((f for f in (plan or {}).get("facilities", []) if f.get("name") == o["name"]), None)
            parts = [f"下山後は「{o['name']}」に寄れます。"]
            mv = (plan or {}).get("moveShort") or (plan or {}).get("move")
            if mv:
                parts.append(f"下山口からは{mv.rstrip('。')}。")
            if fac and (fac.get("feeShort") or fac.get("fee")):
                parts.append(f"料金は{fac.get('feeShort') or fac['fee']}。")
            parts.append("料金・営業時間は変わることがあるので、行く前に公式サイトで確かめてください。記事「日帰り登山と温泉」でも紹介しています。")
            out.append({"question": q, "answer": "".join(parts)})
        else:
            out.append({"question": q, "answer": f"下山後は「{o['name']}」で日帰り入浴ができます。休館日・料金は行く前に施設の案内で確かめてください。"})
    elif a.get("onsenNearby") and "温泉" not in have:
        nb = a["onsenNearby"]
        names = "、".join(f"「{x['name']}」（約{x['km']:g}km" + (f"・{x['station']['name']}から徒歩15分以内" if x.get("station") else "") + "）" for x in nb)
        out.append({"question": f"{name}の下山後に寄れる温泉は？",
                    "answer": f"{names}で日帰り入浴ができます（距離は駐車場からの直線）。休館日は行く前に各施設の案内で確かめてください。"})
    v = views.get(mt["id"])
    if v and "冬" not in have.replace("冬山", ""):
        # 同じ装備が続く月はまとめる（12〜2月は軽アイゼン等、など）
        groups = []
        for mo in (12, 1, 2):
            g = _month_gear(mt, mo)
            if not g:
                continue
            if groups and groups[-1][1] == g:
                groups[-1][0].append(mo)
            else:
                groups.append([[mo], g])
        gears = [(f"{ms[0]}月" if len(ms) == 1 else f"{ms[0]}〜{ms[-1]}月") + f"は{g}" for ms, g in groups]
        ans = v.get("winterAccess", "").replace("ここでは確かめていない", "確かめられていません").rstrip("。") + "。"
        if gears:
            ans += "装備の目安は、" + "、".join(gears) + "。"
        ans += f"冬の見どころは{v.get('what', '')}（記事「樹氷・霧氷が見られる山6選」で紹介）。天気と道の状況は出発前に確かめてください。"
        out.append({"question": f"{name}は冬に行ける？冬の行き方と装備は？", "answer": ans})
    return out


def faq_items(mt):
    return (mt.get("faq") or []) + extra_faq(mt)


def render_jsonld(mt):
    mid = mt["id"]
    name = mt["name"]
    url = f"https://tozan-navi.com/mountains/{mid}/"
    faq = faq_items(mt)
    faq_obj = {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
            {
                "@type": "Question",
                "name": item["question"],
                "acceptedAnswer": {"@type": "Answer", "text": item["answer"]},
            }
            for item in faq
        ],
    }
    breadcrumb_obj = {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Yamatch", "item": "https://tozan-navi.com/"},
            {"@type": "ListItem", "position": 2, "name": name, "item": url},
        ],
    }
    # ページそのものの情報（見出し・説明・更新日）。更新日を検索エンジンに正しく伝える
    page_obj = {
        "@context": "https://schema.org",
        "@type": "Article",
        "headline": mt.get("metaTitle", name)[:110],
        "description": mt.get("metaDescription", ""),
        "mainEntityOfPage": url,
        "inLanguage": "ja",
        "image": [og_image_url(mt)],
        "author": {"@type": "Organization", "name": "Yamatch", "url": "https://tozan-navi.com/about/"},
        "publisher": {"@type": "Organization", "name": "Yamatch", "logo": {"@type": "ImageObject", "url": "https://tozan-navi.com/icon-512.png"}},
    }
    if mt.get("mountainUpdated"):
        page_obj["dateModified"] = mt["mountainUpdated"] + "T00:00:00+09:00"
    lines = [
        '<script type="application/ld+json">'
        + json.dumps(page_obj, ensure_ascii=False, separators=(",", ":"))
        + "</script>"
    ]
    if faq:
        lines.append(
            '<script type="application/ld+json">'
            + json.dumps(faq_obj, ensure_ascii=False)
            + "</script>"
        )
    lines.append(
        '<script type="application/ld+json">'
        + json.dumps(breadcrumb_obj, ensure_ascii=False, separators=(",", ":"))
        + "</script>"
    )
    return "\n".join(lines)


def render_bookmark_tabs(mt):
    tabs = []
    if mt.get("hasWeatherWidget"):
        tabs.append(("weather-card", "天気"))
    # 電車・バスと車は1つの欄のタブ（2026-11-05〜）。押すとその欄へ移り、タブも切り替える
    if render_train_access(mt):
        tabs.append(("sec-access:train", "電車・バス"))
    tabs.append(("sec-access:car", "車・駐車場"))
    tabs.append(("sec-trailhead", "登山口"))
    tabs.append(("sec-season", "アイゼン要否"))
    tabs.append(("sec-routes", "ルート"))
    tabs.append(("sec-gear", "装備"))
    def _btn(target, label):
        acc = ""
        if ":" in target:
            target, a = target.split(":")
            acc = f' data-acc="{a}"'
        return f'<button type="button" class="bookmark-tab" data-target="{target}"{acc}>{label}</button>'
    buttons = "".join(_btn(target, label) for target, label in tabs)
    return f'<div class="bookmark-tabs" id="bookmark-tabs">{buttons}</div>'


def render_hero(mt):
    name = esc(require(mt, "name"))
    kana = esc(mt.get("kana") or "")
    area = esc(require(mt, "area"))
    category = esc(mt.get("category") or "")
    difficulty = esc(require(mt, "difficulty"))
    elevation = require(mt, "elevation")
    coeff_range = esc(require(mt, "courseCoefficientRange"))
    coeff_html = str(coeff_range).replace('〜', '<span class="sv-tilde">〜</span>')   # 「〜」だけ小さく（数字は標高と同じ大きさ）
    ofuna_min = mt.get("driveOfuna")
    hero_time, hero_unit = fmt_hero_time(ofuna_min)

    return (
        f'<div class="hero-new{" hero-100" if mt.get("category") == "百名山" else ""}">\n'
        '    <svg class="hero-bg-svg" viewBox="0 0 100 60" fill="#2a5010" style="opacity:0.04">\n'
        '      <polygon points="50,5 95,55 5,55"/><polygon points="75,20 100,55 50,55"/>'
        '<polygon points="20,28 50,55 0,55"/>\n'
        '    </svg>\n'
        '    <div class="hero-top">\n'
        '      <div>\n'
        # 大見出しは山名＋副題。検索結果の見出しと同じ語（登山・難易度・コース・アクセス）を入れ、見出しが書き換えられにくくする
        f'        <h1 class="mountain-name">{name}</h1>\n'
        f'        <div class="mountain-kana">{kana}</div>\n'
        f'        <div class="mountain-area">📍 {area}</div>\n'
        '        <div class="hero-badges">\n'
        f'          <span class="cat-badge-new">{category}</span>\n'
        f'          <span class="diff-badge-new">{difficulty}</span>\n'
        '        </div>\n'
        '      </div>\n'
        '    </div>\n'
        '    <div class="stats-row">\n'
        f'      <div class="stat-card"><div class="stat-val">{fmt_elevation(elevation)}</div>'
        '<div class="stat-unit">m</div><div class="stat-label">標高</div></div>\n'
        f'      <div class="stat-card"><div class="stat-val">{coeff_html}</div>'
        '<div class="stat-unit">コース定数</div>'
        f'<div class="stat-label">難易度：{difficulty}</div></div>\n'
        '      <div class="stat-card" id="hero-access"><div class="stat-val" id="hero-time">'
        f'{hero_time}</div><div class="stat-unit" id="hero-unit">{hero_unit}</div>'
        '<div class="stat-label" id="hero-dep-label">大船から</div></div>\n'
        '    </div>\n'
        '  </div>\n'
        # 検索結果の見出し（title）と同じ語を、ヒーローの下に小さく1行で出す（画像の上には重ねない。運営者の指示・2026-10-19）
        f'  <p class="mountain-guide-line">{name} 登山ガイド｜難易度・コースタイム・アクセス</p>'
    )


def render_dl_card(mt):
    difficulty = esc(require(mt, "difficulty"))
    score = DIFF_SCORE.get(mt["difficulty"], 5)
    if mt["difficulty"] == "上級":
        on_class = "dl-seg on hard"
    elif mt["difficulty"] == "中〜上級":
        on_class = "dl-seg on warn"
    else:
        on_class = "dl-seg on"
    segs = "".join(
        f'<div class="{on_class if i < score else "dl-seg"}"></div>' for i in range(10)
    )
    note_html = mt.get("dlNoteHtml") or ""
    reasons_html = mt.get("dlReasonsHtml") or ""
    note_html, reasons_html = with_chain(mt, note_html, reasons_html)
    tail = note_html or reasons_html or ""
    return (
        '<div class="card dl-card">\n'
        '  <h2 style="font-size:15px;font-weight:700;color:#2a3820;margin-bottom:8px;'
        'padding-bottom:6px;border-bottom:2px solid #eaf1e0;">'
        '<svg width="16" height="16" viewBox="0 0 24 24" style="vertical-align:-3px;'
        'margin-right:4px" fill="none" stroke="currentColor" stroke-width="2" '
        'stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M3 20 L9 8 L13 15 L16 11 L21 20 Z"/></svg>' + esc(mt['name']) + 'の難易度</h2>\n'
        '  <div class="dl-head">\n'
        '    <span class="dl-label">難易度</span>\n'
        f'    <span class="dl-value">{difficulty}</span>\n'
        f'    <span class="dl-score">10段階中 {score}</span>\n'
        '  </div>\n'
        f'  <div class="dl-bar">{segs}</div>\n'
        '  <div class="dl-scale"><span>やさしい</span><span>難しい</span></div>\n'
        f'  {tail}{tech_summary(mt)}\n'
        '</div>'
    )


def render_weather(mt):
    if not mt.get("hasWeatherWidget"):
        return ""
    _, weather_tpl = load_static_assets()
    return weather_tpl.replace("__MID__", mt["id"]).replace(">山周辺の天気", ">" + esc(mt["name"]) + "周辺の天気")


_BUS_LINK_SEASONS = None


def bus_link_periods(mt, html):
    """バスの時刻表のボタン（.ts-link-bus）に、そのバスの運行期間（data-bus-from / data-bus-to）を書く（2026-11-19〜。運営者の指示
    「バスの時刻表リンクが機能していない間は見えない様に。次のダイヤが出て運行期間前でも見れるように。見えないだけで裏では持っておく」）。
    どのリンクがどの期間かは data/bus_link_seasons.json（scripts/migrations/build_bus_link_seasons_2026_11.py）。
    mountain-engine.js が、開いた日が data-bus-to を過ぎていたら隠す"""
    global _BUS_LINK_SEASONS
    if _BUS_LINK_SEASONS is None:
        path = os.path.join(SITE_ROOT, "data", "bus_link_seasons.json")
        _BUS_LINK_SEASONS = json.load(open(path, encoding="utf-8")) if os.path.exists(path) else {}
    links = _BUS_LINK_SEASONS.get(mt["id"]) or {}
    for url, ref in links.items():
        if ref == "operation":
            op = mt.get("trainAccessOperation") or {}
            fr, to = op.get("validFrom"), op.get("validTo")
        else:
            items = [a for a in mt.get("annualItems") or [] if a.get("kind") == "transport" and a.get("label") == ref]
            fr = min((a.get("validFrom") for a in items if a.get("validFrom")), default=None)
            to = max((a.get("validTo") for a in items if a.get("validTo")), default=None)
        if not to:
            continue
        attrs = f' data-bus-to="{esc(to)}"' + (f' data-bus-from="{esc(fr)}"' if fr else "")
        html = html.replace(f'<a href="{esc(url)}" target="_blank" rel="noopener" class="ts-link ts-link-bus">',
                            f'<a href="{esc(url)}" target="_blank" rel="noopener" class="ts-link ts-link-bus"{attrs}>')
    return html


def render_train_access(mt):
    # 2026-09-23移行: trainRoutes(構造化データ)があればそちらから生成する。
    # 合計所要時間・運賃はレグ合計からではなく既存のtrainTimeXxx/fareXxxを使う
    # （理由はclaude/transit-data-restructure-plan.mdのPhase1検証結果を参照）。
    # trainRoutesが無い場合（車のみ山、パース対象外）は旧来のtrainAccessHtmlに
    # フォールバックし、既存表示を壊さない。
    train_routes = mt.get("trainRoutes")
    caption = ""
    if mt.get("trainAccessLabel"):
        caption = f'<div class="ts-target">行き先：{esc(mt["trainAccessLabel"])}</div>\n  '
    caption += render_annual_items(mt)
    caption += render_transit_seasons(mt)
    ret = render_returns(mt)
    if train_routes:
        ts = render_ts_section(train_routes, mt)
        if ts:
            ts = bus_link_periods(mt, ts)
        if ts:
            # 見出しに山名（「◯◯ アクセス」の検索に合わせる。2026-11-15）
            ts = re.sub(r'(<div class=\"ts-title\">.*?</svg>)電車・バスでのアクセス', lambda m: m.group(1) + esc(mt['name']) + 'への電車・バスでのアクセス', ts, count=1)
        if ts:
            return f'<div class="card" id="sec-train">\n  {caption}{ts}{ret}\n</div>'
    ts = mt.get("trainAccessHtml")
    if not ts:
        return ""
    ts = re.sub(r'(<div class=\"ts-title\">.*?</svg>)電車・バスでのアクセス', lambda m: m.group(1) + esc(mt['name']) + 'への電車・バスでのアクセス', ts, count=1)
    return f'<div class="card" id="sec-train">\n  {ts}{ret}\n</div>'


# 帰り方のカード（運営者の案。2026-11-10 に雲取山で試し、同じ日に全部の山を新しい形にした）
RET_LINK_ICON = ('<svg width="16" height="16" viewBox="0 0 24 24" aria-hidden="true" style="vertical-align:-3px;margin-right:5px" fill="none" '
                 'stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="6" cy="18" r="2.5"/>'
                 '<circle cx="18" cy="6" r="2.5"/><path d="M8.2 16.2 C12 14 9 9.5 15.8 7.8"/></svg>')
RET_CLOCK_ICON = ('<svg width="16" height="16" viewBox="0 0 24 24" aria-hidden="true" style="vertical-align:-3px;margin-right:5px;flex-shrink:0" fill="none" '
                  'stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/>'
                  '<path d="M12 7v5l3 2"/></svg>')


def _short_course(mt, name):
    """コース名を「歩き始め → 山 → 下りる所」の短い形にする（カードの見出し用）"""
    base = re.sub(r'（[^（）]*）$', '', name)
    base = re.sub(r'^[^：]*：', '', base)
    parts = [p for p in base.split('〜') if p]
    if len(parts) < 3:
        return ' → '.join(parts)
    core = re.sub(r'（[^（）]*）', '', mt.get('name') or '')
    mid = next((p for p in parts[1:-1] if core and core in p), parts[len(parts) // 2])
    return ' → '.join([parts[0], mid, parts[-1]])


def _ret_leg(leg, is_last):
    """行きの経路図（render_transit_routes.render_leg）と同じ形。乗り物の行に運賃も足す"""
    node_cls = "ts-node ts-node-last" if is_last else "ts-node"
    out = [f'<div class="ts-step"><div class="{node_cls}"><div class="ts-station">{esc(leg["station"])}</div></div>']
    meth = leg.get("method")
    if meth:
        ic = {"cable": "ropeway"}.get(meth.get("icon"), meth.get("icon"))
        icon = TRANSIT_ICON_SVG.get(ic, TRANSIT_ICON_SVG["train"])
        bits = []
        if leg.get("durationMin"):
            bits.append(f'約{fmt_min(leg["durationMin"])}')
        if leg.get("fareYen"):
            bits.append(f'{leg["fareYen"]:,}円')
        tail = f'<span class="ts-duration">{"・".join(bits)}</span>' if bits else ""
        out.append(f'<div class="ts-arrow"><span class="ts-method">{icon}{esc(meth.get("line") or "")}　{tail}</span></div>')
    out.append("</div>")
    return "".join(out)


def render_returns_v2(mt):
    cards = []
    for i, r in enumerate(mt.get("routes") or [], 1):
        ra = r.get("returnAccess")
        if not ra:
            continue
        legs = ra["legs"]
        route = "".join(_ret_leg(l, k == len(legs) - 1) for k, l in enumerate(legs))
        last = ""
        if ra.get("lastBus"):
            day = f'<div class="ret2-day">{esc(ra.get("lastBusDay") or "")}</div>' if ra.get("lastBusDay") else ""
            first = next((l["method"].get("icon") for l in legs if l.get("method") and l["method"].get("icon") not in ("walk", "taxi")), "bus")
            word = "最終バス" if first == "bus" else "最終便"
            last = f'<div class="ret2-last">{RET_CLOCK_ICON}<div><b>{word} {esc(ra["lastBus"])}発</b>{day}</div></div>'
        note = f'<div class="ret2-note">{esc(ra["note"])}</div>' if ra.get("note") else ""
        links = []
        if ra.get("searchUrl"):
            links.append(render_transit_link({"type": "yahoo", "label": "乗換案内", "url": ra["searchUrl"]}))
        if ra.get("timetableUrl"):
            links.append(render_transit_link({"type": "bus", "label": "公式時刻表", "url": ra["timetableUrl"]}))
        links_html = f'<div class="ts-links">{"".join(links)}</div>' if links else ""
        cards.append(
            f'<div class="ret2-card"><div class="ret2-top"><span class="ret2-n">コース{i}</span>'
            f'<span class="ret2-path">{esc(_short_course(mt, r["name"]))}</span></div>'
            f'<div class="ret2-sub">下山口から駅まで</div><div class="ts-route">{route}</div>'
            f'{last}{note}{links_html}'
            f'<div class="ret2-src">出典：{esc(ra.get("source") or "")}（確認：{esc(ra.get("lastVerified") or "")}）</div></div>'
        )
    if not cards:
        return ""
    return f'\n  <div class="ret2"><div class="ret2-h">{RET_LINK_ICON}縦走コースの帰り方</div>{"".join(cards)}</div>'


def render_returns(mt):
    """縦走のあとの帰り方（routes[].returnAccess。下りる所から最寄りの鉄道の駅まで。2026-11-09〜。運営者の指示）"""
    return render_returns_v2(mt)
    items = []
    for i, r in enumerate(mt.get("routes") or [], 1):
        ra = r.get("returnAccess")
        if not ra:
            continue
        parts = []
        for l in ra["legs"]:
            parts.append(f'<span class="ret-st">{esc(l["station"])}</span>')
            meth = l.get("method")
            if meth:
                bits = [esc(meth.get("line") or "")]
                if l.get("durationMin"):
                    bits.append(f'約{fmt_min(l["durationMin"])}')
                if l.get("fareYen"):
                    bits.append(f'{l["fareYen"]:,}円')
                parts.append(f'<span class="ret-ar">→</span><span class="ret-mv">{" ".join(bits)}</span><span class="ret-ar">→</span>')
        sub = []
        if ra.get("lastBus"):
            sub.append(f'<div class="ret-last">最終 {esc(ra["lastBus"])}（{esc(ra.get("lastBusDay") or "")}。曜日・季節で変わります）</div>')
        if ra.get("note"):
            sub.append(f'<div class="ret-note">{esc(ra["note"])}</div>')
        link = ""
        if ra.get("searchUrl"):
            link = f'<a class="ret-link" href="{esc(ra["searchUrl"])}" target="_blank" rel="noopener">乗換案内で検索 →</a>'
        items.append(
            f'<div class="ret-item"><div class="ret-c"><span class="ret-n">コース{i}</span>{esc(r["name"])}</div>'
            f'<div class="ret-legs">{"".join(parts)}</div>{"".join(sub)}{link}'
            f'<div class="ret-src">出典：{esc(ra.get("source") or "")}</div></div>'
        )
    if not items:
        return ""
    return ('\n  <div class="ret-sec"><div class="ret-h">縦走のあとの帰り方（下りる所から最寄りの駅まで）</div>'
            + "".join(items) + '</div>')


def render_car_access(mt):
    rows = []
    for dep, field in AIA_ORDER:
        minutes = mt.get(field)
        if minutes is None:
            continue
        pct = min(100, round(minutes / CAR_ACCESS_MAX_MIN * 100))
        rows.append(
            f'<div class="ai-a" data-dep="{dep}" data-min="{minutes}">'
            f'<div class="ai-a-dep">{dep}</div>'
            f'<div class="ai-a-bar-wrap"><div class="ai-a-bar" style="width:{pct}%"></div></div>'
            f'<div class="ai-a-val">{fmt_min(minutes)}</div></div>'
        )
    rows_html = "\n".join(rows)
    return (
        '<div class="card" id="sec-car"><h2><svg width="16" height="16" viewBox="0 0 24 24" '
        'style="vertical-align:-3px;margin-right:4px"><path d="M4 13l1.5-4A2 2 0 0 1 7.3 8h9.4a2 '
        '2 0 0 1 1.8 1.2L20 13z" fill="currentColor"/><rect x="2.5" y="13" width="19" height="4.5" '
        'rx="2" fill="currentColor"/><rect x="6.5" y="9.2" width="4" height="2.8" rx="0.5" '
        'fill="white"/><rect x="11.5" y="9.2" width="6" height="2.8" rx="0.5" fill="white"/>'
        '<circle cx="6.5" cy="17.5" r="1.6" fill="#3a3530"/><circle cx="17.5" cy="17.5" r="1.6" '
        'fill="#3a3530"/></svg>' + esc(mt['name']) + 'への車でのアクセス時間</h2>\n'
        f'    <div class="ag-a" id="access-grid">\n{rows_html}\n    </div>\n'
        f'    <p class="car-note">{car_note(mt)}</p>\n'
        '  </div>'
    )


ACC_TRAIN_ICON = ('<svg width="21" height="21" viewBox="0 0 24 24" aria-hidden="true"><path d="M2 7 H14 L20 11.5 V17 H2 Z" fill="currentColor"/>'
                  '<rect x="4" y="9.5" width="3" height="3" fill="white"/><rect x="9" y="9.5" width="3" height="3" fill="white"/>'
                  '<line x1="1" y1="19.5" x2="21" y2="19.5" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/></svg>')
ACC_CAR_ICON = ('<svg width="23" height="23" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 13l1.5-4A2 2 0 0 1 7.3 8h9.4a2 2 0 0 1 1.8 1.2L20 13z" fill="currentColor"/>'
                '<rect x="2.5" y="13" width="19" height="4.5" rx="2" fill="currentColor"/><circle cx="6.5" cy="17.5" r="1.6" fill="#fff"/><circle cx="17.5" cy="17.5" r="1.6" fill="#fff"/></svg>')

# どちらのタブを先に開くか（2026-11-05〜。運営者の指示）。順番：
#  1. URL の ?access=train|car（山選び診断の結果など）
#  2. 来たページ：トップ＝トップで選んでいる車／電車（localStorage ym_transportmode）、
#     出発地別の全件一覧（車の時間の一覧）＝車、路線・駅・エリア・電車の記事＝電車、ほかの山ページ＝最後に選んだタブ（sessionStorage ym_access_last）
#  3. 電車・バスの欄がある山は電車、無い山は車
ACC_SCRIPT = r"""<script>(function(){
var box=document.getElementById('sec-access');if(!box)return;
var hasTrain=box.getAttribute('data-has-train')==='1';
function ok(v){return v==='car'||(v==='train'&&hasTrain);}
function pick(){
  var m=location.search.match(/[?&]access=(train|car)/);if(m&&ok(m[1]))return m[1];
  var p='';try{var r=new URL(document.referrer);if(r.origin===location.origin)p=r.pathname;}catch(e){}
  var v=null;
  if(p==='/'||p==='/index.html'){try{v=localStorage.getItem('ym_transportmode');}catch(e){}if(v)v=v.replace(/"/g,'');}
  else if(/^\/search\/(shinjuku|omiya|yokohama|ofuna)\/$/.test(p))v='car';
  else if(/^\/search\/(train-daytrip|shinjuku-beginner|[a-z0-9-]+-hiking)\//.test(p)||/^\/articles\/(train-access-mountains|cool-mountains-summer)\//.test(p))v='train';
  else if(/^\/mountains\//.test(p)){try{v=sessionStorage.getItem('ym_access_last');}catch(e){}}
  if(ok(v))return v;
  return hasTrain?'train':'car';
}
function set(v,save){
  if(!ok(v))return;
  var tabs=box.querySelectorAll('.acc-tab'),panels=box.querySelectorAll('.acc-panel'),i;
  for(i=0;i<tabs.length;i++){var on=tabs[i].getAttribute('data-acc')===v;tabs[i].setAttribute('aria-selected',on?'true':'false');tabs[i].className='acc-tab'+(on?' on':'');}
  for(i=0;i<panels.length;i++){panels[i].hidden=panels[i].getAttribute('data-acc')!==v;}
  if(save){try{sessionStorage.setItem('ym_access_last',v);}catch(e){}}
}
window.ymSetAccess=function(v){set(v,true);};
var tabs=box.querySelectorAll('.acc-tab');
for(var i=0;i<tabs.length;i++){tabs[i].addEventListener('click',function(){set(this.getAttribute('data-acc'),true);});}
set(pick(),false);
})();</script>"""


def _as_panel(card_html, new_cls="acc-sec"):
    """カードの枠（class="card"）を外して、タブの中の区切りにする"""
    return re.sub(r'^<div class="card" id=', f'<div class="{new_cls}" id=', card_html, count=1)


# 代表的な登山ルートで、電車・バスで行ける場所から歩き始めるコース（routes[].byTrain）の印（2026-11-09〜）
ROUTE_TRAIN_ICON = ('<span class="rl-train" role="img" aria-label="電車・バスで行けるコース" '
                    'style="display:inline-flex;align-items:center;justify-content:center;width:22px;height:22px;border-radius:50%;'
                    'background:#eef2e6;border:1.5px solid #4e6535;color:#4e6535;margin-left:6px;vertical-align:-5px;flex-shrink:0">'
                    '<svg width="13" height="13" viewBox="0 0 24 24" aria-hidden="true">'
                    '<path d="M2 7 H14 L20 11.5 V17 H2 Z" fill="currentColor"/><rect x="4" y="9.5" width="3" height="3" fill="#eef2e6"/>'
                    '<rect x="9" y="9.5" width="3" height="3" fill="#eef2e6"/>'
                    '<line x1="1" y1="19.5" x2="21" y2="19.5" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/></svg></span>')

# 近くの日帰り温泉の電車の印（2026-12-07。運営者の指示「駅から徒歩15分以内の温泉には電車マーク」。build_onsen_near.py の station）
ONSEN_TRAIN_ICON = ROUTE_TRAIN_ICON.replace('class="rl-train"', 'class="onsen-train"').replace(
    'aria-label="電車・バスで行けるコース"', 'aria-label="駅から歩いて15分以内"').replace("width:22px;height:22px", "width:20px;height:20px")


_CHIP = 'display:inline-block;margin:4px 6px 0 0;padding:2px 8px;border-radius:999px;font-size:12px;line-height:1.6;'
_CHIP_GRAY = _CHIP + 'background:#f0ede5;color:#4a4238'
_CHIP_GREEN = _CHIP + 'background:#eef2e6;color:#3a5828;font-weight:700'
_CHIP_AMBER = _CHIP + 'background:#fbf1dc;color:#7a5a1c'
_ONSEN_BTN = ('flex-shrink:0;align-self:center;padding:6px 12px;border:1px solid #c8d4b8;border-radius:8px;'
              'background:#fff;color:#3a5828;font-size:12px;font-weight:700;text-decoration:none;white-space:nowrap')


def onsen_row(name, chips, url=None, btn="案内"):
    """温泉1か所を1行のカードにする（2026-12-08。運営者の指示「文字だけで注意書きも多くて見にくい」）"""
    link = (f'<a href="{esc(url)}" target="_blank" rel="noopener" style="{_ONSEN_BTN}">{btn} ›</a>' if url else "")
    return ('<li style="display:flex;gap:10px;padding:10px 0;border-top:1px solid #e0dbd0">'
            f'<div style="flex:1;min-width:0"><div style="font-size:14px;font-weight:700;color:#2a3820">{esc(name)}</div>'
            f'<div>{"".join(chips)}</div></div>{link}</li>')


def onsen_nearby_html(x):
    chips = [f'<span style="{_CHIP_GRAY}">車 約{x["km"]:g}km</span>']
    st = x.get("station")
    if st:
        icon = ONSEN_TRAIN_ICON.replace("margin-left:6px", "margin-right:4px").replace("width:20px;height:20px", "width:16px;height:16px").replace('width="13" height="13"', 'width="10" height="10"')
        chips.append(f'<span style="{_CHIP_GREEN}">{icon}{esc(st["name"])} 徒歩15分以内</span>')
    if x.get("season"):
        # かっこ書きの補足は外して短く（2026-12-08）
        short = re.sub(r"[（(][^）)]*[）)]", "", x["season"]).strip("・ ")
        chips.append(f'<span style="{_CHIP_AMBER}">{esc(short)}</span>')
    return onsen_row(x["name"], chips, x.get("url"))


# コースの種類（routes[].courseType。2026-11-10〜。運営者の指示）。時間などの印の先頭に出す
COURSE_TYPE = {
    'out_and_back': ('往復', '同じ道で戻るコース',
                     '<path d="M3 8 H17 M13 4 L17 8 L13 12 M21 16 H7 M11 12 L7 16 L11 20"/>'),
    'loop': ('周回', '別の道で歩き始めた場所に戻るコース',
             '<path d="M19 12 A7 7 0 1 1 15.5 5.9"/><path d="M15 2.5 L16 6.3 L12.2 7.3"/>'),
    'traverse': ('縦走', '歩き始めと別の場所に下りるコース',
                 '<circle cx="4" cy="17" r="2"/><path d="M6 17 C10 17 9 7 14 7 H19 M16 4 L19 7 L16 10"/>'),
}
_TYPE_WORDS = '往復|周回|縦走|ピストン'


def course_type_chip(r):
    t = COURSE_TYPE.get(r.get("courseType"))
    if not t:
        return ""
    label, title, path = t
    return (f'<span class="rl-chip rl-type" title="{title}"><svg width="12" height="12" viewBox="0 0 24 24" aria-hidden="true" '
            f'fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round">{path}</svg>{label}</span>')


def route_display_name(r):
    """ページに出すコース名から、種類の語（印で出すので）を外す。データのコース名は変えない"""
    name = r.get("name") or ""
    t = COURSE_TYPE.get(r.get("courseType"))
    if not t:
        return name
    w = '(?:%s)' % _TYPE_WORDS
    out = re.sub(r'（' + w + r'）', '', name)
    out = re.sub(r'（' + w + r'・', '（', out)
    out = re.sub(r'・' + w + r'）', '）', out)
    out = re.sub(r'・' + w + r'・', '・', out)
    out = re.sub(r'(?<=[^〜・（\s])' + w + r'$', '', out)
    return out.strip() or name


def _hm_min(n):
    n = int(n)
    return (f"{n // 60}時間{n % 60}分" if n % 60 else f"{n // 60}時間") if n >= 60 else f"{n}分"


# 代わりの登山口の行き方を作るときに、ほかの山（winter.altAccessFrom）から借りる項目
ALT_ACCESS_KEYS = ("trainRoutes", "trainAccessHtml", "trainAccessLabel", "annualItems", "transitSeasons", "parking", "address",
                   "trailheadAddress", "mapBtnsHtml", "gmapUrl", "amapUrl", "mapTargetName", "trailhead", "carShuttle", "driveTarget",
                   "dataModel", "parkingTrailheads")


def winter_alt_view(mt, by_id):
    """代表コースの登山口が冬に使えないとき、代わりの登山口の行き方を作るための山のデータ（view, winter, コースの番号, 登山口の名前）。
    代わりの登山口が同じほかの山（altAccessFrom）が無ければ None"""
    n_alt = winter_alt_index(mt)
    if not n_alt:
        return None
    w = rep_route_of(mt)["winter"]
    d = by_id.get(w.get("altAccessFrom") or "")
    if not d:
        return None
    view = dict(mt)
    for k in list(view):
        if k.startswith(("drive", "trainTime", "fare", "transfers", "trainAccess")):
            del view[k]
    for k in ALT_ACCESS_KEYS:
        view.pop(k, None)
    for k, v in d.items():
        if k.startswith(("drive", "trainTime", "fare", "transfers", "trainAccess")) or k in ALT_ACCESS_KEYS:
            view[k] = v
    view["routes"] = []     # 縦走の帰り方（render_returns）は出さない
    return view, w, n_alt, d.get("trailhead") or ""


def _strip_ids(html):
    """代わりの登山口の行き方の写しから id を外す（同じ id が2つにならないように）"""
    return re.sub(r'\s+id="[^"]*"', "", html)


def _two_ways(normal, winter):
    return (f'<div class="acc-v acc-v-normal">{normal}</div>\n  '
            f'<div class="acc-v acc-v-winter" hidden>{winter}</div>')


def winter_access_block(mt, by_id):
    """アクセス欄の上に出す、代表コースの登山口が冬に使えない期間の案内（2026-11-19。運営者の指示「代表的な登山口としてアクセス欄で
    書いてある登山口が使えない時は、他の登山口を出す様にしたい」）。期間（winter.from・to）の間だけ WINTER_SCRIPT が出す。
    代わりのコース（winter.alt）があれば、その登山口への行き方を、同じ登山口のほかの山（winter.altAccessFrom）のデータで出す
    （電車・バスの経路・新宿からの時間と運賃・季節運行・車の時間・駐車場・地図）。代わりが無い山は「この登山口へ行けない」だけ"""
    rr = rep_route_of(mt)
    w = (rr or {}).get("winter") or {}
    # keepAccess：代表コースは閉じるが、アクセス欄の登山口へは別の道で行ける山（美ヶ原＝県道178号で山本小屋へ）
    if w.get("state") != "closed" or w.get("keepAccess") or not (w.get("from") and w.get("to")):
        return ""
    st, color = WINTER_STYLE["closed"]
    period = f'{_wmd(w["from"])}〜{_wmd(w["to"])}'
    th = mt.get("trailhead") or ""
    n_alt = winter_alt_index(mt)
    # 災害などで一年じゅう通れないとき（01-01〜12-31）は期間を書かない
    when = "いま" if (w["from"], w["to"]) == ("01-01", "12-31") else f"{period}は"
    head = (f'<div style="font-weight:700;margin-bottom:4px">{ym_icon("snowflake")} {when}、登山口の{esc(th)}へ行けません</div>'
            f'<div style="font-size:12px;line-height:1.6">{esc(w.get("text") or "")}</div>')
    body = ""
    if n_alt and winter_alt_view(mt, by_id):
        ath = winter_alt_view(mt, by_id)[3]
        body = (f'<div style="margin-top:8px;padding-top:8px;border-top:1px dashed #e7b8b8;color:#2a2520">'
                f'この期間は、コース{n_alt}の登山口・{esc(ath)}から歩けます。下の「電車・バスで行く」「車で行く」は{esc(ath)}への行き方です</div>')
    elif n_alt:
        ar = mt["routes"][n_alt - 1]
        d = by_id.get(w.get("altAccessFrom") or "") or {}
        ath = d.get("trailhead") or ar.get("trailheadName") or re.split("〜", ar.get("name") or "")[0]
        rows = []
        if d.get("trainAccess") and d.get("trainTimeShinjuku"):
            legs = (((d.get("trainRoutes") or {}).get("routes") or {}).get("shinjuku") or {}).get("legs") or []
            chain = " → ".join(l.get("station") for l in legs if l.get("station")) or d["trainAccess"]
            fare = f'・{d["fareShinjuku"]:,}円' if isinstance(d.get("fareShinjuku"), int) else ""
            seas = "".join(f'<br><span style="color:{color}">{esc(a["label"])}は{esc(a["validFrom"][:4])}年は{_wmd(a["validFrom"][5:])}〜{_wmd(a["validTo"][5:])}</span>'
                           for a in d.get("annualItems") or [] if a.get("kind") == "transport" and a.get("validFrom") and a.get("validTo"))
            rows.append(f'<div class="info-row"><span class="info-label">電車・バス</span><span class="info-val">{esc(chain)}（新宿から約{_hm_min(d["trainTimeShinjuku"])}{fare}）{seas}</span></div>')
        if d.get("driveTimeShinjuku"):
            rows.append(f'<div class="info-row"><span class="info-label">車</span><span class="info-val">新宿から約{_hm_min(d["driveTimeShinjuku"])}（渋滞を含まない目安）</span></div>')
        if d.get("parking"):
            # 行の名前を「駐車場」にすると mountain-engine.js がこの山の駐車場の文で上書きするので別の名前にする
            rows.append(f'<div class="info-row"><span class="info-label">車を置く所</span><span class="info-val">{esc(d["parking"])}</span></div>')
        # 地図のボタンは mountain-engine.js が class="map-btn-link" をこの山の地図に書き換えるので、別の class と同じ見た目の style にする
        maps = (d.get("mapBtnsHtml") or "").replace(
            'class="map-btn-link"',
            'class="map-btn-alt" style="display:inline-flex;align-items:center;gap:4px;background:#f0f5ec;color:#4a6038;font-size:11px;'
            'padding:5px 12px;border-radius:20px;border:1px solid #c8d8b8;font-weight:500;margin:4px 6px 0 0"')
        more = (f'<div style="font-size:12px;margin-top:4px"><a href="/mountains/{esc(d["id"])}/" style="color:#4a6038">{esc(ath)}への詳しい行き方（{esc(d["name"])}のページ）</a></div>'
                if d.get("id") else '<div style="font-size:12px;margin-top:4px;color:#6a6058">この登山口への行き方は、このサイトにはまだ載っていません</div>')
        body = (f'<div style="margin-top:8px;padding-top:8px;border-top:1px dashed #e7b8b8;color:#2a2520">'
                f'<div style="font-weight:700;margin-bottom:4px">この期間は、コース{n_alt}の登山口・{esc(ath)}から歩けます</div>'
                + (f'<div class="info-rows">{"".join(rows)}</div>' if rows else "") + maps + more + '</div>')
    return (f'<div class="acc-winter" data-from="{esc(w["from"])}" data-to="{esc(w["to"])}" hidden '
            f'style="{st};font-size:13px;line-height:1.6;padding:10px 12px;border-radius:8px;margin:0 0 12px">{head}{body}</div>\n  ')


def render_access_tabs(mt, by_id=None):
    """電車・バスと車（車の時間・駐車場）を1つの欄にまとめ、タブで切り替える。登山口と前泊の宿はタブの下（2026-11-05〜。運営者の指示）。
    JavaScript が動かないときは両方とも出る（隠すのは ACC_SCRIPT）"""
    train = render_train_access(mt)
    car = _as_panel(render_car_access(mt)) + "\n  " + _as_panel(render_parking(mt))
    has_train = bool(train)
    # 代表コースの登山口が冬に使えない期間は、タブの中身を代わりの登山口の行き方にする（2026-11-19。運営者の指示「タブも切り替える」）。
    # 両方を作っておき、WINTER_SCRIPT が期間中だけ .acc-v-normal を隠して .acc-v-winter を出す
    alt = winter_alt_view(mt, by_id or {})
    th_val = esc(require(mt, "trailhead"))
    th_keep = ""
    if alt:
        view, w, n_alt, ath = alt
        note = (f'<div class="acc-v-note" style="font-size:12px;color:#b02a2a;margin:0 0 8px">{ym_icon("snowflake")} '
                f'{_wmd(w["from"])}〜{_wmd(w["to"])}は、コース{n_alt}の登山口・{esc(ath)}への行き方です</div>')
        train_alt = render_train_access(view)
        if has_train:
            train_w = (_strip_ids(_as_panel(train_alt)) if train_alt else
                       '<p style="font-size:13px;color:#5a5248">この登山口へは電車・バスでは行けません</p>')
            train = _two_ways(_as_panel(train), note + train_w)
        car_w = _strip_ids(_as_panel(render_car_access(view)) + "\n  " + _as_panel(render_parking(view)))
        car = _two_ways(car, note + car_w)
        th_val = (f'<span class="acc-v acc-v-normal">{th_val}</span>'
                  f'<span class="acc-v acc-v-winter" hidden>{esc(ath)}（{_wmd(w["from"])}〜{_wmd(w["to"])}。{th_val}へは行けません）</span>')
        th_keep = " data-keep"
    tabs = ""
    if has_train:
        tabs = ('<div class="acc-tabs" role="tablist" aria-label="行き方">'
                f'<button type="button" role="tab" class="acc-tab on" data-acc="train" aria-selected="true">{ACC_TRAIN_ICON}電車・バスで行く</button>'
                f'<button type="button" role="tab" class="acc-tab" data-acc="car" aria-selected="false">{ACC_CAR_ICON}車で行く</button>'
                '</div>\n  ')
    panels = ""
    if has_train:
        panels += f'<div class="acc-panel" data-acc="train" role="tabpanel">\n  {train if alt else _as_panel(train)}\n  </div>\n  '
    panels += f'<div class="acc-panel" data-acc="car" role="tabpanel">\n  {car}\n  </div>'
    # 登山口と前泊の宿は、電車・車のどちらのタブでも出す（タブの下）。駐車場は車のタブだけ（運営者の指示・2026-11-05）
    extra = ('<div class="acc-common">\n  <div class="acc-sec" id="sec-trailhead">\n'
             f'<div class="info-rows">\n<div class="info-row"{th_keep}><span class="info-label">登山口</span><span class="info-val">{th_val}</span></div>\n</div>\n'
             + stay_link(mt) + listing_block(mt) + '</div>\n  </div>\n')
    wab = winter_access_block(mt, by_id or {})
    return (f'<div class="card ym-access" id="sec-access" data-has-train="{1 if has_train else 0}">\n  {winter_hint(mt)}{wab}{tabs}{panels}\n'
            f'{extra}</div>\n{ACC_SCRIPT}')


def car_note(mt):
    """車の所要時間の注記。登山口まで一般車が入れない山は、どこまでの時間かを明記する"""
    tail = '渋滞を含まない目安です。休日や朝夕は長くなります。'
    target = mt.get("driveTarget")
    if target:
        return esc(f'※{target}までの時間です。登山口へは、そこからバス・ケーブルカー・タクシーなどに乗り換えます。{tail}')
    return esc(f'※登山口の駐車場までの時間で、{tail}')


def _course_nums(nums):
    nums = sorted(nums)
    if len(nums) >= 3 and nums == list(range(nums[0], nums[-1] + 1)):
        return f"コース{nums[0]}〜{nums[-1]}"
    return "コース" + "・".join(str(n) for n in nums)


def parking_trailheads_row(mt):
    """駐車場がどの登山口・どのコースに対応するか（parkingTrailheads。2026-11-10〜。運営者の指示）。
    対応しないコースは「別の登山口」として登山口の名前を添える"""
    ents = mt.get("parkingTrailheads") or []
    if not ents:
        return ""
    routes = mt.get("routes") or []
    used = set()
    lines = []
    for e in ents:
        used.update(e["routes"])
        by = f'<span class="pk-th-by">ここから{esc(e["by"])}</span>' if e.get("by") else ""
        lines.append(f'<span class="pk-th"><b>{esc(e["name"])}</b>（{_course_nums(e["routes"])}）{by}</span>')
    others = []
    for i, r in enumerate(routes, start=1):
        if i in used:
            continue
        nm = r.get("trailheadName") or re.split("〜", r.get("name") or "")[0]
        others.append(f"コース{i}（{nm}）")
    if others:
        lines.append(f'<span class="pk-th-other">{esc("・".join(others))}は別の登山口から歩きます</span>')
    # ラベルを「登山口」にすると mountain-engine.js が山の登山口の文で上書きするので別の名前にする
    return ('<div class="info-row"><span class="info-label">対応する<br>登山口</span>'
            f'<span class="info-val">{"".join(lines)}</span></div>\n')


def render_parking(mt):
    parking = esc(mt.get("parking") or "")
    address = esc(mt.get("address") or mt.get("trailheadAddress") or "")
    map_btns = mt.get("mapBtnsHtml") or ""
    map_target = ""
    if mt.get("dataModel") == "ssot-v1" and mt.get("mapTargetName"):
        map_target = f'<div class="map-target">地図の行き先：{esc(mt["mapTargetName"])}</div>\n'
    return (
        '<div class="card" id="sec-parking"><h2><svg width="16" height="16" viewBox="0 0 24 24" '
        'style="vertical-align:-3px;margin-right:4px" fill="none" stroke="currentColor" '
        'stroke-width="2"><rect x="3" y="3" width="18" height="18" rx="3"/>'
        '<path d="M9 16V8h3.5a2.5 2.5 0 0 1 0 5H9" stroke-linecap="round" '
        'stroke-linejoin="round"/></svg>代表的な駐車場と登山口</h2>\n'
        '<div class="info-rows">\n'
        f'<div class="info-row"><span class="info-label">駐車場</span>'
        f'<span class="info-val">{parking}</span></div>\n'
        f'<div class="info-row"><span class="info-label">住所</span>'
        f'<span class="info-val">{address}</span></div>\n'
        '</div>\n'
        f'{map_target}{map_btns}\n'
        '</div>'
    )


# 「登山口の近く（PR）」の掲載枠（data/listings.json。2026-11-03〜）
LISTING_KIND = {'teahouse': '茶屋・食堂', 'onsen': '日帰り温泉', 'lodging': '宿', 'shop': '登山用品・レンタル',
                'guide': 'ガイド・登山教室', 'taxi': 'タクシー・送迎'}
LISTING_MAX = 2
_LISTINGS = None


def load_listings():
    global _LISTINGS
    if _LISTINGS is None:
        p = os.path.join(SITE_ROOT, 'data', 'listings.json')
        _LISTINGS = (json.load(open(p, encoding='utf-8')).get('listings') or []) if os.path.exists(p) else []
    return _LISTINGS


def active_listings(mid, today=None):
    """その山に今出す掲載（期間内・最大2件。始まりの早い順）"""
    today = today or datetime.date.today().isoformat()
    out = [l for l in load_listings()
           if mid in (l.get('mountainIds') or []) and (l.get('validFrom') or '') <= today <= (l.get('validTo') or '')]
    return sorted(out, key=lambda l: (l.get('validFrom') or '', l['id']))[:LISTING_MAX]


def trailhead_latlng(mt):
    m = re.search(r'query=(-?[\d.]+)(?:%2C|,)(-?[\d.]+)', mt.get('gmapUrl') or '')
    return (float(m.group(1)), float(m.group(2))) if m else None


def _km(a, b):
    import math
    r = 6371.0
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * r * math.asin(math.sqrt(h))


def listing_block(mt):
    """登山口・駐車場の欄の下に、地元のお店の掲載（PR）と、掲載の案内への小さなリンクを出す"""
    cards = []
    th = trailhead_latlng(mt)
    for l in active_listings(mt['id']):
        where = ''
        if th and l.get('lat') is not None and l.get('lng') is not None:
            d = _km(th, (l['lat'], l['lng']))
            where = '・登山口から約%skm（直線）' % (('%.1f' % d) if d < 10 else '%d' % round(d))
        img = ''
        if l.get('image'):
            img = (f'<img src="{esc(l["image"])}" alt="{esc(l["name"])}" loading="lazy" width="72" height="72" '
                   'style="width:72px;height:72px;object-fit:cover;border-radius:8px;flex:none">')
        cards.append(
            f'<div class="ym-listing" data-listing-id="{esc(l["id"])}" data-mountain-id="{esc(mt["id"])}" '
            f'data-valid-to="{esc(l["validTo"])}" style="display:flex;gap:10px;margin-top:8px;padding:10px 12px;'
            'background:#fffdf6;border:1px solid #e3d9b8;border-radius:10px">'
            f'{img}<div style="min-width:0">'
            '<div style="font-size:11px;color:#7a7068"><span style="display:inline-block;padding:0 5px;margin-right:5px;'
            'border:1px solid #b9a86e;border-radius:3px;color:#7a6526;font-weight:700;font-size:10px">PR</span>'
            f'{esc(LISTING_KIND.get(l.get("kind"), ""))}{esc(where)}</div>'
            f'<div style="font-size:15px;font-weight:700;color:#2a3820;margin:2px 0">{esc(l["name"])}</div>'
            f'<div style="font-size:13px;color:#3a3530;line-height:1.6">{esc(l.get("text") or "")}</div>'
            f'<a class="ym-listing-link" href="{esc(l["url"])}" target="_blank" rel="sponsored noopener" '
            'style="display:inline-block;margin-top:4px;font-size:13px;font-weight:700;color:#4e6535">公式サイト →</a>'
            '</div></div>')
    head = ''
    if cards:
        head = ('<div style="margin-top:14px;font-size:13px;font-weight:700;color:#5a5048">登山口の近く'
                '<span style="font-weight:400;color:#8a8070">（PR）</span></div>')
    return (head + ''.join(cards) +
            '<div style="margin-top:10px;text-align:right"><a href="/listing/" '
            'style="font-size:11px;color:#8a8070;text-decoration:underline">地元のお店の掲載について（PR枠）</a></div>\n')


def amenities_block(mt):
    """山小屋と下山後の温泉の要約（2026-11-23〜）。はじめは閉じた形で、詳しくは /huts/ へ。
    中身は data/mountain_amenities.json（build_mountain_amenities.py）。データに無い料金・時間は書かない"""
    global _AMENITIES
    if _AMENITIES is None:
        with open(os.path.join(SITE_ROOT, "data", "mountain_amenities.json"), encoding="utf-8") as f:
            _AMENITIES = json.load(f)["mountains"]
    a = _AMENITIES.get(mt["id"])
    if not a:
        return ""
    name = esc(mt["name"])
    sum_st = 'style="cursor:pointer;font-size:15px;font-weight:700;color:#2a3820;padding:10px 0"'
    li_st = 'style="padding:9px 0;border-top:1px solid #e0dbd0;font-size:13px;line-height:1.7;color:#4a4238"'
    link_st = 'style="color:#3a5828;font-weight:700"'
    parts = []
    if a.get("huts"):
        rows = []
        for h in a["huts"]:
            page = os.path.exists(os.path.join(SITE_ROOT, "huts", h["id"], "index.html"))
            title = (f'<a href="/huts/{esc(h["id"])}/" {link_st}>{esc(h["name"])}の予約・空き状況</a>' if page
                     else f'<b>{esc(h["name"])}</b>')
            booking = f'<br>予約の開始：{esc(h["booking"])}' if h.get("booking") else "<br>予約の開始：公式サイトで確認"
            official = (f'<br><a href="{esc(h["url"])}" target="_blank" rel="noopener" {link_st}>公式サイト</a>'
                        if h.get("url") else "")
            rows.append(f"<li {li_st}>{title}{booking}{official}</li>")
        more = a["hutCount"] - len(a["huts"])
        label = f"{name}の山小屋をすべて見る（{a['hutCount']}軒）" if more > 0 else f"{name}の山小屋の比較と予約を見る"
        all_link = (f'<a href="/huts/{esc(mt["id"])}/" {link_st}>{label} →</a>'
                    if os.path.exists(os.path.join(SITE_ROOT, "huts", mt["id"], "index.html")) else "")
        # 2026-11-25：「◯◯ 予約」「空き状況」の検索が多いので、閉じた欄の外にも小屋のページへのリンクを出す
        quick = [f'<a href="/huts/{esc(h["id"])}/" {link_st}>{esc(h["name"])}</a>' for h in a["huts"]
                 if os.path.exists(os.path.join(SITE_ROOT, "huts", h["id"], "index.html"))]
        if quick:
            parts.append('<p style="margin:0 0 4px;font-size:14px;line-height:1.8;color:#4a4238">山小屋の予約・空き状況：'
                         + "・".join(quick) + (f'　<a href="/huts/{esc(mt["id"])}/" {link_st}>比較 →</a>'
                         if os.path.exists(os.path.join(SITE_ROOT, "huts", mt["id"], "index.html")) else "") + '</p>')
        parts.append(f'<details class="ym-amenity"><summary {sum_st}>コース上の山小屋（{a["hutCount"]}軒・予約の開始）</summary>'
                     f'<ul style="list-style:none;margin:0;padding:0">{"".join(rows)}</ul>'
                     f'<p style="margin:6px 0 10px;font-size:13px">{all_link}</p></details>')
    o = a.get("onsen")
    nb = a.get("onsenNearby") or []
    if o or nb:
        rows, foot = [], []
        if o:
            chips = []
            if o.get("move"):
                chips.append(f'<span style="{_CHIP_GRAY}">{esc(o["move"])}</span>')
            if o.get("fee"):
                chips.append(f'<span style="{_CHIP_GRAY}">日帰り {esc(o["fee"])}</span>')
            rows.append(onsen_row(o["name"], chips, o.get("url"), "公式"))
            if o.get("checked"):
                foot.append(f'<a href="/articles/hiking-onsen-sauna/" {link_st}>登山のあとの温泉・サウナ →</a>')
        rows += [onsen_nearby_html(x) for x in nb]
        note = "距離は駐車場からの直線。休館日は行く前に案内で確かめてください。"
        if nb:
            note += "施設の位置 © OpenStreetMap contributors"
        foot.append(f'<span style="font-size:11px;color:#8a8070">{note}</span>')
        parts.append(f'<details class="ym-amenity"><summary {sum_st}>{name}の下山後の日帰り温泉（{len(rows)}か所）</summary>'
                     f'<ul style="list-style:none;margin:0;padding:0">{"".join(rows)}</ul>'
                     f'<p style="margin:6px 0 10px;font-size:13px;line-height:1.7">{"<br>".join(foot)}</p></details>')
    return f'<div class="card" id="sec-amenities"><h2>{name}の山小屋・温泉</h2>{"".join(parts)}</div>'


def stay_link(mt):
    """前泊の宿のページ（/stay/<山ID>/。gen_stay_pages.py）へのリンク1行。ページがある山だけ"""
    if not os.path.exists(os.path.join(SITE_ROOT, "stay", mt["id"], "index.html")):
        return ""
    with open(os.path.join(SITE_ROOT, "data", "lodging_areas.json"), encoding="utf-8") as f:
        areas = (json.load(f).get("mountains", {}).get(mt["id"]) or {}).get("areas", [])
    names = "・".join(a["name"] for a in areas if a.get("rakuten"))
    where = f"{names}の近く" if names else "乗り換える駅・駐車場の近く"
    return (f'<a class="stay-link" href="/stay/{esc(mt["id"])}/" style="display:block;margin:12px 0 0;padding:11px 14px;'
            'background:#eef4e8;border:1px solid #c8d4b8;border-radius:10px;color:#2a3820;font-size:14px;font-weight:700;'
            f'text-decoration:none">前泊の宿を探す（{esc(where)}） →</a>\n')


SEASON_ICON = ('<svg width="16" height="16" viewBox="0 0 24 24" '
               'style="vertical-align:-3px;margin-right:4px" fill="none" stroke="currentColor" '
               'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
               '<rect x="3" y="5" width="18" height="16" rx="2"/><line x1="3" y1="10" x2="21" y2="10"/>'
               '<line x1="8" y1="3" x2="8" y2="7"/><line x1="16" y1="3" x2="16" y2="7"/></svg>')


def annual_attrs(valid_to, kind):
    """毎年変わる情報に付ける属性。期限が無ければ何も付けない"""
    if not valid_to:
        return ""
    return f' class="ym-annual" data-valid-to="{esc(valid_to)}" data-kind="{esc(kind)}"'


def render_annual_items(mt):
    """旧構造の山：annualItems（今年の運行期間など）を電車・バス欄の上に出す。
    季節ダイヤ（transitSeasons）を持つ山は、乗り物の運行期間はそちらで出すので、ここでは出さない（2026-11-17）"""
    out = []
    for it in mt.get("annualItems") or []:
        if not (it.get("validFrom") or it.get("validTo")):
            continue
        if mt.get("transitSeasons") and (it.get("kind") or "transport") == "transport":
            continue
        if it.get("kind") == "suspension":
            continue  # 点検などの運休は、ページの上の注意のバナー（render_suspensions）で期間の前から出す
        rng = f'{_md(it.get("validFrom"))}〜{_md(it.get("validTo"))}'
        link = ""
        if it.get("sourceUrl"):
            link = f' <a href="{esc(it["sourceUrl"])}" target="_blank" rel="noopener">出典</a>'
        note = f'（{esc(it["note"])}）' if it.get("note") else ""
        out.append(f'<div{annual_attrs(it.get("validTo"), it.get("kind") or "transport").replace("ym-annual", "ym-annual ts-op")}>'
                   f'{esc(it.get("label") or "")}：{it.get("seasonYear") or ""}年は{rng}{note}{link}</div>')
    return "".join(out)


def render_transit_seasons(mt):
    """季節ダイヤ（夏ダイヤ・冬ダイヤなど。mt["transitSeasons"]）。2026-11-17〜。運営者の指示
    「冬ダイヤがある山は、夏の期間が終わったら冬ダイヤの表示に切り替える。夏の終わりから冬の始まりの前は、冬ダイヤは何日からかを出す。リンクも冬の案内・時刻表に」。
    全部の季節を書き出し、mountain-engine.js が開いた日の日付で1つだけ見せる（期間中の季節、無ければ次に始まる季節）。
    電車・バス欄の時刻表のボタン（.ts-link-bus）も、見せる季節の timetable に差し替える。JavaScript が動かないときは全部見える"""
    ss = mt.get("transitSeasons") or []
    if not ss:
        return ""
    out = []
    for z in ss:
        lines = "".join(f"<li>{esc(x)}</li>" for x in z.get("lines") or [])
        links = "".join(
            f'<a class="ts-season-link" href="{esc(l["url"])}" target="_blank" rel="noopener">{esc(l["label"])} →</a>'
            for l in z.get("links") or [])
        tt = z.get("timetable") or {}
        out.append(
            f'<div class="ts-season" data-key="{esc(z["key"])}" data-label="{esc(z["label"])}" data-from="{esc(z["from"])}" data-to="{esc(z["to"])}"'
            + (f' data-timetable="{esc(tt["url"])}" data-timetable-label="{esc(tt["label"])}"' if tt.get("url") else "")
            + f'><div class="ts-season-h"><b class="ts-season-name">{esc(z["label"])}</b>'
            f'<span class="ts-season-range">{esc(z.get("rangeText") or (_ymd(z["from"]) + "〜" + _ymd(z["to"])))}</span></div>'
            f'<ul class="ts-season-lines">{lines}</ul>'
            + (f'<div class="ts-season-links">{links}</div>' if links else "")
            + (f'<p class="ts-season-src">確認日：{esc(z["lastVerified"])}</p>' if z.get("lastVerified") else "")
            + '</div>')
    return '<div class="ts-seasons" data-ts-seasons>' + "".join(out) + '</div>'


def _ymd(d):
    """2026-12-12 → 2026年12月12日"""
    if not d:
        return ""
    y, m, dd = d.split("-")
    return f"{int(y)}年{int(m)}月{int(dd)}日"


def _md(d):
    """2026-05-07 → 5/7"""
    if not d:
        return ""
    y, m, dd = d.split("-")
    return f"{int(m)}/{int(dd)}"


def render_season_ssot_extra(mt):
    """新構造の山：装備カレンダーの下に出す、公共交通の月別と注記（運行終了と登山不可を混同しない）"""
    ms = mt["monthlyStatus"]
    head = "".join(f'<div class="cond-h">{i+1}</div>' for i in range(12))
    trail_cls = {"open": "c-ok", "partial": "c-part", "closed": "c-ng"}
    trail_txt = {"open": "○", "partial": "△", "closed": "×"}
    tp_cls = {"ok": "c-ok", "partial": "c-part", "none": "c-ng", "unknown": "c-unk"}
    tp_txt = {"ok": "○", "partial": "△", "none": "×", "unknown": "–"}
    gear_cls = {"normal": "s-ok", "snow_caution": "s-gear", "winter": "s-hard"}
    row_trail = "".join(f'<div class="cond-c {trail_cls[v]}">{trail_txt[v]}</div>' for v in ms["trail"])
    row_tp = "".join(f'<div class="cond-c {tp_cls[v]}">{tp_txt[v]}</div>' for v in ms["transport"])
    row_gear = "".join(
        f'<div class="cond-c {"c-ng" if ms["trail"][i] == "closed" else gear_cls[v]}"></div>'
        for i, v in enumerate(ms["gear"])
    )
    notes = []
    for p in (mt.get("conditions") or {}).get("trailPeriods") or []:
        notes.append(f'登山道：{_md(p.get("from"))}〜{_md(p.get("to"))} {esc(p.get("label") or "")}')
    for r in mt.get("routes") or []:
        st = r.get("status")
        if st and st.get("state") == "closed":
            notes.append(f'{esc(r.get("name") or "")}：{esc(st.get("label") or "通行止め")}')
    op = mt.get("trainAccessOperation") or {}
    if mt.get("transitSeasons"):
        # 季節ダイヤ（夏・冬）の期間は、電車・バスの欄の季節ダイヤの枠で出す（2026-11-17）
        for z in mt["transitSeasons"]:
            notes.append((f'公共交通（{esc(z.get("label") or "")}）：{esc(z.get("rangeText") or (_md(z.get("from")) + "〜" + _md(z.get("to"))))}', z.get("to")))
    elif op.get("validFrom") or op.get("validTo"):
        rng = f'{_md(op.get("validFrom"))}〜{_md(op.get("validTo"))}'
        # 運行期間は毎年変わる。期限（data-valid-to）を過ぎたら mountain-engine.js が「終了」の注記を足す
        notes.append((f'公共交通（{esc(mt.get("trainAccessLabel") or "")}）：{op.get("seasonYear") or ""}年は{rng}'
                      + (f'。{esc(op["reservation"])}' if op.get("reservation") else ""), op.get("validTo")))
    notes_html = ""
    if notes:
        lis = []
        for n in notes:
            if isinstance(n, tuple):
                lis.append(f'<li{annual_attrs(n[1], "transport")}>{n[0]}</li>')
            else:
                lis.append(f"<li>{n}</li>")
        notes_html = '<ul class="cond-notes">' + "".join(lis) + "</ul>"
    return (
        '<div class="cond-table">'
        f'<div class="cond-row"><div class="cond-label"></div>{head}</div>'
        f'<div class="cond-row"><div class="cond-label">公共交通</div>{row_tp}</div>'
        '</div>\n'
        '<p class="cond-key">公共交通：○ 利用可　△ 月の一部のみ　× 運行なし　– 未確認</p>\n'
        f'{notes_html}\n'
    )


def gear_closed_attrs(mt):
    """装備カレンダーで入山不可の月（data-gear-closed）と、月の一部が入山不可の月（data-gear-partial）。
    mountain.js が、入山不可の月は装備カードの代わりに案内を出す"""
    cal = mt.get("gearCalendar") or []
    closed = [str(i + 1) for i, e in enumerate(cal) if e == "closed"]
    partial = [str(i + 1) for i, e in enumerate(cal)
               if isinstance(e, dict) and "closed" in (e.get("before"), e.get("after"))]
    # 月の途中で区分が変わり、翌月がその後の区分と同じ月は、切り替わる日から翌月のカードを出す（mountain.js。2026-11-11）
    switch = [f'{i + 1}:{e["changeDate"]}' for i, e in enumerate(cal)
              if isinstance(e, dict) and e.get("after") != "closed" and cal[(i + 1) % 12] == e.get("after")]
    out = ""
    if switch:
        out += f' data-gear-switch="{",".join(switch)}"'
    if closed:
        out += f' data-gear-closed="{",".join(closed)}"'
    if partial:
        out += f' data-gear-partial="{",".join(partial)}"'
    return out


def render_season(mt):
    """装備カレンダー（4区分＋月途中の切替）。新構造の山は、その下に公共交通の行を出す"""
    cal = require(mt, "gearCalendar")
    body = gear_calendar.render_calendar(cal, mt.get("snowshoeMonths"))   # スノーシューの月（2026-11-17）
    extra = render_season_ssot_extra(mt) if (mt.get("dataModel") == "ssot-v1" and mt.get("monthlyStatus")) else ""
    return (
        f'<div class="card" id="sec-season"><h2>{SEASON_ICON}{esc(mt["name"])}のシーズンカレンダー</h2>\n'
        f'{body}{extra}'
        '  </div>'
    )


# コースの技術的な難しさ（routes[].tech。各県の「山のグレーディング」の技術的難易度。2026-11-04〜）
# C＝難所あり、D・E＝岩場の難所。A・B はラベルを出さない。公式の案内だけのコースは tech.level を使う
TECH_DESC = {
    "C": "はしご・鎖場、場所により雪渓や渡渉があり、ミスをすると転落・滑落のおそれがある",
    "D": "厳しい岩稜や不安定なガレ場、手を使う岩場がある",
    "E": "緊張を強いられる厳しい岩稜の登り下りが続き、高度な技術と経験が要る",
}
TECH_STYLE = {
    "hard": "background:#f5ded9;color:#a0392a",
    "caution": "background:#fff;border:1px solid #d4923a;color:#a0672a",
}


def tech_level(t):
    if not t:
        return None
    if t.get("level"):
        return t["level"]
    g = t.get("grade")
    if g in ("D", "E"):
        return "hard"
    if g == "C":
        return "caution"
    return None


def tech_label(t):
    lv = tech_level(t)
    if not lv:
        return ""
    name = "岩場の難所" if lv == "hard" else "難所あり"
    return f'{name}（技術{t["grade"]}）' if t.get("grade") else name


def tech_tag(t):
    lv = tech_level(t)
    if not lv:
        return ""
    return f'<span class="rl-tag" style="{TECH_STYLE[lv]}">{esc(tech_label(t))}</span>'


def tech_line(t):
    """コースの下に出す1行：何が難しいか・どの評価か・出典"""
    if not tech_level(t):
        return ""
    src = f'<a href="{esc(t["sourceUrl"])}" target="_blank" rel="noopener" style="color:#7a7068">{esc(t["source"])}</a>'
    if t.get("grade"):
        what = TECH_DESC[t["grade"]]
        if t.get("basis") == "contains":
            body = f'このコースが通る「{esc(t["gradedRoute"])}」が技術{t["grade"]}：{what}'
        else:
            body = f'技術{t["grade"]}：{what}'
        if t.get("note"):
            body += f'（{esc(t["note"])}）'
    else:
        body = esc(t.get("note") or "")
    return f'<div class="rl-access" style="color:#7a5a3a">{body}。出典：{src}</div>'


# 鎖場（routes[].chains。2026-11-10〜。運営者の指示：鎖場が多い・有名な鎖場のあるコース）
CHAIN_STYLE = "background:#ece6dc;color:#5a4636"


def chain_tag(r):
    if not r.get("chains"):
        return ""
    return (f'<span class="rl-tag rl-tag-chain" style="{CHAIN_STYLE};display:inline-flex;align-items:center;gap:3px">'
            f'{ym_icon("chain")}鎖場</span>')


def chain_line(r):
    ch = r.get("chains")
    if not ch:
        return ""
    src = f'<a href="{esc(ch["sourceUrl"])}" target="_blank" rel="noopener" style="color:#7a7068">{esc(ch["source"])}</a>'
    return f'<div class="rl-access" style="color:#5a4636">鎖場：{esc(ch["spots"])}。出典：{src}</div>'


def rock_tag(r):
    if not r.get("rocks"):
        return ""
    return (f'<span class="rl-tag rl-tag-rock" style="{CHAIN_STYLE};display:inline-flex;align-items:center;gap:3px">'
            f'{ym_icon("rock")}岩場</span>')


def rock_line(r):
    rk = r.get("rocks")
    if not rk:
        return ""
    src = f'<a href="{esc(rk["sourceUrl"])}" target="_blank" rel="noopener" style="color:#7a7068">{esc(rk["source"])}</a>'
    return f'<div class="rl-access" style="color:#5a4636">岩場：{esc(rk["spots"])}。出典：{src}</div>'


# 冬に使えないコース（routes[].winter。2026-11-19 試作。運営者の指示「特定のコースが冬に利用不可能だったり、そこまでの道のりが
# 冬季に通行止めのコースは分かる様にしたい」）。state：closed＝冬は登山口へ行けない・登山道が閉鎖／car_only＝冬は電車・バスでは
# 行けない（車なら行ける）／unknown＝冬の行き方を確かめられていない。from・to は "MM-DD"（年をまたぐ）
WINTER_STYLE = {
    "closed": ("background:#fde2e2;color:#b02a2a", "#b02a2a"),
    "unknown": ("background:#ececec;color:#5a5a5a", "#6a6a6a"),
}


def _wmd(s):
    m, d = s.split("-")
    return f"{int(m)}/{int(d)}"


def winter_shown(r):
    """印と詳細を出す冬の情報か。car_only（冬は電車・バスでは行けない）は印を出さず、期間中だけ電車のバッジを外す
    （2026-11-19。運営者の指示「冬は車だけは、その期間は電車アクセスバッジを外せば良いだけ」）"""
    w = r.get("winter")
    return bool(w) and w.get("state") != "car_only"


def train_badge(r, icon):
    """電車のバッジ。冬に電車・バスで行けない期間（closed・car_only）は、ページを開いた日の日付で隠す（WINTER_SCRIPT）"""
    w = r.get("winter") or {}
    # 解除日が未発表の閉鎖は from・to を入れず、電車・バスで行けない期間だけ trainFrom・trainTo に持つ（2026-11-23）
    f, t = w.get("trainFrom") or w.get("from"), w.get("trainTo") or w.get("to")
    if w.get("state") in ("closed", "car_only") and f and t:
        return icon.replace('<span class="rl-train"', f'<span class="rl-train" data-wfrom="{esc(f)}" data-wto="{esc(t)}"', 1)
    return icon


def winter_tag(r):
    w = r.get("winter")
    if not winter_shown(r):
        return ""
    st, _ = WINTER_STYLE[w["state"]]
    return (f'<span class="rl-tag rl-tag-winter" style="{st};display:inline-flex;align-items:center;gap:3px">'
            f'{ym_icon("snowflake")}{esc(w["label"])}</span>')


def winter_line(r):
    w = r.get("winter")
    if not winter_shown(r):
        return ""
    _, color = WINTER_STYLE[w["state"]]
    period = f'（{_wmd(w["from"])}〜{_wmd(w["to"])}）' if w.get("from") and w.get("to") else ""
    summary = "通行止めの詳細と出典" if (w.get("from"), w.get("to")) == ("01-01", "12-31") else f"冬{period}の詳細と出典"
    srcs = w.get("sources") or []
    src = "・".join(f'<a href="{esc(s["url"])}" target="_blank" rel="noopener" style="color:#7a7068">{esc(s["label"])}</a>' for s in srcs)
    tail = f'<br>出典：{src}（{esc(w.get("lastVerified") or "")}確認）' if src else ""
    # 詳細と出典は、はじめはたたんでおく（2026-11-19。運営者の指示「詳細や出典はデフォは縮小していてトグルで見れる形に」）
    return (f'<details class="rl-winter" style="font-size:11px;color:{color};margin:0 0 5px;line-height:1.6">'
            f'<summary style="cursor:pointer;font-weight:700">{summary}</summary>'
            f'<div style="margin-top:2px">{esc(w["text"])}{tail}</div></details>')


def rep_route_of(mt):
    """代表コース（新しい形は representativeRouteId、旧い形は1番目）"""
    routes = mt.get("routes") or []
    for r in routes:
        if r.get("id") and r.get("id") == mt.get("representativeRouteId"):
            return r
    return routes[0] if routes and not mt.get("representativeRouteId") else None


def winter_alt_index(mt):
    """代表コースが冬に使えない（state が closed で期間がある）とき、その期間だけ代表にするコースの番号（1から）。
    routes[代表].winter.alt はコースの id か番号"""
    rr = rep_route_of(mt)
    w = (rr or {}).get("winter") or {}
    alt = w.get("alt")
    if w.get("state") != "closed" or not alt or not (w.get("from") and w.get("to")):
        return None
    for i, r in enumerate(mt.get("routes") or [], start=1):
        if alt == i or (r.get("id") and r.get("id") == alt):
            return i
    raise SystemExit("winter.alt のコースが無い：%s %s" % (mt.get("id"), alt))


def winter_hint(mt):
    """冬に歩き始められる登山口のヒント（2026-11-24。運営者の指示「詳しく書かなくても良いからヒントは簡単に」）。
    行き方までは書かない。期間（winterHint.from・to）の間だけ WINTER_SCRIPT が出す"""
    h = mt.get("winterHint")
    if not h:
        return ""
    st, _ = WINTER_STYLE["closed"]
    src = "・".join(f'<a href="{esc(x["url"])}" target="_blank" rel="noopener" style="color:inherit">{esc(x["label"])}</a>' for x in h.get("sources") or [])
    return (f'<div class="w-hint" data-from="{esc(h["from"])}" data-to="{esc(h["to"])}" hidden '
            f'style="{st};font-size:13px;line-height:1.6;padding:8px 10px;border-radius:8px;margin:0 0 10px">'
            f'{ym_icon("snowflake")} {esc(h["text"])}'
            f'<div style="font-size:10px;opacity:.8;margin-top:2px">出典：{src}</div></div>')


def winter_swap_note(mt):
    """代表コースが冬に使えない期間だけ出す案内（2026-11-19。運営者の指示「代表的な登山口がアクセス不可の場合は、アクセスできる
    登山口にその期間だけ変えて欲しい」）。期間はページを開いた日の日付で決める（WINTER_SWAP_SCRIPT）"""
    n_alt = winter_alt_index(mt)
    if not n_alt:
        return ""
    rr = rep_route_of(mt)
    w = rr["winter"]
    routes = mt["routes"]
    n_rep = next(i for i, r in enumerate(routes, start=1) if r is rr)
    st, color = WINTER_STYLE["closed"]
    return (f'<div class="rl-winter-swap" data-from="{esc(w["from"])}" data-to="{esc(w["to"])}" hidden '
            f'style="{st};font-size:12px;line-height:1.6;padding:8px 10px;border-radius:8px;margin:0 0 10px">'
            f'{ym_icon("snowflake")} {_wmd(w["from"])}〜{_wmd(w["to"])}は、コース{n_rep}（{esc(route_display_name(rr))}）の登山口へ行けないため、'
            f'この期間はコース{n_alt}（{esc(route_display_name(routes[n_alt - 1]))}）を代表ルートにしています</div>')


# 開いた日が期間（MM-DD。年をまたぐ）に入るとき：電車・バスで行けないコースの電車のバッジを隠し、
# 代表コースが使えないなら案内を出して代表ルートの印を入れ替える
WINTER_SCRIPT = r"""<script>(function(){
var d=new Date();var md=('0'+(d.getMonth()+1)).slice(-2)+'-'+('0'+d.getDate()).slice(-2);
function inP(f,t){return f<=t?(md>=f&&md<=t):(md>=f||md<=t);}
var wh=document.querySelectorAll('.w-hint');
for(var h=0;h<wh.length;h++){if(inP(wh[h].getAttribute('data-from'),wh[h].getAttribute('data-to')))wh[h].hidden=false;}
var tb=document.querySelectorAll('.rl-train[data-wfrom]');
for(var k=0;k<tb.length;k++){if(inP(tb[k].getAttribute('data-wfrom'),tb[k].getAttribute('data-wto')))tb[k].style.display='none';}
var acc=document.querySelector('.acc-winter');
if(acc&&inP(acc.getAttribute('data-from'),acc.getAttribute('data-to'))){acc.hidden=false;
var vn=document.querySelectorAll('.acc-v-normal');for(var x=0;x<vn.length;x++)vn[x].hidden=true;
var vw=document.querySelectorAll('.acc-v-winter');for(var y=0;y<vw.length;y++)vw[y].hidden=false;}
var box=document.querySelector('.rl-winter-swap');if(!box)return;
if(!inP(box.getAttribute('data-from'),box.getAttribute('data-to')))return;
box.hidden=false;
var a=document.querySelectorAll('.rl-rep-normal');for(var i=0;i<a.length;i++)a[i].hidden=true;
var b=document.querySelectorAll('.rl-rep-winter');for(var j=0;j<b.length;j++)b[j].hidden=false;
})();</script>"""


def chain_mark(mt):
    """難易度の欄に入れる「鎖場」の印とコースの番号（鎖場のコースが無ければ空）"""
    nums = [i for i, r in enumerate(mt.get("routes") or [], start=1) if r.get("chains")]
    if not nums:
        return ""
    which = "すべてのコース" if len(nums) == len(mt["routes"]) and len(nums) > 1 else "・".join(f"コース{n}" for n in nums)
    return (f'<span class="dl-chain" style="{CHAIN_STYLE};display:inline-flex;align-items:center;gap:3px;font-size:11px;'
            f'font-weight:700;padding:1px 6px;border-radius:4px;margin-right:6px;vertical-align:1px">{ym_icon("chain")}鎖場</span>'
            f'<span style="font-weight:700">{which}</span>：')


def with_chain(mt, note_html, reasons_html):
    """難易度の文の数は変えずに鎖場に触れる（運営者の指示）。理由の箇条書きは鎖場について書いた行に印を付け、
    1文だけの山はその文の後ろに一言足す"""
    mark = chain_mark(mt)
    if not mark:
        return note_html, reasons_html
    if reasons_html and not note_html:
        lis = list(re.finditer(r'<li([^>]*)>', reasons_html))
        lis.sort(key=lambda m: 'minus' not in m.group(1))  # 難しくする点の行を先に
        for m in lis:
            end = reasons_html.find('</li>', m.end())
            if '鎖' in reasons_html[m.end():end]:
                return note_html, reasons_html[:m.end()] + mark + reasons_html[m.end():]
        raise SystemExit(f'{mt["id"]}: 難易度の理由に鎖場の行が無い（鎖場の行を書くか、入れ替える行を決める）')
    if note_html:
        nums = [i for i, r in enumerate(mt.get("routes") or [], start=1) if r.get("chains")]
        spots = "・".join(dict.fromkeys(r["chains"]["spots"] for r in mt["routes"] if r.get("chains")))
        add = f' {mark}{esc(spots)}'
        k = note_html.rfind('</p>')
        return (note_html[:k] + add + note_html[k:] if k >= 0 else note_html + add), reasons_html
    return note_html, reasons_html


def tech_summary(mt):
    """難易度の欄に出す、その山のコースでいちばん難しいもの"""
    routes = mt.get("routes") or []
    rank = {"caution": 1, "hard": 2}
    best = None
    for i, r in enumerate(routes, start=1):
        t = r.get("tech")
        lv = tech_level(t)
        if not lv:
            continue
        key = (rank[lv], t.get("grade") or "")
        if best is None or key > best[0]:
            best = (key, lv, t, [i])
        elif key == best[0]:
            best[3].append(i)
    if not best:
        return ""
    _, lv, t, nums = best
    which = "・".join(f"コース{n}" for n in nums)
    return (
        '<div style="margin-top:10px;padding:8px 10px;border-radius:8px;background:#faf6ee;font-size:12px;line-height:1.7;color:#4a4038">'
        f'<span class="rl-tag" style="{TECH_STYLE[lv]};font-size:11px;font-weight:700;padding:1px 6px;border-radius:4px;margin-right:6px">{esc(tech_label(t))}</span>'
        f'代表的な登山ルートの{which}が当てはまります（くわしくは下のコースの欄。出典：{esc(t["source"])}）</div>'
    )


# コースの比較表（2026-11-15〜。運営者の指示「塔ノ岳だけまずつくって」。見た目を確かめてから広げる）
# 2026-11-25：「◯◯ 難易度」「◯◯ ルート 難易度」の検索が多い10山に広げた（Search Console 直近28日で表示350回以上。build_meta.py の DIFF_TEST_IDS と同じ山）
ROUTE_TABLE_IDS = {"tonosaki", "kinpusan", "takao", "fuji", "tsubakurodake", "yari", "oyama", "kitadake", "mizugaki", "hotaka", "myogisan", "tanigawa"}   # kinpusan は冬に使えないコースの試作（2026-11-19）


def render_route_table(mt):
    """代表的な登山ルートの上に、コースを横に並べて比べる表。中身はすべて routes のデータ。難所の列は、どれかのコースに難所のデータがある山だけ"""
    routes = mt.get("routes") or []
    if mt.get("id") not in ROUTE_TABLE_IDS or len(routes) < 2:
        return ""
    has_hz = any(tech_level(r.get("tech")) or r.get("chains") or r.get("rocks") for r in routes)
    has_train = any(r.get("byTrain") for r in routes)
    has_winter = any(winter_shown(r) for r in routes)
    has_coeff = any(r.get("coeff") is not None for r in routes)   # 体力の目安（コース定数。2026-11-25）
    icon = ROUTE_TRAIN_ICON.replace("margin-left:6px", "margin-left:0")
    head = ["コース", "種類", "歩く時間", "距離", "登り"] + (["体力（定数）"] if has_coeff else []) + (["難所"] if has_hz else []) + (["電車"] if has_train else []) + (["冬"] if has_winter else [])
    rows = []
    for i, r in enumerate(routes, start=1):
        t = COURSE_TYPE.get(r.get("courseType"))
        hz = "".join([tech_tag(r["tech"]) if tech_level(r.get("tech")) else "", chain_tag(r), rock_tag(r)]) or "—"
        wt = winter_tag(r) or "—"
        cells = [
            f'<td class="rc-n"><span class="rc-num">{i}</span>{esc(route_display_name(r))}</td>',
            f'<td class="rc-v">{esc(t[0]) if t else "—"}</td>',
            f'<td class="rc-v rc-time">{esc(r.get("time") or "—")}</td>',
            f'<td class="rc-v">{esc(r.get("distance") or "—")}</td>',
            f'<td class="rc-v">{esc((r.get("elevation") or "—").lstrip("+"))}</td>',
        ]
        if has_coeff:
            cells.append(f'<td class="rc-v">{esc(r["coeff"]) if r.get("coeff") is not None else "—"}</td>')
        if has_hz:
            cells.append(f'<td class="rc-hz">{hz}</td>')
        if has_train:
            cells.append(f'<td class="rc-v rc-c">{train_badge(r, icon) if r.get("byTrain") else "—"}</td>')
        if has_winter:
            cells.append(f'<td class="rc-hz">{wt}</td>')
        rows.append("<tr>" + "".join(cells) + "</tr>")
    return ('<div class="rc-title">コースを比べる（%dコース）</div>' % len(routes)
            + '<div class="rc-wrap"><table class="rc-table"><thead><tr>' + "".join(f"<th>{h}</th>" for h in head)
            + '</tr></thead><tbody>' + "".join(rows) + '</tbody></table></div>'
            + '<p class="rc-note">番号は下のコースの一覧と同じです。登りは累積の標高差、体力（定数）は歩く時間・距離・登り下りから計算した体力の目安（大きいほどきつい）、電車の印は電車・バスで行ける場所から歩き始めるコース。</p>')


def render_routes(mt):
    routes = require(mt, "routes")
    items = []
    for i, r in enumerate(routes, start=1):
        name = esc(route_display_name(r))
        chips = []
        if course_type_chip(r):
            chips.append(course_type_chip(r))
        if r.get("time"):
            chips.append(f'<span class="rl-chip">⏱&nbsp;{esc(r["time"])}</span>')
        if r.get("distance"):
            chips.append(f'<span class="rl-chip">距離&nbsp;{esc(r["distance"])}</span>')
        if r.get("elevation"):
            chips.append(f'<span class="rl-chip">↑&nbsp;{esc(r["elevation"])}</span>')
        if r.get("coeff") is not None:
            chips.append(f'<span class="rl-chip">定数&nbsp;{esc(r["coeff"])}</span>')
        ssot_html = ""
        # 旧構造の山でも、ルートに trailheadName / status があれば表示する
        th_name = (mt.get("routeTrailheads") or {}).get(r.get("id")) or r.get("trailheadName")
        if mt.get("dataModel") == "ssot-v1" or th_name or r.get("status") or tech_level(r.get("tech")) or r.get("chains") or r.get("rocks") or winter_shown(r) or i == winter_alt_index(mt):
            tags = []
            if tech_level(r.get("tech")):
                tags.append(tech_tag(r["tech"]))
            if r.get("chains"):
                tags.append(chain_tag(r))
            if r.get("rocks"):
                tags.append(rock_tag(r))
            if r.get("winter"):
                tags.append(winter_tag(r))
            if r.get("id") and r.get("id") == mt.get("representativeRouteId"):
                tags.append('<span class="rl-tag rl-tag-rep rl-rep-normal">代表ルート</span>')
            if i == winter_alt_index(mt):
                tags.append('<span class="rl-tag rl-tag-rep rl-rep-winter" hidden>この期間の代表ルート</span>')
            st = r.get("status")
            if st and st.get("state") == "closed":
                tags.append(f'<span class="rl-tag rl-tag-ng">{esc(st.get("label") or "通行止め")}</span>')
            elif st and st.get("state") == "caution" and st.get("label"):
                # 通行止めではないが、歩く人を選ぶルート（上級者向け・登り専用・健脚向けの日帰りなど）
                tags.append(f'<span class="rl-tag rl-tag-ng">{esc(st["label"])}</span>')
            line = f'登山口：{esc(th_name)}' if th_name else ""
            ssot_html = f'<div class="rl-th">{"".join(tags)}{line}</div>'
        ssot_html += tech_line(r.get("tech"))
        ssot_html += chain_line(r)
        ssot_html += rock_line(r)
        ssot_html += winter_line(r)
        if r.get("note"):
            ssot_html += f'<div class="rl-access">{esc(r["note"])}</div>'
        if r.get("accessNote"):
            caveat = "（未確認の情報を含みます）" if r.get("accessNeedsVerification") else ""
            ssot_html += f'<div class="rl-access">アクセス：{esc(r["accessNote"])}{caveat}</div>'
        waypoints_html = ""
        if r.get("waypoints"):
            waypoints_html = f'<div class="rl-waypoints">{esc(r["waypoints"])}</div>'
        items.append(
            f'<div class="rl-item"><div class="rl-num">{i}</div><div class="rl-content">'
            f'<div class="rl-name">{name}{train_badge(r, ROUTE_TRAIN_ICON) if r.get("byTrain") else ""}</div>{ssot_html}{waypoints_html}'
            f'<div class="rl-chips">{"".join(chips)}</div></div></div>'
        )
    items_html = "".join(items)
    train_note = ""
    if any(r.get("byTrain") for r in routes):
        train_note = ('<p style="font-size:11px;color:#9a9088;margin-top:8px;line-height:1.6;">'
                      + ROUTE_TRAIN_ICON.replace('margin-left:6px', 'margin-right:4px') + '：アクセス欄の電車・バスで行ける場所から歩き始めるコース</p>')
    coeff_note = ""
    if any(r.get("coeff") is not None for r in routes):
        coeff_note = ('<p style="font-size:11px;color:#9a9088;margin-top:8px;line-height:1.6;">'
                      '※ルートごとの定数は、時間・距離・累積標高差から一般式で算出した目安です'
                      '（下りの累積標高差は登りと同じと仮定）。</p>')
    return (
        '<div class="card" id="sec-routes"><h2><svg width="16" height="16" viewBox="0 0 24 24" '
        'style="vertical-align:-3px;margin-right:4px" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<circle cx="5" cy="19" r="2"/><circle cx="19" cy="5" r="2"/>'
        '<path d="M5 17 C5 12 9 12 9 9 C9 6 12 6 12 9 C12 13 19 13 19 7"/></svg>'
        f'{esc(mt["name"])}の代表的な登山ルート</h2>{winter_hint(mt)}{winter_swap_note(mt)}{render_route_table(mt)}<div class="route-list-c">{items_html}</div>{train_note}{coeff_note}'
        f'{WINTER_SCRIPT if mt.get("winterHint") or any((r.get("winter") or {}).get("from") or (r.get("winter") or {}).get("trainFrom") for r in routes) else ""}</div>'
    )


def render_yamap(mt):
    url = mt.get("yamapUrl")
    if not url:
        return ""
    return (
        f'<a href="{esc(url)}" target="_blank" rel="noopener noreferrer" class="yamap-btn">\n'
        '    <svg width="18" height="18" viewBox="0 0 36 36" fill="#4e6535">'
        '<polygon points="18,4 34,30 2,30"/>'
        '<polygon points="18,10 30,30 6,30" fill="#6a8055"/></svg>\n'
        '    YAMAPで詳細を見る\n'
        '  </a>'
    )


def render_climbed(mt):
    mid = mt["id"]
    style = mt.get("climbedBtnStyle", "flat")
    if style == "rounded":
        btn_style = (
            "width:100%;display:flex;align-items:center;justify-content:center;gap:8px;"
            "background:white;color:#4e6535;font-weight:700;font-size:15px;padding:15px;"
            "border-radius:12px;border:2px solid #c8d4b8;margin-bottom:12px;cursor:pointer;"
            "-webkit-tap-highlight-color:transparent;"
        )
        icon_html = '    <span id="climbed-icon">🏳</span>\n'
        icon_on = "        icon.textContent='🚩';\n"
        icon_off = "        icon.textContent='🏳';\n"
        border_off = "        btn.style.borderColor='#c8d4b8';\n"
        cel_icon = '<div style="font-size:36px;margin-bottom:6px">🚩</div>'
    else:
        btn_style = (
            "width:100%;display:flex;align-items:center;justify-content:center;gap:8px;"
            "background:white;color:#4e6535;font-weight:700;font-size:15px;padding:15px;"
            "border-radius:4px;border:1.5px solid #1a1a16;margin-bottom:12px;cursor:pointer;"
            "-webkit-tap-highlight-color:transparent;"
        )
        icon_html = (
            '    <svg id="climbed-icon" width="15" height="15" viewBox="0 0 24 24" fill="none" '
            'stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
            '<path d="M4 21V4a1 1 0 0 1 1-1h11l-2 5 2 5H6"/></svg>\n'
        )
        icon_on = (
            "        icon.innerHTML='<path d=\"M4 21V4a1 1 0 0 1 1-1h11l-2 5 2 5H6\" "
            "fill=\"currentColor\"/>';\n"
        )
        icon_off = (
            "        icon.innerHTML='<path d=\"M4 21V4a1 1 0 0 1 1-1h11l-2 5 2 5H6\"/>';\n"
        )
        border_off = "        btn.style.borderColor='#1a1a16';\n"
        cel_icon = (
            '<div style="margin-bottom:6px"><svg width="32" height="32" viewBox="0 0 24 24" '
            'fill="none" stroke="white" stroke-width="2" stroke-linecap="round" '
            'stroke-linejoin="round"><path d="M4 21V4a1 1 0 0 1 1-1h11l-2 5 2 5H6"/></svg></div>'
        )
    return (
        '<!-- 登頂記録ボタン -->\n'
        f'  <button id="climbed-btn" onclick="toggleClimbed()" style="{btn_style}">\n'
        f'{icon_html}'
        '    <span id="climbed-label">登頂記録に追加</span>\n'
        '  </button>\n'
        '  <script>\n'
        '  (function(){\n'
        f"    var MTN_ID = '{mid}';\n"
        "    var CLM_KEY = 'ym_climbed';\n"
        "    function getArr(){ try{ return JSON.parse(localStorage.getItem(CLM_KEY)||'[]'); "
        "}catch(e){ return []; } }\n"
        "    function isClimbed(){ return getArr().some(function(e){ return e[0]===MTN_ID; }); }\n"
        '    function updateBtn(){\n'
        "      var btn = document.getElementById('climbed-btn');\n"
        "      var icon = document.getElementById('climbed-icon');\n"
        "      var label = document.getElementById('climbed-label');\n"
        '      if (!btn) return;\n'
        '      if (isClimbed()){\n'
        "        btn.style.background='#eaf1e0';\n"
        "        btn.style.borderColor='#4e6535';\n"
        "        btn.style.color='#2a4820';\n"
        f"{icon_on}"
        "        label.textContent='登頂済み（タップで解除）';\n"
        '      } else {\n'
        "        btn.style.background='white';\n"
        f"{border_off}"
        "        btn.style.color='#4e6535';\n"
        f"{icon_off}"
        "        label.textContent='登頂記録に追加';\n"
        '      }\n'
        '    }\n'
        '    window.toggleClimbed = function(){\n'
        '      var arr = getArr();\n'
        '      if (isClimbed()){\n'
        "        if (!confirm('登頂記録を解除しますか？')) return;\n"
        '        arr = arr.filter(function(e){ return e[0]!==MTN_ID; });\n'
        '        localStorage.setItem(CLM_KEY, JSON.stringify(arr));\n'
        '      } else {\n'
        '        // 登頂日を選んでから記録する（以前は押した日がそのまま入り、別の日に登った山を記録できなかった。2026-10-24）\n'
        '        askDate(function(day){\n'
        '          var arr2 = getArr();\n'
        "          arr2.push([MTN_ID, day, '']);\n"
        '          localStorage.setItem(CLM_KEY, JSON.stringify(arr2));\n'
        '          celebrate();\n'
        '          updateBtn();\n'
        '        });\n'
        '        return;\n'
        '      }\n'
        '      updateBtn();\n'
        '    };\n'
        '    // 日本時間の今日（toISOString は世界標準時なので、朝0〜9時に前の日になっていた）\n'
        '    function jstToday(){\n'
        '      var d = new Date(Date.now() + 9 * 3600000);\n'
        '      return d.toISOString().slice(0,10);\n'
        '    }\n'
        '    function askDate(done){\n'
        "      var t = jstToday();\n"
        "      var bg = document.createElement('div');\n"
        "      bg.style.cssText='position:fixed;inset:0;background:rgba(20,20,16,0.45);z-index:9998;display:flex;align-items:flex-end;justify-content:center;';\n"
        "      var box = document.createElement('div');\n"
        "      box.setAttribute('role','dialog');\n"
        "      box.setAttribute('aria-label','登頂日を選ぶ');\n"
        "      box.style.cssText='background:#fff;width:100%;max-width:480px;border-radius:16px 16px 0 0;padding:18px 16px calc(18px + env(safe-area-inset-bottom));box-sizing:border-box;font-family:inherit;';\n"
        "      box.innerHTML='<div style=\"font-size:15px;font-weight:800;color:#2a3520;margin-bottom:4px\">登頂日を選ぶ</div>'\n"
        "        + '<div style=\"font-size:12px;color:#7a7266;margin-bottom:10px\">登った日を選んで「記録する」を押してください。</div>'\n"
        "        + '<input type=\"date\" id=\"climbed-date\" max=\"' + t + '\" value=\"' + t + '\" style=\"width:100%;box-sizing:border-box;padding:12px;font-size:16px;border:1px solid #ddd8d0;border-radius:10px;margin-bottom:12px;\">'\n"
        "        + '<div style=\"display:flex;gap:8px\"><button type=\"button\" id=\"climbed-cancel\" style=\"flex:1;padding:13px;border-radius:10px;border:1px solid #ddd8d0;background:#fff;color:#5a5248;font-size:14px;font-weight:700\">やめる</button>'\n"
        "        + '<button type=\"button\" id=\"climbed-ok\" style=\"flex:2;padding:13px;border-radius:10px;border:none;background:#4e6535;color:#fff;font-size:14px;font-weight:800\">記録する</button></div>';\n"
        '      bg.appendChild(box);\n'
        '      document.body.appendChild(bg);\n'
        '      function close(){ if (bg.parentNode) bg.parentNode.removeChild(bg); }\n'
        "      bg.addEventListener('click', function(e){ if (e.target === bg) close(); });\n"
        "      document.getElementById('climbed-cancel').onclick = close;\n"
        "      document.getElementById('climbed-ok').onclick = function(){\n"
        "        var v = document.getElementById('climbed-date').value;\n"
        "        if (!/^\\d{4}-\\d{2}-\\d{2}$/.test(v)) { alert('登頂日を選んでください'); return; }\n"
        "        if (v > t) { alert('未来の日付は選べません'); return; }\n"
        '        close();\n'
        '        done(v);\n'
        '      };\n'
        '    }\n'
        '    function celebrate(){\n'
        '        // お祝い表示\n'
        "        var cel = document.createElement('div');\n"
        "        cel.style.cssText='position:fixed;top:50%;left:50%;transform:translate(-50%,"
        "-50%);background:rgba(20,45,15,0.92);color:white;border-radius:16px;padding:20px 32px;"
        "text-align:center;z-index:9999;font-family:sans-serif;animation:celPop .35s "
        "cubic-bezier(.34,1.56,.64,1)';\n"
        f"        cel.innerHTML='{cel_icon}"
        "<div style=\"font-size:16px;font-weight:800\">登頂記録に追加しました！</div>"
        "<div style=\"font-size:12px;margin-top:4px;opacity:0.7\">マイページで確認できます</div>';\n"
        '        document.body.appendChild(cel);\n'
        '        setTimeout(function(){ cel.remove(); }, 1800);\n'
        '    }\n'
        '    updateBtn();\n'
        '  })();\n'
        '  </script>'
    )


def render_gear(mt, gear_data):
    mid = mt["id"]
    md = gear_data.get(mid)
    name = esc(mt["name"])
    if not md:
        variants_attr = ""
    else:
        groups = {}
        order = []
        for month in sorted(md.keys(), key=int):
            items = md[month]
            key = json.dumps(items, ensure_ascii=False)
            if key not in groups:
                groups[key] = []
                order.append(key)
            groups[key].append(int(month))
        outer = {k: groups[k] for k in order}
        outer_json = json.dumps(outer, ensure_ascii=False)
        variants_attr = outer_json.replace('"', "&quot;")

    return (
        f'<div class="gear-section" id="sec-gear"><h2><svg width="16" height="16" '
        'viewBox="0 0 24 24" style="vertical-align:-3px;margin-right:4px" fill="none" '
        'stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M20 13V7a2 2 0 0 0-2-2H6a2 2 0 0 0-2 2v6"/>'
        '<path d="M4 13h16v6a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2z"/>'
        f'<path d="M9 5V3h6v2"/></svg>{name}を登るための装備</h2>'
        f'<div class="gear-cards-scroll" data-gear-mid="{mid}"{gear_closed_attrs(mt)} '
        f'data-gear-variants="{variants_attr}"></div>'
        f'{packing_link(mt)}'
        f'{GEAR_NOTE}</div>'
    )


def packing_link(mt):
    """山小屋のページ（/huts/<山ID>/）があり、その山のコース上に山小屋がある山だけ、山小屋泊の持ち物・服装のチェックリストへのリンクを出す。
    山の一覧は data/huts_stay_mountains.json（gen_huts_page.py が作る。登山口の近くの宿・別ルートの小屋だけの山は入らない。2026-11-17）"""
    mid = mt["id"]
    if not os.path.exists(os.path.join(SITE_ROOT, "huts", mid, "index.html")):
        return ""
    try:
        stay = json.load(open(os.path.join(SITE_ROOT, "data", "huts_stay_mountains.json"), encoding="utf-8"))["mountains"]
    except (OSError, ValueError, KeyError):
        stay = None
    if stay is not None and mid not in stay:
        return ""
    return (
        f'<a class="gear-packing-link" href="/huts/{mid}/#packing" '
        'style="display:block;margin:10px 0 2px;padding:11px 14px;background:#eef4e8;border:1px solid #c8d4b8;'
        'border-radius:10px;color:#2a3820;font-size:14px;font-weight:700;text-decoration:none">'
        '山小屋泊の持ち物・服装はこちら（チェックリスト） →</a>'
    )


def render_faq(mt):
    faq = faq_items(mt)
    if not faq:
        return ""
    items = "".join(
        '<div class="faq-item">\n'
        f'    <h2 class="faq-q">{esc(item["question"])}</h2>\n'
        '    <div class="faq-a">\n'
        f'      <div><p>{esc(item["answer"])}</p></div>\n'
        '    </div>\n'
        '  </div>\n'
        for item in faq
    )
    return (
        '<div class="card">\n'
        '  <h2 style="font-size:15px;font-weight:700;color:#2a3820;'
        'margin-bottom:12px;padding-bottom:8px;border-bottom:2px solid #eaf1e0;">'
        '<svg width="16" height="16" viewBox="0 0 24 24" style="vertical-align:-3px;'
        'margin-right:4px" fill="none" stroke="currentColor" stroke-width="2" '
        'stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/>'
        '<path d="M9.5 9.2a2.5 2.5 0 1 1 3.7 2.2c-.8.5-1.2 1-1.2 2"/>'
        f'<line x1="12" y1="17" x2="12" y2="17.1"/></svg>よくある質問</h2>\n{items}</div>'
    )


def render_nearby(mt, by_id):
    nearby_ids = mt.get("nearby") or []
    cards = []
    for nid in nearby_ids:
        nm = by_id.get(nid)
        if not nm:
            continue
        color = "blue" if nm.get("category") == "百名山" else "green"
        diff = nm.get("difficulty") or ""
        bg, fg = DIFF_BADGE_COLOR.get(diff, ("#edf4e8", "#3a5a3a"))
        coeff = nm.get("courseCoefficientRange") or ""
        ofuna_min = nm.get("driveOfuna")
        shinjuku_min = nm.get("driveShinjuku")
        yokohama_min = nm.get("driveYokohama")
        omiya_min = nm.get("driveOmiya")
        ofuna_s = fmt_min(ofuna_min) if ofuna_min is not None else ""
        cards.append(
            f'<a href="/mountains/{nid}/" class="rc rc-{color}">'
            f'<div class="rn">{esc(nm.get("name",""))}</div>'
            f'<div class="rb"><span class="rbd" style="background:{bg};color:{fg}">{esc(diff)}</span>'
            f'<span class="rbc">定数{esc(coeff)}</span></div>'
            f'<div class="rt" id="nearby-time-{nid}" '
            f'data-ofuna="{fmt_min(ofuna_min) if ofuna_min is not None else ""}" '
            f'data-shinjuku="{fmt_min(shinjuku_min) if shinjuku_min is not None else ""}" '
            f'data-yokohama="{fmt_min(yokohama_min) if yokohama_min is not None else ""}" '
            f'data-omiya="{fmt_min(omiya_min) if omiya_min is not None else ""}">{ofuna_s}'
            f'<span class="rs" id="nearby-label-{nid}">大船から</span></div></a>'
        )
    if not cards:
        return ""
    cards_html = "\n".join(cards)
    return (
        '<div class="rw"><p class="rh"><svg width="14" height="14" viewBox="0 0 24 24" '
        'style="vertical-align:-2px;margin-right:3px" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M3 20 L9 9 L13 15 L16 11 L21 20 Z"/></svg>近くて似た山</p>'
        f'<div class="rg">{cards_html}\n</div></div>'
    )


BANNER_END = '\n    </div>\n  </details>'


def warn_box(level, title, body, attrs=""):
    """注意のバナー（2026-11-05〜）。たたんだ状態は見出しだけ（＋期限を過ぎたら「◯年の期間は終了」の印）、
    「詳しく」で本文・リンク・駐車場からのバスを開く（スマホで画面の半分を占めていたため。運営者の指示）"""
    return (
        f'<details class="warn-banner warn-banner-{level}"{attrs}>\n'
        '    <summary class="warn-sum"><span class="warn-icon">⚠️</span>'
        f'<span class="warn-head"><span class="warn-title warn-title-{level}">{title}</span>'
        '<span class="warn-chips"></span></span><span class="warn-more">詳しく</span></summary>\n'
        '    <div class="warn-body">\n'
        f'{body}' + BANNER_END
    )


def render_alerts(mt):
    """新構造の山：「現在のアクセス注意」を出典・確認日つきで全件表示する"""
    out = []
    for a in mt.get("alerts") or []:
        level = a.get("level", "yellow")
        link = ""
        if a.get("sourceUrl"):
            link = (f'\n      <a href="{esc(a["sourceUrl"])}" target="_blank" rel="noopener" '
                    f'class="warn-link">{esc(a.get("linkText") or "公式情報")} →</a>')
        verified = f'<div class="warn-verified">最終確認：{esc(a.get("lastVerified") or "")}</div>' if a.get("lastVerified") else ""
        annual = ""
        if a.get("statusType") == "annual" and a.get("validTo"):
            annual = f' data-annual="1" data-valid-to="{esc(a["validTo"])}" data-kind="alert"'
        out.append(warn_box(level, esc(a.get("title") or ""),
                            f'      <div class="warn-text">{esc(a.get("text") or "")}</div>{link}\n'
                            f'      {verified}', annual))
    return "\n  ".join(out)


def render_car_shuttle(mt):
    """マイカー規制で駐車場からバスに乗り換える山：区間・運賃・運行期間・案内ページ（carShuttle）。規制バナーの中に入れる枠"""
    c = mt.get("carShuttle")
    if not isinstance(c, dict):
        return ""
    annual = f' data-annual="1" data-valid-to="{esc(c["validTo"])}" data-kind="shuttle"' if c.get("validTo") else ""
    rows = f'<div class="warn-shuttle-r"><b>{esc(c["route"])}</b></div>'
    rows += f'<div class="warn-shuttle-r">運賃：{esc(c["fare"])}</div>'
    if c.get("period"):
        rows += f'<div class="warn-shuttle-r">運行：{esc(c["period"])}</div>'
    if c.get("note"):
        rows += f'<div class="warn-shuttle-n">{esc(c["note"])}</div>'
    link = f'<a href="{esc(c["url"])}" target="_blank" rel="noopener" class="warn-link">{esc(c.get("linkText") or "バスの案内")} →</a>' if c.get("url") else ""
    return (f'\n      <div class="warn-shuttle"{annual}><div class="warn-shuttle-h">駐車場からのバス</div>{rows}{link}'
            f'<div class="warn-verified">最終確認：{esc(c.get("lastVerified") or "")}</div></div>')


def _with_shuttle(html, mt):
    box = render_car_shuttle(mt)
    if not box:
        return html
    if not html:
        # 注意表示の無い山は、バスの案内だけの枠を出す
        return warn_box("yellow", "マイカー規制：駐車場でバスに乗り換え", box.lstrip("\n"))
    end = BANNER_END
    i = html.find(end)                      # 最初の注意表示の本文の終わりに入れる
    return html[:i] + box + html[i:] if i >= 0 else html


def render_warn_banner(mt):
    parts = [x for x in (_with_shuttle(_render_warn_banner(mt), mt), render_suspensions(mt)) if x]
    return "\n  ".join(parts)


def _jmd(d):
    """2026-12-01 → 12月1日"""
    y, m, dd = d.split("-")
    return f"{int(m)}月{int(dd)}日"


def render_suspensions(mt):
    """点検などで乗り物が止まる期間（annualItems の kind が suspension）を、ページの上の注意のバナーで出す（2026-11-19〜。運営者の指示
    「点検運休の1か月前から表示を出したい（何日から何日はロープウェイ運休みたいな）」）。
    mountain-engine.js が、開いた日が data-show-from（始まる日の showDaysBefore 日前。決まっていなければ30日前）〜data-show-until（終わる日）の
    あいだだけ見せる（それ以外は hidden のまま）。期間のあとは自動で消える"""
    out = []
    for it in mt.get("annualItems") or []:
        if it.get("kind") != "suspension" or not (it.get("validFrom") and it.get("validTo")):
            continue
        fr = datetime.date.fromisoformat(it["validFrom"])
        show = fr - datetime.timedelta(days=int(it.get("showDaysBefore") or 30))
        same_year = it["validFrom"][:4] == it["validTo"][:4]
        rng = _jmd(it["validFrom"]) if it["validFrom"] == it["validTo"] else \
              f'{_jmd(it["validFrom"])}〜{_jmd(it["validTo"])}' if same_year else \
              f'{it["validFrom"][:4]}年{_jmd(it["validFrom"])}〜{it["validTo"][:4]}年{_jmd(it["validTo"])}'
        title = f'{rng}は{esc(it.get("label") or "運休")}'
        link = ""
        if it.get("sourceUrl"):
            link = (f'\n      <a href="{esc(it["sourceUrl"])}" target="_blank" rel="noopener" '
                    f'class="warn-link">{esc(it.get("linkText") or "公式の案内")} →</a>')
        verified = f'<div class="warn-verified">最終確認：{esc(it.get("lastVerified") or "")}</div>' if it.get("lastVerified") else ""
        attrs = f' hidden data-show-from="{show.isoformat()}" data-show-until="{esc(it["validTo"])}"'
        out.append(warn_box("yellow", title,
                            f'      <div class="warn-text">{esc(it.get("note") or "")}</div>{link}\n      {verified}', attrs))
    return "\n  ".join(out)


def _render_warn_banner(mt):
    if mt.get("dataModel") == "ssot-v1" and mt.get("alerts"):
        return render_alerts(mt)
    wb = mt.get("warnBanner")
    if not isinstance(wb, dict):
        return ""
    level = wb.get("type", "yellow")
    title = esc(wb.get("title", ""))
    text = esc(wb.get("text", ""))
    url = wb.get("url")
    link_text = esc(wb.get("linkText", ""))
    link_html = ""
    if url:
        link_html = f'\n      <a href="{esc(url)}" target="_blank" rel="noopener" class="warn-link">{link_text} →</a>'
    return warn_box(level, title, f'      <div class="warn-text">{text}</div>{link_html}')


def render_share(mt):
    mid = mt["id"]
    name = mt["name"]
    url = f"https://tozan-navi.com/mountains/{mid}/"
    line_text = f"{name}の登山情報"
    return (
        '<div class="share-section">\n'
        '    <button class="share-btn share-btn-native" onclick="shareNative()">'
        '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" '
        'style="vertical-align:middle"><polyline points="16 8 12 4 8 8"/>'
        '<line x1="12" y1="4" x2="12" y2="16"/>'
        '<path d="M8 12H5a1 1 0 0 0-1 1v7a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-7a1 1 0 0 0-1-1h-3"/>'
        '</svg> シェア</button>\n'
        '  </div>\n'
        '  <div class="share-fallback" id="share-fallback" style="display:none;">\n'
        f'    <a href="https://line.me/R/msg/text/?{esc(line_text)}%0A{esc(url)}" target="_blank" '
        "class=\"share-btn share-btn-line\" onclick=\"gtag('event','share_click',"
        "{method:'line'})\"><svg width=\"13\" height=\"13\" viewBox=\"0 0 24 24\" "
        'style="vertical-align:-2px;margin-right:4px" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M4 4h16v12H8l-4 4z"/></svg>LINE</a>\n'
        f'    <a href="https://twitter.com/intent/tweet?text={esc(line_text)}&url={esc(url)}" '
        "target=\"_blank\" class=\"share-btn share-btn-x\" onclick=\"gtag('event',"
        "'share_click',{method:'x'})\">𝕏 X</a>\n"
        '    <button class="share-btn share-btn-copy" onclick="copyUrl()">'
        '<svg width="13" height="13" viewBox="0 0 24 24" style="vertical-align:-2px;'
        'margin-right:4px" fill="none" stroke="currentColor" stroke-width="2" '
        'stroke-linecap="round" stroke-linejoin="round"><path d="M9 15 L15 9"/>'
        '<path d="M10.5 6.5l1-1a4 4 0 0 1 5.6 5.6l-1.4 1.4"/>'
        '<path d="M13.5 17.5l-1 1a4 4 0 0 1-5.6-5.6l1.4-1.4"/>'
        '</svg>URLコピー</button>\n'
        '  </div>\n'
        f'{FEEDBACK_LINK_BLOCK.rstrip(chr(10))}'
    )


def render_scripts(mt):
    mid = mt["id"]
    name = mt["name"]
    hero_min_map = {}
    for _, field, key in DEP_ORDER:
        v = mt.get(field)
        if v is not None:
            hero_min_map[key] = str(v)
    init_obj = {
        "id": mid,
        "name": name,
        "heroMinMap": hero_min_map,
        "nearbyIds": mt.get("nearby") or [],
    }
    init_json = json.dumps(init_obj, ensure_ascii=False, indent=2)
    hero_photo = ""
    if mt.get("hasHeroPhotoScript"):
        hero_photo = load_hero_photo_script().replace("__MID__", mid) + "\n"
    return (
        "<script>\n"
        f"var YM_MOUNTAIN_INIT = {init_json};\n"
        "</script>\n"
        '<script src="../../assets/js/mountain-engine.js?v=' + ASSET_VER + '"></script>\n'
        "\n\n\n"
        f"{hero_photo}"
        f"{NEARBY_STICKY_SCRIPT}"
        "\n\n"
        '<script src="../../assets/js/gear-common.js?v=' + ASSET_VER + '"></script>\n'
        + ('<script src="../../assets/js/volcano-status.js?v=' + ASSET_VER + '"></script>\n' if mt.get("volcanoCodes") else '')
        + '<script src="../../assets/js/mountain.js?v=' + ASSET_VER + '"></script>\n'
        '<script src="../../assets/js/counts-config.js?v=' + ASSET_VER + '"></script>\n'
        '<script src="../../assets/js/ym-counts.js?v=20261025a"></script>'
    )


def generate_page(mt, by_id, gear_data):
    mid = mt["id"]
    updated = esc(mt.get("mountainUpdated") or "")

    body_sections = [
        HEADER_BLOCK.rstrip("\n"),
        "<main>",
        f'  {render_bookmark_tabs(mt)}',
        # ヒーローの上の行：左にお気に入り数・登頂数（assets/js/ym-counts.js が集計先から読んで出す。枠なし。運営者の指示・2026-10-20）、右に最終更新
        f'  <div class="hero-meta-row"><div class="hero-counts" id="hero-counts" data-id="{esc(mt["id"])}" style="display:none"></div>'
        f'<div class="mountain-updated">最終更新: {updated}</div></div>',
        f'  {render_hero(mt)}',
        "",
        "  <!-- ① こんな人におすすめ -->",
        f'  {mt.get("vibesHtml","")}',
    ]
    weather = render_weather(mt)
    weather_before_intro = bool(weather) and mt.get("weatherBeforeIntro")
    if weather_before_intro:
        body_sections.append("")
        body_sections.append(f"  {weather}")
    warn = render_warn_banner(mt)
    if warn:
        body_sections.append(f"  {warn}")
    if mt.get("volcanoCodes"):
        # 噴火警戒レベル：assets/js/volcano-status.js が、気象庁のデータを読んでここに出す
        codes = ",".join(str(c) for c in mt["volcanoCodes"])
        body_sections.append(f'  <div id="volcano-status" data-codes="{esc(codes)}"></div>')
    body_sections.append('  ' + re.sub(r'>山の紹介</h2>', '>' + esc(mt["name"]) + 'の紹介</h2>', mt.get("introHtml", "")))
    body_sections.append("")
    body_sections.append(f'  {render_dl_card(mt)}')

    if weather and not weather_before_intro:
        body_sections.append("")
        body_sections.append(f"  <!-- 天気ウィジェット -->")
        body_sections.append(f"  {weather}")

    caution = mt.get("routeCautionHtml")
    if caution:
        body_sections.append("")
        body_sections.append("")
        body_sections.append(f"  {caution}")

    body_sections.append("")
    body_sections.append(f'  {render_access_tabs(mt, by_id)}')
    amenities = amenities_block(mt)
    if amenities:
        body_sections.append(f'  {amenities}')
    body_sections.append(f'  {render_season(mt)}')
    body_sections.append("")
    body_sections.append(f'  {render_routes(mt)}')
    body_sections.append("")
    yamap = render_yamap(mt)
    if yamap:
        body_sections.append(f"  {yamap}")
        body_sections.append("")
    body_sections.append(f'  {render_climbed(mt)}')
    body_sections.append(f'{render_gear(mt, gear_data)}{mt.get("relatedLinksHtml","")}')
    body_sections.append("")
    faq = render_faq(mt)
    if faq:
        body_sections.append(faq)
        body_sections.append("")
    nearby = render_nearby(mt, by_id)
    if nearby:
        body_sections.append(nearby)
    body_sections.append("")
    body_sections.append(NOTE_BLOCK.rstrip("\n"))
    body_sections.append("")
    body_sections.append(f'  {render_share(mt)}')
    body_sections.append("</main>")
    body_sections.append(FOOTER_BLOCK.rstrip("\n"))
    body_sections.append(render_scripts(mt))
    body_sections.append('<script src="/assets/js/to-top.js?v=20261025a" defer></script>')  # 一番上へ戻るボタン（2026-10-25）
    body_sections.append('<script src="/assets/js/diag-back.js?v=20261126" defer></script>')  # 診断の結果に戻る（2026-11-25）
    body_sections.append("</body>")
    body_sections.append("</html>")

    html = render_head(mt) + "\n<body>\n" + "\n".join(body_sections) + "\n"
    return html


def load_data():
    with open(DATA_PATH, encoding="utf-8") as f:
        data = json.load(f)
    with open(GEAR_DATA_PATH, encoding="utf-8") as f:
        gear_data = json.load(f)
    return data, gear_data


def generate_one(mid, by_id, gear_data, dry_run=False):
    if mid in EXCLUDED_IDS:
        raise GenError(f"{mid}: 特殊構造ページのため自動生成の対象外です（EXCLUDED_IDS）")
    mt = by_id.get(mid)
    if mt is None:
        raise GenError(f"{mid}: mountains.json に存在しません")
    html = generate_page(mt, by_id, gear_data)

    out_path = os.path.join(SITE_ROOT, "mountains", mid, "index.html")
    if dry_run:
        return html

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    tmp_path = out_path + ".tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        f.write(html)

    if os.path.exists(out_path):
        with open(out_path, encoding="utf-8") as f:
            existing = f.read()
        if existing == html:
            os.remove(tmp_path)
            return None  # unchanged

    os.replace(tmp_path, out_path)
    return html


def main():
    parser = argparse.ArgumentParser(description="mountains.json から山ページを自動生成")
    parser.add_argument("--id", help="生成する山のID（1件のみ）")
    parser.add_argument("--all", action="store_true", help="全山を生成")
    parser.add_argument("--dry-run", action="store_true", help="ファイルに書き込まず結果のみ確認")
    args = parser.parse_args()

    if not args.id and not args.all:
        parser.error("--id または --all を指定してください")

    data, gear_data = load_data()
    by_id = {m["id"]: m for m in data}

    if args.id:
        targets = [args.id]
    else:
        targets = [m["id"] for m in data if m["id"] not in EXCLUDED_IDS]
        skipped = [m["id"] for m in data if m["id"] in EXCLUDED_IDS]
        if skipped:
            print(f"スキップ（特殊構造ページ、既存HTMLを保持）: {skipped}")

    changed = 0
    unchanged = 0
    errors = []
    for mid in targets:
        try:
            result = generate_one(mid, by_id, gear_data, dry_run=args.dry_run)
            if args.dry_run:
                print(f"[dry-run] {mid}: {len(result)} chars")
            elif result is None:
                unchanged += 1
            else:
                changed += 1
                print(f"generated: {mid}")
        except GenError as e:
            errors.append(str(e))
            print(f"ERROR: {e}", file=sys.stderr)

    print(f"\n完了: 変更 {changed} / 変更なし {unchanged} / エラー {len(errors)}")

    # 山ページ生成と連動して、診断用の月別軽量装備JSON（recommend-gear/*.json）も
    # gear-data.json から再生成する（dry-runやエラー時は実行しない）。
    if not args.dry_run and not errors:
        written = gen_recommend_gear.generate()
        print(f"診断用装備JSONを更新: {len(written)} ファイル")

    if errors:
        sys.exit(1)


if __name__ == "__main__":
    main()
