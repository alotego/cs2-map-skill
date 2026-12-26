"""OSM -> få, långa linjer i plan. -> data/work/lines2d.json, preview/vagar_plan.png

Motorväg och ramper behåller sina enkelriktade körbanor. Övriga leder: körbanepar slås ihop till en mittlinje och
läggs in en i taget; det som redan täcks av en parallell linje hoppas över. Varje punkt bär OSM-lagret (bro 1, tunnel -1)."""
from collections import defaultdict
from scipy.ndimage import gaussian_filter1d, median_filter
from scipy.spatial import cKDTree
from common import *
from edits import apply, bridges, cut_self, diamonds

STEP, H = 6.0, 7168.0
EXTRA = {'Avenida Amador', 'Avenida Panamá Pacífico', 'Calzada de Amador', 'Vía Veracruz', 'Viaducto Torrijos-Carter'}      # mindre leder som behövs för sammanhanget


def ways(test):
    out = []
    for e in osm('inner'):
        t = e.get('tags', {}); g = e.get('geometry')
        if e['type'] != 'way' or not g or len(g) < 2 or not test(t): continue
        if t.get('area') == 'yes': continue
        p = xz(g); lay = int(float(t.get('layer', 0) or 0)) if t.get('layer', '0').lstrip('-').isdigit() else 0
        if t.get('bridge', 'no') != 'no': lay = max(lay, 1)
        if t.get('tunnel', 'no') not in ('no', 'building_passage'): lay = min(lay, -1)
        one = t.get('oneway', 'yes' if t.get('highway', '').startswith('motorway') or t.get('junction') == 'roundabout' else 'no')
        if one == '-1': p = p[::-1]; one = 'yes'
        out.append({'p': p, 'lay': np.full(len(p), lay), 'one': one == 'yes', 'name': t.get('name', ''), 'cls': t.get('highway', t.get('railway')), 'ring': t.get('junction') == 'roundabout'})
    return out


key = lambda q: (round(q[0], 1), round(q[1], 1))
unit = lambda v: v / (np.hypot(*v) + 1e-9)


def chain(ws, max_turn=50):
    """Fogar ihop vägbitar ände mot ände, rakast möjliga fortsättning först."""
    ws = [dict(w) for w in ws]; alive = set(range(len(ws)))
    while True:
        ends = defaultdict(list)
        for i in alive:
            w = ws[i]; ends[key(w['p'][0])].append((i, 0)); ends[key(w['p'][-1])].append((i, 1))
        cand = []
        for q, l in ends.items():
            for a in range(len(l)):
                for b in range(a):
                    (i, s), (j, t) = l[a], l[b]
                    if i == j or ws[i]['one'] != ws[j]['one'] or ws[i]['cls'].endswith('_link') != ws[j]['cls'].endswith('_link'): continue
                    if ws[i]['one'] and s == t: continue
                    d = lambda k, e: unit(ws[k]['p'][min(2, len(ws[k]['p']) - 1)] - ws[k]['p'][0]) if e == 0 else unit(ws[k]['p'][-1 - min(2, len(ws[k]['p']) - 1)] - ws[k]['p'][-1])
                    turn = np.degrees(np.arccos(np.clip(-d(i, s) @ d(j, t), -1, 1)))
                    if turn < max_turn: cand.append((turn + (0 if ws[i]['name'] == ws[j]['name'] else 15), i, s, j, t))
        used = set(); cand.sort()
        for _, i, s, j, t in cand:
            if i in used or j in used: continue
            used |= {i, j}; a, b = ws[i], ws[j]
            if a['one']:
                if s == 0: a, b = b, a
                pa, la, pb, lb = a['p'], a['lay'], b['p'], b['lay']
            else:
                pa, la = (a['p'], a['lay']) if s == 1 else (a['p'][::-1], a['lay'][::-1]); pb, lb = (b['p'], b['lay']) if t == 0 else (b['p'][::-1], b['lay'][::-1])
            big = max((ws[i], ws[j]), key=lambda w: len(w['p'])); ws[i] = {**big, 'p': np.vstack([pa, pb[1:]]), 'lay': np.r_[la, lb[1:]]}; alive.discard(j)
        if not used: return [ws[i] for i in alive]


def resample(w, step=STEP):
    p = w['p']; s = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]; keep = np.r_[True, np.diff(s) > 1e-6]; s, p, l = s[keep], p[keep], w['lay'][keep]
    q = np.linspace(0, s[-1], max(2, int(round(s[-1] / step)) + 1)); r = np.column_stack([np.interp(q, s, p[:, 0]), np.interp(q, s, p[:, 1])])
    return {**w, 'p': r, 'lay': l[np.clip(np.searchsorted(s, q, 'left'), 0, len(l) - 1)]}


def heading(p):
    g = np.gradient(p, axis=0); return g / (np.hypot(*g.T)[:, None] + 1e-9)


def smooth(p, m):
    """Mjuk kurva med fasta ändar (m = gaussbredd i meter)."""
    if len(p) < 5: return p
    s = min(m / STEP, len(p) / 6); f = np.linspace(0, 1, len(p))[:, None]; base = p[0] * (1 - f) + p[-1] * f; d = p - base
    n = min(len(p) - 1, int(5 * s) + 2); d = np.vstack([-d[n:0:-1], d, -d[-2:-n - 2:-1]]); return base + gaussian_filter1d(d, s, axis=0)[n:-n]


def clip(w):
    """Delar vid kartkanten; ändar där hamnar exakt på +-7168."""
    p, l = w['p'], w['lay']; inn = np.abs(p).max(1) < H; out = []; i = 0
    def edge(a, b):
        t = min(((np.sign(v) * H - a[k]) / v for k, v in enumerate(b - a) if v and 0 <= (np.sign(v) * H - a[k]) / v <= 1), default=1); q = a + t * (b - a); k = np.abs(q).argmax(); q[k] = np.sign(q[k]) * H; return q
    while i < len(p):
        if not inn[i]: i += 1; continue
        j = i
        while j + 1 < len(p) and inn[j + 1]: j += 1
        a, b = ([edge(p[i], p[i - 1])] if i else []), ([edge(p[j], p[j + 1])] if j + 1 < len(p) else [])
        q = np.vstack(a + [p[i:j + 1]] + b); out.append({**w, 'p': q, 'lay': np.r_[l[[i]] if a else [], l[i:j + 1], l[[j]] if b else []].astype(int)}); i = j + 1
    return out


def midline(ws, reach=34):
    """Flyttar varje enkelriktad körbana till mitten mellan den och den motriktade."""
    P = np.vstack([w['p'] for w in ws]); D = np.vstack([heading(w['p']) for w in ws]); one = np.concatenate([[w['one']] * len(w['p']) for w in ws]); T = cKDTree(P); out = []
    for w in ws:
        if not w['one'] or w['ring']: out.append(w); continue
        h = heading(w['p']); sh = np.zeros(len(h)); left = np.column_stack([-h[:, 1], h[:, 0]])
        for i, near in enumerate(T.query_ball_point(w['p'], reach)):
            v = P[near] - w['p'][i]; ok = one[near] & (D[near] @ h[i] < -.88) & (np.abs(v @ h[i]) < 8); lat = (v @ left[i])[ok]; lat = lat[lat > 3]
            if len(lat): sh[i] = lat.min() / 2
        has = sh > 0; sh = np.interp(np.arange(len(sh)), np.where(has)[0], sh[has]) * (gaussian_filter1d(has.astype(float), 5) > .25) if has.any() else sh
        out.append({**w, 'p': w['p'] + left * gaussian_filter1d(median_filter(sh, 11), 5)[:, None]})
    return out


def merge(ws):
    """Lägger in linjerna en i taget, viktigast och längst först."""
    rank = {'trunk': 0, 'primary': 1, 'secondary': 2}; ws = sorted(ws, key=lambda w: (rank.get(w['cls'].replace('_link', ''), 3), w['cls'].endswith('_link'), -len(w['p']))); net = []
    for w in ws:
        p, l = w['p'], w['lay']
        if net:
            P = np.vstack([n['p'] for n in net]); D = np.vstack([heading(n['p']) for n in net]); T = cKDTree(P); h = heading(p); d, j = T.query(p); par = np.abs((D[j] * h).sum(1)) > .82
            cov = (d < 5) | (par & (d < 17)); cov = median_filter(cov.astype(int), 5, mode='nearest') > 0 if len(cov) > 5 else cov
        else: cov = np.zeros(len(p), bool)
        i = 0
        while i < len(p):
            if cov[i]: i += 1; continue
            k = i
            while k + 1 < len(p) and not cov[k + 1]: k += 1
            q, m = p[i:k + 1], l[i:k + 1]; L = STEP * (len(q) - 1); far = d[i:k + 1].max() if net else 1e9; i = k + 1
            free = (np.abs(q[0]).max() < H - 1 and np.abs(q[-1]).max() < H - 1)
            if L < 60 or (L < 260 and far < 38): continue
            if net:
                for end in (0, -1):
                    if np.abs(q[end]).max() > H - 1: continue
                    dd, jj = T.query(q[end])
                    if dd < 45:
                        n = max(int(dd / STEP), 0); t = np.linspace(0, 1, n + 2)[:, None]; add = (P[jj] * (1 - t) + q[end] * t)[:-1]
                        q = np.vstack([add, q]) if end == 0 else np.vstack([q, add[::-1]]); m = np.r_[np.full(len(add), m[0]), m] if end == 0 else np.r_[m, np.full(len(add), m[-1])]
            net.append({**w, 'p': q, 'lay': m})
    return net


city = ways(lambda t: t.get('highway') in ('trunk', 'primary') or (t.get('highway') == 'secondary' and t.get('name') in EXTRA) or t.get('name') == 'Calzada de Amador')
city = [c for w in chain(city) if len(w['p']) > 1 for c in clip(resample(w))]; city = merge(midline([c for c in city if len(c['p']) > 3]))
moto = [c for w in chain(ways(lambda t: t.get('highway') == 'motorway')) for c in clip(resample(w)) if len(c['p']) > 12]
# minst 17 m mellan motorvägens körbanor
P = np.vstack([w['p'] for w in moto]); D = np.vstack([heading(w['p']) for w in moto]); T = cKDTree(P)
for w in moto:
    h = heading(w['p']); left = np.column_stack([-h[:, 1], h[:, 0]]); sh = np.zeros(len(h))
    for i, near in enumerate(T.query_ball_point(w['p'], 17)):
        v = P[near] - w['p'][i]; lat = (v @ left[i])[(D[near] @ h[i] < -.8) & (np.abs(v @ h[i]) < 7)]
        if len(lat): sh[i] = max(0, 17 - lat.min()) / 2
    w['q'] = w['p'] - left * gaussian_filter1d(sh, 6, mode='nearest')[:, None]
for w in moto: w['orig'], w['p'] = w['p'], w.pop('q')
city = apply(cut_self(city), 'led', moto); before = np.vstack([w['p'] for w in moto]), np.vstack([w['orig'] for w in moto]); moto = apply(moto, 'motorväg', city)
for w in moto:                                                                   # samma index i verkligt och flyttat läge, även efter rättning
    dd, jj = cKDTree(before[0]).query(w['p']); w['orig'] = np.where((dd < 1)[:, None], before[1][jj], w['p'])
ramp = [c for w in chain(ways(lambda t: t.get('highway') in ('motorway_link', 'trunk_link')), 40) for c in clip(resample(w)) if len(c['p']) > 6]
CT, MT = cKDTree(np.vstack([w['p'] for w in city])), cKDTree(np.vstack([w['orig'] for w in moto])); CP, MP = np.vstack([w['p'] for w in city]), np.vstack([w['p'] for w in moto])
keep, todo = [], sorted(ramp, key=lambda w: -len(w['p']))
while todo:                                                                      # flera varv: en ramp får sluta i en ramp som kommer med senare
  before, later = len(keep), []
  for w in todo:
    kinds = []; p = w['p'].copy()
    for end in (0, -1):
        if np.abs(p[end]).max() > H - 1: kinds.append('kant'); continue
        dm, jm = MT.query(p[end]); dc, jc = CT.query(p[end]); dr, jr, kr = 1e9, None, None
        for k in keep:
            dd = np.hypot(*(k['raw'] - p[end]).T)
            if dd.min() < dr: dr, jr, kr = dd.min(), dd.argmin(), k
        opt = min((dm if dm < 6 else 1e9, 'motorväg', MP[jm]), (dr if dr < 6 else 1e9, 'ramp', kr['p'][jr] if kr else None), (dc + 5 if dc < 45 else 1e9, 'led', CP[jc]), key=lambda q: q[0])
        if opt[0] > 1e8: kinds.append(None); continue
        kinds.append(opt[1]); f = np.clip(1 - np.arange(len(p)) / min(20, len(p) - 1), 0, 1)[:, None]; f = f if end == 0 else f[::-1]; p = p + (opt[2] - p[end]) * f
    if None in kinds or 'motorväg' not in kinds and 'ramp' not in kinds: later.append(w); continue
    keep.append({**w, 'raw': w['p'], 'p': p, 'ends': kinds})
  todo = later if len(keep) > before else []
print('ramper med', len(keep), 'av', len(ramp)); keep = apply(keep, 'ramp', moto + city); streets, extra = diamonds(city, moto); city = bridges(city + streets); keep += extra
rail = [c for w in chain(ways(lambda t: t.get('railway') == 'rail' and t.get('gauge') != '1524' and t.get('service') not in ('yard', 'siding', 'crossover')), 25) for c in clip(resample(w)) if len(c['p']) > 40]

lines = {}
for kind, ws, sm in (('led', city, 14), ('motorväg', moto, 14), ('ramp', keep, 8), ('järnväg', rail, 20)):
    for i, w in enumerate(ws): lines[f'{kind}_{i:03}'] = {'kind': kind, 'cls': w['cls'], 'name': w['name'], 'points': np.round(smooth(w['p'], sm), 2).tolist(), 'layer': [int(v) for v in w['lay']]}
    print(f'{kind:9} {len(ws):4} linjer {sum(len(w["p"]) for w in ws) * STEP / 1000:7.1f} km  längsta', [(w['name'][:22], round(len(w['p']) * STEP)) for w in sorted(ws, key=lambda w: -len(w['p']))[:7]])
json.dump(lines, open(ROOT / 'data/work/lines2d.json', 'w', encoding='utf-8'), ensure_ascii=False)

# lösa ändar
pts = {k: np.array(v['points']) for k, v in lines.items()}
for k, p in pts.items():
    for e in (0, -1):
        if np.abs(p[e]).max() > H - 1: continue
        d = min(np.hypot(*(q - p[e]).T).min() for j, q in pts.items() if j != k)
        if d > 8: print(f'lös ände {k} {lines[k]["name"]} ({p[e][0]:.0f},{p[e][1]:.0f}) avstånd {d:.0f}, linjens längd {len(p) * STEP:.0f}')
im = Image.open(ROOT / 'preview/hojdkarta.png').convert('RGB').resize((2000, 2000)); im = Image.blend(im, Image.new('RGB', im.size, 'white'), .45); d = ImageDraw.Draw(im)
COL = {'led': (225, 130, 20), 'motorväg': (190, 20, 30), 'ramp': (150, 60, 190), 'järnväg': (0, 0, 0)}
for k, p in pts.items():
    q = [((x + H) / 14336 * 2000, (H - z) / 14336 * 2000) for x, z in p]; d.line(q, fill=COL[lines[k]['kind']], width=3 if lines[k]['kind'] != 'ramp' else 2)
    for e in (q[0], q[-1]): d.ellipse([e[0] - 3, e[1] - 3, e[0] + 3, e[1] + 3], outline=(0, 60, 200))
im.save(ROOT / 'preview/vagar_plan.png')
