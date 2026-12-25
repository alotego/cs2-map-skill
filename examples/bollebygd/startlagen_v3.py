"""Jämför startlägen (3x3 rutor à 623,3 m) med kartans egna data. startlagen_v3.py <P>"""
import sys, json, numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import gaussian_filter
P = sys.argv[1] + '/bollebygd_v3/'; N = 4096; PX = 3.5; T = 14336 / 23
H = np.asarray(Image.open(P + 'bollebygd_v3_heightmap.png')).astype(np.float32) / 65535 * 4096
kr = np.load(P + 'krona.npy') > 4.5; sjo = np.load(P + 'lakemask.npy') > 0; J = json.load(open(P + 'linjer.json', encoding='utf-8'))
def linje(namn, grupp, w):
    im = Image.new('1', (N, N)); d = ImageDraw.Draw(im)
    for n in namn: d.line([((x + 7168) / PX, (7168 - z) / PX) for x, z in J[grupp][n]], fill=1, width=w)
    return np.array(im)
a = linje(J['a'], 'a', 9); gy, gx = np.gradient(gaussian_filter(H, 2), PX); lut = np.hypot(gx, gy)
R = np.loadtxt(P + 'resurs.tsv').reshape(256, 256, 2)[::-1]; bo = np.kron(R[..., 0], np.ones((16, 16))) / 1e4; gr = np.kron(R[..., 1], np.ones((16, 16))) / 1e4
vag = {n: linje([n], 'vag', 1) for n in J['vag']}
# påfarter: V40 möter 527 och 1627
def ruta(i, j): x0 = i * T; z0 = j * T; return slice(int(round(z0 / PX)), int(round((z0 + T) / PX))), slice(int(round(x0 / PX)), int(round((x0 + T) / PX)))
fl = (lut < .08) & ~sjo & ~a
G = {}
for j in range(23):
    for i in range(23):
        s = ruta(i, j); G[i, j] = dict(flat=fl[s].mean(), brant=(lut[s] > .2).mean(), a=a[s].any(), vatten=(sjo[s] | a[s]).mean(), bord=bo[s].mean(), grund=gr[s].mean(), skog=kr[s].mean(), topp=H[s].max(), medel=H[s].mean(), **{n: v[s].any() for n, v in vag.items()})
def block(i0, j0):
    c = [G[i, j] for i in range(i0, i0 + 3) for j in range(j0, j0 + 3)]; m = lambda k: float(np.mean([q[k] for q in c]))
    return dict(i=i0, j=j0, x=(i0 + 1.5) * T - 7168, z=7168 - (j0 + 1.5) * T, flat=m('flat'), brant=m('brant'), vatten=m('vatten'), bord=m('bord'), grund=m('grund'), skog=m('skog'), topp=max(q['topp'] for q in c), medel=m('medel'), a=sum(q['a'] for q in c), vag=[n for n in vag if any(q[n] for q in c)])
if __name__ == '__main__':
    B = [block(i, j) for i in range(1, 20) for j in range(1, 20)]; f = lambda b: f"i{b['i']:2} j{b['j']:2} x{b['x']:6.0f} z{b['z']:6.0f} flackt {b['flat']:.0%} brant {b['brant']:.0%} vatten {b['vatten']:.1%} bördig {b['bord']:.0%} grundv {b['grund']:.0%} skog {b['skog']:.0%} topp {b['topp']:.0f} medel {b['medel']:.0f} årutor {b['a']} {' '.join(b['vag'])}"
    nu = [b for b in B if abs(b['x'] + 3116) < 50 and abs(b['z'] + 5610) < 50]; print('NU  ', *map(f, nu), sep='\n')
    kand = [b for b in B if 'V40' in b['vag'] and (b['a'] or b['vatten'] > .01)]; print('MED V40+VATTEN'); [print(f(b)) for b in sorted(kand, key=lambda b: -b['flat'] - b['grund'])[:14]]
    print('ALLA MED VÄG'); [print(f(b)) for b in sorted([b for b in B if b['vag']], key=lambda b: -b['flat'])[:12]]
    print('per ruta nu (väst->öst, norr->söder)'); i0, j0 = nu[0]['i'], nu[0]['j']
    for j in range(j0 - 1, j0 + 4): print(' | '.join(f"{G[i, j]['flat']:.0%} g{G[i, j]['grund']:.0%} b{G[i, j]['bord']:.0%} {'å' if G[i, j]['a'] else '-'} t{G[i, j]['topp']:.0f} {','.join(n for n in vag if G[i, j][n])}" for i in range(i0 - 2, i0 + 5)))
