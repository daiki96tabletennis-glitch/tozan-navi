"""榛名山の写真を3枚足す（2026-12-09。運営者の指示「21、46も使う」「自動スクロール式で。山ページにも同じの採用して」）。

温泉旅行×ゆる登山の記事（伊香保温泉×榛名山）の試作で運営者が選んだ3枚。
  1. 榛名富士の山頂から見た関東平野（2010-09-25・xe zna・CC BY-SA 3.0・Wikimedia Commons）
  2. 8月の榛名湖と榛名富士（2023-08-05・inunami・CC BY 2.0・Flickr）
  3. 11月、湖に映る榛名富士（2010-11-17・shinohal・CC BY-SA 3.0・Wikimedia Commons）
元の写真を取り直し、管理画面の「山画像を管理」と同じ長辺1600pxの WebP（品質80）にする。
何度流しても同じ結果（写真がそろっていれば足さない）。
"""
import hashlib, io, json, os, subprocess, sys, urllib.request
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
MID = 'harunasan'
UA = {'User-Agent': 'yamatch-photo-import/1.0'}
TODAY = '2026-12-09'
PHOTOS = [
    {'file': '01.webp', 'url': 'https://upload.wikimedia.org/wikipedia/commons/5/57/%E6%A6%9B%E5%90%8D%E5%B1%B1%E9%A0%82%E3%81%8B%E3%82%89%E6%9C%9B%E3%82%80%E9%96%A2%E6%9D%B1%E5%B9%B3%E9%87%8E%2C_The_Kanto_Plains_from_Mt._Haruna_-_panoramio.jpg',
     'credit': {'fileName': '榛名山頂から望む関東平野, The Kanto Plains from Mt. Haruna - panoramio.jpg', 'author': 'xe zna',
                'license': 'CC BY-SA 3.0', 'licenseUrl': 'https://creativecommons.org/licenses/by-sa/3.0',
                'commonsPageUrl': 'https://commons.wikimedia.org/wiki/File:%E6%A6%9B%E5%90%8D%E5%B1%B1%E9%A0%82%E3%81%8B%E3%82%89%E6%9C%9B%E3%82%80%E9%96%A2%E6%9D%B1%E5%B9%B3%E9%87%8E,_The_Kanto_Plains_from_Mt._Haruna_-_panoramio.jpg',
                'source': 'wikimedia_commons'}},
    {'file': '02.webp', 'url': 'https://live.staticflickr.com/65535/53472254210_59d8105f5b_b.jpg',
     'credit': {'fileName': 'haruna_20230805124422', 'author': 'inunami', 'license': 'CC BY 2.0',
                'licenseUrl': 'https://creativecommons.org/licenses/by/2.0', 'commonsPageUrl': None,
                'sourcePageUrl': 'https://www.flickr.com/photos/94693136@N05/53472254210',
                'source': 'flickr', 'sourceName': 'Flickr', 'sourceId': 'flickr:53472254210'}},
    {'file': '03.webp', 'url': 'https://commons.wikimedia.org/wiki/Special:FilePath/%E9%80%86%E3%81%95%E6%A6%9B%E5%90%8D%E5%AF%8C%E5%A3%AB_-_panoramio.jpg',
     'credit': {'fileName': '逆さ榛名富士 - panoramio.jpg', 'author': 'shinohal', 'license': 'CC BY-SA 3.0',
                'licenseUrl': 'https://creativecommons.org/licenses/by-sa/3.0',
                'commonsPageUrl': 'https://commons.wikimedia.org/wiki/File:%E9%80%86%E3%81%95%E6%A6%9B%E5%90%8D%E5%AF%8C%E5%A3%AB_-_panoramio.jpg',
                'source': 'wikimedia_commons'}},
]


def fetch(url):
    # Commons の Special:FilePath は転送があるので curl -L で取る
    return subprocess.run(['curl', '-sL', '-A', UA['User-Agent'], url], check=True, capture_output=True).stdout


def main():
    d = os.path.join(ROOT, 'images', 'mountains', MID)
    os.makedirs(d, exist_ok=True)
    credits = []
    for p in PHOTOS:
        out = os.path.join(d, p['file'])
        if not os.path.exists(out):
            im = Image.open(io.BytesIO(fetch(p['url']))).convert('RGB')
            im.thumbnail((1600, 1600))
            im.save(out, 'WEBP', quality=80)
        c = dict(p['credit'])
        c['localPath'] = '/images/mountains/%s/%s' % (MID, p['file'])
        c['contentHash'] = hashlib.sha256(open(out, 'rb').read()).hexdigest()
        c['modifications'] = '長辺1600pxのWebPに変換'
        c['licenseVerifiedAt'] = TODAY
        credits.append(c)
    paths = [c['localPath'] for c in credits]

    mp = os.path.join(ROOT, 'data', 'mountains.json')
    ms = json.load(open(mp, encoding='utf-8'))
    m = [x for x in ms if x.get('id') == MID]
    assert len(m) == 1
    m = m[0]
    changed = m.get('photos') != paths
    if changed:
        m['photos'] = paths
        m['mountainUpdated'] = TODAY
        json.dump(ms, open(mp, 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
    cp = os.path.join(ROOT, 'data', 'image-credits.json')
    cr = json.load(open(cp, encoding='utf-8'))
    if cr.get(MID) != credits:
        cr[MID] = credits
        json.dump(cr, open(cp, 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
        changed = True
    print('changed' if changed else 'no change', paths)


if __name__ == '__main__':
    main()
