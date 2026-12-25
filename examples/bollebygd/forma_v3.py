"""Formar marken längs linjerna i linjer.json. Allt i spelmeter (höjd = verklig höjd*K).
forma(ground, h, wet, lakelip, linjer) -> ny h.  ground = mark före grävning, h = med åar/sjöar, wet = åfåra+sjö+strandkant."""
import numpy as np, math
from scipy.ndimage import distance_transform_edt, gaussian_filter, gaussian_filter1d, map_coordinates
from shapely.geometry import LineString
N, PX, H = 4096, 3.5, 7168
SPEC = {'V40': (0.035, 17, 34, 400), 'rail': (0.015, 6, 28, 500), '1757': (0.05, 8, 22, 180), '554': (0.05, 8, 24, 180), '1758': (0.055, 8, 24, 180), '527': (0.05, 8, 24, 180), '1627': (0.05, 8, 24, 180)}
UPPER = ('rail', '527', '1627')      # går på bro över V40
CLEAR = 9.5                          # fri höjd (vägbana till vägbana) vid planskild korsning
VIADUKT = {'V40': [((-4904, -6172), (-4760, -6247))]}   # OSM: bridge=yes, 159 m över Nolån
S = lambda t: (lambda u: u * u * (3 - 2 * u))(np.clip(t, 0, 1))
def samp(a, p): return map_coordinates(a, [(H - p[:, 1]) / PX - .5, (p[:, 0] + H) / PX - .5], order=1, mode='nearest')
def limit(z, g):
    a, b = z.copy(), z.copy(); c, d = z.copy(), z.copy()
    for i in range(1, len(z)): a[i] = min(a[i], a[i - 1] + g); c[i] = max(c[i], c[i - 1] - g)
    for i in range(len(z) - 2, -1, -1): a[i] = min(a[i], a[i + 1] + g); c[i] = max(c[i], c[i + 1] - g)
    return (a + c) / 2                # medel av undre och övre hölje: båda håller lutningen
def cross(p, q):
    g = LineString(p).intersection(LineString(q)); return [] if g.is_empty else [np.array((o.centroid.x, o.centroid.y)) for o in (g.geoms if hasattr(g, 'geoms') else [g])]
def forma(ground, h, wet, L, D, bed):
    """D = avstånd till åns mitt, bed = närmaste åbotten (spelmeter)."""
    L = {k: np.array(v) for k, v in L.items()}; Z = {}; st = {k: np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))] for k, p in L.items()}
    near = lambda k, x: int(np.argmin(np.hypot(*(L[k] - x).T)))
    def bump(k, i, dz, flat, grade): s = np.abs(st[k] - st[k][i]) - flat; return dz * (1 - S(s / max(80, 3 * abs(dz) / grade)))
    dalig = np.minimum(ground, h); AD = {k: samp(D, p) for k, p in L.items()}; AB = {k: samp(bed, p) for k, p in L.items()}
    for k, p in L.items():
        g, half, bl, win = SPEC[k]; z = samp(ground, p)
        if k not in ('V40', 'rail'):                                 # vägarna följer den verkliga åslänten; över ån rakt mellan stränderna
            z = samp(dalig, p); torr = AD[k] >= 24; z = np.interp(st[k], st[k][torr], z[torr]); z = np.where(AD[k] < 50, np.maximum(z, AB[k] + 5.5), z)
        for a, b in VIADUKT.get(k, []):
            i, j = sorted((near(k, a), near(k, b))); i, j = max(0, i - 3), min(len(z) - 1, j + 3); z[i:j + 1] = np.linspace(z[i], z[j], j - i + 1)
        z = gaussian_filter1d(z, win / 4 / 10, mode='nearest'); Z[k] = gaussian_filter1d(limit(z, g * 10), 3, mode='nearest')
    X = {(a, b): cross(L[a], L[b]) for a in L for b in L if a < b}; XX = lambda a, b: X[(min(a, b), max(a, b))]
    # planskilt mot V40: dela höjdskillnaden, V40 sänks och den övre höjs
    sites = sorted([(float(x[0]), u, x) for u in UPPER for x in XX(u, 'V40')], key=lambda s: s[0]); low = np.zeros(len(L['V40']))
    for _, u, x in sites:
        i, j = near(u, x), near('V40', x); m = CLEAR - (Z[u][i] - Z['V40'][j]); print(f'  {u} över V40 vid ({x[0]:.0f},{x[1]:.0f}): naturlig skillnad {CLEAR - m:.1f} m')
        if m > 0: low = np.minimum(low, bump('V40', j, -0.5 * m, 60, 0.03))
    Z['V40'] = Z['V40'] + low
    fix = {k: [] for k in L}
    for _, u, x in sites: fix[u].append((near(u, x), Z['V40'][near('V40', x)] + CLEAR, 25, SPEC[u][0]))
    order = ['V40', 'rail', '1757', '554', '1758', '527', '1627']
    for n, k in enumerate(order):
        if k != 'V40':
            for a in order[1:n]:
                xs = list(XX(k, a))
                for e in (0, -1):                                   # vägände som möter en annan väg
                    d = np.hypot(*(L[a] - L[k][e]).T); 
                    if d.min() < 25: xs.append(L[k][e])
                for x in xs: fix[k].append((near(k, x), Z[a][near(a, x)], 12, SPEC[k][0]))
            if k == '1757' or k == '527':                            # tätt intill spåret: följ spårets höjd
                R, zr = L['rail'], Z['rail']; D = np.array([[*divmod(0, 1)]]); d = np.array([np.hypot(*(R - q).T).min() for q in L[k]]); j = np.array([np.hypot(*(R - q).T).argmin() for q in L[k]])
                w = 1 - S((d - 30) / 30); Z[k] = Z[k] + w * (np.clip(Z[k] - zr[j], -5, 2) + zr[j] - Z[k]); Z[k] = gaussian_filter1d(Z[k], 3, mode='nearest')
            nd = np.where(AD[k] < 14)[0]; broar = [g[AD[k][g].argmin()] for g in np.split(nd, np.where(np.diff(nd) > 3)[0] + 1) if len(g)]
            for _ in range(12):
                for i, t, fl, g in fix[k]: Z[k] = Z[k] + bump(k, i, t - Z[k][i], fl, g)
                for i in broar: Z[k] = Z[k] + bump(k, i, max(AB[k][i] + 7.0 - Z[k][i], 0), 25, SPEC[k][0])   # bro: minst 7 m över åbotten
        gr = np.abs(np.gradient(Z[k], 10)); ins = np.abs(L[k]).max(1) < H; r = max([abs(Z[k][i] - t) for i, t, _, _ in fix[k]] + [0])
        d = (Z[k] - samp(ground, L[k]))[ins]; print(f'  {k:5s} lutning max {gr[ins].max() * 100:.1f} % (p99 {np.percentile(gr[ins], 99) * 100:.1f}), bank max {d.max():.1f} m, skärning max {-d.min():.1f} m, avvik i korsning {r:.1f} m')
    num = np.zeros((N, N)); den = np.zeros((N, N)); keep = np.ones((N, N)); dv = None
    for k in order:
        g, half, bl, win = SPEC[k]; p = L[k]; q = np.linspace(0, st[k][-1], int(st[k][-1] / 1.75)); x = np.interp(q, st[k], p[:, 0]); y = np.interp(q, st[k], p[:, 1]); z = np.interp(q, st[k], Z[k])
        c = ((x + H) / PX).astype(int); r = ((H - y) / PX).astype(int); ok = (c >= 0) & (c < N) & (r >= 0) & (r < N); T = np.full((N, N), np.nan); T[r[ok], c[ok]] = z[ok]; off = np.zeros((N, N), bool)
        for a, b in VIADUKT.get(k, []):
            i, j = sorted((st[k][near(k, a)], st[k][near(k, b)])); m = ok & (q >= i - 8) & (q <= j + 8); off[r[m], c[m]] = True
        dist, (ny, nx) = distance_transform_edt(np.isnan(T), return_indices=True); dist = gaussian_filter(dist * PX, 1.2); TT = gaussian_filter(T[ny, nx], 3); w = 1 - S((dist - half) / bl)   # jämnt fält, annars räfflade slänter
        w[off[ny, nx]] = 0                                          # under bron får dalen vara kvar
        if k == 'V40': dv = np.where(off[ny, nx], 1e9, dist)
        elif k in UPPER: w = np.where(dv < 24, 0, w)                 # öppning under bron
        W = w ** 2 / (1 - w + 2e-3); num += W * TT; den += W; keep *= 1 - w
    out = np.where(den > 0, h * keep + num / np.maximum(den, 1e-9) * (1 - keep), h); out = np.where(wet, h, out)
    return out, Z, L
