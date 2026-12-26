# cs2-map-skill

A skill for Claude Code that makes, repairs and checks maps for Cities: Skylines II, also of real places. You describe the map; Claude fetches elevation and OpenStreetMap data,
shapes the ground, lays roads and rail, places water and forest, looks at the result in the game's editor and tests it. A small mod carries out Claude's commands in the editor.

Ask for things like:

- "Make a Cities Skylines 2 map of the area around Voss in Norway."
- "One of the rivers on my map starts in the middle of a field. Fix it."
- "The ramps at this interchange lie on top of each other. Can you repair my map?"
- "My game crashed while I tested my map. Is it the map?"

## Get started

You need Windows, the game on Steam, [Claude Code](https://claude.com/claude-code), git, a .NET SDK and Python 3.

```powershell
git clone https://github.com/alotego/cs2-map-skill.git "$env:USERPROFILE\.claude\skills\cs2-map"
pip install numpy scipy pillow rasterio pyproj
python "$env:USERPROFILE\.claude\skills\cs2-map\scripts\cs2map.py" doctor
```

`doctor` lists what is missing. If it cannot find the game or the SDK, copy `cs2map.example.json` to `cs2map.local.json` and write the paths there.
Then start Claude Code and ask. Claude builds and installs the mod itself.

Good to know before you begin:

- The game takes over the screen while Claude works in it. Claude should ask first.
- Choose an empty playset in the Paradox launcher while a map is being made, and switch back before you open your own city.
- Claude works on a copy of your map. Cities you already play keep their old map: changes show in a new game.
- The last save is made without mods and needs screen control (computer use) in Claude. Without it you do some clicks yourself, with guidance.
- Large interchanges come out simplified. Claude should list what is left to fix by hand.
- Written for game version 1.7.0. The mod must be rebuilt after each game update.

To remove the mod: `cs2map.py uninstall`. It deletes the mod's own folders, not your maps.

## What is here

- `SKILL.md`, `references/` - how to work, and what went wrong before
- `mod/CS2MapTool.cs` - the editor mod. It only acts on commands written to its folder in the game's `ModsData`
- `scripts/`
  - `cs2map.py` - build, install, start and drive the game
  - `fetch_dem.py`, `fetch_osm.py`, `heightmap.py`, `roads.py` - from real data to files for the game
  - `check_rivers.py` - does every river begin and end somewhere; `check_paper.py`, `draw_areas.py` - the road net on paper, and pictures of its problems
  - `check_net.py` - the net in the running game; `check_map.py` - a saved map file, against an earlier version
- `examples/` - scripts of two finished maps, for reading: [bollebygd](examples/bollebygd/README.md) (countryside), [panama](examples/panama/README.md) (complex interchanges)
- `evals/` - test cases for the skill

## What has been tested

On one computer, with game version 1.7.0, December 2026.

| Tested in the game | Not tested |
|---|---|
| Building, installing and removing the mod; load, save and all editor commands | Other game versions, the game from other stores |
| A real countryside map and a real city, finished and saved without mods | Long games: no city has been played for years on them |
| A new map from the empty editor, with sea | A long game on a coast |
| Short test games with traffic, trains and water | |
| New river pieces added to a finished map | |
| `start` with an empty playset (67 s) and with 43 mods (164 s, and it warned); `trees`, `shots`, `trains`, `check_net.py` | |

Outside the game: elevation and OpenStreetMap download for Sweden, Norway and New Zealand, and a wider download for Panama. `check_rivers.py` on one real map, where it finds the three
faults known there, on fresh data for a place in Norway, and on a small made-up map. `check_paper.py` and `draw_areas.py` on one real city.

The cases in `evals/` ask Claude for advice, with and without the skill and without the game; another Claude model judges the answers. They do not test map building. Answers that met every point,
2026-12-27:

| Case | With the skill | Without |
|---|---|---|
| `river-flows-backwards` | 3 of 3 | 0 of 3 |
| `rail-crossing-bridge` | 3 of 3 | 0 of 3 |
| `river-from-nowhere` | 5 of 5 | 0 of 5 |
| `crash-with-mods` | 3 of 3 | 2 of 3 |

`river-from-nowhere` first gave 1 of 3 with the skill: the answers forgot to have the other rivers checked. The skill was made clearer on that point and only this case was run again.
The crash case is nearly as good without the skill, so it does not show that the skill helps there.

## Sources

Maps made with this use data from OpenStreetMap contributors (ODbL) and elevation from GEDTM30 (CC BY 4.0) or Copernicus. Credit them when you publish a map.

## License

[MIT](LICENSE). The coordinates and names in `examples/panama/rattningar.json` come from OpenStreetMap and follow the ODbL instead.
Not affiliated with Colossal Order or Paradox Interactive.
