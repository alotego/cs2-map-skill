# cs2-map-skill

A Claude skill for making and repairing maps in Cities: Skylines II, with a small mod that lets Claude work in the map editor
without mouse or screen control.

- `SKILL.md`, `references/` - how to work, and what went wrong before
- `mod/CS2MapTool.cs` - the editor mod. It only acts on commands written to its folder in the game's `ModsData`
- `scripts/` - `cs2map.py` (build, install, start, drive the game), `heightmap.py`, `fetch_osm.py`, `roads.py`, `check_net.py`
- `examples/bollebygd/` - the scripts of a finished real map, for reading; comments in Swedish
- `evals/` - test cases for the skill

Needs Windows, the game on Steam, a .NET SDK and Python 3 with numpy, scipy, pillow (plus rasterio and pyproj for real places).
Copy `cs2map.example.json` to `cs2map.local.json` if the game or the SDK is not found, then run `python scripts/cs2map.py doctor`.

Written for game version 1.7.0. Rebuild the mod after each game update.

## Status

The original mod built and saved the Bollebygd map. This generalised English version compiles against 1.7.0, and the Python tools are tested
against a stand-in, but it has not yet been run inside the game. First run: `ping`, `status` and a save to a `_test` map. Remove this note after that.
