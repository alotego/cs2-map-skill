"""Gräver in åfåror (river burning) längs OSM-linjer i en CS2-höjdkarta.

Användning: python burn_rivers.py <osm.json> <heightmap_in.png> <heightmap_out.png> <utmapp> <lat> <lon>

Botten sänks DEPTH m under dalbotten och tvingas att bara gå nedåt i flödesriktningen,
så att broar, skog och mätbrus i ytmodellen inte blir dammar.
"""
import sys, os, json, math
import numpy as np
from PIL import Image, ImageDraw
from pyproj import Transformer
from scipy.ndimage import distance_transform_edt, minimum_filter1d, gaussian_filter1d

osm, hin, hout, outdir, lat, lon = sys.argv[1:7]
lat, lon = float(lat), float(lon)
SIZE, HS = 4096, 4096.0
EXT = float(os.environ.get("REAL_EXT", 14336))
SCALE = 14336.0 / EXT  # spelmeter per verklig meter
PX = EXT / SIZE

# namn -> (bredd m, djup m)
RIVERS = {"Storån": (42, 5.5), "Sörån": (32, 5.0), "Nolån": (32, 5.0)}  # bredd i spelmeter, djup i m
RIVERS = {k: (w / SCALE, d) for k, (w, d) in RIVERS.items()}  # -> verkliga meter
MIN_DROP_PER_PX = 0.0004   # ca 0,11 m/km – minsta lutning så att vattnet alltid rinner
VALLEY_WIN_M = 150         # fönster för "dalbotten" (tar bort broar och trädkronor)
BANK_SLOPE = 0.70          # slänt utanför fåran (m upp per m ut)

fwd = Transformer.from_crs("EPSG:4326", "EPSG:3006", always_xy=True)
cx, cy = fwd.transform(lon, lat)
x0, y0 = cx - EXT / 2, cy + EXT / 2

h = np.array(Image.open(hin)).astype("float64") / 65535 * HS
orig = h.copy()

# --- 1. samla OSM-vägar per å och foga ihop dem till kedjor i ritriktning
# OSM-bitar som saknar namn men hör till en å (sista biten av Sörån fram till Storån)
EXTRA_WAYS = {677376956: "Sörån"}
BRIDGE_M = 900  # binder ihop delar av samma å (t.ex. genom en sjö) om glappet är mindre än så

ways = {n: [] for n in RIVERS}
for e in json.load(open(osm, encoding="utf-8"))["elements"]:
    t = e.get("tags", {})
    name = t.get("name") if t.get("name") in RIVERS else EXTRA_WAYS.get(e["id"])
    if e["type"] == "way" and t.get("waterway") in ("river", "stream") and name and "geometry" in e and e["id"] not in (1419341375,):  # bäckstump vid Hultafors, kopplas annars tvärs genom en höjd
        xs, ys = fwd.transform([p["lon"] for p in e["geometry"]], [p["lat"] for p in e["geometry"]])
        ways[name].append([((x - x0) / PX, (y0 - y) / PX) for x, y in zip(xs, ys)])

key = lambda p: (round(p[0], 1), round(p[1], 1))

def chain(segs):
    segs = [list(s) for s in segs]
    out = []
    while segs:
        c = segs.pop(0)
        grown = True
        while grown:
            grown = False
            for i, s in enumerate(segs):
                if key(s[0]) == key(c[-1]):
                    c += s[1:]; segs.pop(i); grown = True; break
                if key(s[-1]) == key(c[0]):
                    c = s + c[1:]; segs.pop(i); grown = True; break
        out.append(c)
    # överbrygga glapp: en kedjas slut nära en annan kedjas början -> rak förbindelse
    merged = True
    while merged and len(out) > 1:
        merged = False
        for a in out:
            for b in out:
                if a is not b and math.hypot(b[0][0] - a[-1][0], b[0][1] - a[-1][1]) < BRIDGE_M / PX:
                    a += b; out.remove(b); merged = True; break
            if merged:
                break
    return out

def densify(pts):
    """Punkter med ~1 px mellanrum."""
    res = []
    for (ax, ay), (bx, by) in zip(pts[:-1], pts[1:]):
        n = max(1, int(math.ceil(math.hypot(bx - ax, by - ay))))
        for k in range(n):
            res.append((ax + (bx - ax) * k / n, ay + (by - ay) * k / n))
    res.append(pts[-1])
    return np.array(res)

def inside(p):
    return (p[:, 0] >= 0) & (p[:, 0] < SIZE) & (p[:, 1] >= 0) & (p[:, 1] < SIZE)

lines = []  # (namn, punkter Nx2, botten N, halvbredd px)
for name, segs in ways.items():
    w, depth = RIVERS[name]
    for c in chain(segs):
        p = densify(c)
        ins = inside(p)
        if ins.sum() < 20:
            continue
        ix = np.clip(p[:, 0].round().astype(int), 0, SIZE - 1)
        iy = np.clip(p[:, 1].round().astype(int), 0, SIZE - 1)
        ground = np.where(ins, h[iy, ix], np.nan)
        g = np.where(np.isnan(ground), np.nanmax(ground), ground)
        # flödesriktning: OSM ritas nedströms, men kontrollera mot höjddata
        gi = ground[ins]
        q = max(1, len(gi) // 10)
        if np.median(gi[:q]) < np.median(gi[-q:]) - 3.0:  # vänd bara vid tydlig motsägelse
            print(f"  vänder {name} (OSM-riktning motsägs av höjddata)")
            p, g, ins = p[::-1], g[::-1], ins[::-1]
        floor = minimum_filter1d(g, size=max(3, int(VALLEY_WIN_M / PX)), mode="nearest")
        floor = gaussian_filter1d(floor, 250 / PX, mode="nearest")   # dalens lutning, inte bruset
        bed = floor - depth
        lines.append([name, p, bed, ins, w / 2 / PX, depth])

# --- 2. tvinga botten nedåt; biflöden får inte hamna under huvudfåran där de möts
def monotone(bed):
    i = np.arange(len(bed)) * MIN_DROP_PER_PX
    return np.minimum.accumulate(bed + i) - i

for _ in range(3):
    for L in lines:
        L[2] = monotone(L[2])
    # där ett biflödes slut ligger nära en annan å: sänk den andra åns botten nedströms om punkten
    for A in lines:
        end = A[1][-1]
        for B in lines:
            if B is A:
                continue
            d = np.hypot(B[1][:, 0] - end[0], B[1][:, 1] - end[1])
            j = int(d.argmin())
            if d[j] < 60 / PX and B[2][j] > A[2][-1]:
                B[2][j:] = np.minimum(B[2][j:], A[2][-1])

# --- 3. rasterisera fårans mittlinje och gräv med avståndstransform
bedgrid = np.full((SIZE, SIZE), np.inf)
hwgrid = np.zeros((SIZE, SIZE))
dpgrid = np.zeros((SIZE, SIZE))
for name, p, bed, ins, hw, depth in lines:
    ix = np.clip(p[ins, 0].round().astype(int), 0, SIZE - 1)
    iy = np.clip(p[ins, 1].round().astype(int), 0, SIZE - 1)
    b = bed[ins]
    upd = b < bedgrid[iy, ix]
    bedgrid[iy[upd], ix[upd]] = b[upd]
    hwgrid[iy, ix] = np.maximum(hwgrid[iy, ix], hw)
    dpgrid[iy, ix] = np.maximum(dpgrid[iy, ix], depth)

mask = np.isfinite(bedgrid)
dist, (ny, nx) = distance_transform_edt(~mask, return_indices=True)
b = bedgrid[ny, nx]; hw = hwgrid[ny, nx]; dp = dpgrid[ny, nx]
flat = 0.6 * hw
target = np.where(dist <= flat, b,
          np.where(dist <= hw, b + dp * (dist - flat) / np.maximum(hw - flat, 1e-6),
                   b + dp + (dist - hw) * PX * BANK_SLOPE))
near = dist <= (hw + 60 / PX)
MAX_CUT = 26.0  # aldrig djupare än så under ursprunglig yta – hellre en damm än en kanjon
h = np.where(near, np.maximum(np.minimum(h, target), orig - MAX_CUT), h)
u = np.clip((dist - hw) * PX / 60, 0, 1); soft = orig - np.minimum(np.maximum(orig - (b + dp), 0), 6.0) * (1 - u * u * (3 - 2 * u))
h = np.where(near & (dist > hw), np.minimum(h, soft), h)   # flack strand utan att hyvla bort bergssidor

v = np.clip(np.round(h / HS * 65535), 0, 65535).astype(np.uint16)
Image.fromarray(v).save(hout)

# --- 4. rapport: kantpassager (för vattenkällor) och lutning
def side(pt):
    x, y = pt
    return min((x, "västra"), (SIZE - x, "östra"), (y, "norra"), (SIZE - y, "södra"))[1]

report = []
for name, p, bed, ins, hw_, depth in lines:
    idx = np.where(ins)[0]
    if not len(idx):
        continue
    a, z = idx[0], idx[-1]
    sampled = h[np.clip(p[idx, 1].round().astype(int), 0, SIZE - 1), np.clip(p[idx, 0].round().astype(int), 0, SIZE - 1)]
    bump = sampled - np.minimum.accumulate(sampled)   # hur mycket högre än lägsta punkt uppströms
    rises = f"max tröskel {bump.max():.1f} m, {(bump > 1).sum() * PX / 1000:.2f} km med damm > 1 m"
    length_km = len(idx) * PX / 1000
    for q in np.where((bump > 1) & (np.r_[0, bump[:-1]] <= 1))[0]:
        j = q + int(np.argmax(bump[q:q + 120])); u, v_ = p[idx[j]]; print(f'    tröskel {name} {bump[j]:.1f} m vid spel ({(u*PX-EXT/2)*SCALE:.0f},{(EXT/2-v_*PX)*SCALE:.0f})')
    entry = p[a]; exit_ = p[z]
    e_on_edge = min(entry[0], entry[1], SIZE - entry[0], SIZE - entry[1]) < 15
    x_on_edge = min(exit_[0], exit_[1], SIZE - exit_[0], SIZE - exit_[1]) < 15
    report.append(dict(name=name, km=length_km, top=sampled[0], bottom=sampled[-1],
                       rises=rises, entry=entry, entry_edge=e_on_edge, exit=exit_, exit_edge=x_on_edge))
    print(f"{name}: {length_km:.1f} km i kartan, botten {sampled[0]:.1f} -> {sampled[-1]:.1f} m, "
          f"uppförsbackar i botten: {rises}, "
          f"in: {'kanten (' + side(entry) + ')' if e_on_edge else 'inne i kartan'} @ px {entry.round()}, "
          f"ut: {'kanten (' + side(exit_) + ')' if x_on_edge else 'inne i kartan'} @ px {exit_.round()}")

print(f"Grävt: {(h < orig - 0.5).sum() * PX * PX / 1e6:.2f} km², max sänkning {(orig - h).max():.1f} m")

# --- 5. förhandsbild: skuggning av centrum + markerade in-/utlopp
gy, gx = np.gradient(h * 2, PX)
s = np.arctan(np.hypot(gx, gy)); asp = np.arctan2(-gx, gy)
shade = np.clip(np.sin(.75) * np.cos(s) + np.cos(.75) * np.sin(s) * np.cos(5.5 - asp), 0, 1)
dug = np.clip((orig - h) / 4, 0, 1)
rgb = np.stack([shade * 230 * (1 - dug) + 40 * dug, shade * 225 * (1 - dug) + 110 * dug, shade * 210 * (1 - dug) + 230 * dug], -1)
img = Image.fromarray(rgb.astype(np.uint8))
d = ImageDraw.Draw(img)
for r in report:
    for pt, ok, col in ((r["entry"], r["entry_edge"], (0, 200, 0)), (r["exit"], r["exit_edge"], (230, 0, 0))):
        if ok:
            d.ellipse([pt[0] - 40, pt[1] - 40, pt[0] + 40, pt[1] + 40], outline=col, width=14)
img.resize((1024, 1024), Image.LANCZOS).save(os.path.join(outdir, "preview_aar_hela.png"))
img.crop((1248, 1248, 2848, 2848)).resize((1024, 1024), Image.LANCZOS).save(os.path.join(outdir, "preview_aar_centrum.png"))
