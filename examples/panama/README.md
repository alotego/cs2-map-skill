# Panama City: scripts of a map with complex interchanges

For reading, like `examples/bollebygd/`: place, names, paths and sizes are written into them, comments are in Swedish, and they have
only been used on this one map. The way of working is in [interchanges.md](../../references/interchanges.md).

| File | Shows |
|---|---|
| `lines2d.py` | OpenStreetMap ways to few, long centre lines; carriageways and ramps kept one-way |
| `edits.py`, `rattningar.json` | general repairs (cut a line that doubles back, push parallel lines apart, `steepen` ramps that meet a street almost parallel) and repairs of single places, pointed out by name and a point they pass |
| `lines3d.py` | joins lines, solves all heights together (slope, clearance, water), shapes the ground |
| `check_detour.py` | shortest drive between all arms of a rebuilt crossing |
| `seaway.py`, `images.py` | a shipping lane far from land; preview and thumbnail as relief pictures |

The repair of flat ramps (`steepen`) was built and looked at in the game on this map; hardly any traffic used those ramps in the short test.
Coordinates and names in `rattningar.json` come from OpenStreetMap contributors (ODbL).
