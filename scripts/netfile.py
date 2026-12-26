"""Shared by roads.py, check_paper.py and draw_areas.py: reads the piece files made for the mod command `net`."""
import json
from pathlib import Path
import numpy as np
from scipy.spatial import cKDTree

HALF_MAP = 7168.0
# metres, from `prefabs` in game 1.7.0; use_widths() replaces them with the current list
WIDTH = {'Small Road': 16, 'Medium Road': 24, 'Large Road': 32, 'Highway Oneway - 1 lane': 8, 'Highway Oneway - 2 lanes': 12, 'Double Train Track': 12, 'Twoway Train Track': 8}
_told = set()


def use_widths(path):
    for r in Path(path).read_text(encoding='utf-8-sig').splitlines()[1:]:
        c = r.split('\t')
        try: WIDTH[c[0]] = float(c[2])
        except (IndexError, ValueError): pass


def width(prefab):
    if prefab not in WIDTH and prefab not in _told: _told.add(prefab); print(f'NOTE width of "{prefab}" unknown, 16 m assumed; pass --widths prefabs.tsv from the game')
    return WIDTH.get(prefab, 16)


is_rail = lambda p: 'Track' in p
is_highway = lambda p: 'Highway' in p
is_ramp = lambda p: 'Highway' in p and '1 lane' in p
is_oneway = lambda p: 'Oneway' in p
is_city = lambda p: not is_rail(p) and not is_highway(p)


def curve(B, n):
    """n points on each bezier; B is (..., 4, 3)."""
    t = np.linspace(0, 1, n)[:, None]; B = np.asarray(B)[..., None, :]
    return (1 - t) ** 3 * B[..., 0, :, :] + 3 * t * (1 - t) ** 2 * B[..., 1, :, :] + 3 * t * t * (1 - t) * B[..., 2, :, :] + t ** 3 * B[..., 3, :, :]


class Net:
    """Pieces of a net file. Power lines and seaways are left out. pre: prefab, B: beziers, up: elevation start/middle/end,
    a, b: node number at the start and end, nodes: positions, Q: 41 points per piece, L: length."""
    def __init__(s, path):
        R = [l.split('\t') for l in Path(path).read_text(encoding='utf-8-sig').splitlines() if l.count('\t') >= 15]
        R = [r for r in R if 'oltage' not in r[0] and 'Seaway' not in r[0]]
        if not R: raise SystemExit(f'ERROR no roads or tracks in {path}')
        s.pre = [r[0] for r in R]; s.n = n = len(R); s.B = np.array([[float(x) for x in r[1:13]] for r in R]).reshape(-1, 4, 3); s.up = np.array([[float(x) for x in r[13:16]] for r in R])
        E = np.vstack([s.B[:, 0], s.B[:, 3]]); lab = -np.ones(2 * n, int); c = 0
        for near in cKDTree(E).query_ball_point(E, .6):
            k = [lab[j] for j in near if lab[j] >= 0]; lab[near] = k[0] if k else c; c += not k
        s.a, s.b = lab[:n], lab[n:]; s.nodes = np.array([E[lab == i].mean(0) if (lab == i).any() else [1e9] * 3 for i in range(c)])
        s.Q = curve(s.B, 41); s.L = np.hypot(*np.diff(s.Q[..., [0, 2]], axis=1).transpose(2, 0, 1)).sum(1); s.w = np.array([width(p) for p in s.pre], float)


def load_osm(path):
    """Output of fetch_osm.py -> list of (points, tags, id)."""
    D = json.loads(Path(path).read_text(encoding='utf-8'))
    if D and 'id' not in D[0]: raise SystemExit('ERROR this OSM file was made by an older fetch_osm.py (no ids); fetch it again')
    return [(np.array(e['points'], float), e['tags'], e['id']) for e in D if len(e['points']) > 1]


def osm_level(t):
    l = t.get('layer', '0'); l = int(l) if l.lstrip('-').isdigit() else 0
    if t.get('bridge', 'no') != 'no': l = max(l, 1)
    if t.get('tunnel', 'no') not in ('no', 'building_passage'): l = min(l, -1)
    return l
