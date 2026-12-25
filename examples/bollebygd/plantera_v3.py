"""Träd ur trädhöjdskartan. plantera_v3.py <P> <ut.tsv> <antal> [x0 z0 x1 z1]   rad: prefab x z vridning ålder"""
import sys, json, numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import gaussian_filter, distance_transform_edt, label
P, UT, ANT = sys.argv[1], sys.argv[2], int(sys.argv[3]); N = 4096; PX = 3.5; rg = np.random.default_rng(1758)
k = gaussian_filter(np.load(P + '/bollebygd_v3/krona.npy'), 1.2); sjo = np.load(P + '/bollebygd_v3/lakemask.npy') > 0; T = np.asarray(Image.open(P + '/bollebygd_v3/bollebygd_v3_heightmap.png')).astype(np.float32) / 65535 * 4096
def linje(L, bredd):
    im = Image.new('1', (N, N)); d = ImageDraw.Draw(im); [d.line([((x + 7168) / PX, (7168 - z) / PX) for x, z in p], fill=1, width=max(1, round(bredd / PX))) for p in L]; return np.array(im)
J = json.load(open(P + '/bollebygd_v3/linjer.json', encoding='utf-8')); V = J['vag']; vag = linje([p for n, p in V.items() if n not in ('V40', 'rail')], 34) | linje([V['V40']], 58) | linje([V['rail']], 22); a = linje(J['a'].values(), 34)
ramp = np.zeros((N, N), bool)                                       # trafikplatserna: alla vägbitar från generatorn
nat = [list(map(float, r.split('\t')[1:13])) for r in open(sys.argv[2].rsplit('/', 1)[0] + '/vagar.tsv', encoding='utf-8')]; ramp = linje([[(b[0], b[2]), (b[3], b[5]), (b[6], b[8]), (b[9], b[11])] for b in nat], 26)
sj = distance_transform_edt(~sjo) * PX; skog = (k > 4.2); lb, n = label(~skog); st = np.bincount(lb.ravel()); st[0] = 0; oppet = st[lb] * PX * PX > 6000   # öppningar större än 0,6 ha
skog &= ~vag & ~a & ~ramp & (sj > 9); gy, gx = np.gradient(gaussian_filter(T, 2), PX); skog &= np.hypot(gx, gy) < .9
bryn = np.minimum(distance_transform_edt(~oppet), distance_transform_edt(~(vag | a | ramp))) * PX; vagn = distance_transform_edt(~(vag | ramp)) * PX; print('skog km2', skog.sum() * PX * PX / 1e6)
C = np.hypot(*np.meshgrid(-7168 + PX * np.arange(N) + 3790, 7168 - PX * np.arange(N) + 5650))    # avstånd till centrum
tät = 1.0 + 5.0 * np.exp(-(bryn / 22) ** 2) + 2.2 * np.exp(-(np.minimum(vagn, sj) / 260) ** 2) + 1.5 * np.exp(-(C / 2200) ** 2)
fl = gaussian_filter(rg.standard_normal((N, N)).astype(np.float32), 9); fl /= fl.std(); tät *= np.clip(1 + .55 * fl, .15, 2.2) * np.clip((k - 2) / 7, .4, 1.25); tät[~skog] = 0     # dungar och luckor
f = ANT / tät.sum(); p = np.minimum(f * tät, .9); p *= ANT / p.sum(); r, c = np.where(rg.random((N, N)) < p)
if len(sys.argv) > 4:
    x0, z0, x1, z1 = map(float, sys.argv[4:8]); xx = c * PX - 7168; zz = 7168 - r * PX; m = (xx > x0) & (xx < x1) & (zz > z0) & (zz < z1); r, c = r[m], c[m]
n = len(r); x = (c + rg.random(n)) * PX - 7168; z = 7168 - (r + rg.random(n)) * PX; ok = (np.abs(x) < 7160) & (np.abs(z) < 7160)
tpi = T - gaussian_filter(T, 45); torr = np.clip(.5 + tpi[r, c] / 14, 0, 1); kk = k[r, c]; blot = np.exp(-(np.minimum(sj[r, c], distance_transform_edt(~a)[r, c] * PX) / 35) ** 2); br = np.exp(-(bryn[r, c] / 14) ** 2)
fl2 = gaussian_filter(rg.standard_normal((N, N)).astype(np.float32), 14); fl2 /= fl2.std(); bes = fl2[r, c]
w = np.c_[(1 - torr) * 1.3 * np.exp(.8 * bes), (1 - torr) * .55 * np.exp(.8 * bes), torr * 1.5 * np.exp(-.8 * bes), .16 + .55 * br + .3 * blot, .5 * blot, np.full(n, .012) + .06 * br]
w /= w.sum(1)[:, None]; art = (rg.random(n)[:, None] > w.cumsum(1)).sum(1).clip(0, 5); NAMN = ['EuropeanSpruce01', 'SpruceTree01', 'PineTree01', 'BirchTree01', 'EU_AlderTree01', 'OakTree01']
alder = np.clip(.12 + (kk - 4) / 14 * .42 + rg.normal(0, .07, n), .11, .72); v = rg.random(n) * 6.283
o = rg.permutation(n); o = o[ok[o]]
open(UT, 'w', newline='\n').write(''.join(f'{NAMN[art[i]]}\t{x[i]:.1f}\t{z[i]:.1f}\t{v[i]:.2f}\t{alder[i]:.2f}\n' for i in o)); print(len(o), 'träd', {NAMN[i]: int((art == i).sum()) for i in range(6)}, 'tätast 1 per', round(PX * PX / p.max(), 0), 'm2')
