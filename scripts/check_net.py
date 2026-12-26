#!/usr/bin/env python3
"""Compare every road and track in the running game with the ground and water below it. Needs numpy.

  check_net.py [--all]     prints statistics per type and the places that stand out (first 12 per list, or all)

Reads the net from the game itself, so it finds what was really built, not what was meant to be built."""
import sys, numpy as np
import cs2map as g
sys.stdout.reconfigure(encoding='utf-8')
g.checked('prefabs\ndumpnet\ttool_net_now.tsv'); lim = 10 ** 9 if '--all' in sys.argv else 12
W = {r.split('\t')[0]: float(r.split('\t')[2]) for r in (g.BOX / 'prefabs.tsv').read_text(encoding='utf-8-sig').splitlines()[1:]}
P, loose, deg = [], [], {}
for r in (g.BOX / 'tool_net_now.tsv').read_text(encoding='utf-8-sig').splitlines():
    c = r.split('\t')
    if c[0] == 'N' and int(c[7]) == 1 and (len(c) < 9 or c[8] != 'OUT'): loose.append((c[2], c[3], c[5]))
    if c[0] != 'E' or 'oltage' in c[2]: continue
    B = np.array(c[5:17], float).reshape(4, 3); n = max(3, int(np.hypot(*(B[3] - B[0])[[0, 2]]) / 12)); w = W.get(c[2], 12) / 2 - .5
    for t in (np.arange(n) + .5) / n:
        q = (1 - t) ** 3 * B[0] + 3 * t * (1 - t) ** 2 * B[1] + 3 * t * t * (1 - t) * B[2] + t ** 3 * B[3]
        d = 3 * (1 - t) ** 2 * (B[1] - B[0]) + 6 * t * (1 - t) * (B[2] - B[1]) + 3 * t * t * (B[3] - B[2]); u = np.array([d[2], -d[0]]) / max(1e-6, np.hypot(d[0], d[2]))
        for s in (-w, 0, w): P.append((q[0] + u[0] * s, q[2] + u[1] * s, q[1], c[2], float(c[17]) > 0))
if not P: sys.exit('no roads or tracks in this map')
(g.BOX / 'tool_net_pts.tsv').write_text(''.join(f'{p[0]:.2f}\t{p[1]:.2f}\n' for p in P)); g.checked('measure\ttool_net_pts.tsv\ttool_net_y.tsv', 120)
M = np.loadtxt(g.BOX / 'tool_net_y.tsv', ndmin=2); y = np.array([p[2] for p in P]); br = np.array([p[4] for p in P]); typ = np.array([p[3] for p in P]); f = y - M[:, 2]; wet = M[:, 3]; inside = np.abs(M[:, :2]).max(1) < 7160
for t in sorted(set(typ)):
    m = (typ == t) & ~br & inside
    if m.any(): print(f'{t:28s} above ground: median {np.median(f[m]):.2f}  min {f[m].min():.2f}  max {f[m].max():.2f} m;  flooded points {((wet > .05) & (M[:, 2] + wet > y - .3) & m).sum()}')
if br.any(): print('bridges: lowest clearance to ground or water %.2f m (small at the abutments is normal)' % (y - M[:, 2] - wet)[br].min())


def show(name, ok):
    i = np.where(ok & inside)[0]; print(f'{name}: {len(i)} points'); last = None; k = 0
    for j in i:
        if (last is None or np.hypot(*(M[j, :2] - last)) > 60) and k < lim: k += 1; last = M[j, :2]; print(f'   {typ[j]:26s} ({M[j, 0]:.0f},{M[j, 1]:.0f}) surface {y[j]:.1f} ground {M[j, 2]:.1f} water {wet[j]:.1f}')


show('buried > 0.5 m', ~br & (f < -.5)); show('floating > 1 m', ~br & (f > 1)); show('water beside or on it', ~br & (wet > .05))
print('dead ends inside the map:', len(loose)); [print('  ', *l) for l in loose[:lim]]
