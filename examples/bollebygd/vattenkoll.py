"""Jämför vattnet i spelet med facit (sjömask + åar). vattenkoll.py <P> punkter | svar [bild.png]"""
import sys, json, numpy as np
from scipy.ndimage import distance_transform_edt, label
P = sys.argv[1]; D = 'MODDATA/'; ST = 28; n = 512; g = -7168 + 14 + ST * np.arange(n); X, Z = np.meshgrid(g, g[::-1])
if sys.argv[2] == 'punkter': open(D + 'vp.tsv', 'w', newline='\n').write(''.join(f'{x:.0f}\t{z:.0f}\n' for x, z in zip(X.ravel(), Z.ravel()))); sys.exit()
d = np.loadtxt(D + 'vm.tsv')[:, 3].reshape(n, n); mark = np.loadtxt(D + 'vm.tsv')[:, 2].reshape(n, n); sjo = np.load(P + '/bollebygd_v3/lakemask.npy') > 0; f = np.zeros((4096, 4096), bool) | sjo
for p in json.load(open(P + '/bollebygd_v3/linjer.json', encoding='utf-8'))['a'].values():
    p = np.array(p, float); q = np.vstack([p + (np.roll(p, -1, 0) - p) * t for t in np.linspace(0, .99, 4)][:]); r = ((7168 - q[:, 1]) / 3.5).astype(int); c = ((q[:, 0] + 7168) / 3.5).astype(int); ok = (r >= 0) & (r < 4096) & (c >= 0) & (c < 4096); f[r[ok], c[ok]] = True
av = distance_transform_edt(~f)[3:, 3:][::8, ::8][:n, :n] * 3.5; vatt = d > .15; ute = vatt & (av > 35); l, k = label(ute, np.ones((3, 3))); print('vatten utanför facit:', int(ute.sum()) * ST * ST / 1e4, 'ha i', k, 'fläckar')
for i in sorted(range(1, k + 1), key=lambda i: -(l == i).sum())[:15]: m = l == i; print(f'   {m.sum() * ST * ST / 1e4:.1f} ha vid ({X[m].mean():.0f},{Z[m].mean():.0f}) djup max {d[m].max():.1f}')
lab, k = label(sjo); s8 = lab[3:, 3:][::8, ::8][:n, :n]
for L in json.load(open(P + '/bollebygd_v3/lakes.json', encoding='utf-8')):
    r = int((7168 - L['z']) / 3.5); c = int((L['x'] + 7168) / 3.5); i = lab[r, c]; m = (s8 == i) & (np.abs(X) < 7000) & (np.abs(Z) < 7000)
    if i and m.sum(): y = (mark + d)[m & vatt]; print(f"{L['name']:18s} fylld {100 * (vatt & m).sum() / m.sum():5.1f} %  nivå {np.median(y) if len(y) else 0:.1f} (ska {L['level']:.1f})  djup median {np.median(d[m]):.1f}")
if len(sys.argv) > 3:
    from PIL import Image
    im = np.zeros((n, n, 3), np.uint8) + 200; im[av < 1] = (160, 200, 255); im[vatt] = (30, 90, 200); im[ute] = (255, 0, 0); im[(av < 1) & ~vatt] = (255, 200, 0); Image.fromarray(im).resize((1024, 1024), 0).save(sys.argv[3])
