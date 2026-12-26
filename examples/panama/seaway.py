"""Farled för fartyg mitt i rännan, så långt från land som möjligt, från Balboa till södra kanten. -> out/seaway.tsv
Farleden är 210 m bred och plattar till marken under sig, därför måste den hållas minst 105 m från land."""
from scipy.ndimage import distance_transform_edt as edt, gaussian_filter1d
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import dijkstra
from common import *
S = 8; sea = np.load(ROOT / 'data/work/bodies.npz')['hav']; D = edt(sea) * 3.5; d = D[S // 2::S, S // 2::S]; n = d.shape[0]
X = lambda c: (c * S + S // 2 + .5) * 3.5 - 7168
Z = lambda r: 7168 - (r * S + S // 2 + .5) * 3.5
C = lambda x: int(round(((x + 7168) / 3.5 - .5 - S // 2) / S))
R = lambda z: int(round(((7168 - z) / 3.5 - .5 - S // 2) / S))
cost = np.where(d > 20, 1 + (220 / np.maximum(d, 20)) ** 4, 1e6); I = np.arange(n * n).reshape(n, n); a, b, w = [], [], []
for dr, dc in ((0, 1), (1, 0), (1, 1), (1, -1)):
    r0, r1 = 0, n - dr; c0, c1 = max(0, -dc), n - max(0, dc); u = I[r0:r1, c0:c1]; v = I[r0 + dr:r1 + dr, c0 + dc:c1 + dc]
    a.append(u.ravel()); b.append(v.ravel()); w.append(((cost.ravel()[u] + cost.ravel()[v]) / 2 * np.hypot(dr, dc)).ravel())
G = coo_matrix((np.concatenate(w), (np.concatenate(a), np.concatenate(b))), (n * n, n * n)).tocsr()
# start: bredaste stället i rännan vid containerhamnen
r0, r1, c0, c1 = R(300), R(-700), C(-4900), C(-3700); sub = d[r0:r1, c0:c1]; i, j = np.unravel_index(sub.argmax(), sub.shape); s = I[r0 + i, c0 + j]; e = I[n - 1, C(100)]
_, pre = dijkstra(G, directed=False, indices=s, return_predecessors=True); p = [e]
while p[-1] != s: p.append(pre[p[-1]])
p = np.array(p[::-1]); P = np.column_stack([X(p % n), Z(p // n)]).astype(float); P = np.column_stack([gaussian_filter1d(P[:, k], 12, mode='nearest') for k in (0, 1)]); P[-1] = [P[-1, 0], -7168]
q0 = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]; N = round(q0[-1] / 500); q = np.linspace(0, q0[-1], N + 1); Q = np.column_stack([np.interp(q, q0, P[:, k]) for k in (0, 1)]); t = np.gradient(Q, q, axis=0); h = q[1] / 3; rows = []; m = []
for k in range(N):
    B = np.array([Q[k], Q[k] + t[k] * h, Q[k + 1] - t[k + 1] * h, Q[k + 1]]); u = np.linspace(0, 1, 40)[:, None]; c = (1-u)**3*B[0] + 3*(1-u)**2*u*B[1] + 3*(1-u)*u*u*B[2] + u**3*B[3]
    m.append(D[np.clip(((7168 - c[:, 1]) / 3.5).astype(int), 0, 4095), np.clip(((c[:, 0] + 7168) / 3.5).astype(int), 0, 4095)].min()); rows.append(['Medium Seaway'] + [f'{v:.3f}' for g in B for v in (g[0], LIFT, g[1])] + ['0'] * 3)
(ROOT / 'out/seaway.tsv').write_text(''.join('\t'.join(r) + '\n' for r in rows), encoding='utf-8', newline='\n'); print(N, 'bitar', round(q0[-1]), 'm, minsta avstånd till land per bit', np.round(m)); print(np.round(Q).astype(int).tolist())
