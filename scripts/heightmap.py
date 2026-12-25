#!/usr/bin/env python3
"""Build the editor's heightmap + world map (4096x4096, 16 bit) from elevation GeoTIFFs around a point.

  heightmap.py DEM.tif[,DEM2.tif...] OUTDIR LAT LON [--extent 14336] [--smooth 7] [--lift 100] [--sea 40] [--keep-heights]

--extent  real metres squeezed into the 14 336 m playable square. Heights are scaled by the same factor, otherwise
          hills get steeper than in reality; --keep-heights turns that off.
--smooth  gaussian in metres. --lift  added to all heights so that dug rivers and lakes stay above sea level 0.
--sea     digs sea and fjords to this depth in game metres, sloping 1:4 from the shore: every connected area over 1 km2 lower
          than 1.5 m above real sea level. Low polders count too, so look at the result. Then send `sealevel LIFT` to the game.
Scale tags in the file are applied; compare the printed heights with a known peak.
Import both files in the editor with Height Scale 4096. Prints the projection used for OSM data as well."""
import argparse
from pathlib import Path
import numpy as np
import rasterio
from PIL import Image
from pyproj import Transformer
from rasterio.merge import merge
from rasterio.transform import from_origin
from rasterio.warp import Resampling, reproject
from scipy.ndimage import distance_transform_edt, gaussian_filter, label

ap = argparse.ArgumentParser(); ap.add_argument('dem'); ap.add_argument('outdir'); ap.add_argument('lat', type=float); ap.add_argument('lon', type=float)
ap.add_argument('--extent', type=float, default=14336); ap.add_argument('--smooth', type=float, default=7); ap.add_argument('--lift', type=float, default=100); ap.add_argument('--keep-heights', action='store_true'); ap.add_argument('--sea', type=float, default=0)
A = ap.parse_args(); N = 4096; k = 14336 / A.extent; kz = 1 if A.keep_heights else k
utm = f"EPSG:{(32600 if A.lat >= 0 else 32700) + int((A.lon + 180) // 6) + 1}"; cx, cy = Transformer.from_crs('EPSG:4326', utm, always_xy=True).transform(A.lon, A.lat)
src = [rasterio.open(p) for p in A.dem.split(',')]; scale = src[0].scales[0] or 1
dem, tf = merge(src, nodata=-32768, dtype='float32'); dem = dem[0]; dem[(dem <= -9000) | (dem > 9e4)] = np.nan      # nodata differs between sources
dem *= scale


def render(extent):
    px = extent / N; out = np.full((N, N), np.nan, 'float32')
    reproject(dem, out, src_transform=tf, src_crs=src[0].crs, dst_transform=from_origin(cx - extent / 2, cy + extent / 2, px, px), dst_crs=utm, resampling=Resampling.cubic, src_nodata=np.nan, dst_nodata=np.nan)
    hole = np.isnan(out)
    if hole.mean() > .01: raise SystemExit(f'ERROR the elevation data misses {hole.mean() * 100:.1f} % of a {extent / 1000:.0f} km square; the world map needs 4x the extent')
    if hole.any(): out = out[tuple(distance_transform_edt(hole, return_distances=False, return_indices=True))]; print(f'filled {hole.sum()} missing pixels from their neighbours')
    return gaussian_filter(out, A.smooth / px) if A.smooth / px > .3 else out


def save(h, name):
    v = h * kz + A.lift
    if A.sea:
        px = 14336 / N * (4 if name.startswith('world') else 1); m, n = label(h < 1.5); size = np.bincount(m.ravel()) * px * px; size[0] = 0; m = size[m] > 1e6
        v[m] = np.minimum(v[m], A.lift) - np.minimum(distance_transform_edt(m)[m] * px / 4, A.sea) - 1; print(f'{name}: sea {m.sum() * px * px / 1e6:.1f} km2 dug')
    if v.min() < 0 or v.max() > 4096: raise SystemExit(f'ERROR heights {v.min():.0f}..{v.max():.0f} m do not fit 0..4096')
    Image.fromarray(np.round(v / 4096 * 65535).astype(np.uint16)).save(Path(A.outdir) / name); return v


Path(A.outdir).mkdir(parents=True, exist_ok=True); w = save(render(4 * A.extent), 'worldmap.png'); h = save(render(A.extent), 'heightmap.png')
print(f'heights in game: playable {h.min():.0f}-{h.max():.0f} m, world {w.min():.0f}-{w.max():.0f} m'); gy, gx = np.gradient(h, 3.5); print(f'steeper than 15 degrees: {(np.hypot(gx, gy) > .268).mean() * 100:.1f} %')
print(f'game x = (E - {cx:.1f}) * {k:.5f}, z = (N - {cy:.1f}) * {k:.5f} with E, N in {utm}')
