#!/usr/bin/env python3
"""Does every river begin and end somewhere? Run it on paper, before digging. Needs numpy, scipy, pillow.

  check_rivers.py RIVERS.json OSM.json [--heightmap PNG] [--springs NAME,NAME] [--near 40]

RIVERS.json: {"name": [[x, z], ...]} in game metres, listed downstream: the lines you are going to dig.
OSM.json: from fetch_osm.py, same centre and extent as the map.
A river must begin and end at the map edge, a lake, the sea or another river. --springs names those that begin in open ground on purpose.
For the others the script follows OpenStreetMap upstream through shared points, never by name: the next piece may be spelled differently or have
no name. With --heightmap it also prints how deep the way from there would have to be cut. Exits with 1 if a river begins or ends nowhere.
The lakes are OpenStreetMap's. Whether you dug them, and gave them a source, the script cannot know."""
import argparse, json, sys
from collections import defaultdict
from pathlib import Path
import numpy as np
from scipy.spatial import cKDTree
from netfile import HALF_MAP

EDGE = 150              # the game drains a strip of about 140 m along the edge
FLOWING = ('river', 'stream', 'canal', 'ditch', 'drain', 'rapids', 'lock')


def dense(p, step=10):
    p = np.asarray(p, float); n = np.maximum(1, np.ceil(np.hypot(*np.diff(p, axis=0).T) / step).astype(int))
    return np.vstack([a + (b - a) * np.arange(k)[:, None] / k for a, b, k in zip(p[:-1], p[1:], n)] + [p[-1:]])


def rings(parts):
    """Join the open pieces of a shoreline end to end."""
    parts = [list(map(tuple, p)) for p in parts]; out = []
    while parts:
        r = parts.pop()
        while r[0] != r[-1]:
            i = next((i for i, p in enumerate(parts) if r[-1] in (p[0], p[-1])), None)
            if i is None: break
            p = parts.pop(i); r += (p if p[0] == r[-1] else p[::-1])[1:]
        out.append(np.array(r))
    return out


def inside(p, r):
    x, z = r[:, 0], r[:, 1]; x2, z2 = np.roll(x, 1), np.roll(z, 1); m = (z > p[1]) != (z2 > p[1])
    return bool((p[0] < (x2 - x)[m] * (p[1] - z[m]) / (z2 - z)[m] + x[m]).sum() % 2)


class Water:
    """Lakes and coastline. The drawn area of a river is left out: every river begins in its own, which would hide the fault.
    The tag alone does not tell: a wide piece of river may be tagged water=lake. So a narrow area counts as river if it is long, or shares its name with a waterway."""
    def __init__(s, osm):
        by = defaultdict(list); s.lakes = []; s.wide = []; pts = []; own = []; streams = {o['tags'].get('name') for o in osm if 'waterway' in o['tags']} - {None}
        for o in osm:
            t = o['tags']
            if t.get('natural') == 'water' and t.get('water') not in FLOWING and len(o['points']) > 1: by[o['id']].append(o)
            if t.get('natural') == 'coastline' and len(o['points']) > 1: s.lakes.append(('the sea', np.array(o['points']), None))
        for g in by.values():
            t = g[0]['tags']
            for r in rings(o['points'] for o in g):
                x, z = r.T; area = abs(x @ np.roll(z, 1) - z @ np.roll(x, 1)) / 2; round_ = np.hypot(*np.diff(r, axis=0).T).sum() + .1
                if 2 * area / round_ < 40 and (t.get('name') in streams or 12.6 * area / round_ ** 2 < .15): s.wide.append(set(map(tuple, r))); continue
                s.lakes.append((t.get('name') or 'unnamed lake', r, area if (r[0] == r[-1]).all() else None))
        for i, (_, r, _) in enumerate(s.lakes): d = dense(r); pts.append(d); own += [i] * len(d)
        s.tree = cKDTree(np.vstack(pts)) if pts else None; s.own = own; s.box = np.array([[*r.min(0), *r.max(0)] if a else [1e9, 1e9, -1e9, -1e9] for _, r, a in s.lakes]).reshape(-1, 4)

    def at(s, p, near, least=0):
        """The lake at p, if it is at least so many m2. A pond on the way up is not where a river comes from."""
        if s.tree is None: return None
        d, i = s.tree.query(p); hit = [s.own[i]] if d < near else [i for i in np.where((s.box[:, :2] < p).all(1) & (s.box[:, 2:] > p).all(1))[0] if inside(p, s.lakes[i][1])]
        for n, _, a in (s.lakes[i] for i in hit):
            if a is None or a >= least: return n + (f' ({a / 1e4:.1f} ha{", small: is it in your map?" if a < 2e4 else ""})' if a else '')


def at_edge(p): return np.abs(p).max() > HALF_MAP - EDGE


def upstream(ways, start, water, near):
    """All ways up from the river's start: (what it reaches or None, line from there down to the start, names passed)."""
    own = [i for i, w in enumerate(ways) for _ in w[0]]; tree = cKDTree(np.vstack([w[0] for w in ways])); d, k = tree.query(start)
    if d > 150: return [], d
    touch = defaultdict(set)
    for i, (p, _) in enumerate(ways):
        for q in map(tuple, p): touch[q].add(i)
    first = tuple(ways[own[k]][0][k - own.index(own[k])]); seen = set(); out = []; todo = [(first, [first], [])]
    while todo:
        q, line, names = todo.pop(); what = 'the map edge' if at_edge(np.array(q)) else water.at(np.array(q), near, 1e4)
        if what: out.append((what, line, names)); continue
        more = False
        for i in touch[q]:
            p, name = ways[i]; j = max(j for j, v in enumerate(map(tuple, p)) if v == q)
            if j == 0 or (i, j) in seen: continue
            seen.add((i, j)); more = True; todo.append((tuple(p[j - 1]), line + [tuple(p[j - 1])], names if names and names[-1] == name else names + [name]))
        if not more:                    # a wide piece may be drawn as an area only: go on with the ways that run into it
            here = [w for w in water.wide if q in w]
            for i, (p, name) in enumerate(ways if here else ()):
                e = tuple(p[-1])
                if (i, 'area') not in seen and e != q and any(e in w for w in here): seen.add((i, 'area')); more = True; todo.append((e, line + [e], names + [name]))
        if not more: out.append((water.at(np.array(q), near), line, names))
    # the main river first: few changes of name, then a real lake or the edge, then the longest
    return sorted(out, key=lambda f: (f[0] is None or 'small' in f[0], len(set(f[2])), -len(f[1]))), d


def main():
    sys.stdout.reconfigure(encoding='utf-8'); ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('rivers'); ap.add_argument('osm'); ap.add_argument('--heightmap'); ap.add_argument('--height-scale', type=float, default=4096); ap.add_argument('--springs', default=''); ap.add_argument('--near', type=float, default=40)
    A = ap.parse_args(); R = {n: np.array(p, float)[:, :2] for n, p in json.loads(Path(A.rivers).read_text(encoding='utf-8')).items()}
    osm = json.loads(Path(A.osm).read_text(encoding='utf-8')); water = Water(osm); springs = [s for s in A.springs.split(',') if s]
    if set(springs) - set(R): sys.exit(f'ERROR --springs names no such river: {set(springs) - set(R)}')
    ways = [(np.array(o['points']), o['tags'].get('name') or '(no name)') for o in osm if o['tags'].get('waterway') in ('river', 'stream', 'canal') and len(o['points']) > 1]; T = None
    if A.heightmap:
        from PIL import Image
        Image.MAX_IMAGE_PIXELS = None; T = np.asarray(Image.open(A.heightmap)).astype(float) / 65535 * A.height_scale
    px = 2 * HALF_MAP / len(T) if T is not None else 1
    def ground(p): p = np.clip(p, -HALF_MAP, HALF_MAP); return T[np.clip(((HALF_MAP - p[:, 1]) / px).astype(int), 0, len(T) - 1), np.clip(((p[:, 0] + HALF_MAP) / px).astype(int), 0, len(T) - 1)]
    def place(p, name, k):              # k: 0 = start, -1 = end. Two rivers that begin at the same spot in a field do not vouch for each other
        if at_edge(p): return 'the map edge'
        w = water.at(p, A.near)
        return w or next(('river ' + m for m, q in R.items() if m != name and np.hypot(*(q[k] - p)) >= A.near and cKDTree(dense(q)).query(p)[0] < A.near), None)
    bad = 0
    for name, line in R.items():
        a, b = line[0], line[-1]; begin, end = place(a, name, 0), place(b, name, -1)
        if not begin and name in springs: begin = 'a spring, as you said'
        print(f'{"ok  " if begin and end else "MUST"} {name}: begins ({a[0]:.0f},{a[1]:.0f}) at {begin or "NOTHING"}, ends ({b[0]:.0f},{b[1]:.0f}) at {end or "NOTHING"}'); bad += not (begin and end)
        if T is not None and np.subtract(*ground(line[[0, -1]])) < 0: print('     its start lies lower than its end: is it listed downstream?')
        if begin or not ways: continue
        found, d = upstream(ways, a, water, A.near)
        if not found: print(f'     no waterway in OpenStreetMap within 150 m (nearest {d:.0f} m)'); continue
        good = [f for f in found if f[0]] or [max(found, key=lambda f: len(f[1]))]
        for what, up, names in good[:4]:
            p = dense(np.array(up)[::-1]) if len(up) > 1 else np.array(up); L = np.hypot(*np.diff(p, axis=0).T).sum(); t = ''
            if T is not None and len(p) > 1: h = ground(p); cut = h - np.minimum.accumulate(h); i = cut.argmax(); t = f'; to run downhill it must be cut {cut[i]:.0f} m deep at ({p[i, 0]:.0f},{p[i, 1]:.0f})' + (' - a ridge: compare another elevation model, and look for another lake' if cut[i] > 8 else '')
            print(f'     upstream {L:.0f} m by {", ".join(dict.fromkeys(names)) or "-"} to ' + (what or f'({p[0, 0]:.0f},{p[0, 1]:.0f}), where OpenStreetMap ends too') + t)
        if len(good) > 4: print(f'     and {len(good) - 4} smaller ways up')
        if not any(f[0] for f in found): print('     no lake or edge that way: end it in a lake you dig, or keep it as a spring on purpose (--springs)')
    print(f'{len(R)} rivers, {bad} begin or end nowhere. Lakes named above must also be dug and have a source.'); sys.exit(bool(bad))


if __name__ == '__main__': main()
