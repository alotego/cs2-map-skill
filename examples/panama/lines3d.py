"""Knyter ihop linjerna, löser alla höjder gemensamt och formar marken.
-> data/work/lines.json (för roads.py), out/heightmap_vagar.png, data/work/korsningar.json

Höjdlösning: minsta kvadrat mot marken plus mjukhet, med olikheter (lutning, fri höjd, vatten) som aktiva straff."""
import sys
from scipy.ndimage import distance_transform_edt as edt, map_coordinates
from scipy.sparse import coo_matrix, diags
from scipy.sparse.linalg import spsolve
from scipy.spatial import cKDTree
from common import *
from edits import spread, steepen

H, STEP = 7168.0, 6.0
SLOPE = {'motorväg': .045, 'led': .07, 'ramp': .065, 'järnväg': .02}; HALF = {'motorväg': 9, 'led': 13, 'ramp': 7, 'järnväg': 9}
PREFAB = {'motorväg': 'Highway Oneway - 2 lanes', 'ramp': 'Highway Oneway - 1 lane', 'led': 'Small Road', 'järnväg': 'Double Train Track'}
T = np.array(Image.open(ROOT / 'out/heightmap.png')) / 65535 * 4096; B = np.load(ROOT / 'data/work/bodies.npz'); LEV = json.load(open(ROOT / 'data/work/levels.json'))
at = lambda A, p, o=1: map_coordinates(A, [(H - p[:, 1]) / 3.5 - .5, (p[:, 0] + H) / 3.5 - .5], order=o, mode='nearest')
L = json.load(open(ROOT / 'data/work/lines2d.json', encoding='utf-8')); X = {}
rails = sorted((k for k, v in L.items() if v['kind'] == 'järnväg'), key=lambda k: -len(L[k]['points']))
for k, v in L.items():
    if v['kind'] == 'järnväg' and k != rails[0]: continue                  # en dubbelspårig huvudlinje; bangården bygger spelaren
    length = STEP * len(v['points']); edges = [max(abs(c) for c in v['points'][e]) > H - 30 for e in (0, -1)]
    if v['kind'] == 'ramp' and length < 100 or v['kind'] == 'led' and all(edges) and length < 1500: print('utelämnad', k, v['name'], length); continue
    X[k] = {**v, 'p': np.array(v['points']), 'lay': np.array(v['layer'])}


def resample(v, step=STEP):
    p = v['p']; s = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]; q = np.linspace(0, s[-1], max(3, int(round(s[-1] / step)) + 1))
    v['lay'] = v['lay'][np.clip(np.round(np.interp(q, s, np.arange(len(p)))).astype(int), 0, len(p) - 1)]; v['p'] = np.column_stack([np.interp(q, s, p[:, 0]), np.interp(q, s, p[:, 1])])


# --- 1. ändar -----------------------------------------------------------------------------------------------------
for k, v in X.items():
    for e in (0, -1):
        q = v['p'][e]; i = np.abs(q).argmax()
        if -30 < H - abs(q[i]) < 0: v['p'][e][i] = np.sign(q[i]) * H; continue
        if .001 < H - abs(q[i]) < 30: n = q.copy(); n[i] = np.sign(q[i]) * H; v['p'] = np.vstack([n, v['p']]) if e == 0 else np.vstack([v['p'], n]); v['lay'] = np.r_[v['lay'][0], v['lay']] if e == 0 else np.r_[v['lay'], v['lay'][-1]]
    resample(v)
city_half = lambda v: 4 if v['kind'] == 'ramp' else 6 if v['kind'] in ('motorväg', 'järnväg') else 12 if v['cls'] in ('trunk', 'primary') else 8
spread(X, {k: city_half(v) for k, v in X.items()})
HOST = {'led': ('led',), 'ramp': ('motorväg', 'led', 'ramp'), 'motorväg': ('led', 'motorväg'), 'järnväg': ()}
order = {'led': 0, 'motorväg': 1, 'ramp': 2, 'järnväg': 3}; nodes = {k: [] for k in X}; joints = []; dead = []
for k in sorted(X, key=lambda k: (order[X[k]['kind']], -len(X[k]['p']))):
    v = X[k]
    for e in (0, -1):
        q = v['p'][e].copy()
        if np.abs(q).max() > H - .01: continue
        best = None
        for j, w in X.items():
            if j == k or w['kind'] not in HOST[v['kind']]: continue
            d = np.hypot(*(w['p'] - q).T); i = d.argmin(); lim = {'led': 115, 'motorväg': 60, 'ramp': 45}[v['kind']]
            cost = d[i] + (100 if v['kind'] == 'motorväg' and w['kind'] != 'led' else 0)            # motorväg slutar hellre i en led än i en annan körbana
            if d[i] < lim and (best is None or cost < best[3] - .5): best = (d[i], j, i, cost)
        if best is None: dead.append((k, q.round().tolist())); continue
        d, j, i, _ = best; w = X[j]; n = len(w['p'])
        if v['kind'] != 'led':                                                                 # sluta vid sista korsningen med samma väg, inte efter den
            back = range(1, min(16, len(v['p']) - 12)); tail = [m for m in back if np.hypot(*(w['p'] - v['p'][m if e == 0 else -1 - m]).T).min() < 4]
            if tail:
                m = max(tail); v['p'], v['lay'] = (v['p'][m:], v['lay'][m:]) if e == 0 else (v['p'][:-m], v['lay'][:-m]); nodes[k] = [a - m for a in nodes[k]] if e == 0 else nodes[k]
                q = v['p'][e].copy(); i = int(np.hypot(*(w['p'] - q).T).argmin())
        old = [m for m in nodes[j] + [0, n - 1] if abs(m - i) * STEP < 27]                    # undvik mycket korta bitar mellan noder
        if old: i = min(old, key=lambda m: abs(m - i))
        nodes[j].append(i); target = w['p'][i]; m = min(len(v['p']) - 1, 14); f = np.clip(1 - np.arange(len(v['p'])) / m, 0, 1); f = f * f * (3 - 2 * f); f = f if e == 0 else f[::-1]
        g = np.hypot(*(target - q))
        if g < 50: v['p'] = v['p'] + (target - q) * f[:, None]
        else:
            t = np.linspace(0, 1, int(g / STEP) + 2)[:, None]; add = (target * (1 - t) + q * t)[:-1]; pad = np.full(len(add), v['lay'][e])
            v['p'], v['lay'] = (np.vstack([add, v['p']]), np.r_[pad, v['lay']]) if e == 0 else (np.vstack([v['p'], add[::-1]]), np.r_[v['lay'], pad]); nodes[k] = [a + len(add) for a in nodes[k]] if e == 0 else nodes[k]
        joints.append((k, e, j, i, target.copy()))
steepen(X, joints, {k: city_half(v) for k, v in X.items()})
# spåret ska ligga minst 24 m från väg som inte korsas
r = X[rails[0]]; city = np.vstack([v['p'] for v in X.values() if v['kind'] != 'järnväg']); TT = cKDTree(city)
for _ in range(60):
    d, j = TT.query(r['p']); away = (r['p'] - city[j]) / (d[:, None] + 1e-6); push = np.where((d < 26)[:, None], away * (26 - np.minimum(d, 26))[:, None] * .3, 0); push[0] = 0
    r['p'] = r['p'] + push; q = r['p']; q[1:-1] = .5 * q[1:-1] + .25 * (q[:-2] + q[2:])
print('dubbelspår mot väg, minsta avstånd', TT.query(r['p'])[0].min().round(1)); print('återvändsgator', dead)

# --- 2. variabler och korsningar ------------------------------------------------------------------------------------
off = {}; n = 0
for k, v in X.items(): off[k] = n; n += len(v['p'])
P = np.vstack([v['p'] for v in X.values()]); lay = np.concatenate([v['lay'] for v in X.values()]); kind = np.concatenate([[v['kind']] * len(v['p']) for v in X.values()])
end_of = {}; eq = []
for k, e, j, i, tg in joints:
    a = off[k] + (0 if e == 0 else len(X[k]['p']) - 1); b = off[j] + int(np.hypot(*(X[j]['p'] - tg).T).argmin()); eq.append((a, b))
seg = np.array([i for k, v in X.items() for i in range(off[k], off[k] + len(v['p']) - 1)]); own = np.concatenate([[c] * (len(v['p']) - 1) for c, v in enumerate(X.values())]); keys = list(X); mid = (P[seg] + P[seg + 1]) / 2
LEVEL = json.load(open(ROOT / 'data/rattningar.json', encoding='utf-8')).get('plankorsning', []); sep, level = [], []; J = np.array([P[b] for _, b in eq])
for a, b in cKDTree(mid).query_pairs(STEP + 1, output_type='ndarray'):
    if own[a] == own[b]: continue
    p, r1, q, s1 = P[seg[a]], P[seg[a] + 1] - P[seg[a]], P[seg[b]], P[seg[b] + 1] - P[seg[b]]; den = r1[0] * s1[1] - r1[1] * s1[0]
    if abs(den) < 1e-6: continue
    t, u = ((q - p)[0] * s1[1] - (q - p)[1] * s1[0]) / den, ((q - p)[0] * r1[1] - (q - p)[1] * r1[0]) / den
    if not (0 <= t < 1 and 0 <= u < 1): continue
    c = p + t * r1
    if any(np.hypot(*(c - q)) < 45 for q in LEVEL): level.append((seg[a], seg[b])); continue
    ka, kb = X[keys[own[a]]], X[keys[own[b]]]
    if any((own[a] == keys.index(x[0]) and own[b] == keys.index(x[2]) or own[b] == keys.index(x[0]) and own[a] == keys.index(x[2])) and np.hypot(*(x[4] - c)) < 20 for x in joints): continue
    na, nb = keys[own[a]], keys[own[b]]; hit = [{x[0], x[2]} for x in joints if np.hypot(*(x[4] - c)) < 45]      # möts redan i samma nod
    if any(na in h1 and nb in h2 and h1 & h2 for h1 in hit for h2 in hit): continue
    win = lambda i: (lambda z: z[np.abs(z).argmax()])(lay[max(0, i - 3):i + 4]); la, lb = win(seg[a]), win(seg[b]); K2 = {ka['kind'], kb['kind']}
    if la == lb:
        if K2 in ({'led'}, {'led', 'järnväg'}): level.append((seg[a], seg[b])); continue
        up = {'ramp': 1, 'motorväg': 2, 'led': 0, 'järnväg': 0}; la, lb = up[ka['kind']], up[kb['kind']]
        if la == lb: la += 1
    sep.append((seg[a], seg[b]) if la > lb else (seg[b], seg[a]))
print('delade noder', len(eq), ' plankorsningar', len(level), ' planskilda', len(sep))

# --- 3. höjder ------------------------------------------------------------------------------------------------------
g = at(T, P); lakes = [(LEV[k], B[k]) for k in B.files if k != 'hav']; lo = np.full(n, LIFT + 2.5); NW = np.s_[:2400, :1600]
for lv, m in lakes:
    d = np.full(T.shape, 1e4, 'float32'); d[NW] = edt(~m[NW]) * 3.5; lo = np.where(at(d, P) < 45, np.maximum(lo, lv + 2), lo)
sea = at(B['hav'].astype('float32'), P) > .4; over = sea & (lay >= 1); lo[over] = LIFT + 8
canal = np.where((kind == 'led') & over & (P[:, 0] < -2300) & (P[:, 1] < -1000) & (P[:, 1] > -2400))[0]      # Puente de las Américas
if len(canal): deep = canal[at(T, P[canal]) < LIFT - 14]; print('huvudspann', len(deep) * STEP, 'm'); lo[deep] = LIFT + 50
w = np.where(lay >= 1, .002, 1.0); w[lay < 0] = .3; t = np.maximum(np.where(lay < 0, g - 7, g), lo)
for k, v in X.items():
    a = slice(off[k], off[k] + len(v['p'])); z = t[a]; t[a] = np.convolve(np.pad(z, 5, 'edge'), np.ones(11) / 11, 'valid')
rows = []; rhs = []; wt = []
def add(idx, co, b, ww): rows.append((idx, co)); rhs.append(b); wt.append(ww)
i2 = np.array([i for k, v in X.items() for i in range(off[k] + 1, off[k] + len(v['p']) - 1)]); dl = np.hypot(*(P[seg + 1] - P[seg]).T); sl = np.array([SLOPE[kind[i]] for i in seg]) * dl
def mat(I, C):
    I = np.asarray(I); r = np.repeat(np.arange(len(I)), I.shape[1]); return coo_matrix((np.tile(C, len(I)), (r, I.ravel())), shape=(len(I), n)).tocsr()
D2 = mat(np.column_stack([i2 - 1, i2, i2 + 1]), [1., -2., 1.]); D1 = mat(np.column_stack([seg, seg + 1]), [-1., 1.]); E = mat(eq + level, [1., -1.]); S = mat(sep, [1., -1.]); I = diags(np.ones(n)).tocsr()
base = I.T @ diags(w) @ I + 60 * D2.T @ D2 + 1e5 * E.T @ E; b0 = w * t; act = np.zeros(n + 2 * len(seg) + len(sep), bool); y = spsolve(base.tocsc(), b0)
for it in range(80):
    s = D1 @ y; new = np.r_[y < lo - .02, s > sl * 1.01, s < -sl * 1.01, S @ y < 8.9]; lam = 40 * min(1, .1 + it / 40) * (1 + it / 4)
    act = new | (act & (np.r_[y < lo + .02, s > sl * .98, s < -sl * .98, S @ y < 9.02]))
    a, u, dn, c = np.split(act, [n, n + len(seg), n + 2 * len(seg)]); A = base + lam * 5 * diags(a.astype(float)) + lam * 20 * D1.T @ diags((u | dn).astype(float)) @ D1 + lam * 10 * S.T @ diags(c.astype(float)) @ S
    y = spsolve(A.tocsc(), b0 + lam * 5 * a * lo + lam * 20 * D1.T @ (u * sl - dn * sl) + lam * 10 * S.T @ (c * 9.0))
s = np.abs(D1 @ y) / dl
for q in SLOPE: z = s[[kind[i] == q for i in seg]]; print(f'{q:9} lutning 99 % {np.percentile(z, 99):.1%} max {z.max():.1%}')
print('planskilda, minsta höjdskillnad', np.sort(S @ y)[:6].round(1), ' noder, största fel', np.abs(E @ y).max().round(2), ' under vattenkrav', (y < lo - .5).sum(), ' högsta bro', (y - LIFT)[over].max().round(1))

for i in np.argsort(S @ y)[:3]: print('  trång korsning', P[sep[i][0]].round(), [keys[np.searchsorted(list(off.values()), q, 'right') - 1] for q in sep[i]], (S @ y)[i].round(1))
ow = np.array([keys[c] for c in own]); bad = s > np.array([SLOPE[kind[i]] for i in seg]) * 1.12
for k in keys:
    m = bad & (ow == k)
    if m.any(): j = seg[m]; print(f'  brant {k} {X[k]["name"][:24]:24} {m.sum() * STEP:.0f} m, max {s[m].max():.1%} vid {P[j[s[m].argmax()]].round()} y {y[j].min() - LIFT:.0f}..{y[j].max() - LIFT:.0f} mark {g[j].min() - LIFT:.0f}..{g[j].max() - LIFT:.0f} krav {lo[j].min() - LIFT:.0f}..{lo[j].max() - LIFT:.0f}')
for k, e, j, i, tg in joints:
    a, b = off[k] + (0 if e == 0 else len(X[k]['p']) - 1), off[j] + int(np.hypot(*(X[j]['p'] - tg).T).argmin())
    if abs(y[a] - y[b]) > .25: print('  nodfel', k, j, tg.round(), (y[a] - y[b]).round(2))

# --- 4. mark --------------------------------------------------------------------------------------------------------
bridge = (lay >= 1) & (sea | (y - g > 4.5)); tree = cKDTree(P)
for hi, low in sep: near = tree.query_ball_point(P[hi], HALF[kind[low]] + 16); hk = np.searchsorted(list(off.values()), hi, 'right'); bridge[[i for i in near if np.searchsorted(list(off.values()), i, 'right') == hk]] = True
U, Lw = np.full(T.shape, 1e9, 'float32'), np.full(T.shape, -1e9, 'float32'); core = np.full(T.shape, 1e9, 'float32'); cy = np.zeros(T.shape, 'float32')
for k, v in X.items():
    a = np.arange(off[k], off[k] + len(v['p'])); hw = HALF[v['kind']]; hw = 9 if 'Amador' in v['name'] else hw; fine = np.linspace(0, len(a) - 1, len(a) * 5); fx = np.interp(fine, a - a[0], P[a, 0]); fz = np.interp(fine, a - a[0], P[a, 1]); fy = np.interp(fine, a - a[0], y[a]); fb = bridge[a][np.round(fine).astype(int)]
    rr = 70
    for lo_i in range(0, len(fine), 400):                                       # i bitar: litet fönster per bit
        z = slice(max(0, lo_i - 5), lo_i + 405); x_, z_, y_, b_ = fx[z], fz[z], fy[z], fb[z]
        c0, c1 = int(max(0, (x_.min() - rr + H) / 3.5)), int(min(4096, (x_.max() + rr + H) / 3.5 + 1)); r0, r1 = int(max(0, (H - z_.max() - rr) / 3.5)), int(min(4096, (H - z_.min() + rr) / 3.5 + 1)); W = np.s_[r0:r1, c0:c1]
        gx, gz = np.meshgrid((np.arange(c0, c1) + .5) * 3.5 - H, H - (np.arange(r0, r1) + .5) * 3.5); q = np.column_stack([gx.ravel(), gz.ravel()])
        d, j = cKDTree(np.column_stack([x_, z_])).query(q, distance_upper_bound=rr); ok = np.isfinite(d); d, j = d[ok], j[ok]; m = np.zeros(gx.shape, bool).ravel(); m[ok] = True; m = m.reshape(gx.shape); yy = y_[j] - .15; ex = np.maximum(d - hw, 0) / 2; br = b_[j]
        under = np.where(br, 1.0, 0)                                            # under en bro räcker det att marken inte sticker upp
        U[W][m] = np.minimum(U[W][m], yy - under + ex); Lw[W][m] = np.maximum(Lw[W][m], np.where(br, -1e9, yy - ex)); c = np.where((d < hw) & ~br, d / hw, 1e9); f = c < core[W][m]
        t1 = core[W]; t2 = cy[W]; v1, v2 = t1[m], t2[m]; v1[f] = c[f]; v2[f] = yy[f]; t1[m] = v1; t2[m] = v2
N2 = np.clip(T, np.minimum(Lw, U), np.maximum(U, np.minimum(Lw, U))); N2 = np.where(core < 1e8, np.minimum(cy, U + .3), N2)
wet = np.any([B[k] for k in B.files], 0); keepw = wet & (core > 1e8) & (Lw < T); N2 = np.where(keepw, T, N2)
im = Image.fromarray(np.round(N2 / 4096 * 65535).astype(np.uint16)); im.save(ROOT / 'out/heightmap_vagar.png'); ch = np.abs(N2 - T) > .1; print(f'mark ändrad på {ch.sum() * 12.25 / 1e4:.0f} ha, schakt max {(T - N2).max():.0f} m, bank max {(N2 - T).max():.0f} m')

out = {}
for k, v in X.items():
    a = np.arange(off[k], off[k] + len(v['p'])); fixed = {0, len(a) - 1} | {q - off[k] for pair in eq + level for q in pair if off[k] <= q < off[k] + len(a)}; idx = sorted(fixed); pick = []
    for u, z in zip(idx[:-1], idx[1:]): pick += list(np.unique(np.linspace(u, z, max(1, round((z - u) / 5)) + 1).round().astype(int)))
    pick = sorted(set(pick)); out[k] = {'prefab': 'Medium Road' if v['cls'] in ('trunk', 'primary') and 'Amador' not in v['name'] else PREFAB[v['kind']], 'label': v['name'], 'kind': v['kind'], 'cls': v['cls'], 'points': [[round(float(P[a[i], 0]), 3), round(float(y[a[i]]), 3), round(float(P[a[i], 1]), 3)] for i in pick]}
for k, e, j, i, tg in joints: out[k]['points'][e] = [round(float(tg[0]), 3), out[k]['points'][e][1], round(float(tg[1]), 3)]
json.dump(out, open(ROOT / 'data/work/lines.json', 'w', encoding='utf-8'), ensure_ascii=False); json.dump({'planskilda': P[[a for a, _ in sep]].round().tolist(), 'plan': P[[a for a, _ in level]].round().tolist()}, open(ROOT / 'data/work/korsningar.json', 'w'))
