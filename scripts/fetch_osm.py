#!/usr/bin/env python3
"""Fetch OpenStreetMap roads, railways, water, coastline, power lines and forest for a map square and convert them to game metres.

  fetch_osm.py OUT.json LAT LON [--extent 14336]

OUT.json: list of {"id", "kind", "tags", "points": [[x, z], ...]}, same projection as heightmap.py.
Coastline has land on its left side. Prints how much complex infrastructure there is: tell the user before going on.
Credit OpenStreetMap contributors (ODbL) when the map is published."""
import argparse, json, urllib.parse, urllib.request
from pyproj import Transformer

ap = argparse.ArgumentParser(); ap.add_argument('out'); ap.add_argument('lat', type=float); ap.add_argument('lon', type=float); ap.add_argument('--extent', type=float, default=14336); A = ap.parse_args()
utm = f"EPSG:{(32600 if A.lat >= 0 else 32700) + int((A.lon + 180) // 6) + 1}"; f = Transformer.from_crs('EPSG:4326', utm, always_xy=True); g = Transformer.from_crs(utm, 'EPSG:4326', always_xy=True)
cx, cy = f.transform(A.lon, A.lat); R = A.extent / 2 + 300; k = 14336 / A.extent; q = [g.transform(cx + a, cy + b) for a in (-R, R) for b in (-R, R)]
bb = f'{min(p[1] for p in q):.5f},{min(p[0] for p in q):.5f},{max(p[1] for p in q):.5f},{max(p[0] for p in q):.5f}'
query = f'''[out:json][timeout:180];(way["highway"~"^(motorway|trunk|primary|secondary|tertiary|unclassified|motorway_link|trunk_link|primary_link|secondary_link)$"]({bb});way["railway"="rail"]({bb});
way["waterway"~"^(river|stream|canal)$"]({bb});way["natural"~"^(water|wood|coastline)$"]({bb});way["power"="line"]({bb});relation["natural"="water"]({bb});way["landuse"="forest"]({bb}););out geom;'''
data = None
for url in ('https://overpass-api.de/api/interpreter', 'https://overpass.private.coffee/api/interpreter'):
    try:
        data = json.load(urllib.request.urlopen(urllib.request.Request(url, urllib.parse.urlencode({'data': query}).encode(), {'User-Agent': 'cs2-map-skill'}), timeout=200)); break
    except Exception as e: print('failed', url, str(e)[:100])
if not data: raise SystemExit('ERROR no Overpass server answered; try again later')
out = []
for e in data['elements']:
    t = e.get('tags', {}); kind = next((n for n in ('highway', 'railway', 'waterway', 'natural', 'landuse', 'power') if n in t), '?')
    for part in [e.get('geometry')] + [m.get('geometry') for m in e.get('members', []) if m.get('role') != 'inner']:
        if part: out.append({'id': e['id'], 'kind': kind, 'tags': t, 'points': [[round((x - cx) * k, 2), round((y - cy) * k, 2)] for x, y in (f.transform(p['lon'], p['lat']) for p in part)]})
json.dump(out, open(A.out, 'w', encoding='utf-8'), ensure_ascii=False); print(len(out), 'lines ->', A.out)
inside = [o for o in out if o['kind'] == 'highway' and any(abs(x) < 7168 and abs(z) < 7168 for x, z in o['points'])]; big = ('motorway', 'trunk', 'primary', 'secondary')
print('inside the map:', sum(o['tags']['highway'].endswith('_link') for o in inside), 'ramp pieces,', sum(o['tags'].get('bridge', 'no') != 'no' and o['tags']['highway'].replace('_link', '') in big for o in inside), 'bridges on larger roads. Hundreds mean interchanges that will not all come out right: see references/interchanges.md')
