"""温泉・サウナの施設の3D（360度で見回す画面）を記事に差し込む部品（2027-01-01。運営者の指示）
data/spa3d/<施設のkey>.json がある施設だけ出す。画像は /images/spa3d/<key>/、画面は assets/js/spa3d.js・assets/css/spa3d.css。
3Dの作り直しは .claude/prototypes/spa3d/（Blender）。"""
import html
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VER = '20270101'
CSS = '<link rel="stylesheet" href="/assets/css/spa3d.css?v=%s">' % VER
JS = '<script src="/assets/js/spa3d.js?v=%s" defer></script>' % VER


def block(key):
    p = os.path.join(ROOT, 'data', 'spa3d', key + '.json')
    if not os.path.exists(p):
        return ''
    d = json.load(open(p, encoding='utf-8'))
    for src in [d['poster']] + [s['src'] for s in d['scenes']]:
        if not os.path.exists(ROOT + src.split('?')[0]):
            raise SystemExit('3Dの画像が無い: ' + src)
    return ('<div class="spa3d" data-spa3d="/data/spa3d/%s.json?v=%s"><button class="s3-open" type="button">'
            '<img class="s3-poster" src="%s" width="1200" height="800" loading="lazy" alt="%s"><span>3Dで中を見る</span></button></div>\n'
            '    <p class="s3-note">公開されている写真を参考に Yamatch が作ったイメージの3Dで、施設の公式のものではありません。大きさ・配置・小物は目安で、実物と違うところがあります。</p>\n    ') % (
                key, VER, d['poster'], html.escape(d['alt'], quote=True))
