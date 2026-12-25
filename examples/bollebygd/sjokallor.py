"""Exakta sjökällor: flera i stora sjöar (högst ~700 m till närmaste). sjokallor.py <P> -> bollebygd_v3/sjokallor.txt"""
import sys, json, numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt, label
P = sys.argv[1]; T = np.asarray(Image.open(P + '/bollebygd_v3/bollebygd_v3_heightmap.png')) / 65535 * 4096; sjo = np.load(P + '/bollebygd_v3/lakemask.npy') > 0; sjo[:45] = sjo[-45:] = 0; sjo[:, :45] = sjo[:, -45:] = 0
lab, k = label(sjo); ds = distance_transform_edt(sjo) * 3.5; ut = []; klar = set()
for L in json.load(open(P + '/bollebygd_v3/lakes.json', encoding='utf-8')):
    r = int((7168 - L['z']) / 3.5); c = int((L['x'] + 7168) / 3.5); i = lab[r, c]
    if i == 0: print('utanför mask', L['name']); continue
    if i in klar: print('samma vatten som annan sjö', L['name']); continue
    klar.add(i); m = (lab == i) & (np.abs(T - L['bed']) < .4) & (ds > 18); rr, cc = np.where(m); x = cc * 3.5 - 7168 + 1.75; z = 7168 - rr * 3.5 - 1.75; d = ds[rr, cc]; w = d.copy(); n = 0; far = np.full(len(x), 1e9)
    while n < 8:
        j = np.argmax(np.minimum(far, 1200) * np.minimum(d, 60) if n else d)
        if n and far[j] < 650: break
        R = int(np.clip(d[j] * .75, 15, 300)); ut.append((L['name'], x[j], z[j], L['level'] - T[rr[j], cc[j]], R)); far = np.minimum(far, np.hypot(x - x[j], z - z[j])); n += 1
    print(f"{L['name']:16s} {n} källor")
open(P + '/bollebygd_v3/sjokallor.txt', 'w', newline='\n').write(''.join(f'vattenny\t{x:.1f}\t{z:.1f}\t{h:.2f}\t{R}\n' for _, x, z, h, R in ut)); print(len(ut), 'totalt; höjder', min(u[3] for u in ut), max(u[3] for u in ut))
