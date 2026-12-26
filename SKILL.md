---
name: cs2-map
description: "Build, edit, repair and check maps for Cities: Skylines II (CS2), including maps of real places. Bundles CS2MapTool, a small mod that lets Claude drive the map editor with text commands - lay roads and rail from coordinates, import heightmaps, place water sources, plant forests, take screenshots, run test games, save - with no mouse or screen control. Use it whenever the user mentions a Cities Skylines 2 map, the CS2 map editor, heightmaps or world maps for the game, OpenStreetMap or elevation data for a city builder, rivers that flood, run dry, flow backwards or start from nowhere, bridges, rail or level crossings on a map, outside connections, start tiles, or why a CS2 map or modded game crashes, even when they do not ask for a tool or a mod. Not for Cities: Skylines 1 and not for general gameplay advice."
---

# Cities: Skylines II maps

Build maps from data, let the mod do the work in the editor, then measure and look at what the game really made.
Drawing by mouse in the editor is the fallback, not the method: hand-drawn roads end up kinked, float, or miss each
other by metres, and each fix costs minutes. The same network from coordinates takes seconds and can be redone.

## Before touching anything

1. `python scripts/cs2map.py doctor` shows paths, what is missing, the running game, maps and mods. Scripts need numpy, scipy, pillow
   (and rasterio, pyproj for real-world data); with uv: `uv run --no-project --with numpy --with scipy --with pillow python ...`.
   If paths are missing, copy `cs2map.example.json` to `cs2map.local.json` and fill it in.
2. If the game is running and you did not start it, the user may be playing. Do not stop it; ask.
3. The game starts in full screen. Tell the user before starting it, and ask if they have not agreed.
   The playset last used in the launcher can load too, with every mod in it. Mods can change water, traffic and saved maps. If `start` warns, ask the user to
   choose an empty playset in the launcher, start again, and remind them at the end to switch back.
   `stop` ends the game by force. To the user that looks like a crash, sometimes with a crash window: tell them first.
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
cs2map.py shots views.txt out.jpg     # rows "name x z zoom pitch yaw"; then look at the picture
python scripts/check_net.py           # roads against ground and water
cs2map.py save MyMap_work
cs2map.py newgame MyMap_work && cs2map.py trains 60    # traffic, trains, warnings
cs2map.py stop
```

`cs2map.py send CMD ARG ...` runs one mod command. All commands: [references/mod-commands.md](references/mod-commands.md).
`newgame` switches autosave off in that process, because autosaves from a test game push out the user's own older ones.
For the same reason, close that process afterwards instead of handing it to the user to play in.

## Order of work for a new map

**Before anything else, for a real place:** run `fetch_osm.py` and tell the user what the printed number of ramp pieces and bridges means. Hundreds mean that
interchanges will be simplified and some will need work by the user; offer another cut. See [interchanges.md](references/interchanges.md).

`start` opens the editor with an empty flat map: no `load` needed. Import `worldmap` and `heightmap`, set `sealevel`, and `save NAME_work`.
Name, description, theme, climate, start camera and pictures are set in the editor at the end. **Claude does this**, with screen control: see
[editor-and-release.md](references/editor-and-release.md). Never hand the user a list of clicks. The user only gives permission.
The one exception is when screen control is missing or refused: that file says what to do then.

Each step rests on the one before, so finish and check one before the next. Read the reference when you get there.

| Step | Read |
|---|---|
| 1. On paper: elevation -> heightmap + world map, `check_rivers.py` on the river lines, lakes and river beds dug | [terrain-and-water.md](references/terrain-and-water.md) |
| 2. On paper: road and rail lines, ground shaped along them, `roads.py`, `check_paper.py` on the whole net, repairs. Finish this before the first import: a fault found later means new ground, new import and new water | [roads-and-rail.md](references/roads-and-rail.md); in a city also [interchanges.md](references/interchanges.md) |
| 3. In the game: import, water sources, fill, check levels, leaks and direction of flow | terrain-and-water.md |
| 4. Lay roads and rail, names; look at bridges, ramp ends, crossings, outside connections | roads-and-rail.md |
| 5. Forest, resources, start tiles, power, air connections, climate | [content.md](references/content.md) |
| 6. Test game, thumbnail, final save without mods, publishing | [editor-and-release.md](references/editor-and-release.md) |

Crashes, hangs, "playset" errors: [troubleshooting.md](references/troubleshooting.md).
`examples/bollebygd/` holds the scripts of a complete real map: read them, and the known fault in its README, for algorithms (river burning, corridor shaping,
flow profile, forest density), `examples/panama/` those of a city with complex interchanges. They have those maps' names and paths inside and are not meant to run as they are.

## Changing an existing map

Faults in interchanges, overlapping roads, flat crossings: follow [interchanges.md](references/interchanges.md).
Changing a road usually means changing the ground. A safe order:

1. Change the lines and heights in the data, build the new heightmap, compare it with the old one: only the intended area may differ.
2. `send treesdel` (trees keep their old height otherwise), **only with the complete tree list at hand**: nothing can read the trees back out of the map.
   Without it, `cleartrees` along the reshaped ground. Then `send clearnet Road`, `clearnet Highway`, `clearnet "Train Track"`.
   Leave power lines unless you have their data. `clearnet "*"` takes everything.
3. `send worldmap PATH`, `send heightmap PATH`. Import after removing roads, since a removed road leaves its shape in the ground.
4. `put` + `send net FILE`, `send roadnames FILE`, `trees FILE`.
5. Measure water before and after on the same grid (`measure`); report the difference.

**Only the water:** a missing river piece, a new lake. Roads and power lines stay, so this is much quicker.

1. `check_rivers.py` on all river lines, then dig the new bed in the heightmap the map was built from. Compare old and new: no road body, no other lake, nothing far from
   the bed may differ. Do the same to the middle of the world map. No heightmap kept? Then the ground cannot be changed this way without losing it: say so.
2. On a `_work` copy: `waterdump` and `measure` before, `send worldmap PATH`, `send heightmap PATH`, `waterdump` again. Sources over unchanged ground must have the same height as before.
3. Add only the new sources with `wateradd`. Leave the old ones.
4. Trees now stand in the new bed or at the old height. `cleartrees x0 z0 x1 z1 r` along the bed, with r covering all reshaped ground, then `trees` for the banks.
   `treesdel` only if you have the complete list the forest was planted from.
5. Fill, let the game run, `measure` and `flow`, compare with step 2, look at the joins with the old river. Then the final save as for a new map.

## What counts as done

- `check_paper.py` has gone through the whole net: no pillar in a road, no roads inside each other (except where a ramp joins), every piece can be reached and left.
- `check_rivers.py` finds no river that begins or ends nowhere, or the user knows about each one.
- Every crossing that is grade separated in OpenStreetMap is so in the map too, or is named to the user.
- The user has the numbered list and picture of what remains. Never call a city map finished without it.
- Do not say a road or bridge is fixed until you have looked at it close up (zoom 150-700). The overview at 2500 hides gaps,
  kinks and height steps. Pillars show only from the side, bad ramp ends only from close above.
- Read numbers from the game (`dumpnet`, `measure`, `check_net.py`), not from your own input files.
- Check the saved file, not the memory: load it in a new game process and count again.
- Say what you did not test. A test game of a minute proves traffic and trains, not a whole year or an economy.

## Coordinates

Game metres: x east, z north, y up, origin in the middle, edge at exactly +-7168. Heightmap 4096 x 4096 pixels, 3.5 m per
pixel, row 0 = north: `col = (x + 7168) / 3.5`, `row = (7168 - z) / 3.5`, height = value / 65535 * 4096 with Height Scale 4096.
The world map covers four times that width. 23 x 23 tiles of 623.3 m, 9 of them start tiles.
