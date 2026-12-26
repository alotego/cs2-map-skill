#!/usr/bin/env python3
"""Turn centre lines into bezier pieces for the mod command `net`.

  roads.py LINES.json HEIGHTMAP.png OUT.tsv [--height-scale 4096]

LINES.json: {"name": {"prefab": "Small Road", "label": "Main Street", "points": [[x, y, z], ...]}, ...}
x east, z north, y = road surface height in metres. Points on x or z = +-7168 become outside connections.
Lines that start or end within 1 m of each other share a node; an end within 2.5 m of another line is joined to it (T-junction). Two lines that cross within 3 m of height get a
common node (a level crossing for rail + road); with more height between them they stay grade separated.
Where the surface is > 4.2 m above the ground a bridge is made. Writes OUT_names.tsv for the mod command `roadnames`.
The game puts a pillar at every joint between two bridge pieces: joints are moved so that none stands in a road or track below.
Shape the ground to the lines (heightmap) first: this only lays the net. Then run check_paper.py on OUT.tsv."""
import argparse, json
from pathlib import Path
import numpy as np
from PIL import Image
from scipy.interpolate import CubicSpline
from scipy.ndimage import map_coordinates
from scipy.spatial import cKDTree
from netfile import use_widths, width

ap = argparse.ArgumentParser(); ap.add_argument('lines'); ap.add_argument('heightmap'); ap.add_argument('out'); ap.add_argument('--height-scale', type=float, default=4096); ap.add_argument('--widths', help='prefabs.tsv from the game')
A = ap.parse_args(); H = 7168.0; Image.MAX_IMAGE_PIXELS = None
if A.widths: use_widths(A.widths)
T = np.asarray(Image.open(A.heightmap)).astype(float) / 65535 * A.height_scale; PX = 2 * H / T.shape[0]
ground = lambda p: map_coordinates(T, [(H - p[:, 1]) / PX - .5, (p[:, 0] + H) / PX - .5], order=1, mode='nearest')


class Line:
    def __init__(s, d):
        p = np.array(d['points'], float); keep = np.r_[True, np.hypot(*np.diff(p[:, [0, 2]], axis=0).T) > .01]; p = p[keep]
        if len(p) < 2: raise SystemExit('ERROR a line needs at least two points')
        s.prefab, s.label = d['prefab'], d.get('label', ''); s.s = np.r_[0, np.cumsum(np.hypot(*np.diff(p[:, [0, 2]], axis=0).T))]
        s.f = CubicSpline(s.s, p) if len(p) > 2 else (lambda t, a=p[0], b=p[1], l=s.s[-1]: a + (b - a) * np.asarray(t, float)[..., None] / l)
        s.d = s.f.derivative() if len(p) > 2 else (lambda t, v=(p[1] - p[0]) / s.s[-1]: v)
        s.len = s.s[-1]; s.q = np.linspace(0, s.len, max(2, int(s.len) + 1)); s.pq = s.f(s.q); s.nodes = {0.0: p[0].copy(), float(s.len): p[-1].copy()}

    def node(s, at, p):
        at = min(s.nodes, key=lambda t: abs(t - at)) if min(abs(t - at) for t in s.nodes) < 8 else float(at)
        s.nodes[at] = np.array(p, float)


L = {k: Line(v) for k, v in json.load(open(A.lines, encoding='utf-8')).items()}; names = list(L)
ends = [(k, t) for k in names for t in (0.0, float(L[k].len))]
for i, (a, s) in enumerate(ends):
    for b, t in ends[:i]:
        if np.hypot(*(L[a].nodes[s] - L[b].nodes[t])[[0, 2]]) < 1: L[a].nodes[s] = L[b].nodes[t].copy()

for a, s in ends:                       # T-junctions: a line that ends on the middle of another one
    for b in names:
        p = L[a].nodes[s]; d = np.hypot(L[b].pq[:, 0] - p[0], L[b].pq[:, 2] - p[2]); j = int(d.argmin()); t = float(L[b].q[j])
        if a == b or d[j] > 30 or min(t, L[b].len - t) < 1: continue
        if d[j] > 2.5: print(f'WARNING {a} ends {d[j]:.1f} m from {b} at ({p[0]:.0f},{p[2]:.0f}): not joined; move the end onto the line if they should meet'); continue
        dy = p[1] - L[b].pq[j, 1]
        if abs(dy) >= 3: print(f'WARNING {a} ends over or under {b} at ({p[0]:.0f},{p[2]:.0f}), dy {dy:.1f}: not joined'); continue
        L[b].node(t, L[b].f(t)); near = min(L[b].nodes, key=lambda v: abs(v - t)); L[a].nodes[s] = L[b].nodes[near].copy(); print(f'joined     {a} onto {b} ({p[0]:.0f},{p[2]:.0f}) dy {dy:.1f}')

    m = np.abs(L[a].nodes[s][[0, 2]]).max()
    if .01 < abs(m - H) < 25: print(f'WARNING {a} ends {H - m:.1f} m from the map edge: no outside connection unless x or z is exactly +-7168')


def crossings(a, b):
    ia, ib = (np.unique(np.r_[np.arange(0, len(l.q), 4), len(l.q) - 1]) for l in (a, b)); P, Q = a.pq[ia][:, [0, 2]], b.pq[ib][:, [0, 2]]; r = np.diff(P, axis=0); q = np.diff(Q, axis=0); out = []
    for i in range(len(r)):
        den = r[i, 0] * q[:, 1] - r[i, 1] * q[:, 0]; w = Q[:-1] - P[i]
        with np.errstate(divide='ignore', invalid='ignore'):
            t = (w[:, 0] * q[:, 1] - w[:, 1] * q[:, 0]) / den; u = (w[:, 0] * r[i, 1] - w[:, 1] * r[i, 0]) / den
        out += [(a.q[ia][i] + t[j] * np.diff(a.q[ia])[i], b.q[ib][j] + u[j] * np.diff(b.q[ib])[j]) for j in np.where((t >= 0) & (t < 1) & (u >= 0) & (u < 1))[0]]
    return out


for i, a in enumerate(names):
    for b in names[:i]:
        for s, t in crossings(L[a], L[b]):
            p, q = L[a].f(s), L[b].f(t); dy = p[1] - q[1]
            if min(s, L[a].len - s) < 8 or min(t, L[b].len - t) < 8: continue            # ends are joined above
            if abs(dy) < 3:
                m = (p + q) / 2; L[a].node(s, m); L[b].node(t, m); print(f'same level {a} x {b} ({m[0]:.0f},{m[2]:.0f}) dy {dy:.1f}')
            else: print(f'separated  {a} x {b} ({p[0]:.0f},{p[2]:.0f}) dy {dy:.1f}' + ('  TOO LOW, aim for 8 m or more' if abs(dy) < 8 else ''))


def bridges(l):
    d = l.pq[:, 1] - ground(l.pq[:, [0, 2]]); out = []; i = 0
    while i < len(d):
        if d[i] > 4.2:
            a = b = i
            while a > 0 and d[a] > 1.6: a -= 1
            while b < len(d) - 1 and d[b] > 1.6: b += 1
            if out and a - out[-1][1] < 25: a = out.pop()[0]
            out.append((max(0, a - 8), min(l.len, b + 8))); i = b
        i += 1
    return out


def bez(l, a, b, p, q):
    h = (b - a) / 3; return np.array([p, p + l.d(a) * h, q - l.d(b) * h, q])


def curve(B, n=25):
    t = np.linspace(0, 1, n)[:, None]; return (1 - t) ** 3 * B[0] + 3 * t * (1 - t) ** 2 * B[1] + 3 * t * t * (1 - t) * B[2] + t ** 3 * B[3]


def ok(l, a, b, side=.8, up=.45):
    q = curve(bez(l, a, b, l.f(a), l.f(b))); r = l.f(np.linspace(a, b, 300)); d = np.hypot(q[:, None, 0] - r[None, :, 0], q[:, None, 2] - r[None, :, 2]); j = d.argmin(1)
    return d.min(1).max() < side and np.abs(q[:, 1] - r[j, 1]).max() < up


TREE = {k: cKDTree(l.pq[:, [0, 2]]) for k, l in L.items()}


def blocked(k, s, room=3.0):
    """Would a pillar at s on line k stand in a road or track at least 4 m below?"""
    p = L[k].f(s)
    for j, l in L.items():
        if j == k: continue
        d, i = TREE[j].query(p[[0, 2]])
        if d < width(l.prefab) / 2 + room and p[1] - l.pq[i, 1] > 4: return True
    return False


def spans(k, s0, s1, inside):
    """Fewest pieces between s0 and s1 with every joint on the bridge clear of roads below. Follows the line less exactly if it must."""
    l = L[k]; c = np.linspace(s0, s1, max(2, int((s1 - s0) / 3) + 1)); free = [i in (0, len(c) - 1) or not (inside(x) and blocked(k, x)) for i, x in enumerate(c)]
    for side, up in ((.8, .45), (1.5, .7), (2.5, 1.0)):
        best = {0: (0, None)}
        for j in range(1, len(c)):
            if not free[j]: continue
            opt = [(best[i][0] + 1 + ((c[j] - c[i]) / 150) ** 2 * .3, i) for i in best if 18 <= c[j] - c[i] <= 150 and ok(l, c[i], c[j], side, up)]
            if opt: best[j] = min(opt)
        if len(c) - 1 in best:
            out = [len(c) - 1]
            while best[out[-1]][1] is not None: out.append(best[out[-1]][1])
            return c[out[::-1]], side
    return None, None


rows, labels = [], []
for k, l in L.items():
    br = bridges(l); steep = 0
    for a, b in br:
        for s in (a, b):
            if min(abs(s - t) for t in l.nodes) > 12: l.nodes[float(s)] = l.f(s)
        print(f'bridge {k} {b - a:.0f} m at ({l.f((a + b) / 2)[0]:.0f},{l.f((a + b) / 2)[2]:.0f})')
    S = sorted(l.nodes); n0 = len(rows)
    for s0, s1 in zip(S[:-1], S[1:]):
        n = 1
        while (s1 - s0) / n > 150 or not all(ok(l, u, v) for u, v in zip(np.linspace(s0, s1, n + 1)[:-1], np.linspace(s0, s1, n + 1)[1:])):
            if n > 1 and (s1 - s0) / (n + 1) < 18: break
            n += 1
        g = np.linspace(s0, s1, n + 1); raised = lambda s: any(a + 13 < s < b - 13 for a, b in br); mid = l.f((s0 + s1) / 2)
        if any(raised(x) and blocked(k, x) for x in g[1:-1]):
            h, side = spans(k, s0, s1, raised)
            if h is None: print(f'WARNING pillar in a road under {k} near ({mid[0]:.0f},{mid[2]:.0f}): no free joints; move the line or shorten the bridge')
            else: print(f'joints moved {k} ({mid[0]:.0f},{mid[2]:.0f}): {len(g) - 1} -> {len(h) - 1} pieces, longest {np.diff(h).max():.0f} m, off the line by at most {side} m'); g = h
        for x in (s0, s1):
            if raised(x) and blocked(k, x): print(f'WARNING pillar in a road under {k} at ({l.f(x)[0]:.0f},{l.f(x)[2]:.0f}): fixed node above a road')
        for u, v in zip(g[:-1], g[1:]):
            B = bez(l, u, v, l.nodes.get(float(u), l.f(u)), l.nodes.get(float(v), l.f(v))); m = (u + v) / 2
            up = lambda s: max(8.5, float(l.f(s)[1] - ground(l.f(s)[None, [0, 2]])[0])); inner = raised
            e = (up(u) if inner(u) else 0, up(m) if any(a - 1 <= m <= b + 1 for a, b in br) else 0, up(v) if inner(v) else 0)
            rows.append('\t'.join([l.prefab] + [f'{x:.3f}' for x in B.ravel()] + [f'{x:.2f}' for x in e])); c = curve(B); steep = max(steep, np.abs(np.gradient(c[:, 1], (v - u) / 24)).max())
            if l.label: labels.append(f'{c[12][0]:.1f}\t{c[12][2]:.1f}\t{v - u:.0f}\t{l.label}')
    print(f'{k}: {l.len:.0f} m, {len(rows) - n0} pieces, max slope {steep * 100:.1f} %')
Path(A.out).write_text('\n'.join(rows) + '\n', encoding='utf-8', newline='\n')
o = Path(A.out); o.with_name(o.stem + '_names.tsv').write_text(''.join(x + '\n' for x in labels), encoding='utf-8', newline='\n'); print(len(rows), 'pieces ->', o)
