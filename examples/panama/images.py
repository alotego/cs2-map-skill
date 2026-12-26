"""Förhandsbild (16:9) och miniatyrbild (kvadrat) som reliefkarta ur kartans egna data. -> slutsteg/*.png"""
from scipy.ndimage import distance_transform_edt as edt, gaussian_filter
from PIL import ImageFont
from common import *
H = np.asarray(Image.open(ROOT / 'out/heightmap_vagar.png')).astype(np.float32) / 65535 * 4096; B = np.load(ROOT / 'data/work/bodies.npz'); C = np.load(ROOT / 'data/work/content.npz')
wet = np.any([B[k] for k in B.files], 0); h = gaussian_filter(np.where(wet, 100, H), 1.2); gy, gx = np.gradient(h, 3.5); gx, gy = gx * 2.6, gy * 2.6
s = np.clip((gx * .55 + gy * .55 + .72) / np.sqrt(1 + gx ** 2 + gy ** 2) / .72, .45, 1.45)[..., None]
t = np.clip((h - 100) / 160, 0, 1)[..., None]; land = np.array([168, 178, 112]) * (1 - t) + np.array([176, 150, 104]) * t
f = gaussian_filter(C['forest'].astype(np.float32), 1.5)[..., None]; rng = np.random.default_rng(1); g = gaussian_filter(rng.normal(size=H.shape).astype(np.float32), 1.6)[..., None] * 60
land = land * (1 - f) + (np.array([58, 98, 52]) + g) * f; land = land * s
d = np.clip(edt(wet) * 3.5 / 520, 0, 1)[..., None] ** .6; sea = np.array([96, 190, 188]) * (1 - d) + np.array([18, 66, 104]) * d
rgb = Image.fromarray(np.clip(np.where(wet[..., None], sea, land), 0, 255).astype(np.uint8)); D = ImageDraw.Draw(rgb); px = lambda x, z: ((x + 7168) / 3.5, (7168 - z) / 3.5)
P = [l.split('\t') for l in open(ROOT / 'out/roads.tsv', encoding='utf-8')]; u = np.linspace(0, 1, 9)[:, None]
for col, extra in (((60, 56, 50), 5), (None, 0)):
    for p in sorted(P, key=lambda p: 'Highway' in p[0]):
        q = np.array(p[1:13], float).reshape(4, 3)[:, [0, 2]]; c = (1-u)**3*q[0] + 3*(1-u)**2*u*q[1] + 3*(1-u)*u*u*q[2] + u**3*q[3]; hw, tr = 'Highway' in p[0], 'Train' in p[0]
        w = (13 if hw else 5 if tr else 8) + extra; k = col or ((246, 178, 66) if hw else (90, 84, 80) if tr else (250, 244, 226)); L = [px(*a) for a in c]; D.line(L, fill=k, width=w, joint='curve')
        for a in (L[0], L[-1]): D.ellipse([a[0] - w / 2, a[1] - w / 2, a[0] + w / 2, a[1] + w / 2], fill=k)
def out(box, size, name, fs, pos):
    im = rgb.crop(box).resize(size, Image.LANCZOS); d = ImageDraw.Draw(im); ft = ImageFont.load_default(fs); d.text(pos, 'Panama City', font=ft, fill='white', anchor='rs', stroke_width=max(2, fs // 18), stroke_fill=(14, 44, 70)); im.save(ROOT / 'slutsteg' / name); print(name, im.size)
out((0, 900, 4096, 3204), (1920, 1080), 'panamacity_preview.png', 110, (1860, 1010))
out((500, 850, 3000, 3350), (512, 512), 'panamacity_thumbnail.png', 54, (496, 486))
