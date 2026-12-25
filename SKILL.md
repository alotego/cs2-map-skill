---
name: cs2-map
description: "Build, edit, repair and check maps for Cities: Skylines II (CS2), including maps of real places. Bundles CS2MapTool, a small mod that lets Claude drive the map editor with text commands - lay roads and rail from coordinates, import heightmaps, place water sources, plant forests, take screenshots, run test games, save - with no mouse or screen control. Use it whenever the user mentions a Cities Skylines 2 map, the CS2 map editor, heightmaps or world maps for the game, OpenStreetMap or elevation data for a city builder, rivers that flood or run dry or flow backwards in the editor, bridges, rail or level crossings on a map, outside connections, start tiles, or why a CS2 map or modded game crashes, even when they do not ask for a tool or a mod. Not for Cities: Skylines 1 and not for general gameplay advice."
---

# Cities: Skylines II maps

Build maps from data, let the mod do the work in the editor, then measure and look at what the game really made.
Drawing by mouse in the editor is the fallback, not the method: hand-drawn roads end up kinked, float, or miss each
other by metres, and each fix costs minutes. The same network from coordinates takes seconds and can be redone.

## Before touching anything

1. `python scripts/cs2map.py doctor` shows paths, the running game, maps and mods. Scripts need numpy, scipy, pillow
   (and rasterio, pyproj for real-world data); with uv: `uv run --no-project --with numpy --with scipy --with pillow python ...`.
   If paths are missing, copy `cs2map.example.json` to `cs2map.local.json` and fill it in.
2. If the game is running and you did not start it, the user may be playing. Do not stop it; ask.
3. The game starts in full screen. Tell the user before starting it, and ask if they have not agreed.
4. Back up the map first: `cs2map.py backup MAP DIR`. Then work on a copy named `MAP_work`. The original changes only when
   the user has seen the result and said yes. The mod itself refuses to overwrite any map not ending in `_work` or `_test`.

Cities already saved in the game keep the old map. Tell the user that they need a new game to see map changes.

## The loop

```
cs2map.py build                 # once per game update; needs a .NET SDK, no packages
cs2map.py install               # game must be closed; mods load only at start
cs2map.py start                 # editor, no launcher; Steam must be running
cs2map.py load MyMap
cs2map.py save MyMap_work
  ... change things with `send`, `put`, `trees` ...
cs2map.py shots views.txt out.jpg     # then look at the picture
python scripts/check_net.py           # roads against ground and water
cs2map.py save MyMap_work
cs2map.py newgame MyMap_work && cs2map.py trains 60    # traffic, trains, warnings
cs2map.py stop
```

`cs2map.py send CMD ARG ...` runs one mod command. All commands: [references/mod-commands.md](references/mod-commands.md).
`newgame` switches autosave off in that process, because autosaves from a test game push out the user's own older ones.
For the same reason, close that process afterwards instead of handing it to the user to play in.

## Order of work for a new map

`start` opens the editor with an empty flat map: no `load` needed. Import `worldmap` and `heightmap`, set `sealevel`, and `save NAME_work`.
Name, description, theme, climate, start camera and thumbnail are set by hand in the editor at the end.

Each step rests on the one before, so finish and check one before the next. Read the reference when you get there.

| Step | Read |
|---|---|
| 1. Elevation -> heightmap + world map, lakes and river beds dug, ground shaped along roads and rail | [terrain-and-water.md](references/terrain-and-water.md) |
| 2. Water sources, fill, check levels, leaks and direction of flow | same |
| 3. Rail and main roads, bridges, outside connections, names | [roads-and-rail.md](references/roads-and-rail.md) |
| 4. Forest, resources, start tiles, power, air connections, climate | [content.md](references/content.md) |
| 5. Test game, thumbnail, final save without mods, publishing | [editor-and-release.md](references/editor-and-release.md) |

Crashes, hangs, "playset" errors: [troubleshooting.md](references/troubleshooting.md).
`examples/bollebygd/` holds the scripts of a complete real map: read them for algorithms (river burning, corridor shaping,
flow profile, forest density). They have that map's names and paths inside and are not meant to run as they are.

## Changing an existing map

Changing a road usually means changing the ground. A safe order:

1. Change the lines and heights in the data, build the new heightmap, compare it with the old one: only the intended area may differ.
2. `send treesdel` (trees keep their old height otherwise), `send clearnet Road`, `clearnet Highway`, `clearnet "Train Track"`.
   Leave power lines unless you have their data. `clearnet "*"` takes everything.
3. `send worldmap PATH`, `send heightmap PATH`. Import after removing roads, since a removed road leaves its shape in the ground.
4. `put` + `send net FILE`, `send roadnames FILE`, `trees FILE`.
5. Measure water before and after on the same grid (`measure`); report the difference.

## What counts as done

- Do not say a road or bridge is fixed until you have looked at it close up (zoom 150-700). The overview at 2500 hides gaps,
  kinks and height steps.
- Read numbers from the game (`dumpnet`, `measure`, `check_net.py`), not from your own input files.
- Check the saved file, not the memory: load it in a new game process and count again.
- Say what you did not test. A test game of a minute proves traffic and trains, not a whole year or an economy.

## Coordinates

Game metres: x east, z north, y up, origin in the middle, edge at exactly +-7168. Heightmap 4096 x 4096 pixels, 3.5 m per
pixel, row 0 = north: `col = (x + 7168) / 3.5`, `row = (7168 - z) / 3.5`, height = value / 65535 * 4096 with Height Scale 4096.
The world map covers four times that width. 23 x 23 tiles of 623.3 m, 9 of them start tiles.
