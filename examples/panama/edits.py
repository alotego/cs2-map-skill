"""Rättningar i plan, före höjdlösningen. Allmänna regler först, sedan platsens egna (data/rattningar.json).
En linje pekas ut med sort, del av namnet och en punkt den passerar nära, aldrig med löpnummer: numren ändras så fort urvalet ändras."""
from scipy.ndimage import gaussian_filter1d
from scipy.spatial import cKDTree
from common import *
STEP = 6.0


def cut_self(ws, near=12, gap=10):
    """En väg som går ut och tillbaka på sig själv (vändslinga, hopslagna körbanor) kapas vid vändpunkten."""
    for w in ws:
        p = w['p']; T = cKDTree(p); back = [i for i, l in enumerate(T.query_ball_point(p, near)) if any(j < i - gap for j in l)]
        if len(back) * STEP > 60:
            end = back[0]; mate = min(j for j in T.query_ball_point(p[end], near)); keep = (end + mate) // 2 if mate < end else end
            print(f'  självtäckande: {w["name"]} {len(p) * STEP:.0f} m kapas till {keep * STEP:.0f} m vid {p[keep].round()}'); w['p'], w['lay'] = p[:keep + 1], w['lay'][:keep + 1]
    return ws


def find(ws, e):
    pts = e.get('through', [e['near']]); c = [(max(np.hypot(*(w['p'] - q).T).min() for q in pts), i) for i, w in enumerate(ws) if e.get('name', '') in w['name']]
    if not c or min(c)[0] > e.get('within', 25): raise SystemExit(f'ERROR hittar ingen linje för {e}: närmast {min(c)[0] if c else None}')
    return ws[min(c)[1]]


def dense(q):
    q = np.array(q, float); s = np.r_[0, np.cumsum(np.hypot(*np.diff(q, axis=0).T))]; t = np.linspace(0, s[-1], max(3, int(s[-1] / STEP) + 1)); return np.column_stack([np.interp(t, s, q[:, 0]), np.interp(t, s, q[:, 1])])


def apply(ws, group, others=None):
    for e in json.load(open(ROOT / 'data/rattningar.json', encoding='utf-8')).get(group, []):
        w = find(ws, e); p = w['p']; do = e['do']; at = lambda q: int(np.hypot(*(p - q).T).argmin())
        if do == 'drop': ws = [x for x in ws if x is not w]
        elif do == 'path':                                                       # byt sträckan mellan två punkter mot en egen väg
            i, j = sorted((at(e['from']), at(e['to']))); mid = np.array(e['via'], float); dd = lambda u, v: np.hypot(*(u - v)); ok = dd(p[i], mid[0]) < dd(p[i], mid[-1]) if e.get('new_end') and not e.get('new_start') else dd(p[j], mid[-1]) < dd(p[j], mid[0]) if e.get('new_start') and not e.get('new_end') else dd(p[i], mid[0]) < dd(p[j], mid[0]); mid = mid if ok else mid[::-1]
            head = p[:i] if not e.get('new_start') else p[:0]; tail = p[j + 1:] if not e.get('new_end') else p[:0]
            new = dense(np.vstack([*([p[[i]]] if len(head) else []), mid, *([p[[j]]] if len(tail) else [])])); w['p'] = np.vstack([head, new, tail]); w['lay'] = np.r_[w['lay'][:len(head)], np.full(len(new), e.get('layer', 0)), w['lay'][len(w['lay']) - len(tail):] if len(tail) else []].astype(int)
        elif do == 'beside':                                                     # lägg vägen på fast avstånd bredvid en annan
            o = find(others, e['along'])['p']; a, b = (int(np.hypot(*(o - e[k]).T).argmin()) for k in ('from', 'to')); s = 1 if b > a else -1; q = o[a:b + s:s]; g = np.gradient(q, axis=0); g /= np.hypot(*g.T)[:, None]; q = q + np.column_stack([-g[:, 1], g[:, 0]]) * e['left']
            i, j = at(e['leave']), at(e['rejoin']); flip = i > j
            if flip: q = q[::-1]; i, j = j, i
            if e.get('open'):                                                    # linjen börjar eller slutar här, bredvid
                lo, hi = i < 25, j > len(p) - 25; new = dense(np.vstack([*([] if lo else [p[[i]]]), q[::4], q[-1:], *([] if hi and not lo else [p[[j]]])])); a_, b_ = p[:0] if lo else p[:i], p[j + 1:] if not (hi and not lo) else p[:0]
            else: new = dense(np.vstack([p[[i]], q[::4], p[[j]]])); a_, b_ = p[:i], p[j + 1:]
            w['p'] = np.vstack([a_, new, b_]); w['lay'] = np.r_[w['lay'][:len(a_)], np.zeros(len(new), int), w['lay'][len(w['lay']) - len(b_):] if len(b_) else []].astype(int)
        elif do == 'merge':                                                      # avsluta linjen i en annan, med mjuk övergång
            o = find([x for x in ws + (others or []) if x is not w], e['into'])['p']; i = at(e['near_end']); t = o[int(np.hypot(*(o - e['near_end']).T).argmin())]; end = e['end']; q = p[:i + 1] if end == -1 else p[i:]; l = w['lay'][:i + 1] if end == -1 else w['lay'][i:]
            m = min(len(q) - 1, int(e.get('blend', 150) / STEP)); f = np.clip(1 - np.arange(len(q)) / m, 0, 1); f = f * f * (3 - 2 * f); f = f[::-1] if end == -1 else f; w['p'], w['lay'] = q + (t - q[end]) * f[:, None], l
        elif do == 'join':                                                       # två linjer blir en genomgående väg
            o = find([x for x in ws if x is not w], e['with']); q = o['p']; c = min(((np.hypot(*(p[a_] - q[b_])), a_, b_) for a_ in (0, -1) for b_ in (0, -1))); A, la = (p, w['lay']) if c[1] == -1 else (p[::-1], w['lay'][::-1]); C, lc = (q, o['lay']) if c[2] == 0 else (q[::-1], o['lay'][::-1])
            if c[0] > 60: raise SystemExit(f'ERROR join: {c[0]:.0f} m mellan ändarna')
            k = 1 if c[0] < 1 else 0; w['p'], w['lay'] = np.vstack([A, C[k:]]), np.r_[la, lc[k:]]; w['one'] = False; ws = [x for x in ws if x is not o]
        elif do == 'cut': i = at(e['near_end']); w['p'], w['lay'] = (p[:i + 1], w['lay'][:i + 1]) if e['end'] == -1 else (p[i:], w['lay'][i:])
        else: raise SystemExit(f'ERROR okänd rättning {do}')
        print('  rättning', group, do, e.get('name', ''), e['near'])
    return ws


def bridges(city):
    """"forbindelser": gator mellan två leder, ändarna läggs på närmaste led. "broar": vilken väg som går överst, och var."""
    D = json.load(open(ROOT / 'data/rattningar.json', encoding='utf-8')); T = cKDTree(np.vstack([w['p'] for w in city])); new = []
    for e in D.get('forbindelser', []):
        q = np.array(e['street'], float); d, j = T.query(q[[0, -1]])
        if d.max() > 40: raise SystemExit(f'ERROR förbindelse {e["name"]}: änden är {d.max():.0f} m från närmaste led')
        q[0], q[-1] = T.data[j]; q = dense(q); new.append({'p': q, 'lay': np.zeros(len(q), int), 'name': e.get('label', ''), 'cls': 'secondary', 'one': False, 'ring': False}); print('  förbindelse', e['name'], f'{len(q) * STEP:.0f} m')
    for e in D.get('broar', []):
        w = find(city, {'name': e['over'], 'near': e['at'], 'within': 30})
        for x in city: m = np.hypot(*(x['p'] - e['at']).T) < 60; x['lay'] = np.where(m, 1 if x is w else 0, x['lay'])
        print('  bro', e['name'], w['name'], e['at'])
    return city + new


def diamonds(city, moto, reach=300, out=48):
    """Förenklad trafikplats: en gata på bro över motorvägen och fyra ramper. Ger (nya gator, nya ramper).
    data/rattningar.json, "ruter": {"at": punkt på motorvägen, "street": [punkt på en led, ..., punkt på andra sidan], "name"}."""
    streets, ramps = [], []
    for e in json.load(open(ROOT / 'data/rattningar.json', encoding='utf-8')).get('ruter', []):
        q = dense(e['street']); T = cKDTree(np.vstack([w['p'] for w in city])); q = np.vstack([T.data[T.query(q[0])[1]], q[1:]]); lanes = sorted(moto, key=lambda w: np.hypot(*(w['p'] - e['at']).T).min())[:2]
        dist = np.min([cKDTree(w['p']).query(q)[0] for w in lanes], axis=0); streets.append({'p': q, 'lay': (dist < 60).astype(int), 'name': e['name'], 'cls': 'secondary', 'one': False, 'ring': False}); far = 0
        for w in lanes:
            p = w['p']; d = np.hypot(*(p[:, None] - q[None]).transpose(2, 0, 1)); c, m = np.unravel_index(d.argmin(), d.shape); h = np.gradient(p, axis=0); h /= np.hypot(*h.T)[:, None]; r = np.column_stack([h[:, 1], -h[:, 0]])
            s = ((q - p[c]) @ r[c]); n = int(np.abs(s - out).argmin()); far = max(far, n); j = int(reach / STEP)          # gatans punkt på körbanans högra sida
            if c - j < 0 or c + j >= len(p): raise SystemExit(f'ERROR ruter {e["name"]}: motorvägen är för kort')
            for a, sg in ((c - j, 1), (c + j, -1)):
                k = np.arange(0, j - 5); f = k / k[-1]; f = f * f * (3 - 2 * f); pts = p[a + sg * k] + r[a + sg * k] * (f * out * .8)[:, None]; pts = dense(np.vstack([pts[::3], q[n]])); pts = pts if sg == 1 else pts[::-1]
                ramps.append({'p': pts, 'lay': np.zeros(len(pts), int), 'name': '', 'cls': 'motorway_link', 'one': True, 'ring': False})
        print('  ruter', e['name'], e['at'], f'gata {len(q) * STEP:.0f} m'); streets[-1]['p'], streets[-1]['lay'] = q[:far + 1], streets[-1]['lay'][:far + 1]
    return streets, ramps


def spread(X, half, margin=1.0, rounds=60, taper=110, soft=48):
    """Knuffar isär nästan parallella linjer som inte får plats bredvid varandra.
    Sidan bestäms en gång, i utgångsläget, så att linjer aldrig byter plats. Kring en korsning i plan och nära en gemensam ände görs inget.
    Bara den samlade flytten jämnas ut (gaussbredd soft meter), aldrig vägens egen form."""
    keys = list(X); mv = {'motorväg': .0, 'led': .4, 'ramp': 1.0, 'järnväg': 0}; P0 = {k: X[k]['p'].copy() for k in keys}; jobs = []
    head = {k: (lambda g: g / (np.hypot(*g.T)[:, None] + 1e-9))(np.gradient(P0[k], axis=0)) for k in keys}; tree = {k: cKDTree(P0[k]) for k in keys}
    for x, a in enumerate(keys):
        for b in keys[:x]:
            need = half[a] + half[b] + margin; d, j = tree[b].query(P0[a], distance_upper_bound=need + 25); ok = np.isfinite(d)
            if ok.sum() < 4: continue
            i = np.where(ok)[0]; j = j[ok]; n = np.column_stack([-head[b][j, 1], head[b][j, 0]]); side = ((P0[a][i] - P0[b][j]) * n).sum(1); par = np.abs((head[a][i] * head[b][j]).sum(1)) > .93
            f = par.astype(float); run = np.split(np.arange(len(i)), np.where(np.diff(i) > 1)[0] + 1)
            for r in run:                                                        # korsar linjerna varandra här?
                for c in r[1:][np.sign(side[r[1:]]) != np.sign(side[r[:-1]])]: f[r] = np.minimum(f[r], np.clip((np.abs(r - c) * STEP - 60) / taper, 0, 1))
            for l, o in ((a, b), (b, a)):                                        # gemensam ände
                for e in (P0[l][0], P0[l][-1]):
                    if tree[o].query(e)[0] < 20: f = np.minimum(f, np.clip((np.hypot(*(P0[a][i] - e).T) - 25) / taper, 0, 1))
            if f.max() > 0: jobs.append((a, b, i, j, np.where(side >= 0, 1, -1), f, need))
    U = {k: np.zeros_like(P0[k]) for k in keys}
    for _ in range(rounds):
        S = {k: np.zeros_like(P0[k]) for k in keys}
        for a, b, i, j, sd, f, need in jobs:
            n = np.column_stack([-head[b][j, 1], head[b][j, 0]]); g = ((P0[a][i] + U[a][i] - P0[b][j] - U[b][j]) * n).sum(1) * sd; lack = np.maximum(need - g, 0) * f; ma, mb = mv[X[a]['kind']], mv[X[b]['kind']]
            if ma + mb == 0: continue
            push = n * (sd * lack)[:, None]; S[a][i] += push * ma / (ma + mb) * .5; np.add.at(S[b], j, -push * mb / (ma + mb) * .5)
        for k in keys:
            m = len(P0[k]); q = U[k] + np.clip(S[k], -4, 4); fix = np.clip(np.minimum(np.arange(m), np.arange(m)[::-1]) * STEP / 60, 0, 1)[:, None]; U[k] = gaussian_filter1d(q, soft / STEP / 4, axis=0, mode='nearest') * fix
    for k in keys: X[k]['p'] = P0[k] + U[k]
    print('  isärflyttning, största flytt i meter:', {k: round(float(np.hypot(*U[k].T).max())) for k in keys if np.hypot(*U[k].T).max() > 3})


def steepen(X, joints, half, limit=30, angle=60, radius=30, room=3):
    """Ramper och motorvägar som möter en gata nästan parallellt: vägkropparna ligger då på varandra i 30-60 m.
    Linjen följs tills den ligger fri från gatan (halva bredderna + room) och svänger där in mot gatan i angle grader. Noden flyttas alltså längs gatan.
    Ändrar X och joints på plats. Skriver ut det som inte går."""
    unit = lambda v: v / (np.hypot(*v) + 1e-9); turn = lambda v, a: np.array([v[0] * np.cos(a) - v[1] * np.sin(a), v[0] * np.sin(a) + v[1] * np.cos(a)])
    for n, (k, e, j, i, tg) in enumerate(joints):
        v, w = X[k], X[j]
        if v['kind'] not in ('ramp', 'motorväg') or w['kind'] != 'led': continue
        p = v['p'] if e == 0 else v['p'][::-1]; lay = v['lay'] if e == 0 else v['lay'][::-1]; h = w['p']; g = np.gradient(h, axis=0); g /= np.hypot(*g.T)[:, None]; T = cKDTree(h)
        c = int(np.hypot(*(h - tg).T).argmin()); a = min(np.degrees(np.arccos(np.clip(abs(unit(p[x] - p[0]) @ g[c]), 0, 1))) for x in (1, 2, 3, 4)); bend = radius if v['kind'] == 'ramp' else 1.5 * radius
        if a >= limit or min(c, len(h) - 1 - c) < 4: continue                    # i gatans ände är det en fortsättning, ingen avfart
        fh = np.column_stack([np.interp(np.arange(0, len(h) - .99, .1), np.arange(len(h)), h[:, x]) for x in (0, 1)]); TF = cKDTree(fh)
        d = T.query(p)[0]; need = half[k] + half[j] + room; free = np.where(d >= need)[0]; where = f'{k} mot {j} {w["name"]} ({tg[0]:.0f},{tg[1]:.0f}) {a:.0f} grader'
        if not len(free) or free[0] > len(p) - 6: print('  FLACK KVAR', where, f'blir aldrig fri från gatan, längst bort {d.max():.0f} m, behöver {need:.0f}'); continue
        m = int(free[0]); q = p[m].copy(); b = int(T.query(q)[1]); u = unit(p[max(0, m - 2)] - p[min(len(p) - 1, m + 2)]); s = g[b] if u @ g[b] > 0 else -g[b]; to = unit(h[b] - q)
        now = np.arccos(np.clip(u @ s, -1, 1)); sg = np.sign(s[0] * to[1] - s[1] * to[0]); now *= np.sign(s[0] * u[1] - s[1] * u[0]) * sg; new = [q]; ds = 1.0
        while TF.query(new[-1])[0] > .8 and len(new) < 120:                       # sväng med given radie, sedan rakt in till gatans mitt
            now = min(now + ds / bend, np.radians(angle)); new.append(new[-1] + turn(s, sg * now) * ds)
        if len(new) >= 120: print('  FLACK KVAR', where, 'når inte gatan'); continue
        i2 = int(T.query(new[-1])[1]); t2 = h[i2].copy(); new = np.array(new); new += (t2 - new[-1]) * (np.linspace(0, 1, len(new)) ** 2)[:, None]
        lost = [x[0] for x in joints if x[2] == k and np.hypot(*(p[:m] - x[4]).T).min() < 4]
        if lost: print('  FLACK KVAR', where, 'andra ramper börjar på biten som skulle bort', lost); continue
        twin = [x[0] for o, x in enumerate(joints) if o != n and x[2] == j and np.hypot(*(x[4] - tg)) < 1]
        if twin and np.hypot(*(t2 - tg)) < 27: print('  FLACK KVAR', where, 'delar nod med', twin, 'och skulle hamna för nära den'); continue
        r = np.r_[0, np.cumsum(np.hypot(*np.diff(new, axis=0).T))]; f = np.linspace(0, r[-1], max(3, round(r[-1] / STEP) + 1)); new = np.column_stack([np.interp(f, r, new[:, 0]), np.interp(f, r, new[:, 1])])[::-1]
        p, lay = np.vstack([new, p[m + 1:]]), np.r_[np.full(len(new), lay[m]), lay[m + 1:]]; v['p'], v['lay'] = (p, lay) if e == 0 else (p[::-1], lay[::-1]); joints[n] = (k, e, j, i2, t2)
        print('  avfart', where, f'-> ({t2[0]:.0f},{t2[1]:.0f}), noden flyttad {np.hypot(*(t2 - tg)):.0f} m')
    for n, (k, e, j, i, tg) in enumerate(joints):
        near = [(round(float(np.hypot(*(x[4] - tg)))), x[0]) for o, x in enumerate(joints) if o > n and x[2] == j and 1 < np.hypot(*(x[4] - tg)) < 27]
        if near: print('  tätt mellan anslutningar', k, tg.round(), near)
