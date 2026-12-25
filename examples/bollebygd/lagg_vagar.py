"""Gör om linjer.json + linjer_hojd.json till Bézierbitar för modden (kommando: nat).
python lagg_vagar.py <P> <ut.tsv> [namn,namn]   Skriver också <ut>.png som kontrollbild."""
import sys, json, math
import numpy as np
from PIL import Image, ImageDraw
from scipy.interpolate import CubicSpline
from scipy.ndimage import map_coordinates, gaussian_filter1d
from shapely.geometry import LineString
Image.MAX_IMAGE_PIXELS = None
P, UT = sys.argv[1:3]; H = 7168.0; HP = 7168.0   # kartkanten; nod exakt på kanten blir anslutning ut
L = {k: np.array(v, float) for k, v in json.load(open(P + '/bollebygd_v3/linjer.json', encoding='utf-8'))['vag'].items()}
Z = {k: np.array(v, float) for k, v in json.load(open(P + '/bollebygd_v3/linjer_hojd.json', encoding='utf-8')).items()}
T = np.asarray(Image.open(P + '/bollebygd_v3/bollebygd_v3_heightmap.png')).astype(float) / 65535 * 4096
mark = lambda p: map_coordinates(T, [(H - p[:, 1]) / 3.5 - .5, (p[:, 0] + H) / 3.5 - .5], order=1, mode='nearest')
VAG, SPAR, RAMP, STUB = 'Small Road', 'Twoway Train Track', 'Highway Oneway - 1 lane', 'Highway Twoway - 2 lanes'
PRE = {'V40E': 'Highway Oneway - 2 lanes', 'V40W': 'Highway Oneway - 2 lanes', 'rail': SPAR}; ISAR = 8.0  # körbanans mitt från V40:s mitt
class K:
    """Slät kurva längs en linje, parametriserad i längd."""
    def __init__(s, p, z):
        p = np.array(p, float); s.s = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]; s.f = CubicSpline(s.s, np.c_[p[:, 0], z, p[:, 1]]); s.d = s.f.derivative(); s.l = s.s[-1]
        s.q = np.arange(0, s.l + .5, 1.0); s.pq = s.f(s.q)
    def near(s, x): return float(s.q[np.hypot(s.pq[:, 0] - x[0], s.pq[:, 2] - x[1]).argmin()])
def offset(p, d):
    t = np.gradient(p, axis=0); t /= np.hypot(*t.T)[:, None]; return p + np.c_[t[:, 1], -t[:, 0]] * d      # höger sida i färdriktningen
KU = {k: K(L[k], Z[k]) for k in L if k != 'V40'}
KU['V40E'] = K(offset(L['V40'], ISAR), Z['V40']); KU['V40W'] = K(offset(L['V40'][::-1], ISAR), Z['V40'][::-1])
must = {k: {} for k in KU}      # längd -> gemensam nodpunkt (x, y, z)
def nod(k, x, y=None, punkt=None):
    s = KU[k].near(x); s = 0.0 if s < 8 else KU[k].l if s > KU[k].l - 8 else s; q = np.array(punkt if punkt is not None else KU[k].f(s), float)
    if y is not None: q[1] = y
    must[k][s] = q; return q
C = np.array([-3790., Z['1757'][0], -5650.])                         # korsningen i centrum
for k in ('1757', '554', '1758', '527'): nod(k, C[[0, 2]], punkt=C)
q = nod('1757', L['1627'][0]); nod('1627', L['1627'][0], punkt=q)
UND = {'527': [], '1627': [], 'rail': []}
for a in KU:
    for b in KU:
        if a >= b: continue
        g = LineString(L[a] if a in L else KU[a].pq[:, [0, 2]]).intersection(LineString(L[b] if b in L else KU[b].pq[:, [0, 2]]))
        for o in ([] if g.is_empty else getattr(g, 'geoms', [g])):
            x = np.array(o.centroid.coords[0])
            if abs(x).max() > H - 20 or np.hypot(*(x - C[[0, 2]])) < 60 or np.hypot(*(x - L['1627'][0])) < 30: continue
            ya, yb = KU[a].f(KU[a].near(x))[1], KU[b].f(KU[b].near(x))[1]
            if abs(ya - yb) < 3: q = nod(a, x, y=(ya + yb) / 2); nod(b, x, punkt=q); print(f'plankorsning {a} x {b} ({x[0]:.0f},{x[1]:.0f}) dy {ya - yb:.1f}')
            else: print(f'planskilt {a} x {b} ({x[0]:.0f},{x[1]:.0f}) dy {ya - yb:.1f}')
# ---- trafikplatserna (formen från OSM motorway_link, spelmeter) ----
R = {}
def ramp(namn, pre, a, pts, b, flat=(45, 10)):
    """a/b = (x, y, z)-noder."""
    p = np.array([a[[0, 2]], *pts, b[[0, 2]]], float); s = np.r_[0, np.cumsum(np.sqrt(np.hypot(*np.diff(p, axis=0).T)))]   # centripetal: ingen översläng
    c = CubicSpline(s, p)(np.linspace(0, s[-1], 400)); u = np.r_[0, np.cumsum(np.hypot(*np.diff(c, axis=0).T))]; n = max(4, int(u[-1] / 6)); q = np.linspace(0, u[-1], n + 1); c = np.c_[np.interp(q, u, c[:, 0]), np.interp(q, u, c[:, 1])]
    t = np.clip((q - flat[0]) / max(1, u[-1] - flat[0] - flat[1]), 0, 1); z = a[1] + (b[1] - a[1]) * (t * t * (3 - 2 * t) * .5 + t * .5)
    KU[namn] = K(c, z); must[namn] = {0.0: a, KU[namn].l: b}; PRE[namn] = pre
    g = np.abs(np.gradient(z, q)).max(); d = np.gradient(np.unwrap(np.arctan2(*np.gradient(c, axis=0).T)), q); print(f'{namn}: {u[-1]:.0f} m, {a[1]:.1f}->{b[1]:.1f} m, lutning {g * 100:.1f} %, minsta radie {1 / np.abs(d[1:-1]).max():.0f} m')
def fri(x, z, y): return np.array([x, y, z], float)
# öst, 1627 Boråsvägen
n = nod('1627', (-1514, -6213)); Q = fri(-1417, -6214, n[1] + (KU['V40E'].f(KU['V40E'].near((-1417, -6100)))[1] - n[1]) * .25); ramp('ostStub', STUB, n, [(-1465, -6213)], Q, (10, 5))
ramp('ostAvE', RAMP, nod('V40E', (-1505, -6129)), [(-1436, -6122), (-1408, -6122), (-1388, -6128), (-1373, -6142), (-1366, -6162), (-1367, -6179), (-1376, -6196), (-1393, -6207)], Q)
ramp('ostPaE', RAMP, Q, [(-1393, -6217), (-1371, -6209), (-1356, -6193), (-1348, -6175), (-1341, -6151), (-1332, -6124), (-1320, -6100), (-1301, -6079), (-1278, -6062)], nod('V40E', (-1212, -6022)), (5, 60))
n = nod('1627', (-1536, -6087)); ramp('ostAvW', RAMP, nod('V40W', (-1305, -6046)), [(-1391, -6058), (-1451, -6071)], n)
ramp('ostPaW', RAMP, n, [(-1580, -6104), (-1633, -6126), (-1667, -6141)], nod('V40W', (-1745, -6173)), (10, 25))
# väst, 527 Rävlandavägen
n = nod('527', (-4430, -6344)); Q = fri(-4478, -6280, n[1] - 1.5); ramp('vastStub', STUB, n, [(-4454, -6312)], Q, (10, 5))
ramp('vastAvW', RAMP, nod('V40W', (-4499, -6367)), [(-4543, -6331), (-4563, -6309), (-4571, -6294), (-4573, -6277), (-4569, -6262), (-4556, -6248), (-4538, -6242), (-4519, -6245), (-4501, -6257)], Q)
ramp('vastPaW', RAMP, Q, [(-4492, -6248), (-4505, -6234), (-4520, -6227), (-4542, -6225), (-4568, -6233), (-4593, -6249), (-4616, -6261), (-4642, -6266), (-4680, -6260)], nod('V40W', (-4738, -6247)), (5, 45))
n = nod('527', (-4600, -6430)); Q = fri(-4605, -6405, n[1]); ramp('sydStub', STUB, n, [(-4602.5, -6417)], Q, (10, 5))
ramp('vastAvE', RAMP, nod('V40E', (-4728, -6274)), [(-4684, -6307), (-4650, -6336), (-4630, -6358), (-4617, -6382)], Q)
ramp('vastPaE', RAMP, Q, [(-4600, -6390), (-4591, -6379), (-4577, -6373), (-4558, -6371)], nod('V40E', (-4504, -6383)), (2, 12))
# ---- noder vid kartkanten ----
for k in ('V40E', 'V40W', 'rail', '1757', '554', '1758', '1627', '527'):
    c = KU[k]; inne = (c.pq[:, 0] >= -H) & (c.pq[:, 0] <= HP) & (c.pq[:, 2] >= -H) & (c.pq[:, 2] <= HP); i = np.where(inne)[0]
    for j, e in ((i[0], -1), (i[-1], 1)):
        if 0 < j < len(c.q) - 1:
            s = c.q[j]; q = c.f(s)
            for m, lim in ((0, -H), (0, HP), (2, -H), (2, HP)):
                if abs(q[m] - lim) < 1.6: q[m] = lim
            must[k][float(s)] = q; c.a = s if e < 0 else getattr(c, 'a', 0); c.b = s if e > 0 else getattr(c, 'b', c.l)
        else: must[k].setdefault(0.0 if e < 0 else c.l, c.f(0.0 if e < 0 else c.l))
# ---- broar ----
rader = []; bitar = []; brolista = []
def broar(k):
    c = KU[k]; a, b = getattr(c, 'a', 0), getattr(c, 'b', c.l); d = c.pq[:, 1] - mark(c.pq[:, [0, 2]]); ut = []; i = int(a)
    if k in R or k.startswith(('ost', 'vast', 'syd')): return []
    while i < min(int(b), len(d)):
        if d[i] > 4.2:
            j0 = i; j1 = i
            while j0 > a and d[j0] > 1.6: j0 -= 1
            while j1 < min(b, len(d) - 1) and d[j1] > 1.6: j1 += 1
            if ut and j0 - ut[-1][1] < 25: j0 = ut.pop()[0]
            ut.append((max(a, j0 - 8), min(b, j1 + 8))); i = j1
        i += 1
    return ut
def bez(c, s0, s1, p0, p3):
    h = (s1 - s0) / 3; a, b = c.d(s0), c.d(s1); return np.array([p0, p0 + a * h, p3 - b * h, p3])
def fel(c, s0, s1, B):
    t = np.linspace(0, 1, 25)[:, None]; q = (1 - t) ** 3 * B[0] + 3 * t * (1 - t) ** 2 * B[1] + 3 * t * t * (1 - t) * B[2] + t ** 3 * B[3]; r = c.f(np.linspace(s0, s1, 400))
    d = np.hypot(q[:, None, 0] - r[None, :, 0], q[:, None, 2] - r[None, :, 2]); j = d.argmin(1); return d.min(1).max(), np.abs(q[:, 1] - r[j, 1]).max()
val = sys.argv[3].split(',') if len(sys.argv) > 3 else list(KU)
for k, c in KU.items():
    a, b = getattr(c, 'a', 0), getattr(c, 'b', c.l); M = {s: q for s, q in must[k].items() if a - .6 <= s <= b + .6}; bro = broar(k)
    for i, j in bro:
        for s in (i, j):
            if not any(abs(s - t) < 12 for t in M): M[float(s)] = c.f(s)
        brolista.append((k, *c.f(i)[[0, 2]].round(), *c.f(j)[[0, 2]].round(), round(j - i)))
    S = sorted(M); mx = 180 if k == 'rail' else 150
    ut = [S[0]]
    for s1 in S[1:]:
        s0 = ut[-1]; n = 1
        while True:                                                  # färre, långa bitar så länge kurvan följs
            g = np.linspace(s0, s1, n + 1)
            if (s1 - s0) / n <= mx and all((lambda e: e[0] < .8 and e[1] < .45)(fel(c, u, v, bez(c, u, v, c.f(u), c.f(v)))) for u, v in zip(g[:-1], g[1:])) or (s1 - s0) / (n + 1) < 18: break
            n += 1
        for v in g[1:]:
            M.setdefault(float(v), c.f(v)); ut.append(float(v)) if v != s1 else ut.append(s1)
    bi = lambda s: any(i - 13 < s < j + 13 for i, j in bro)
    for s0, s1 in zip(ut[:-1], ut[1:]):
        B = bez(c, s0, s1, np.array(M[s0], float), np.array(M[s1], float)); m = (s0 + s1) / 2; upp = any(i - 1 <= m <= j + 1 for i, j in bro)
        inre = lambda s: any(i + 13 < s < j - 13 for i, j in bro); hj = lambda s: float(c.f(s)[1] - mark(c.f(s)[None, [0, 2]])[0])
        e = (max(8.5, hj(s0)) if inre(s0) else 0, max(8.5, hj(m)) if upp else 0, max(8.5, hj(s1)) if inre(s1) else 0)
        if k in val: rader.append('\t'.join([PRE.get(k, VAG)] + [f'{v:.3f}' for v in B.ravel()] + [f'{v:.2f}' for v in e]))
        bitar.append((k, B, upp, s1 - s0))
open(UT, 'w', encoding='utf-8', newline='\n').write('\n'.join(rader) + '\n')
NAMN = {'V40E': 'Riksväg 40', 'V40W': 'Riksväg 40', '1757': 'Boråsvägen', '554': 'Hindåsvägen', '1758': 'Töllsjövägen', '527': 'Rävlandavägen', '1627': 'Väg 1627', 'rail': 'Kust till kust-banan'}   # OSM-namn
open(UT[:-4] + '_namn.tsv', 'w', encoding='utf-8', newline='\n').write(''.join('\t'.join([f'{q[0]:.1f}', f'{q[2]:.1f}', f'{l:.0f}', NAMN.get(k, 'Avfart Bollebygd')]) + '\n' for k, B, _, l in bitar for q in [(B[0] + 3 * B[1] + 3 * B[2] + B[3]) / 8]))
for b in brolista: print('bro', *b)
for k in KU:
    q = [x for x in bitar if x[0] == k]; g = max(abs(np.gradient(((1 - t) ** 3 * B[0, 1] + 3 * t * (1 - t) ** 2 * B[1, 1] + 3 * t * t * (1 - t) * B[2, 1] + t ** 3 * B[3, 1]), l / 20)).max() for _, B, _, l in q for t in [np.linspace(0, 1, 21)])
    print(f'{k:8s} {len(q):3d} bitar, längd {min(x[3] for x in q):.0f}-{max(x[3] for x in q):.0f} m, lutning max {g * 100:.1f} %, bro {sum(x[2] for x in q)}')
# ---- kontrollbilder av trafikplatserna ----
def rita(cx, cz, r, fil):
    S = 1100 / (2 * r); im = Image.new('RGB', (1100, 1100), (235, 240, 225)); dr = ImageDraw.Draw(im); pp = lambda x, z: ((x - cx + r) * S, (cz + r - z) * S)
    br = {'Small Road': 16, SPAR: 8, RAMP: 8, STUB: 12}
    for vuxen in (0, 1):
        for k, B, upp, _ in bitar:
            if bool(upp) != bool(vuxen): continue
            t = np.linspace(0, 1, 30)[:, None]; q = (1 - t) ** 3 * B[0] + 3 * t * (1 - t) ** 2 * B[1] + 3 * t * t * (1 - t) * B[2] + t ** 3 * B[3]
            dr.line([pp(x, z) for x, _, z in q], fill=(200, 80, 60) if upp else {'rail': (90, 60, 40)}.get(k, (70, 90, 160) if 'V40' in k else (90, 90, 90)), width=int(br.get(PRE.get(k, VAG), 12) * S)); x, y = pp(B[0, 0], B[0, 2]); dr.ellipse([x - 4, y - 4, x + 4, y + 4], fill=(255, 220, 0))
    im.save(fil)
rita(-4600, -6320, 230, UT[:-4] + '_vast.png'); rita(-1450, -6130, 330, UT[:-4] + '_ost.png'); rita(-3790, -5750, 700, UT[:-4] + '_centrum.png')
