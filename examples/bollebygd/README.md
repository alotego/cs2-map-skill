# Bollebygd: scripts of a complete real map

For reading: place, names, paths and sizes are written into them, and comments are in Swedish. The way of working is in `SKILL.md` and `references/`.

**Known fault, do not copy it:** `linjer_v3.py` picks the rivers by name (`t.get('name') in (...)`). On this map one piece was spelled differently and one had no name.
So three rivers began in open ground, and it was found only when someone played the map. `scripts/check_rivers.py` was written because of it and finds all three.

| File | Shows |
|---|---|
| `make_v3.py` | elevation to ground, with lakes, rivers and corridors |
| `linjer_v3.py` | final lines for roads, rail and rivers with safe distances between them (see the fault above) |
| `burn_rivers_v3.py`, `strand_v3.py` | river beds dug along lines; banks high enough to hold the water |
| `flatten_v3.py`, `forma_v3.py`, `lagg_vagar.py`, `dubbelspar_v3.py` | ground shaped to roads and rail; lines to pieces for `net`; single track made double |
| `sjokallor.py`, `akallor.py`, `strom_v3.py` | sources for lakes and rivers, with a level that always falls |
| `vattenkoll.py`, `flodeskoll.py` | water in the game against the plan; direction of flow |
| `plantera_v3.py`, `resurser_v3.py`, `malm_olja_v3.py`, `startlagen_v3.py` | forest from canopy height, fertile land and groundwater, ore and oil, choice of start tiles |

The line data came from OpenStreetMap contributors (ODbL).
