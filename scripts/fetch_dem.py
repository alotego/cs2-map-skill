#!/usr/bin/env python3
"""Download elevation for a map square anywhere on earth, enough for the world map (4x the extent).

  fetch_dem.py OUT.tif LAT LON [--extent 14336] [--surface]

Default: GEDTM30, bare ground without trees, 30 m, CC BY 4.0 (OpenGeoHub).
--surface: Copernicus GLO-30, including tree tops and buildings. Surface minus ground = usable tree height; not for terrain.
Reads only the window needed. No account. Needs numpy, rasterio, pyproj."""
import argparse, math
import numpy as np
import rasterio
from pyproj import Transformer
from rasterio.merge import merge
from rasterio.windows import from_bounds

GEDTM = 'https://s3.opengeohub.org/global/dtm/v1.2/gedtm_rf_m_30m_s_20060101_20151231_go_epsg.4326.3855_v1.2.tif'
COP = 'https://copernicus-dem-30m.s3.amazonaws.com/{0}/{0}.tif'
ap = argparse.ArgumentParser(); ap.add_argument('out'); ap.add_argument('lat', type=float); ap.add_argument('lon', type=float); ap.add_argument('--extent', type=float, default=14336); ap.add_argument('--surface', action='store_true'); A = ap.parse_args()
utm = f"EPSG:{(32600 if A.lat >= 0 else 32700) + int((A.lon + 180) // 6) + 1}"; f = Transformer.from_crs('EPSG:4326', utm, always_xy=True); g = Transformer.from_crs(utm, 'EPSG:4326', always_xy=True)
cx, cy = f.transform(A.lon, A.lat); q = np.linspace(-1, 1, 41) * (2 * A.extent + 500); X, Y = np.meshgrid(cx + q, cy + q); lo, la = g.transform(X, Y)
box = (lo.min(), la.min(), lo.max(), la.max())
if box[2] - box[0] > 180: raise SystemExit('ERROR the square crosses the date line')
with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN='EMPTY_DIR', CPL_VSIL_CURL_ALLOWED_EXTENSIONS='.tif', GDAL_HTTP_TIMEOUT='60', GDAL_HTTP_MAX_RETRY='3'):
    if A.surface:
        src = []
        for y in range(math.floor(box[1]), math.floor(box[3]) + 1):
            for x in range(math.floor(box[0]), math.floor(box[2]) + 1):
                n = f"Copernicus_DSM_COG_10_{'N' if y >= 0 else 'S'}{abs(y):02d}_00_{'E' if x >= 0 else 'W'}{abs(x):03d}_00_DEM"
                try: src.append(rasterio.open('/vsicurl/' + COP.format(n)))
                except rasterio.errors.RasterioIOError as e:
                    if '404' not in str(e): raise
                    print('no tile (open sea):', n)
        if not src: raise SystemExit('ERROR no land here')
        a, tf = merge(src, bounds=box, nodata=-32768, dtype='float32'); a = a[0]; crs = src[0].crs
    else:
        with rasterio.open('/vsicurl/' + GEDTM) as s:      # the file declares scale 0.1, but its values are metres already: do not apply it
            w = from_bounds(*box, s.transform).round_offsets().round_lengths(); a = s.read(1, window=w).astype('float32'); tf = s.window_transform(w); crs = s.crs
a[~(np.abs(a) < 9000)] = -32768; ok = a > -9000
if not ok.any(): raise SystemExit('ERROR no elevation data here')
with rasterio.open(A.out, 'w', driver='GTiff', height=a.shape[0], width=a.shape[1], count=1, dtype='float32', crs=crs, transform=tf, nodata=-32768, compress='deflate', predictor=3) as d: d.write(a, 1)
print(f'{A.out}: {a.shape[1]} x {a.shape[0]}, heights {a[ok].min():.0f} to {a[ok].max():.0f} m, missing {(~ok).mean() * 100:.1f} % (usually sea)')
