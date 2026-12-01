"""温泉・サウナ・冬の絶景の3記事の検索対策（2026-11-26。運営者の指示「サウナ記事・温泉記事・冬絶景記事が見られてない。SEO改善できる？」→「3つとも進めて」「他のコンテンツの見やすさも考慮して」）

調べた数字（Search Console 11/1〜11/25：温泉108回・サウナシュラン46回・冬の絶景83回の表示）と検索の候補は .claude/seo_2026_11_25/articles_3.json・suggest_articles.json。
1. 山ページ：よくある質問に「◯◯の下山後に寄れる温泉は？」（mountain_amenities.json の温泉がある山）と「◯◯は冬に行ける？冬の行き方と装備は？」（冬の絶景の6山）を、
   gen_mountain_pages.py の extra_faq がデータから作る（新しい欄は作らない）。閉じた欄の見出しも「◯◯の下山後の日帰り温泉」にした
2. 3記事の題名・説明文・見出し（gen_onsen_article.py・gen_sauna_article.py・gen_winter_specials.py。前の題名は各スクリプトの説明に）と、山ページの「関連するまとめ」の文（add_*_links の3本）
3. 冬でも登れる山7選・ダイヤモンド富士の記事の「選び方」の欄の下に、3記事への1行の入口
このスクリプトは、記事一覧の alt、更新日（mountainUpdated）とサイトマップの日付を合わせる。何度流しても同じ結果。
このあと gen_mountain_pages.py --all → check_pages.py
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import gen_mountain_pages as G  # noqa: E402

DAY = '2026-11-26'
ALT = [('サウナシュラン受賞サウナに寄れる山（登山口から車30分以内・日帰り）', '登山とサウナ｜サウナシュラン受賞サウナに寄れる山（関東・長野・日帰り）'),
       ('登山のあとの温泉・サウナが最高な山12選（関東発・日帰り）', '日帰り登山と温泉【関東】下山後に寄れる温泉がある山12選'),
       ('冬の絶景が見られる山【関東発】樹氷・霧氷・雪原と冬の行き方', '樹氷・霧氷が見られる山【関東発】冬の絶景と行き方・装備')]
ARTS = ['hiking-onsen-sauna', 'saunachelin-hiking', 'winter-views', 'winter-no-crampons', 'diamond-fuji']


def main():
    p = os.path.join(ROOT, 'articles', 'index.html')
    s = open(p, encoding='utf-8').read()
    for a, b in ALT:
        s = s.replace('alt="%s"' % a, 'alt="%s"' % b)
    open(p, 'w', encoding='utf-8').write(s)
    mp = os.path.join(ROOT, 'data', 'mountains.json')
    M = json.load(open(mp, encoding='utf-8'))
    ids = []
    for m in M:
        if G.extra_faq(m) and (m.get('mountainUpdated') or '') < DAY:
            m['mountainUpdated'] = DAY
        if m.get('mountainUpdated') == DAY:
            ids.append(m['id'])
    json.dump(M, open(mp, 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
    sp = os.path.join(ROOT, 'sitemap.xml')
    sm = open(sp, encoding='utf-8').read()
    n = 0
    for path in ['/mountains/%s/' % i for i in ids] + ['/articles/%s/' % a for a in ARTS]:
        sm, k = re.subn(r'(<loc>https://tozan-navi\.com%s</loc>\s*<lastmod>)[0-9-]+' % re.escape(path), r'\g<1>' + DAY, sm)
        n += k
    open(sp, 'w', encoding='utf-8').write(sm)
    print('山', len(ids), 'サイトマップ', n)


if __name__ == '__main__':
    main()
