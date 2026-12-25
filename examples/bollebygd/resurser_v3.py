"""Bördig mark (öppen, flack, låg mark) och grundvatten (dalbottnar) till 256x256. resurser_v3.py <P> <ut.tsv> <bild.png>"""
import sys, json, numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import gaussian_filter, distance_transform_edt
P = sys.argv[1]; N = 4096; PX = 3.5; T = np.asarray(Image.open(P + '/bollebygd_v3/bollebygd_v3_heightmap.png')).astype(np.float32) / 65535 * 4096; k = gaussian_filter(np.load(P + '/bollebygd_v3/krona.npy'), 1.5); sjo = np.load(P + '/bollebygd_v3/lakemask.npy') > 0
im = Image.new('1', (N, N)); d = ImageDraw.Draw(im); [d.line([((x + 7168) / PX, (7168 - z) / PX) for x, z in p], fill=1, width=6) for p in json.load(open(P + '/bollebygd_v3/linjer.json', encoding='utf-8'))['a'].values()]; a = np.array(im)
da, ix = distance_transform_edt(~a, return_indices=True); over = T - T[ix[0], ix[1]]; da *= PX                  # höjd över närmaste å
gy, gx = np.gradient(gaussian_filter(T, 3), PX); lut = np.hypot(gx, gy); oppen = np.clip((4.5 - k) / 2, 0, 1); flack = np.clip((.16 - lut) / .10, 0, 1)
dal = np.clip((38 - over) / 22, 0, 1) * np.clip((1500 - da) / 700, 0, 1); bord = gaussian_filter(oppen * flack * (.30 + .70 * dal) * ~sjo * ~a, 8)
grund = gaussian_filter(np.clip((22 - over) / 16, 0, 1) * np.clip((900 - da) / 500, 0, 1) * ~sjo, 14)
c = lambda m: m.reshape(256, 16, 256, 16).mean((1, 3)); b = c(bord); b = np.where(b > .22, np.clip((b - .12) / .55, 0, 1), 0) * 9000; g = c(grund); g = np.where(g > .15, g, 0) * 8500
b2, g2 = b[::-1].astype(int), g[::-1].astype(int); open(sys.argv[2], 'w', newline='\n').write(''.join(f'{x}\t{y}\n' for x, y in zip(b2.ravel(), g2.ravel()))); print('bördig andel', (b > 0).mean().round(3), 'medel', b[b > 0].mean().round(), 'grundvatten andel', (g > 0).mean().round(3))
Image.fromarray(np.dstack([sjo[::16, ::16] * 120, b / 9000 * 255, g / 8500 * 255]).astype(np.uint8)).resize((768, 768), 0).save(sys.argv[3])
