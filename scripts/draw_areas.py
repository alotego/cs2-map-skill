#!/usr/bin/env python3
"""Draw the areas found by check_paper.py. Needs numpy, scipy, pillow.

  draw_areas.py problems.json ROADS.tsv OUT.png --osm OSM.json [--pick 1,2,3] [--radius 280]     close-ups: the map | OpenStreetMap
  draw_areas.py problems.json ROADS.tsv OUT.png --heightmap PNG [--pick 1,2,3]                   numbered overview for the user

Close-ups: roads in true width with height in metres, arrows for one-way; to the right reality, number = level (bridge 1, tunnel -1)."""
import argparse, json
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from netfile import HALF_MAP, Net, is_highway, is_oneway, is_rail, is_ramp, load_osm, osm_level, use_widths

ap = argparse.ArgumentParser(); ap.add_argument('problems'); ap.add_argument('roads'); ap.add_argument('out')
for o in ('--osm', '--heightmap', '--pick', '--widths'): ap.add_argument(o)
ap.add_argument('--radius', type=float, default=280); A = ap.parse_args()
if bool(A.osm) == bool(A.heightmap): raise SystemExit('ERROR give --osm for close-ups or --heightmap for the overview')
if A.widths: use_widths(A.widths)
P = json.loads(Path(A.problems).read_text(encoding='utf-8')); areas = P['areas']; serious = [i + 1 for i, s in enumerate(areas) if any(h in P['must'] for h in s['hits'])]; N = Net(A.roads); Q = N.Q
pick = [int(v) for v in A.pick.split(',')] if A.pick else list(range(1, min(len(areas), 6) + 1)) if A.osm else sorted({*serious, *range(1, min(len(areas), 30) + 1)})
if not pick or max(pick) > len(areas) or min(pick) < 1: raise SystemExit(f'ERROR there are {len(areas)} areas')


def font(size):
    try: return ImageFont.truetype('arial.ttf', size)
    except OSError: return ImageFont.load_default(size)


color = lambda p: (0, 0, 0) if is_rail(p) else (150, 60, 190) if is_ramp(p) else (200, 30, 40) if is_highway(p) else (225, 140, 30)
if A.heightmap:
    Image.MAX_IMAGE_PIXELS = None; W = 1800; T = np.asarray(Image.open(A.heightmap)).astype(float); T = T[::2, ::2]; g0, g1 = np.gradient(T); shade = np.clip(170 - (g0 + g1) * 1.2, 90, 235).astype(np.uint8)
    im = Image.fromarray(shade).resize((W, W)).convert('RGB'); d = ImageDraw.Draw(im); px = lambda p: [((x + HALF_MAP) / (2 * HALF_MAP) * W, (HALF_MAP - z) / (2 * HALF_MAP) * W) for x, z in p]
    for i in range(N.n): d.line(px(Q[i][::4, [0, 2]]), fill=color(N.pre[i]), width=3)
    for n in pick:
        s = areas[n - 1]; x, y = px([(s['x'], s['z'])])[0]; c = (190, 0, 30) if n in serious else (30, 60, 170); lx, ly = min(max(x + 34, 20), W - 20), min(max(y - 30, 20), W - 20)
        d.ellipse([x - 20, y - 20, x + 20, y + 20], outline=c, width=4); d.ellipse([lx - 17, ly - 17, lx + 17, ly + 17], fill=c); d.text((lx, ly), str(n), fill='white', font=font(19), anchor='mm')
    im.save(A.out); print(A.out, '(red: something that must be fixed or told, blue: worth a look)'); raise SystemExit
W, R = 560, A.radius; k = W / (2 * R); real = [(p, t) for p, t, _ in load_osm(A.osm) if t.get('railway') == 'rail' or t.get('highway', '').replace('_link', '') in ('motorway', 'trunk', 'primary', 'secondary', 'tertiary')]
sheet = Image.new('RGB', ((2 * W + 20) * min(2, len(pick)), (W + 34) * ((len(pick) + 1) // 2)), 'white'); D = ImageDraw.Draw(sheet)
for m, n in enumerate(pick):
    s = areas[n - 1]; c = np.array([s['x'], s['z']]); left, right = (Image.new('RGB', (W, W), (225, 235, 215)) for _ in 'ab'); px = lambda p: [((x - c[0] + R) * k, (c[1] + R - z) * k) for x, z in p]; d = ImageDraw.Draw(left)
    for j in np.argsort(Q[:, 20, 1]):
        q = Q[j][::2, [0, 2]]; w = N.w[j] * k
        if np.abs(q - c).max(1).min() > R: continue
        d.line(px(q), fill=(50, 50, 50), width=max(2, int(w)), joint='curve'); d.line(px(q), fill=color(N.pre[j]), width=max(1, int(w) - 3), joint='curve')
        if is_oneway(N.pre[j]):
            a, b = np.array(px(q[[9, 12]])); v = (b - a) / (np.hypot(*(b - a)) + 1e-6) * 7; o = np.array([-v[1], v[0]]) * .7; d.polygon([tuple(b + v), tuple(b + o), tuple(b - o)], fill='white')
        d.text(px(q[[10]])[0], f'{Q[j, 20, 1]:.0f}', fill='black', font=font(13))
    d = ImageDraw.Draw(right)
    for p, t in sorted(real, key=lambda r: osm_level(r[1])):
        if np.abs(p - c).max(1).min() > R + 100: continue
        h = t.get('highway', ''); l = osm_level(t); d.line(px(p), fill=(0, 0, 0) if not h else (150, 60, 190) if h.endswith('_link') else (200, 30, 40) if h == 'motorway' else (225, 140, 30) if h in ('trunk', 'primary') else (150, 150, 150), width=4 if h in ('motorway', 'trunk', 'primary') else 2)
        if l: d.text(px([p[len(p) // 2]])[0], str(l), fill='black', font=font(15))
    x, y = m % 2 * (2 * W + 20), m // 2 * (W + 34); D.text((x + 4, y + 6), f"{n}. ({s['x']}, {s['z']}) {', '.join(s['names'][:2])}   the map | OpenStreetMap", fill='black', font=font(17)); sheet.paste(left, (x, y + 30)); sheet.paste(right, (x + W + 4, y + 30))
sheet.save(A.out); print(A.out)
