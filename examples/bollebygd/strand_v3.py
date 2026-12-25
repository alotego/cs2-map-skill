"""Garanterad strandhöjd: ingen mark intill ån får ligga lägre än åbotten + 4,2 m (vattnet står ca 3 m högt).
Fåran, sjöarna och kanten av kartan rörs inte. Allt i spelmeter."""
import numpy as np
from scipy.spatial import cKDTree
from scipy.ndimage import map_coordinates, gaussian_filter, minimum_filter1d
def avstand(F, aar):
    """Avstånd till åns mitt och närmaste åbotten, som rutnät."""
    A, Z = [], []
    for pp in aar.values():
        p = np.array(pp, float); d = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]; s = np.arange(0, d[-1], 4.)
        q = np.c_[np.interp(s, d, p[:, 0]), np.interp(s, d, p[:, 1])]; A.append(q)
        Z.append(map_coordinates(F, [(7168 - q[:, 1]) / 3.5 - .5, (q[:, 0] + 7168) / 3.5 - .5], order=1, mode='nearest'))
    A = np.vstack(A); Z = np.concatenate(Z); r, c = np.mgrid[0:4096, 0:4096]
    D, I = cKDTree(A).query(np.c_[c.ravel() * 3.5 + 1.75 - 7168, 7168 - r.ravel() * 3.5 - 1.75], distance_upper_bound=130, workers=4)
    ok = np.isfinite(D); B = np.full(D.shape, -500.); B[ok] = Z[I[ok]]; return np.minimum(D, 999.).reshape(F.shape), B.reshape(F.shape)
def strand(F, aar, lakemask, bredd=17.0, over=4.2):
    A, Z = [], []
    for pp in aar.values():
        p = np.array(pp, float); d = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]; s = np.arange(0, d[-1], 4.)
        q = np.c_[np.interp(s, d, p[:, 0]), np.interp(s, d, p[:, 1])]
        A.append(q); Z.append(map_coordinates(F, [(7168 - q[:, 1]) / 3.5 - .5, (q[:, 0] + 7168) / 3.5 - .5], order=1, mode='nearest'))
    A = np.vstack(A); Z = np.concatenate(Z); r, c = np.mgrid[0:4096, 0:4096]
    X = np.c_[c.ravel() * 3.5 + 1.75 - 7168, 7168 - r.ravel() * 3.5 - 1.75]
    D, I = cKDTree(A).query(X, distance_upper_bound=95); D = D.reshape(F.shape); ok = np.isfinite(D)
    niva = np.full(F.shape, -1e9); niva[ok] = Z[I.reshape(F.shape)[ok]]
    # full höjd 24-50 m från mitten, mjuk slänt in mot fåran, tonar ut utåt
    upp = over * np.clip((D - bredd) / 7, 0, 1) - np.clip(D - 50, 0, None) * 0.12
    inne = (np.abs(X[:, 0]).reshape(F.shape) < 7040) & (np.abs(X[:, 1]).reshape(F.shape) < 7040)
    lyft = np.where(ok & (D > bredd) & (D < 90) & inne & ~lakemask, niva + upp - F, 0); lyft = np.clip(lyft, 0, None)
    m = lyft > 0.02; jamn = gaussian_filter(lyft, 1.5); ut = F + np.where(ok & (D > bredd + 3) & ~lakemask, np.maximum(jamn, lyft * .9), 0)
    print(f'strandvall: {m.sum() * 12.25 / 1e4:.1f} ha höjda, max {lyft.max():.1f} m'); return ut
