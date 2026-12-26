#!/usr/bin/env python3
"""Check a whole road net on paper, before it goes into the game. Needs numpy, scipy, pillow.

  check_paper.py ROADS.tsv [--heightmap PNG] [--osm OSM.json] [--widths prefabs.tsv] [--out problems.json]

ROADS.tsv: the file for `net`, made by roads.py. OSM.json: from fetch_osm.py, same centre and extent as the map.
Prints first what must be fixed or told to the user (MUST), then areas to look at, heaviest first. All of it is geometry:
it says where to look, not that every hit is a visible fault. draw_areas.py draws the areas beside OpenStreetMap."""
import argparse, json, sys
from collections import Counter, defaultdict
from pathlib import Path
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree
from netfile import HALF_MAP, Net, is_city, is_highway, is_oneway, is_rail, is_ramp, load_osm, osm_level, use_widths

sys.stdout.reconfigure(encoding='utf-8')
ap = argparse.ArgumentParser(); ap.add_argument('roads')
for o in ('--heightmap', '--osm', '--widths', '--out'): ap.add_argument(o)
ap.add_argument('--height-scale', type=float, default=4096); A = ap.parse_args()
if A.widths: use_widths(A.widths)
N = Net(A.roads); n, pre, Q, nodes = N.n, N.pre, N.Q, N.nodes; XZ = [0, 2]; hits = []; must = []
rail, high, one, city = (np.array([f(p) for p in pre]) for f in (is_rail, is_highway, is_oneway, is_city)); edge = np.abs(nodes[:, XZ]).max(1) > HALF_MAP - .2


def hit(kind, p, text, weight, need=False):
    h = {'kind': kind, 'x': round(float(p[0])), 'z': round(float(p[-1])), 'text': text, 'weight': weight}; hits.append(h)
    if need: must.append(h)


def angle(u, v): return float(np.degrees(np.arccos(np.clip(u @ v, -1, 1))))
def unit(v): return v / (np.hypot(*v) + 1e-9)


def meet(p, r, q, s):
    c = r[0] * s[1] - r[1] * s[0]
    if abs(c) < 1e-9: return None
    u, v = ((q - p)[0] * s[1] - (q - p)[1] * s[0]) / c, ((q - p)[0] * r[1] - (q - p)[1] * r[0]) / c
    return (u, v) if 0 <= u <= 1 and 0 <= v <= 1 else None


arms = defaultdict(list)                                        # node -> (piece, direction away from the node, which end)
for i in range(n):
    for q, k, e in ((Q[i][:, XZ], N.a[i], 0), (Q[i][::-1, XZ], N.b[i], 1)): d = np.hypot(*(q - q[0]).T); arms[k].append((i, unit(q[min(40, np.searchsorted(d, 20))] - q[0]), e))

# 1. Bridge pillars. The game puts one at every joint between two raised pieces, none in the middle of a piece.
pillars = {k: i for i in range(n) for k, h in ((N.a[i], N.up[i, 0]), (N.b[i], N.up[i, 2])) if h > 0}; S = Q.reshape(-1, 3); own = np.repeat(np.arange(n), 41); TS = cKDTree(S[:, XZ]); bad = 0
for k, i in pillars.items():
    p = nodes[k]; near = [j for j in TS.query_ball_point(p[XZ], N.w.max() / 2 + 4) if p[1] - S[j, 1] > 4 and np.hypot(*(S[j] - p)[XZ]) < N.w[own[j]] / 2 + 1.5]
    if near: bad += 1; hit('pillar in road', p[XZ], f'joint in a {pre[i]} bridge stands in {pre[own[near[0]]]}', 5, True)
print(f'bridge pillars {len(pillars)}, standing in a road or track below: {bad}')

# 2. Ramps that leave a street with pavements at a flat angle: the two road bodies lie on each other
joins = []
for k, l in arms.items():
    for i, _, e in l:
        if not high[i]: continue
        c = Q[i] if e == 0 else Q[i][::-1]; d = unit((c[8] - c[0])[XZ]); a = [(angle(d, unit((o[8] - o[0])[XZ])), j) for j, _, f in l if city[j] for o in (Q[j] if f == 0 else Q[j][::-1],)]
        if a: joins.append((*min(a), i, k))
for a, j, i, k in joins:
    if a < 35: hit('flat ramp', nodes[k][XZ], f'{pre[i]} meets {pre[j]} at {a:.0f} degrees', 5 if a < 20 else 2, a < 20)
print(f'ramps and motorways joined to a street {len(joins)}, under 20 degrees: {sum(j[0] < 20 for j in joins)}, under 35: {sum(j[0] < 35 for j in joins)}')

# 3. Clearance where two pieces cross without a shared node
P0, P1 = Q[:, :-1:2].reshape(-1, 3), Q[:, 2::2].reshape(-1, 3); o2 = np.repeat(np.arange(n), 20); seen = set(); low = 0; reach = np.hypot(*(P1 - P0)[:, XZ].T).max() + .1
for u, v in cKDTree((P0 + P1)[:, XZ] / 2).query_pairs(reach):
    i, j = o2[u], o2[v]
    if i == j or {N.a[i], N.b[i]} & {N.a[j], N.b[j]}: continue
    c = meet(P0[u][XZ], (P1[u] - P0[u])[XZ], P0[v][XZ], (P1[v] - P0[v])[XZ])
    if not c: continue
    p, q = P0[u] + c[0] * (P1[u] - P0[u]), P0[v] + c[1] * (P1[v] - P0[v]); key = tuple(p[XZ].round(-1)); h = abs(p[1] - q[1])
    if key in seen: continue
    seen.add(key)
    if h < 7: low += 1; hit('low clearance', p[XZ], f'{pre[i]} and {pre[j]} cross with {h:.1f} m between them and no junction', 5, True)
print(f'grade separated crossings {len(seen)}, under 7 m clearance: {low}')

# 4. Can every piece be reached and left in the right direction?
F, G = defaultdict(set), defaultdict(set); two = set(np.where(edge)[0])
for i in np.where(~rail)[0]:
    a, b = N.a[i], N.b[i]; F[a].add(b); G[b].add(a)
    if not one[i]: F[b].add(a); G[a].add(b); two |= {a, b}


def walk(g, s):
    seen, q = set(s), list(s)
    while q:
        for m in g[q.pop()] - seen: seen.add(m); q.append(m)
    return seen


fr, to = walk(F, two), walk(G, two); lost = 0
for i in np.where(~rail)[0]:
    if N.a[i] not in fr or N.b[i] not in to: lost += 1; hit('unreachable', Q[i, 20, XZ], f'{pre[i]} ' + ('cannot be reached' if N.a[i] not in fr else 'leads nowhere'), 5, True)
road = np.where(~rail)[0]; cc = connected_components(coo_matrix((np.ones(len(road)), (N.a[road], N.b[road])), shape=(len(nodes),) * 2), directed=False)[1]; size = Counter()
for i in road: size[cc[N.a[i]]] += N.L[i]
print(f'road pieces {len(road)}, impossible to reach or leave: {lost}; separate road nets inside the map: {len(size)}')
for c, l in size.most_common()[1:]: i = next(i for i in road if cc[N.a[i]] == c); hit('separate net', Q[i, 20, XZ], f'{l:.0f} m of road with no link to the largest net', 4, True)
print('forks where only ramps meet (normal for a split; wrong if an entry begins in an exit: compare with OSM):')
for k, l in arms.items():
    if len(l) > 2 and all(is_ramp(pre[i]) for i, _, _ in l): print(f'   ({nodes[k][0]:.0f},{nodes[k][2]:.0f}) in {sum(e == 1 for *_, e in l)} out {sum(e == 0 for *_, e in l)}')

# 5. Shape: sharp joints, kinks, close junctions, tight curves, loose ends
for k, l in arms.items():
    p = nodes[k][XZ]
    if len(l) == 1 and not edge[k]: hit('loose end', p, pre[l[0][0]], 2)
    if len(l) < 2 or any(rail[i] for i, _, _ in l): continue
    if len(l) == 2:
        t = 180 - angle(l[0][1], l[1][1])
        if t > (35 if city[l[0][0]] else 20): hit('kink', p, f'{t:.0f} degrees in {pre[l[0][0]]}', 2)
        continue
    a, i, j = min((angle(u[1], v[1]), u[0], v[0]) for x, u in enumerate(l) for v in l[:x]); both = city[i] and city[j]
    if a < (35 if both else 9): hit('sharp junction', p, f'{a:.0f} degrees between {pre[i]} and {pre[j]}', 3 if a < 20 and both else 2)
    if len(l) > 4: hit('many arms', p, f'{len(l)} roads in one junction', 2)
    inn, out = [-d for i, d, e in l if one[i] and e == 1], [d for i, d, e in l if one[i] and e == 0]
    if inn and out and not any(city[i] for i, _, _ in l):
        for here, there in ((inn, out), (out, inn)):
            for d in here:
                a = min(angle(d, o) for o in there)
                if a > 55: hit('wrong way', p, f'one-way road has to turn {a:.0f} degrees; an entry may begin in an exit', 5, True)
J = [k for k in arms if len(arms[k]) > 2]
if len(J) > 1:
    for u, v in cKDTree(nodes[J][:, XZ]).query_pairs(42): p = (nodes[J[u]] + nodes[J[v]]) / 2; hit('close junctions', p[XZ], f'{np.hypot(*(nodes[J[u]] - nodes[J[v]])[XZ]):.0f} m apart', 2)
D = np.diff(Q[:, ::2][..., XZ], axis=1); H = np.unwrap(np.arctan2(D[..., 1], D[..., 0]), axis=1); bend = np.abs(H[:, 6:] - H[:, :-6]).max(1) / (N.L * .3 + 1e-6)
for i in range(n):
    if not rail[i] and bend[i] > 1 / (60 if high[i] and not is_ramp(pre[i]) else 22): hit('tight curve', Q[i, 20, XZ], f'radius about {1 / bend[i]:.0f} m in {pre[i]}', 2)
    if N.L[i] < 16: hit('very short piece', Q[i, 20, XZ], f'{N.L[i]:.0f} m', 1)

# 6. Roads inside each other without a shared node
S2 = Q[:, ::2].reshape(-1, 3); own2 = np.repeat(np.arange(n), 21); over = defaultdict(list); nb = [set(j for k in (N.a[i], N.b[i]) for j, _, _ in arms[k]) for i in range(n)]
for u, v in cKDTree(S2[:, XZ]).query_pairs(N.w.max(), output_type='ndarray'):
    i, j = own2[u], own2[v]
    if i == j or j in nb[i]: continue
    d = np.hypot(*(S2[u] - S2[v])[XZ]); need = (N.w[i] + N.w[j]) / 2
    if d < need: over[min(i, j), max(i, j)].append((d, abs(S2[u, 1] - S2[v, 1]), (S2[u] + S2[v])[XZ] / 2, need))
for (i, j), l in over.items():
    d, dy, p, need = min(l, key=lambda q: q[0]); h = min(q[1] for q in l)
    # normal where a ramp has just joined or left the other road: the overlap then lies close to a node they share through one more piece
    merge = high[i] and high[j] and any(np.hypot(*(nodes[k][XZ] - p)) < 90 for k in {k for m in nb[i] for k in (N.a[m], N.b[m])} & {k for m in nb[j] for k in (N.a[m], N.b[m])})
    if h < 7 and not (d < 3 and dy >= 7): bad = h < 5 and d < .75 * need; hit('roads overlap', p, f'{pre[i]} and {pre[j]}: {d:.0f} m apart, need about {need:.0f}, height difference {h:.1f} m' + (' (near a ramp junction, often normal)' if merge else ''), 4 if bad else 2, bad and not merge)

# 7. Slope and height above ground
sl = (np.abs(np.diff(Q[:, ::2, 1], axis=1)) / (np.hypot(*D.transpose(2, 0, 1)) + 1e-6)).max(1)
for i in range(n):
    if sl[i] > (.025 if rail[i] else .065 if high[i] and not is_ramp(pre[i]) else .08): hit('steep', Q[i, 20, XZ], f'{sl[i]:.1%} in {pre[i]}', 1)
if A.heightmap:
    from PIL import Image
    from scipy.ndimage import map_coordinates
    Image.MAX_IMAGE_PIXELS = None; T = np.asarray(Image.open(A.heightmap)).astype(float) / 65535 * A.height_scale; px = 2 * HALF_MAP / len(T); dy = Q[..., 1] - map_coordinates(T, [(HALF_MAP - Q[..., 2]) / px - .5, (Q[..., 0] + HALF_MAP) / px - .5], order=1, mode='nearest')
    for i in range(n):
        if N.up[i].max() <= 0 and np.abs(dy[i]).max() > 1.5: hit('floating or buried', Q[i, 20, XZ], f'{dy[i][np.abs(dy[i]).argmax()]:+.1f} m from the ground', 2)

# 8. Against reality: crossings that lost their bridge, ramps and roundabouts that are missing
grades = []
if A.osm:
    LINK = ('motorway_link', 'trunk_link', 'primary_link', 'secondary_link'); BIG = ('motorway', 'trunk', 'primary', 'secondary', 'tertiary') + LINK; O = []; W = load_osm(A.osm)
    for p, t, oid in W:
        r = t.get('railway') == 'rail'; h = t.get('highway')
        if not r and h not in BIG: continue
        for a, b in zip(p[:-1], p[1:]): m = int(np.hypot(*(b - a)) // 40) + 2; q = np.linspace(a, b, m); O += [(q[k], q[k + 1], osm_level(t), 'railway' if r else t.get('name') or h, 'rail' if r else h, oid) for k in range(m - 1)]
    s0, s1 = Q[:, :-1].reshape(-1, 3), Q[:, 1:].reshape(-1, 3); so = np.repeat(np.arange(n), 40); sd = (s1 - s0)[:, XZ]; sd /= np.hypot(*sd.T)[:, None] + 1e-9; ST = cKDTree((s0 + s1)[:, XZ] / 2); found = []
    ours = lambda x, d: [i for i in ST.query_ball_point(x, 32) if abs(sd[i] @ d) > .9]
    for a, b in (cKDTree([(o[0] + o[1]) / 2 for o in O]).query_pairs(42) if O else ()):
        a, b = O[a], O[b]
        if a[5] == b[5] or a[2] == b[2]: continue
        r, s = a[1] - a[0], b[1] - b[0]; c = meet(a[0], r, b[0], s)
        if not c or min(np.hypot(*(e - f)) for e in a[:2] for f in b[:2]) < .5: continue
        x = a[0] + c[0] * r
        if np.abs(x).max() < HALF_MAP - 68 and abs(unit(r) @ unit(s)) <= .97: found.append((x, a, b, unit(r), unit(s)))
    left = np.ones(len(found), bool); X = cKDTree([f[0] for f in found]) if found else None
    for i in range(len(found)):
        if not left[i]: continue
        g = [j for j in X.query_ball_point(found[i][0], 45) if left[j]]; left[g] = False; best = (-1, 'road not in the map', found[i][0], 0, sorted({q[3] for q in found[i][1:3]}))
        for j in g:
            x, a, b, da, db = found[j]; ia, ib = ours(x, da), ours(x, db); z = None
            if not ia or not ib: continue
            for u in ia:
                for v in ib:
                    c = meet(s0[u][XZ], (s1[u] - s0[u])[XZ], s0[v][XZ], (s1[v] - s0[v])[XZ]) if so[u] != so[v] else None
                    if c: z = max(z or 0, abs((s0[u] + c[0] * (s1[u] - s0[u]))[1] - (s0[v] + c[1] * (s1[v] - s0[v]))[1]))
            state = 'do not cross' if z is None else 'separated' if z >= 5 else 'FLAT'; rank = {'FLAT': 2, 'do not cross': 1, 'separated': 0}[state]
            if rank > best[0]: best = (rank, state, x, z or 0, sorted({q[3] for q in (a, b)}))
        grades.append(best)
    print(f'grade separated in OpenStreetMap: {len(grades)}', dict(Counter(g[1] for g in grades)))
    for r, state, x, z, names in grades:
        if state == 'FLAT': hit('flat, separated in reality', x, f'{" / ".join(names)}: {z:.1f} m between them here', 4, True)
        if state == 'do not cross': hit('crossing changed', x, f'{" / ".join(names)} are separated in reality and do not cross here', 2)
    mine = cKDTree(S2[~rail[own2]][:, XZ]) if (~rail).any() else None; rings = []
    for p, t, _ in W if mine else ():
        h = t.get('highway')
        if h not in BIG or np.abs(p).max() > HALF_MAP - 68: continue
        if t.get('junction') == 'roundabout' and h != 'tertiary' and mine.query(p.mean(0))[0] < 60 and not any(np.hypot(*(p.mean(0) - q)) < 90 for q in rings): rings.append(p.mean(0))
        if h in LINK:
            s = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]; f = np.linspace(0, s[-1], max(2, int(s[-1] / 8))); r = np.column_stack([np.interp(f, s, p[:, 0]), np.interp(f, s, p[:, 1])])
            if s[-1] > 40 and (mine.query(r)[0] > 14).mean() > .4: hit('ramp missing', r[len(r) // 2], f'{s[-1]:.0f} m {h} in reality', 2 if h == 'motorway_link' else 1)
    for p in rings: hit('roundabout', p, 'roundabout in reality; check what became of it', 2)
else: print('NOT CHECKED against reality: pass --osm to find crossings that lost their bridge and missing ramps')

print(f'\nMUST be fixed, or named to the user: {len(must)}'); [print(f'   ({h["x"]},{h["z"]}) {h["kind"]}: {h["text"]}') for h in sorted(must, key=lambda h: h['kind'])]
print('\nall hits', dict(Counter(h['kind'] for h in hits).most_common())); areas = []
if hits:
    P = np.array([[h['x'], h['z']] for h in hits], float); W_ = np.array([h['weight'] for h in hits]); left = np.ones(len(P), bool); ball = cKDTree(P).query_ball_point(P, 260)
    while left.any(): m = max(range(len(P)), key=lambda m: W_[[j for j in ball[m] if left[j]]].sum()); i = [j for j in ball[m] if left[j]]; left[i] = False; q = np.average(P[i], axis=0, weights=W_[i]); areas.append({'x': round(q[0]), 'z': round(q[1]), 'weight': int(W_[i].sum()), 'names': [], 'hits': [hits[j] for j in i]})
    areas.sort(key=lambda s: -s['weight']); f = Path(A.roads); f = f.with_name(f.stem + '_names.tsv')
    if f.exists():
        R = [l.split('\t') for l in f.read_text(encoding='utf-8-sig').splitlines() if l.count('\t') >= 3]; NT = cKDTree([[float(r[0]), float(r[1])] for r in R]) if R else None
        for s in areas if R else (): s['names'] = list(dict.fromkeys(R[j][3] for j in NT.query([s['x'], s['z']], k=min(40, len(R)), distance_upper_bound=260)[1].ravel() if j < len(R)))[:3]
for i, s in enumerate(areas[:30]): print(f'{i + 1:3} ({s["x"]},{s["z"]}) weight {s["weight"]} {dict(Counter(h["kind"] for h in s["hits"]))} {", ".join(s["names"])}')
print(f'areas {len(areas)}, weight 8 or more: {sum(s["weight"] >= 8 for s in areas)}')
if A.out: Path(A.out).write_text(json.dumps({'areas': areas, 'must': must}, ensure_ascii=False, indent=1), encoding='utf-8'); print('->', A.out)
