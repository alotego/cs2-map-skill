"""Mäter vattnets riktning längs åarna. flodeskoll.py <P> punkter | svar [bild.png]
Punkter: var 40 m längs varje å, 9 lägen tvärs (-16..16 m). Svar: medelhastighet medströms, vägd med djupet."""
import sys, json, numpy as np
P = sys.argv[1]; D = 'MODDATA/'
O = np.arange(-16, 16.1, 4); L = []
for namn, p in json.load(open(P + '/bollebygd_v3/linjer.json', encoding='utf-8'))['a'].items():
    p = np.array(p, float); s = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]; q = np.arange(20, s[-1], 40)
    c = np.c_[np.interp(q, s, p[:, 0]), np.interp(q, s, p[:, 1])]; t = np.gradient(c, axis=0); t /= np.hypot(*t.T)[:, None]; n = np.c_[-t[:, 1], t[:, 0]]
    L.append((namn, q, c, t, c[:, None] + n[:, None] * O[None, :, None]))
if sys.argv[2] == 'punkter':
    open(D + 'hp.tsv', 'w', newline='\n').write(''.join(f'{x:.1f}\t{z:.1f}\n' for *_, g in L for x, z in g.reshape(-1, 2))); print(sum(g[..., 0].size for *_, g in L), 'punkter'); sys.exit()
V = np.loadtxt(D + 'hs.tsv'); i = 0
for namn, q, c, t, g in L:
    m = g[..., 0].size; v = V[i:i + m].reshape(len(q), len(O), 6); i += m; dj = v[..., 3]; w = dj.sum(1); med = (dj * (v[..., 4] * t[:, None, 0] + v[..., 5] * t[:, None, 1])).sum(1) / np.maximum(w, .01)
    yta = np.array([np.median((r[:, 2] + r[:, 3])[r[:, 3] > .3]) if (r[:, 3] > .3).any() else np.nan for r in v]); vat = w > .5
    print(f'== {namn}: {len(q)} snitt, torra {(~vat).sum()}, motströms {(vat & (med < -1e-3)).sum()}, medströms {(vat & (med > 1e-3)).sum()}, stilla {(vat & (abs(med) <= 1e-3)).sum()}; |v| median {np.nanmedian(abs(med[vat])):.4f}')
    for k in range(0, len(q)): print(f'{q[k]:6.0f} ({c[k][0]:6.0f},{c[k][1]:6.0f}) botten {v[k, :, 2].min():6.1f} djup {dj[k].max():4.1f} yta {yta[k]:6.2f} v {med[k]:+.4f}' + ('  <-- MOTSTRÖMS' if vat[k] and med[k] < -1e-3 else '  torr' if not vat[k] else ''))
