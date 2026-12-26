"""Gemensamt för utsnitt C: projektion, OSM-läsning, rasterisering. Spelmeter: x öst, z nord, mitten i origo."""
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from pyproj import Transformer

ROOT = Path(__file__).resolve().parent.parent
LAT, LON, EXTENT, UTM = 8.960, -79.530, 15500, 'EPSG:32617'
K, LIFT, N = 14336 / EXTENT, 100, 4096
F = Transformer.from_crs('EPSG:4326', UTM, always_xy=True)
CX, CY = F.transform(LON, LAT)


def osm(name):
    return json.load(open(ROOT / f'data/osm/{name}.json', encoding='utf-8'))['elements']


def xz(geom):
    e, n = F.transform([p['lon'] for p in geom], [p['lat'] for p in geom])
    return np.column_stack([(np.array(e) - CX) * K, (np.array(n) - CY) * K])


def rings(ways):
    """Fogar ihop relationens lösa linjer till slutna ringar."""
    left = [[(p['lon'], p['lat']) for p in w] for w in ways if len(w) > 1]
    out, broken = [], 0
    while left:
        r = left.pop()
        while r[0] != r[-1]:
            for i, w in enumerate(left):
                if w[0] == r[-1]: r += w[1:]
                elif w[-1] == r[-1]: r += w[-2::-1]
                else: continue
                left.pop(i); break
            else:
                broken += 1; break
        if r[0] == r[-1] and len(r) > 3: out.append(xz([{'lon': a, 'lat': b} for a, b in r]))
    return out, broken


def polygon(e):
    """(yttre ringar, inre ringar, antal ej slutna)"""
    if e['type'] == 'way':
        return rings([e['geometry']])[0], [], 0
    m = [m for m in e['members'] if m.get('geometry')]
    o, a = rings([x['geometry'] for x in m if x.get('role') != 'inner'])
    i, b = rings([x['geometry'] for x in m if x.get('role') == 'inner'])
    return o, i, a + b


class Grid:
    def __init__(self, size):
        self.size, self.px = size, size / N

    def pix(self, p):
        return [((x + self.size / 2) / self.px - .5, (self.size / 2 - z) / self.px - .5) for x, z in p]

    def fill(self, outer, inner=()):
        im = Image.new('1', (N, N)); d = ImageDraw.Draw(im)
        for r in outer: d.polygon(self.pix(r), fill=1)
        for r in inner: d.polygon(self.pix(r), fill=0)
        return np.array(im)

    def lines(self, ls, width=1):
        im = Image.new('1', (N, N)); d = ImageDraw.Draw(im)
        for l in ls: d.line(self.pix(l), fill=1, width=width)
        return np.array(im)

    def coords(self):
        q = (np.arange(N) + .5) * self.px - self.size / 2
        return q.astype('float32'), -q.astype('float32')


PLAY, WORLD = Grid(14336), Grid(4 * 14336)
