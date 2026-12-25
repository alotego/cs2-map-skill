"""Jämnar ut terrängen längs järnväg och huvudvägar (bankar och skärningar), som i verkligheten.

Användning: python flatten_corridors.py <osm.json> <raw_heightmap.png> <final_heightmap.png> <ut.png> <utmapp> <lat> <lon>
  raw   = höjdkarta före ågrävning (för att hitta åfårorna, som lämnas orörda -> broar)
  final = höjdkarta med grävda åar (+ eventuell höjning), det som ändras

Copernicus GLO-30 är en ytmodell (trädtoppar, hus) med 30 m upplösning, så längs
banor och vägar blir marken knölig. Här räknas en jämn profil med maxlutning fram
längs varje OSM-linje, och terrängen formas efter den.
Env: REAL_EXT (verklig bredd i meter som blir spelets 14 336 m).
"""
import sys, os, json, math
import numpy as np
from PIL import Image
from pyproj import Transformer
from scipy.ndimage import distance_transform_edt, gaussian_filter1d, median_filter

osm, hraw, hfin, hout, outdir, lat, lon = sys.argv[1:8]
lat, lon = float(lat), float(lon)
SIZE, HS = 4096, 4096.0
EXT = float(os.environ.get("REAL_EXT", 14336))
PX = EXT / SIZE

# klass: (filter, maxlutning, halvbredd plan del m, övergångszon m, utjämningsfönster m)
CLASSES = [
    ("vägar", lambda t: t.get("highway") in ("primary", "secondary", "tertiary")
        and any(r in (t.get("ref") or "").replace(" ", "") for r in ("554", "1757", "1758", "527", "1627")), 0.06, 7, 30, 300),
    ("V40", lambda t: t.get("highway") in ("motorway", "trunk") and "40" in (t.get("ref") or "").split(";"),
        0.035, 14, 45, 600),
    ("järnväg", lambda t: t.get("railway") == "rail", 0.012, 7, 45, 900),
]

fwd = Transformer.from_crs("EPSG:4326", "EPSG:3006", always_xy=True)
cx, cy = fwd.transform(lon, lat)
x0, y0 = cx - EXT / 2, cy + EXT / 2

raw = np.array(Image.open(hraw)).astype("float64") / 65535 * HS
h = np.array(Image.open(hfin)).astype("float64") / 65535 * HS
orig = h.copy()
lift = float(np.median(h - raw))           # +100 m-höjningen
river = (raw + lift - h) > 0.3              # grävda åfåror: rörs inte

els = json.load(open(osm, encoding="utf-8"))["elements"]
key = lambda p: (round(p[0], 1), round(p[1], 1))


def chains(segs):
    segs = [list(s) for s in segs]
    out = []
    while segs:
        c = segs.pop(0)
        grown = True
        while grown:
            grown = False
            for i, s in enumerate(segs):
                if key(s[0]) == key(c[-1]): c += s[1:]
                elif key(s[-1]) == key(c[0]): c = s + c[1:]
                elif key(s[0]) == key(c[0]): c = s[::-1] + c[1:]
                elif key(s[-1]) == key(c[-1]): c += s[::-1][1:]
                else: continue
                segs.pop(i); grown = True; break
        out.append(c)
    return out


def densify(pts):
    res = []
    for (ax, ay), (bx, by) in zip(pts[:-1], pts[1:]):
        n = max(1, int(math.ceil(math.hypot(bx - ax, by - ay))))
        res += [(ax + (bx - ax) * k / n, ay + (by - ay) * k / n) for k in range(n)]
    res.append(pts[-1])
    return np.array(res)


def profile(z, grade, win_m):
    """Jämn profil nära marken med |lutning| <= grade."""
    ds = np.hypot(*np.diff(P, axis=0).T).mean() * PX if len(P) > 1 else PX
    n = len(z)
    zm = median_filter(z, size=max(3, int(win_m / ds) | 1), mode="nearest")
    sig = win_m / ds / 4
    zs = gaussian_filter1d(zm, sig, mode="nearest")
    g = grade * ds
    for _ in range(60):  # skär toppar/fyll dalar tills lutningen håller
        d = np.diff(zs)
        if np.abs(d).max() <= g * 1.0001:
            break
        sig *= 1.15
        zs = gaussian_filter1d(zm, sig, mode="nearest")
    # sista säkring: fram- och bakåtpass med lutningsgräns, medelvärde av de två
    f = zs.copy(); b = zs.copy()
    for i in range(1, n): f[i] = np.clip(f[i], f[i - 1] - g, f[i - 1] + g)
    for i in range(n - 2, -1, -1): b[i] = np.clip(b[i], b[i + 1] - g, b[i + 1] + g)
    out = (f + b) / 2
    for i in range(1, n): out[i] = np.clip(out[i], out[i - 1] - g, out[i - 1] + g)
    return out


report = []
for name, pred, grade, half, blend, win in CLASSES:
    segs = []
    for e in els:
        t = e.get("tags", {})
        if e["type"] == "way" and "geometry" in e and pred(t):
            xs, ys = fwd.transform([p["lon"] for p in e["geometry"]], [p["lat"] for p in e["geometry"]])
            segs.append([((x - x0) / PX, (y0 - y) / PX) for x, y in zip(xs, ys)])
    tgt = np.full((SIZE, SIZE), np.nan)
    for c in chains(segs):
        P = densify(c)
        ins = (P[:, 0] >= 0) & (P[:, 0] < SIZE) & (P[:, 1] >= 0) & (P[:, 1] < SIZE)
        if ins.sum() < 30:
            continue
        P = P[ins]
        ix = P[:, 0].round().astype(int).clip(0, SIZE - 1)
        iy = P[:, 1].round().astype(int).clip(0, SIZE - 1)
        z = h[iy, ix].copy()
        wet = river[iy, ix]
        if wet.all():
            continue
        if wet.any():  # över åar: interpolera mellan stränderna (bron)
            k = np.arange(len(z))
            z[wet] = np.interp(k[wet], k[~wet], z[~wet])
        prof = profile(z, grade, win)
        zz = z[:: max(1, int(200 / PX))]
        before = np.abs(np.diff(zz)).max() / 200 * 100 if len(zz) > 1 else 0.0
        report.append((name, len(P) * PX / 1000, before, np.abs(prof - z).max()))
        tgt[iy, ix] = np.where(np.isnan(tgt[iy, ix]), prof, np.fmin(tgt[iy, ix], prof))
    mask = np.isfinite(tgt)
    if not mask.any():
        print(name, ": inga linjer hittades"); continue
    dist, (ny, nx) = distance_transform_edt(~mask, return_indices=True)
    dist *= PX
    T = tgt[ny, nx]
    w = np.clip((dist - half) / blend, 0, 1)
    w = w * w * (3 - 2 * w)  # mjuk övergång
    new = T + (h - T) * w
    zone = (dist <= half + blend) & ~river
    h = np.where(zone, new, h)
    print(f"{name}: {mask.sum()} px mittlinje, {zone.sum() * PX * PX / 1e6:.2f} km² formad")

for name, km, before, dz in report:
    if km > 0.5:
        print(f"  {name:8s} {km:5.1f} km  lutning före (200 m) max {before:4.1f} %   största ändring {dz:4.1f} m")

v = np.clip(np.round(h / HS * 65535), 0, 65535).astype(np.uint16)
Image.fromarray(v).save(hout)
d = h - orig
print(f"Ändring: höjt max {d.max():.1f} m, sänkt max {-d.min():.1f} m, åfåror orörda: {np.allclose(h[river], orig[river])}")

# förhandsbild: skuggning, rött = fyllt (bank), blått = schaktat (skärning)
gy, gx = np.gradient(h * 2, PX)
s = np.arctan(np.hypot(gx, gy)); asp = np.arctan2(-gx, gy)
shade = np.clip(np.sin(.75) * np.cos(s) + np.cos(.75) * np.sin(s) * np.cos(5.5 - asp), 0, 1)
up = np.clip(d / 6, 0, 1); dn = np.clip(-d / 6, 0, 1)
rgb = np.stack([shade * 220 * (1 - dn) + 30 * dn + 35 * up, shade * 220 * (1 - up - dn) + 60 * dn, shade * 210 * (1 - up) + 230 * dn], -1)
img = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8))
img.resize((1024, 1024), Image.LANCZOS).save(os.path.join(outdir, "preview_korridorer_hela.png"))
img.crop((900, 2700, 2300, 4096)).resize((1024, 1024), Image.LANCZOS).save(os.path.join(outdir, "preview_korridorer_bollebygd.png"))
