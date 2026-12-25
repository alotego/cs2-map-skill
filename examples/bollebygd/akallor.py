"""Extra vattenkällor i åarna: tätt där det är brant. python akallor.py <P> <dump från modden> -> kommandorader 'vattenny x z höjd radie'"""
import sys, json, re, numpy as np
from PIL import Image
from scipy.ndimage import map_coordinates
P = sys.argv[1]; T = np.asarray(Image.open(P + '/bollebygd_v3/bollebygd_v3_heightmap.png')).astype(float) / 65535 * 4096
mk = lambda p: map_coordinates(T, [(7168 - p[:, 1]) / 3.5 - .5, (p[:, 0] + 7168) / 3.5 - .5], order=1, mode='nearest')
fin = [tuple(map(float, r.split('\t')[1:4])) for r in open(sys.argv[2], encoding='utf-8-sig') if re.match(r'\d+\t-?\d', r)]; X = np.array([(a, c) for a, _, c in fin]); ny = 0
for namn, p in json.load(open(P + '/bollebygd_v3/linjer.json', encoding='utf-8'))['a'].items():
    p = np.array(p, float); t = np.gradient(p, axis=0); t /= np.hypot(*t.T)[:, None]; n = np.c_[-t[:, 1], t[:, 0]]
    G = np.array([mk(p + n * o) for o in np.arange(-12, 12.1, 3)]); b = G.min(0); mitt = p + n * np.arange(-12, 12.1, 3)[G.argmin(0)][:, None]     # djupaste punkten
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]; w = 20; lut = np.array([abs(b[min(len(b) - 1, i + w)] - b[max(0, i - w)]) / (s[min(len(b) - 1, i + w)] - s[max(0, i - w)]) for i in range(len(b))])
    ok = np.abs(p).max(1) < 7000; avst = np.clip(2.4 / np.maximum(lut, 1e-4), 160, 420); print(f'# {namn}: {s[-1]:.0f} m, botten {b[0]:.0f}->{b[-1]:.0f}, lutning max {lut.max() * 100:.1f} %', file=sys.stderr)
    for i in range(3, len(p) - 3):
        if ok[i] and np.hypot(*(X - mitt[i]).T).min() > avst[i]: X = np.vstack([X, mitt[i]]); ny += 1; print(f'vattenny\t{mitt[i][0]:.1f}\t{mitt[i][1]:.1f}\t3\t{30 if lut[i] < .015 else 22}')
print('nya', ny, file=sys.stderr)
