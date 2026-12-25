"""Åkällor med jämnt fallande nivå så att vattnet alltid rinner medströms.
python strom_v3.py <P> <vattendump.txt> <ut_kommandon.tsv> [lo hi faktor]   (kräver hs.tsv från flodeskoll.py punkter + 'hast')
Mellan två källor med samma nivå sjunker ytan och vattnet rinner in från båda håll; därför: strama linjen i röret [botten+lo, botten+hi], tätare källor där fallet är litet."""
import sys, json, numpy as np
P, DUMP, UT = sys.argv[1:4]; LO, HI, FK = (list(map(float, sys.argv[4:7])) + [2.1, 3.7, .6][len(sys.argv[4:7]):])
D = 'MODDATA/'; O = np.arange(-16, 16.1, 4); SLUT = {'Sörån': 11900}
V = np.loadtxt(D + 'hs_bas.tsv'); A = json.load(open(P + '/bollebygd_v3/linjer.json', encoding='utf-8'))['a']; i = 0; R = {}
for namn, p in A.items():
    p = np.array(p, float); s = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]; q = np.arange(20, s[-1], 40); v = V[i:i + len(q) * 9].reshape(len(q), 9, 6); i += len(q) * 9
    k = v[..., 2].argmin(1); R[namn] = (q, v[np.arange(len(q)), k, :2], v[..., 2].min(1), p)
def profil(b, slutmin=None):
    b = np.minimum.accumulate(b); lo, hi = b + LO, b + HI
    if slutmin is not None: lo = np.maximum(lo, np.minimum(slutmin, hi))
    L = (lo + hi) / 2
    for _ in range(60000):
        L[1:-1:2] = np.clip((L[:-2:2] + L[2::2])[:len(L[1:-1:2])] / 2, lo[1:-1:2], hi[1:-1:2]); L[2:-1:2] = np.clip((L[1:-2:2] + L[3::2])[:len(L[2:-1:2])] / 2, lo[2:-1:2], hi[2:-1:2]); L[0] = hi[0]; L[-1] = max(lo[-1], b[-1] + LO)
    return L
ut = []; gamla = [r.rstrip().split('\t') for r in open(DUMP, encoding='utf-8-sig') if r[:1].isdigit()]; nb = 0
allp = np.vstack([x[3] for x in R.values()])
for c in gamla:
    if len(c) > 7 and float(c[5]) < 4.5 and np.hypot(*(allp - (float(c[1]), float(c[3]))).T).min() < 90: ut.append(f'vattenbort\t{c[1]}\t{c[3]}\t4'); nb += 1
LN = None; tot = 0
for namn in ['Nolån', 'Nolån2', 'Sörån']:
    q, m, b, p = R[namn]; e = np.searchsorted(q, SLUT.get(namn, 1e9)); q, m, b = q[:e], m[:e], b[:e]; sm = None
    if namn == 'Nolån2': j = np.hypot(*(R['Nolån'][1] - m[-1]).T).argmin(); sm = LN[j] + .15
    L = profil(b, sm); LN = L if namn == 'Nolån' else LN; sl = -np.gradient(L, q); k = 0; n = 0
    while k < len(q):
        d = np.clip(max(sl[k:k + 3].mean(), 1e-6) / 4.8e-6 * FK, 80, 240)
        ut.append(f'vattenny\t{m[k][0]:.1f}\t{m[k][1]:.1f}\t{L[k] - b[k]:.2f}\t{20 if d < 160 else 24}'); n += 1; k += max(2, int(round(d / 40)))
    tot += n; print(f'{namn}: {n} källor, nivå {L[0]:.1f}->{L[-1]:.1f}, djup {(L - b).min():.2f}-{(L - b).max():.2f}, minsta fall {sl.min() * 1000:.2f} m/km, andel <0.4 m/km {100 * (sl < 4e-4).mean():.0f} %')
open(UT, 'w', newline='\n', encoding='utf-8').write('\n'.join(ut) + '\n'); print(nb, 'gamla bort,', tot, 'nya')
