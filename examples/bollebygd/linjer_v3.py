"""Slutliga linjer för v3 (spelmeter): vägar, järnväg och åar med garanterade avstånd.
python linjer_v3.py <projektmapp>  -> bollebygd_v3/linjer.json, samma linjer används för terräng OCH ritning."""
import sys, json, math, collections
import numpy as np
from pyproj import Transformer
from scipy.ndimage import gaussian_filter1d
from scipy.spatial import cKDTree
from shapely.geometry import LineString, Point
from shapely.ops import linemerge
P = sys.argv[1]; K = 14336 / 17250; H = 7168
f = Transformer.from_crs('EPSG:4326', 'EPSG:3006', always_xy=True); cx, cy = f.transform(12.63122, 57.73385)
els = json.load(open(P + '/data/osm/bollebygd_v2.json', encoding='utf-8'))['elements']
def G(e):
    x, y = f.transform([p['lon'] for p in e['geometry']], [p['lat'] for p in e['geometry']]); return LineString(np.c_[(np.array(x) - cx) * K, (np.array(y) - cy) * K])
grp = collections.defaultdict(list)
for e in els:
    t = e.get('tags', {})
    if e['type'] != 'way' or len(e.get('geometry', [])) < 2 or e['id'] == 1419341375: continue
    r = (t.get('ref') or '').replace(' ', '')
    if t.get('highway') == 'motorway' and '40' in r.split(';'): grp['V40'].append(G(e))
    elif t.get('highway') == 'tertiary' and r in ('O554', 'O1757', 'O1758', 'O527', 'O1627'): grp[r[1:]].append(G(e))
    elif t.get('railway') == 'rail' and not t.get('service'): grp['rail'].append(G(e))
    elif t.get('waterway') and (t.get('name') in ('Sörån', 'Nolån', 'Storån') or e['id'] == 677376956): grp[t.get('name') or 'Sörån'].append(G(e))
def parts(k):
    m = linemerge(grp[k]); return sorted([np.array(p.coords) for p in (m.geoms if hasattr(m, 'geoms') else [m])], key=lambda p: -LineString(p).length)
def join(ps, start, gap):
    """Väv ihop bitar från en startpunkt, närmaste ände först (små glapp vid korsningar)."""
    ps = [p for p in ps if LineString(p).length > 25]; out = [np.array(start)]
    while ps:
        c = [(math.dist(out[-1], p[0]), i, 0) for i, p in enumerate(ps)] + [(math.dist(out[-1], p[-1]), i, 1) for i, p in enumerate(ps)]
        d, i, rev = min(c)
        if d > gap: break
        p = ps.pop(i); out += list(p[::-1] if rev else p)
    return np.array(out)
def rs(p, step=10.0):
    p = np.array(p); p = p[np.r_[True, np.hypot(*np.diff(p, axis=0).T) > 0.01]]; s = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]
    q = np.linspace(0, s[-1], max(2, int(round(s[-1] / step)) + 1)); return np.c_[np.interp(q, s, p[:, 0]), np.interp(q, s, p[:, 1])]
def sm(p, sig):  # utjämning med fasta ändar
    n = int(4 * sig / 10) + 1; e = np.vstack([2 * p[0] - p[n:0:-1], p, 2 * p[-1] - p[-2:-n - 2:-1]]); return gaussian_filter1d(e, sig / 10, axis=0)[n:-n]
def clip(p):  # till spelytan + 200 m marginal
    i = np.where(np.abs(p).max(1) < H + 200)[0]; return p[i[0]:i[-1] + 1]
C = np.array([-3790.0, -5650.0])   # korsningen i centrum
L = {}
v = [rs(p) for p in parts('V40')[:2]]; T = cKDTree(v[1]); d, j = T.query(v[0]); ok = (d < 60) & (np.abs(v[0]).max(1) < H + 400)
mid = (v[0] + v[1][j]) / 2; mid = mid[ok]; mid = mid[np.argsort(mid[:, 0])]; L['V40'] = clip(sm(rs(mid), 40)); print('V40 körbanor isär (spelmeter) p5/50/95', np.percentile(d[ok], [5, 50, 95]).round(1))
r = parts('rail')[0]; L['rail'] = clip(sm(rs(r if r[0, 0] < r[-1, 0] else r[::-1]), 30))
L['1757'] = clip(sm(rs(join(parts('1757'), C, 320)), 18))
q = parts('554')[0]; L['554'] = clip(sm(rs(np.vstack([q if q[0, 0] < q[-1, 0] else q[::-1], C])), 18))
q = parts('1758')[0]; L['1758'] = clip(sm(rs(np.vstack([C, q if q[0, 1] < q[-1, 1] else q[::-1]])), 18))
q = parts('527')[0]; L['527'] = clip(sm(rs(np.vstack([C, q if q[0, 0] > q[-1, 0] else q[::-1]])), 18))
q = parts('1627')[0]; q = clip(sm(rs(q if q[0, 1] > q[-1, 1] else q[::-1]), 18)); L['1627'] = q
rivers = {}
for n in ('Sörån', 'Nolån', 'Storån'):
    for i, p in enumerate([x for x in parts(n)]):
        if LineString(p).length > 250 and np.abs(p).max(1).min() < H: rivers[n + ('' if i == 0 else str(i))] = p
# Sörån: foga ihop östra och västra delen genom centrum (dammen vid Forsa ligger emellan)
s = [k for k in rivers if k.startswith('Sörån')]; a = sorted([rivers.pop(k) for k in s], key=lambda p: -p[0, 0]); c = a[0]
for p in a[1:]:
    if math.dist(c[-1], p[0]) < 900: c = np.vstack([c, p])
rivers['Sörån'] = c
rivers = {k: clip(sm(rs(p), 12)) for k, p in rivers.items()}
rivers = {k: p for k, p in rivers.items() if np.median(H - np.abs(p).max(1)) > 160}   # åbitar i spelets torra kantband hoppas över
def cross(p, q):
    g = LineString(p).intersection(LineString(q)); return [] if g.is_empty else [(o.centroid.x, o.centroid.y) for o in (g.geoms if hasattr(g, 'geoms') else [g])]
def push(p, ref, dmin, it=6):
    R = rs(ref, 4); tr = cKDTree(R); tan = np.gradient(R, axis=0); tan /= np.hypot(*tan.T)[:, None]; X = cross(p, ref); p = p.copy(); p0 = p.copy()
    for _ in range(it):
        d, i = tr.query(p); n = np.c_[-tan[i, 1], tan[i, 0]]; sd = ((p - R[i]) * n).sum(1); end = (i == 0) | (i == len(R) - 1)
        need = np.full(len(p), float(dmin))
        for x in X: need = np.minimum(need, np.maximum(0, np.hypot(*(p - x).T) - 12) * 0.55)
        mv = np.where((np.abs(sd) < need) & ~end, np.sign(sd) * (need - np.abs(sd)), 0); p += gaussian_filter1d(n * mv[:, None], 2.0, axis=0) * 1.15
    return p, np.hypot(*(p - p0).T).max()
for a, b, d in (('1757', 'rail', 23), ('527', 'rail', 23), ('554', 'rail', 23), ('1627', 'rail', 23)):
    L[a], m = push(L[a], L[b], d); L[a] = sm(rs(L[a]), 14); print(f'{a} flyttad från {b}: max {m:.0f} m')
for n in rivers:
    for _ in range(2):
        for b, d in (('rail', 28), ('V40', 42), ('1757', 32), ('1758', 32), ('554', 32), ('527', 32), ('1627', 32)): rivers[n], m = push(rivers[n], L[b], d, 4)
def report(a, pa, b, pb, lim):
    d = cKDTree(rs(pb, 4)).query(pa)[0]; X = cross(pa, pb); far = np.ones(len(pa), bool) & (np.abs(pa).max(1) < H)
    for x in X + ([tuple(C)] if a[0] != 'S' else []): far &= np.hypot(*(pa - x).T) > lim * 2.6
    if far.any() and d[far].min() < lim * 1.6: print(f'  {a:7s}-{b:5s} minsta avstånd {d[far].min():.0f} m vid ({pa[far][d[far].argmin()][0]:.0f},{pa[far][d[far].argmin()][1]:.0f})  mål {lim}  korsningar {[(round(x), round(y)) for x, y in X]}')
report('1757', L['1757'], 'rail', L['rail'], 23); report('527', L['527'], 'rail', L['rail'], 23)
for n, p in rivers.items():
    for b, d in (('rail', 28), ('V40', 42), ('1757', 32), ('1758', 32), ('554', 32), ('527', 32)): report(n, p, b, L[b], d)
for k, p in list(L.items()) + list(rivers.items()):
    t = np.unwrap(np.arctan2(*np.diff(p, axis=0).T[::-1])); c = np.abs(gaussian_filter1d(np.gradient(t), 1)); print(f'{k:7s} {len(p) * 10 / 1000:.1f} km  ({p[0][0]:.0f},{p[0][1]:.0f}) -> ({p[-1][0]:.0f},{p[-1][1]:.0f})  minsta kurvradie {10 / max(c.max(), 1e-6):.0f} m')
json.dump({'vag': {k: p.round(1).tolist() for k, p in L.items()}, 'a': {k: p.round(1).tolist() for k, p in rivers.items()}}, open(P + '/bollebygd_v3/linjer.json', 'w', encoding='utf-8'), ensure_ascii=False)
