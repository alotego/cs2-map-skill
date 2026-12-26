# cs2-map-skill

A Claude skill for making and repairing maps in Cities: Skylines II, with a small mod that lets Claude work in the map editor
without mouse or screen control.

- `SKILL.md`, `references/` - how to work, and what went wrong before
- `mod/CS2MapTool.cs` - the editor mod. It only acts on commands written to its folder in the game's `ModsData`
- `scripts/` - `cs2map.py` (build, install, start, drive the game), `fetch_dem.py`, `fetch_osm.py`, `heightmap.py`, `roads.py`,
  `check_paper.py` (the whole road net before the game), `draw_areas.py` (its findings as pictures), `check_net.py` (the net in the running game),
  `check_map.py` (a saved map file, against an earlier version)
- `examples/bollebygd/` - the scripts of a finished real map, for reading; comments in Swedish
- `examples/panama/` - road scripts of a city with complex interchanges, for reading
- `evals/` - test cases for the skill

Needs Windows, the game on Steam, a .NET SDK and Python 3 with numpy, scipy, pillow (plus rasterio and pyproj for real places).
Copy `cs2map.example.json` to `cs2map.local.json` if the game or the SDK is not found, then run `python scripts/cs2map.py doctor`.

Written for game version 1.7.0. Rebuild the mod after each game update.

## Status

Tested in game version 1.7.0 on 2026-12-25 on a copy of a finished map: load, save, overwrite guard, net, names, trees, clearnet, water sources,
measure, flow, screenshots, a test game with trains, uninstall. Also a new map from the empty editor: height imports, sea level, water source,
resources, start tiles, air connections, save, reload. Untested: a long game on a coast.
Elevation and OpenStreetMap download is tested for Sweden, Norway and New Zealand, outside the game.
A map of Panama City was made with the skill on 2026-12-25 and 26. What it taught is in `references/interchanges.md`. Bridge joints clear of roads below were seen in
the game there. `check_paper.py`, `draw_areas.py` and the new `roads.py` are tested on that map's data and a small made-up net, outside the game.
Not tested: the wider OpenStreetMap download, other cities, long games on such a map.
Seen in the game on 2026-12-26: ramps repaired with `steepen`, and `trains` noticing a game paused by a milestone window.
The repaired map then replaced the finished one, saved in the editor without mods, checked with a new game: trees, water, camera and warnings as expected.
Maps made with an earlier `roads.py` may have pillars in roads under bridges.
The cases in `evals/` were run on 2026-12-26, three times each with and without the skill, without shell access or the game: all pass with the skill. Without it the river and
bridge cases fail. The crash case passes either way, so it does not show that the skill helps there. They test advice, not map building.
