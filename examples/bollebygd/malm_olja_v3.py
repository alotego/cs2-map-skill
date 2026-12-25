"""Malm- och oljefält (256x256; mängd = summan av cellvärden, samma enhet som i MapMetadata), mängd som på spelets egna kartor. malm_olja_v3.py <P> <ut.tsv>
Undviker sjöar, bördig mark, grundvatten och startrutorna. Rad: malm olja (0-10000), söder->norr, väster->öster."""
import sys; sys.path.insert(0, 'bollebygd_cs2/skript'); import startlagen_v3 as S, numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, distance_transform_edt, uniform_filter
C = 56.; rnd = np.random.default_rng(1757); m = lambda a: np.asarray(a, np.float32).reshape(256, 16, 256, 16).mean((1, 3))
sjo = m(S.sjo | S.a); flack = m(S.lut < .16); hojd = m(S.H); R = np.loadtxt(S.P + 'resurs.tsv').reshape(256, 256, 2)[::-1]
START = [(i, j) for i in (5, 6) for j in (19, 20, 21)] + [(4, 20), (4, 21), (6, 18)]; st = np.zeros((4096, 4096), bool)
for c in START: st[S.ruta(*c)] = True
st = m(st) > 0; vag = np.zeros((4096, 4096), bool)
for v in S.vag.values(): vag |= v
dv = distance_transform_edt(m(vag) == 0) * C; ds = distance_transform_edt(~st) * C
fri = np.clip(1 - 2 * sjo, 0, 1) * np.clip(1 - R[..., 0] / 3000, 0, 1) * np.clip(1 - R[..., 1] / 3000, 0, 1) * (ds > 250)
yy, xx = np.mgrid[:256, :256]; brus = gaussian_filter(rnd.normal(size=(256, 256)), 4); brus /= brus.std(); kant = np.minimum.reduce([xx, yy, 255 - xx, 255 - yy]) * C
tagen = np.zeros((256, 256)); ut = {}; info = {}
# (rx, ry) i meter; första fältet av varje sort nära starten
for sort, plan in {'malm': [(950, 800, 1)] + [(1350, 1100, 0)] * 4, 'olja': [(950, 850, 1)] + [(1450, 1200, 0)] * 4}.items():
    F = np.zeros((256, 256)); info[sort] = []
    for rx, rz, nara in [(a * .74, b * .74, c) for a, b, c in plan]:
        bra = uniform_filter(fri * flack, int(1.5 * rx / C)) - tagen * 2 - np.clip(dv - 900, 0, None) / 4000 + (hojd - hojd.mean()) / 400 * (1 if sort == 'malm' else -1)
        bra = np.where(kant < rx * .8, -9, bra); bra = np.where((ds < 700) | (ds > 2000), -9, bra) if nara else np.where(ds < 2200, -9, bra)
        y, x = np.unravel_index(bra.argmax(), bra.shape); v = rnd.uniform(0, 3.14); dx, dy = (xx - x) * C, (yy - y) * C
        r = np.hypot((dx * np.cos(v) + dy * np.sin(v)) / rx, (dy * np.cos(v) - dx * np.sin(v)) / rz) + brus * .13
        F = np.maximum(F, np.clip((1.12 - r) / .45, 0, 1)); d = np.hypot(dx, dy); tagen = np.maximum(tagen, np.clip((3300 - d) / 1500, 0, 1)); info[sort].append((round(x * C - 7168), round(7168 - y * C), round(float(dv[y, x])), round(float(ds[y, x]))))
    ut[sort] = F * fri * (.75 + .25 * np.clip(.5 + brus / 3, 0, 1))
ut['olja'][ut['malm'] > .02] = 0; MAL = {'malm': 2.8e7, 'olja': 3.2e7}
for k in ut:
    a = ut[k] * 10000; a = np.where(a < 800, 0, a); print(k, 'före skalning %.1f milj' % (a.sum() / 1e6)); 
    for _ in range(6): a = np.minimum(a * MAL[k] / (a.sum()), 10000)
    ut[k] = a.astype(int)
    print(k, '%.1f milj (mål %.0f)' % (ut[k].sum() / 1e6, MAL[k] / 1e6), 'yta %.1f km2' % ((ut[k] > 0).sum() * C * C / 1e6), 'max', ut[k].max(), 'fält x z tillväg tillstart', info[k])
print('överlapp', int(((ut['malm'] > 0) & (ut['olja'] > 0)).sum()), 'i startruta', int((ut['malm'][st] > 0).sum() + (ut['olja'][st] > 0).sum()))
open(sys.argv[2], 'w', newline='\n').write(''.join(f'{a}\t{b}\n' for a, b in zip(ut['malm'][::-1].ravel(), ut['olja'][::-1].ravel())))
np.savez(S.P + 'malm_olja.npz', **ut)
