#!/usr/bin/env python3
"""サウナシュランの記事の地図の下絵（data/sauna_map/<施設>.json・all.json）を作る（2027-01-02。運営者の指示「地図も余計な線が混ざってない見やすいものが良い」）
国土地理院のベクトルタイル（experimental_bvmap）から、海・湖、高速道路、国道、鉄道、市町村の名前だけを取り出す（等高線・細い道・細い川は入れない）。
  python3 scripts/build_sauna_map.py      施設・山・地図ボタンの行き先を足したり変えたりしたら流す
タイルの読み取りは .claude/prototypes/mountain3d/mvt.py"""
import concurrent.futures as cf
import gzip
import json
import math
import os
import sys
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, 'scripts'), os.path.join(ROOT, '.claude', 'prototypes', 'mountain3d')]
from mvt import decode  # noqa: E402
import gen_sauna_article as G  # noqa: E402

PREF = {'東京': (35.70, 139.50), '神奈川': (35.43, 139.33), '千葉': (35.52, 140.25), '埼玉': (36.00, 139.30), '山梨': (35.63, 138.62),
        '長野': (36.20, 138.05), '静岡': (35.02, 138.40), '群馬': (36.52, 138.98), '栃木': (36.68, 139.80), '茨城': (36.25, 140.25), '新潟': (37.12, 138.75)}


def tile(z, x, y):
    for _ in range(3):
        try:
            b = urllib.request.urlopen('https://cyberjapandata.gsi.go.jp/xyz/experimental_bvmap/%d/%d/%d.pbf' % (z, x, y), timeout=60).read()
            return decode(gzip.decompress(b) if b[:2] == b'\x1f\x8b' else b)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return {}
        except OSError:
            pass
    raise SystemExit('タイルを読めない %d/%d/%d' % (z, x, y))


def dist(p, a, b, k):
    ax, ay, bx, by, px, py = a[1] * k, a[0], b[1] * k, b[0], p[1] * k, p[0]
    L = math.hypot(bx - ax, by - ay)
    return (abs((bx - ax) * (ay - py) - (ax - px) * (by - ay)) / L if L > 1e-9 else math.hypot(px - ax, py - ay)) * 111320


def thin(P, t):
    keep, st, k = {0, len(P) - 1}, [(0, len(P) - 1)], math.cos(math.radians(P[0][0]))
    while st:
        a, b = st.pop()
        m, mi = 0, 0
        for i in range(a + 1, b):
            q = dist(P[i], P[a], P[b], k)
            if q > m:
                m, mi = q, i
        if m > t:
            keep.add(mi)
            st += [(a, mi), (mi, b)]
    return [P[i] for i in sorted(keep)]


def join(S):
    """端が同じ線をつなぐ（短い線のままだと間引けない）"""
    S = [list(s) for s in S if len(s) > 1]
    key = lambda p: (round(p[0], 5), round(p[1], 5))
    ends, used, out = {}, set(), []
    for i, s in enumerate(S):
        for p in (s[0], s[-1]):
            ends.setdefault(key(p), []).append(i)
    for i, s in enumerate(S):
        if i in used:
            continue
        used.add(i)
        for side in (1, 0):
            while True:
                e = key(s[-1] if side else s[0])
                n = [j for j in ends.get(e, []) if j not in used]
                if not n or len(ends[e]) != 2:
                    break
                used.add(n[0])
                t = S[n[0]] if key(S[n[0]][0]) == e else S[n[0]][::-1]
                s = s + t[1:] if side else t[::-1][:-1] + s
        out.append(s)
    return out


def area(r):
    return abs(sum(a[1] * b[0] - b[1] * a[0] for a, b in zip(r, r[1:] + r[:1]))) / 2 * 111320 ** 2 * math.cos(math.radians(r[0][0]))


def perim(r):
    k = math.cos(math.radians(r[0][0]))
    return sum(math.hypot(a[0] - b[0], (a[1] - b[1]) * k) for a, b in zip(r, r[1:] + r[:1])) * 111320


def base(pts, z, tol, nd, local=False, wide=False):
    la0, la1, lo0, lo1 = min(p[0] for p in pts), max(p[0] for p in pts), min(p[1] for p in pts), max(p[1] for p in pts)
    la, lo = (la0 + la1) / 2, (lo0 + lo1) / 2
    k = math.cos(math.radians(la))
    h = max((la1 - la0) / 2, (lo1 - lo0) / 2 * k, .018) * (1.35 if wide else 1.9)
    w = h * 3.2 / k
    B = [la - h, lo - w, la + h, lo + w]
    n = 2 ** z
    fx = lambda o: (o + 180) / 360 * n
    fy = lambda a: (1 - math.asinh(math.tan(math.radians(a))) / math.pi) / 2 * n
    ts = [(x, y) for x in range(int(fx(B[1])), int(fx(B[3])) + 1) for y in range(int(fy(B[2])), int(fy(B[0])) + 1)]
    with cf.ThreadPoolExecutor(6) as ex:
        V = list(ex.map(lambda t: tile(z, *t), ts))
    L = {'w': [], 'm': [], 'n': [], 'p': [], 'r': [], 't': []}
    lines = {'m': [], 'n': [], 'p': [], 'r': []}
    hit = lambda s: any(B[0] <= p[0] <= B[2] and B[1] <= p[1] <= B[3] for p in s)
    rnd = lambda s: [[round(p[0], nd), round(p[1], nd)] for p in s]
    seen = set()
    for (x, y), v in zip(ts, V):
        C = lambda P: [(math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * (y + b) / n)))), (x + a) / n * 360 - 180) for a, b in P]
        if not any(v.get(q) for q in ('road', 'contour', 'railway', 'landforma')):      # 陸のものが何も無いタイルは沖の海
            L['w'].append([rnd(C([(0, 0), (1, 0), (1, 1), (0, 1)]))])
        for _, pr, g in v.get('waterarea', []):
            R = [C(r) for r in g if len(r) > 3]
            if not R:
                continue
            a = max(area(r) for r in R)
            big = max(R, key=area)
            if a < (3e6 if wide else 1.5e5) or (a < 4e7 and 4 * math.pi * a / perim(big) ** 2 < .05) or not (hit(big) or a > 5e7):
                continue
            q = [rnd(thin(r[:len(r) // 2 + 1], tol)[:-1] + thin(r[len(r) // 2:], tol)) for r in R if area(r) > tol * tol * 30]
            L['w'].append([r for r in q if len(r) > 3])
        for _, pr, g in v.get('road', []):
            c = 'm' if pr.get('rdCtg') in (3, 6) or pr.get('motorway') == 1 else 'n' if pr.get('rdCtg') == 0 and not wide else 'p' if pr.get('rdCtg') == 1 and local else None
            if c:
                lines[c] += [C(s) for s in g]
        if not wide:
            for _, pr, g in v.get('railway', []):
                if pr.get('railState') in (0, 100) and str(pr.get('rtCode1')) != '40206800149':      # 40206800149 はスキー場のリフト
                    lines['r'] += [C(s) for s in g]
            for _, pr, g in v.get('label', []):
                t = pr.get('knj') or ''
                if pr.get('annoCtg') == 110 and t not in seen and len(t) > 1:
                    p = C(g[0][:1])[0]
                    if hit([p]):
                        seen.add(t)
                        L['t'].append([t] + rnd([p])[0])
    if wide:
        L['t'] = [[t, a, b] for t, (a, b) in PREF.items()]
    for c, S in lines.items():
        for s in join(S):
            if hit(s) and perim(s + s[::-1]) / 2 > tol * 6:
                L[c].append(rnd(thin(s, tol)))
    L['b'] = [round(q, 4) for q in B]
    return L


def main():
    D = json.load(open(os.path.join(ROOT, 'data', 'saunachelin_hiking.json'), encoding='utf-8'))
    M = {m['id']: m for m in json.load(open(os.path.join(ROOT, 'data', 'mountains.json'), encoding='utf-8'))}
    out, every = {}, []
    for s in D['saunas']:
        P = [(s['lat'], s['lng'])] + [(x['lat'], x['lng']) if x.get('lat') else G.gm(M[x['id']]) for x in s['mountains']]
        every += P
        span = max(max(p[i] for p in P) - min(p[i] for p in P) for i in (0, 1))
        out[s['key']] = base(P, 11, 30 if span > .1 else 15, 4, local=span < .02)
    out['all'] = base(every, 8, 350, 3, wide=True)
    d = os.path.join(ROOT, 'data', 'sauna_map')
    os.makedirs(d, exist_ok=True)
    for k, v in out.items():
        json.dump(v, open(os.path.join(d, k + '.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    print({k: len(json.dumps(v, separators=(',', ':'))) // 1000 for k, v in out.items()}, 'KB')


if __name__ == '__main__':
    main()
