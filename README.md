# cs2-map-skill

A Claude skill for making and repairing maps in Cities: Skylines II, with a small mod that lets Claude work in the map editor
without mouse or screen control.

- `SKILL.md`, `references/` - how to work, and what went wrong before
- `mod/CS2MapTool.cs` - the editor mod. It only acts on commands written to its folder in the game's `ModsData`
- `scripts/` - `cs2map.py` (build, install, start, drive the game), `fetch_dem.py`, `fetch_osm.py`, `heightmap.py`, `roads.py`, `check_net.py`
- `examples/bollebygd/` - the scripts of a finished real map, for reading; comments in Swedish
- `evals/` - test cases for the skill

Needs Windows, the game on Steam, a .NET SDK and Python 3 with numpy, scipy, pillow (plus rasterio and pyproj for real places).
Copy `cs2map.example.json` to `cs2map.local.json` if the game or the SDK is not found, then run `python scripts/cs2map.py doctor`.

Written for game version 1.7.0. Rebuild the mod after each game update.

## Status

Tested in game version 1.7.0 on 2026-12-25 on a copy of a finished map: load, save, overwrite guard, net, names, trees, clearnet, water sources,
measure, flow, screenshots, a test game with trains, uninstall. Not tested in this English version: height imports, fertility, ore and oil,
start tiles, air connections and `start --no-mods`. The code behind them is the same as in the mod that built the original map.
Elevation and OpenStreetMap download is tested for Sweden, Norway and New Zealand, outside the game.
The cases in `evals/` have not been run.
