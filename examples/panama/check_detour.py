"""Går alla svängar att göra? Kortaste körväg mellan varje par av ben vid en plats, ur roads.tsv (enkelriktning räknas).
check_detour.py [roads.tsv ...]  Platser: "broar" i data/rattningar.json. Ben = vägar som korsar en cirkel på 260 m."""
import sys
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import dijkstra
from common import *
R = 260; sites = json.load(open(ROOT / 'data/rattningar.json', encoding='utf-8'))['broar']
def load(f):
    N = []; E = []
    def nid(p):
        for k in range(len(N)):
            if abs(N[k][0] - p[0]) < .5 and abs(N[k][2] - p[2]) < .5 and abs(N[k][1] - p[1]) < 2: return k
        N.append(p); return len(N) - 1
    for l in open(f, encoding='utf-8'):
        r = l.split('\t'); b = np.array(r[1:13], float).reshape(4, 3)
        if 'Track' not in r[0]: E.append((nid(b[0]), nid(b[3]), float(np.hypot(*(b[3] - b[0])[[0, 2]])), 'Oneway' in r[0]))
    return np.array(N), E
for f in sys.argv[1:] or [str(ROOT / 'out/roads.tsv')]:
    N, E = load(f); print(f); I = [(a, b, w) for a, b, w, o in E] + [(b, a, w) for a, b, w, o in E if not o]; a, b, w = map(np.array, zip(*I)); G = coo_matrix((w, (a, b)), shape=(len(N),) * 2).tocsr()
    for s in sites:
        d = np.hypot(N[:, 0] - s['at'][0], N[:, 2] - s['at'][1]); legs = []
        for x, y, _, o in E:
            if o or (d[x] < R) == (d[y] < R): continue
            k = x if d[x] >= R else y; legs.append((k, np.degrees(np.arctan2(N[k][2] - s['at'][1], N[k][0] - s['at'][0])) % 360))
        legs.sort(key=lambda l: l[1]); D = dijkstra(G, indices=[k for k, _ in legs])
        print('  ', s['name'], 'ben (grader)', [round(g) for _, g in legs]); worst = []
        for i, (k, g) in enumerate(legs): print('      ', ' '.join(f'{D[i, m]:6.0f}' for m, _ in legs))
