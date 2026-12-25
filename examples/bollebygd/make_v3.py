"""Terräng v3: GEDTM30 (markmodell utan träd) + sjöar + åar + korridorer, höjd skalad som bredden.
python make_v3.py <projektmapp>   Allt räknas i verkliga meter; sista steget: höjd*K + 100."""
import sys, os, json, subprocess, math
import numpy as np, rasterio
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from PIL import Image, ImageDraw
from pyproj import Transformer
from rasterio.warp import reproject, Resampling
from rasterio.transform import from_origin
from scipy.ndimage import gaussian_filter, distance_transform_edt, binary_erosion
from shapely.geometry import LineString, box
from shapely.ops import polygonize, unary_union
P = sys.argv[1]; O = P + '/bollebygd_v3/'; HERE = os.path.dirname(os.path.abspath(__file__))
N, HS, EXT = 4096, 4096.0, 17250.0; PX = EXT / N; K = 14336 / EXT; LIFT = 100.0
LAT, LON = '57.73385', '12.63122'; SIG = 50.0
f = Transformer.from_crs('EPSG:4326', 'EPSG:3006', always_xy=True); cx, cy = f.transform(float(LON), float(LAT))
save = lambda h, n: Image.fromarray(np.clip(np.round(h / HS * 65535), 0, 65535).astype(np.uint16)).save(O + n)
load = lambda n: np.array(Image.open(n)).astype('float64') / 65535 * HS
def dtm(ext, sig=SIG):
    out = np.full((N, N), np.nan, 'float32'); p = ext / N
    with rasterio.open(P + '/data/dem/gedtm30/gedtm30_bollebygd.tif') as s:
        reproject(s.read(1), out, src_transform=s.transform, src_crs=s.crs, src_nodata=s.nodata, dst_nodata=np.nan,
                  dst_transform=from_origin(cx - ext / 2, cy + ext / 2, p, p), dst_crs='EPSG:3006', resampling=Resampling.cubic)
    bad = np.isnan(out) | (np.abs(out) > 9000)
    if bad.any():  # hav/vatten utan data: närmaste giltiga pixel
        print(f'  fyller {bad.sum()} px utan data ({bad.mean()*100:.3f} %)'); i = distance_transform_edt(bad, return_distances=False, return_indices=True); out = out[tuple(i)]
    return gaussian_filter(out.astype('float64'), sig / p)
cop = load(P + '/bollebygd_v2/bollebygd_heightmap_4096_16bit.png')      # radarn är helt plan på vatten -> säkra sjönivåer
els = json.load(open(P + '/data/osm/bollebygd_v2.json', encoding='utf-8'))['elements']
def xy(geo):
    x, y = f.transform([p['lon'] for p in geo], [p['lat'] for p in geo]); return [((a - cx + EXT / 2) / PX, (cy + EXT / 2 - b) / PX) for a, b in zip(x, y)]
im = Image.new('L', (N, N), 1); d = ImageDraw.Draw(im)                          # smala ådalar: lättare utjämning nära vattendrag
for e in els:
    t = e.get('tags', {})
    if t.get('waterway') in ('river', 'stream') and 'geometry' in e and (t.get('name') in ('Storån', 'Sörån', 'Nolån') or e['id'] == 677376956): d.line(xy(e['geometry']), fill=0, width=2)
w = np.clip((distance_transform_edt(np.array(im)) * PX - 90) / 220, 0, 1); w = w * w * (3 - 2 * w)
g = dtm(EXT, 18.0) * (1 - w) + dtm(EXT) * w; save(g, 'v3_1_mark.png')
LJ = json.load(open(O + 'linjer.json', encoding='utf-8')); topx = lambda pts: [((x + 7168) / K / PX, (7168 - z) / K / PX) for x, z in pts]
from shapely.geometry import LineString as LS
fri = unary_union([LS(topx(p)).buffer((20 if k == 'V40' else 15) / K / PX) for k, p in LJ['vag'].items()])
rim = np.full((N, N), -1e9)
h = g.copy(); surf = g.copy(); lip = np.full((N, N), -1e9); lakes = []; lakemask = np.zeros((N, N), bool); frame = box(0, 0, N, N)
for e in els:
    t = e.get('tags', {})
    if t.get('natural') != 'water' or t.get('water') in ('river', 'stream'): continue
    if 'geometry' in e: outer, inner = [xy(e['geometry'])], []
    else:
        mm = [m for m in e.get('members', []) if m.get('geometry')]
        outer = [xy(m['geometry']) for m in mm if m.get('role') != 'inner']; inner = [xy(m['geometry']) for m in mm if m.get('role') == 'inner']
    poly = lambda L: unary_union(list(polygonize(unary_union([LineString(l) for l in L if len(l) > 1])))) if L else None
    A = poly(outer)
    if A is None or A.is_empty:
        if t.get('name'): print('  ! kunde inte sluta konturen:', t.get('name'))
        continue
    B = poly(inner); A = (A.difference(B) if B is not None and not B.is_empty else A).intersection(frame.buffer(-160 / K / PX)).difference(fri)
    ha = A.area * PX * PX * K * K / 1e4
    if ha < 8: continue
    im = Image.new('L', (N, N)); d = ImageDraw.Draw(im)
    for q in (A.geoms if hasattr(A, 'geoms') else [A]):
        if q.geom_type != 'Polygon': continue
        d.polygon(list(q.exterior.coords), fill=1)
        for r in q.interiors: d.polygon(list(r.coords), fill=0)
    ys, xs = np.nonzero(np.array(im)); 
    if not len(ys): continue
    pad = 25; r0, r1, c0, c1 = max(0, ys.min() - pad), min(N, ys.max() + pad), max(0, xs.min() - pad), min(N, xs.max() + pad)
    m = np.array(im)[r0:r1, c0:c1] > 0; core = binary_erosion(m, iterations=6); core = core if core.sum() > 20 else m
    v = cop[r0:r1, c0:c1][core]; lvl = float(np.median(v)); din = distance_transform_edt(m) * PX; dout = distance_transform_edt(~m) * PX
    H = h[r0:r1, c0:c1]; bed = lvl - np.minimum(1.0 + din * 0.30, 9.0)   # plan botten ~27 m från stranden, så källans exakta läge spelar ingen roll
    rim[r0:r1, c0:c1] = np.maximum(rim[r0:r1, c0:c1], np.where(dout < 40, lvl + 1.2, -1e9))   # strandkant så sjön inte läcker
    h[r0:r1, c0:c1] = np.where(m, bed, H); lakemask[r0:r1, c0:c1] |= m
    surf[r0:r1, c0:c1] = np.where(m, lvl, surf[r0:r1, c0:c1])                    # ån räknas mot vattenytan, inte botten
    lip[r0:r1, c0:c1] = np.maximum(lip[r0:r1, c0:c1], np.where(~m & (dout < 30), lvl - 0.4, -1e9))   # tröskel vid in-/utlopp
    j = int(np.argmax(din)); py, qx = np.unravel_index(j, din.shape)
    lakes.append(dict(name=t.get('name'), ha=round(ha, 1), sd=round(float(v.std()), 1), level=round(lvl * K + LIFT, 1), bed=round(float(bed.min()) * K + LIFT, 1) if m.any() else None,
                      x=round((qx + c0) * PX * K - 7168), z=round(7168 - (py + r0) * PX * K), r=round(float(din.max()) * K)))
h = np.where(lakemask, h, np.maximum(h, rim)); _d = np.minimum(distance_transform_edt(lakemask), 12) - np.minimum(distance_transform_edt(~lakemask), 12)   # mjuk strandlinje, annars syns pixlarna som taggar
_w = np.clip(1.5 - np.abs(_d) / 5, 0, 1); h = h * (1 - _w) + gaussian_filter(h, 1.8) * _w; lakes.sort(key=lambda l: -l['ha']); json.dump(lakes, open(O + 'lakes.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
print(len(lakes), 'sjöar'); [print('  ', l) for l in lakes[:14]]
save(surf, 'v3_2_sjoar.png'); np.save(O + 'lakemask.npy', lakemask)
env = dict(os.environ, REAL_EXT=str(EXT), PYTHONIOENCODING='utf-8'); osm = O + 'aar_v3.json'
inv = Transformer.from_crs('EPSG:3006', 'EPSG:4326', always_xy=True); E = []
for i, (k, p) in enumerate(LJ['a'].items()):
    p = np.array(p) / K; lo, la = inv.transform(p[:, 0] + cx, p[:, 1] + cy); E.append(dict(type='way', id=i + 1, tags=dict(name=k.rstrip('0123456789'), waterway='river'), geometry=[dict(lon=a, lat=b) for a, b in zip(lo, la)]))
json.dump({'elements': E}, open(osm, 'w', encoding='utf-8'), ensure_ascii=False)
def run(s, *a):
    r = subprocess.run([sys.executable, HERE + '/' + s, osm, *a, O, LAT, LON], capture_output=True, text=True, encoding='utf-8', env=env); print(r.stdout[-3500:], r.stderr[-1500:]); r.check_returncode()
run('burn_rivers_v3.py', O + 'v3_2_sjoar.png', O + 'v3_3_aar.png')
b = load(O + 'v3_3_aar.png'); dug = surf - b > 0.3
h = np.where(lakemask, h, np.where(dug, np.maximum(b, lip), h)); save(h, 'v3_3_aar.png')
cut = np.where(dug & ~lakemask, g - h, 0); j = np.unravel_index(cut.argmax(), cut.shape)
print('åfåra: djup under marken p50/p90/p99/max %.1f/%.1f/%.1f/%.1f m' % (*np.percentile(cut[cut > 0.5], [50, 90, 99]), cut.max()), 'max vid spel', round(j[1] * PX * K - 7168), round(7168 - j[0] * PX * K))
from forma_v3 import forma
from strand_v3 import avstand
AD, AB = avstand(h * K, LJ['a'])
wet = dug & (AD < 19) | lakemask | (rim > 0) & (h <= rim + 0.05)
F, Zl, _ = forma(g * K, h * K, wet, LJ['vag'], AD, AB); 
from strand_v3 import strand
F = strand(F, LJ['a'], lakemask)
F = F + LIFT; save(F, 'bollebygd_v3_heightmap.png'); json.dump({k: (z + LIFT).round(2).tolist() for k, z in Zl.items()}, open(O + 'linjer_hojd.json', 'w'))
if 'nara' in sys.argv: sys.exit()
# världskarta: samma markmodell, mitten från höjdkartan, sömlös kant
W = dtm(4 * EXT) * K + LIFT; C = F.reshape(1024, 4, 1024, 4).mean((1, 3)); M = np.zeros((N, N), bool); M[1536:2560, 1536:2560] = True
w = np.clip(distance_transform_edt(~M) / 48, 0, 1); w = w * w * (3 - 2 * w); D = np.pad(C - W[1536:2560, 1536:2560], 1536, mode='edge')            # bara skillnaden mot omgivningen tonas ut, inte själva kanthöjden
q = np.clip(distance_transform_edt(~M) / 10, 0, 1); D = D * (1 - q) + gaussian_filter(D, 12) * q; out = W + D * (1 - w); out[M] = C.ravel()
save(out, 'bollebygd_v3_worldmap.png'); print('höjdkarta %.0f-%.0f  värld %.0f-%.0f' % (F.min(), F.max(), out.min(), out.max()))
