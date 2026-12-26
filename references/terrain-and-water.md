# Terrain and water

## Heightmap

Same LAT LON and `--extent` for all three, anywhere on earth:

```
python scripts/fetch_dem.py dem.tif LAT LON            # ground, GEDTM30; --surface for Copernicus with tree tops
python scripts/heightmap.py dem.tif out LAT LON        # heightmap.png and worldmap.png
python scripts/fetch_osm.py osm.json LAT LON           # roads, rail, water, coastline in game metres
```

- **Check the height range against a known peak.** Scale tags lie: the GEDTM30 file declares 0.1 while its values are metres already
  (`fetch_dem.py` handles it; a file fetched another way will come out ten times too flat). A second source, `--surface`, should
  agree within some tens of metres.
- **Sea, fjords and big lakes come out as a flat surface with no depth.** No elevation model here knows the bottom. For sea use
  `heightmap.py ... --sea 40`, then `send sealevel 100` (the same number as `--lift`): the sea fills itself, needs no sources and stays put.
  Tried on a fjord. Lakes above sea level are dug and given sources as below.
- Steep places (fjords, alps: half the map over 15 degrees) leave little to build on. Show the user the share printed by
  `heightmap.py` before going on, and suggest another cut or a flatter side valley.

- **Use a terrain model, not a surface model.** Copernicus GLO-30 includes tree tops; smoothing does not remove a forest on a
  hill. GEDTM30 (30 m, global, CC BY 4.0) has the trees removed. A national lidar model is better still where it exists.
  The difference between the two is a usable canopy height map for planting.
- **Scale heights like widths.** 17 km squeezed into 14.3 km with real heights makes every hill 20 % steeper; people notice.
- **Lift everything by about 100 m** so that dug lakes and rivers stay above sea level 0. A new map in the editor starts with
  sea level 511.7: `send sealevel 0`, or the value of `--lift` on a coast.
- Height Scale 4096. A 16-bit PNG has to stay 16-bit; check dtype after saving.
- Decide the cut before the details. Moving the centre later means redoing roads and water.

## Lakes and rivers

- Dig only water that gets a source (roughly lakes over 8-10 ha), or you leave dry pits.
- River bed: follow the line, force the bed to fall monotonically downstream, about 3-4 m deep, wide enough to see (30-40 m).
  Banks at least 4 m above the bed within about 50 m, or the river spills over low ground.
- **Every river must begin somewhere:** at the map edge, in a lake, in another river, or in a spring the user knows about. Otherwise it starts as a full-width river in
  the middle of a field. Everything measured in the game looks right, so nobody sees it until someone plays there. Run this on the lines before digging:
  `python scripts/check_rivers.py rivers.json osm.json --heightmap heightmap.png`, where rivers.json is `{"name": [[x, z], ...]}`, listed downstream.
  **Put every river of the map in the file, not only the one the user saw,** and tell the user so. Rivers chosen the same way have the same fault: one report turned out to be three rivers.
- **Follow a river upstream by shared points, never by name.** The next piece can be spelled differently, or have no name at all. An area tagged as a lake can be a wide
  piece of the river itself. The script does this and prints where the river really comes from.
- **Compare OpenStreetMap with the ground before digging there.** A stream may be drawn straight over a ridge. If the way has to be cut more than about 8 m deep, look at a
  second elevation model. If they agree, use the lowest path in the ground or another lake, and tell the user that it differs from reality.
- **Joining an existing river:** end the new bed at the old bed's own height. A rule that keeps lowering the bed past the join leaves a hole there.
- **Outlet of a lake:** keep a sill, bed about 1 m below the lake's level, or the river empties the lake. Start the bed straight out from the shore, not along it.
- Test on paper before importing: flood-fill each lake from its level minus 0.5 m. If it reaches the edge or another lake, it leaks.
- The game drains a strip of about 140 m along the map edge. Keep shorelines out of it and expect dry water there.

## Sources

- `height` in `waterdump`, `wateradd` and `waterset` is metres above the ground at the source. When a heightmap is imported the game
  recalculates it so that the water SURFACE stays at the same absolute level, but never less than 1 m. Import a map 200 m lower and every
  source becomes 200 m deep and floods everything. So place sources after the last import, or read `waterdump` and set them again.
- Place sources with the simulation paused. Sources made by hand start at 10 m and flood the valley at once.
- Lakes: a source in deep water, height = wanted level minus ground there; several (about every 700 m) in big lakes.
  A source on the shore sits too high and floods hectares.
- A lake with a new outlet can sink at the far end although its old sources are left. Measure in several places, and add a source of the same absolute level where it sinks.
- Rivers need many sources, not one at the top: the water disappears on the way. Every 80-240 m, radius 20-30.
- **Rivers that flow backwards:** happens where neighbouring sources have the same level. The surface sags between them and
  water runs in from both sides. Compute a level that always falls (bed + 2 to 3.7 m) and place sources closer where the fall is small.
  Measure with `flow` across the river and take the depth-weighted speed along the line.
  **Let the game run first**, about a minute at `sim 4`. Right after loading, over a third of the sections of a sound river pointed upstream; a minute later 2 of 249.
  A small eddy where two rivers meet is normal.
- Fill with `watersim 64` and `sim 1`, then check: share of each lake filled, level against the target, water outside the mask,
  dry stretches, direction. Water can look missing in low views right after an import although `measure` is right: reload the map before searching for a fault. Save with the water in place; a player who starts with empty rivers waits a long time.

## Shaping the ground to roads

The game does not make embankments for you when a map is imported. Shape the heightmap along the same lines you will lay:
flat a little wider than the road, slopes of 1:2 or gentler, then blend. Slope targets: rail under 2.5 %, motorway under 5 %, main roads
under 6-7 %. Protect river beds and lakes, but let the road bank win over the river slope, or the road floats beside the river.
Two parallel corridors at different heights need distance: 16 m for a small road, 12 m for double track, plus the slope between them.
A sharp shelf edge shows as a row of dark pits, since 3.5 m pixels make steps. A slope computed from the distance to the line avoids it.
