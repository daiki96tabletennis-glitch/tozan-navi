"""山の「関連するまとめ」に温泉旅行のプランを追加する。"""
import json
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from gen_onsen_trip import DAY, ROOT, trip_data
from ym_icons import svg

ICON = svg('waves', size='14', cls='ym-ic', style='vertical-align:-2px;margin-right:3px')


def main():
    path = ROOT / 'data/mountains.json'
    mountains = json.loads(path.read_text(encoding='utf-8'))
    by_id = {m['id']: m for m in mountains}
    changed = []
    for trip in trip_data():
        mountain = by_id[trip['mid']]
        current = mountain['relatedLinksHtml']
        url = trip['url']
        title = f'{trip["onsen"]}に泊まって{trip["mountain"]}へ'
        link = (f'    <a href="{url}" class="related-link-item">\n'
                f'      <span class="related-link-main">{ICON}{title}</span>\n'
                '      <span class="related-link-sub">温泉旅行のついでにゆる登山</span>\n'
                '    </a>\n')
        existing = rf'^    <a href="{re.escape(url)}" class="related-link-item">.*?</a>\n'
        remaining = re.sub(existing, '', current, flags=re.M | re.S)
        updated, count = re.subn(r'^    <a href="/recommend/"', lambda m: link + m[0], remaining, flags=re.M)
        if count != 1:
            raise ValueError(f'{trip["mid"]}: 登山タイプ診断のリンク数が {count}')
        if updated != current:
            mountain['relatedLinksHtml'] = updated
            mountain['mountainUpdated'] = max(mountain.get('mountainUpdated') or '', DAY)
            changed.append(trip['mid'])
    if changed:
        path.write_text(json.dumps(mountains, ensure_ascii=False, indent=2), encoding='utf-8')
    print(' '.join(changed))


if __name__ == '__main__':
    main()
