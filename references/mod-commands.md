# CS2MapTool commands

`cs2map.py send CMD ARG ...`, or many rows at once: `printf 'sim\t0\nstatus\n' | cs2map.py send -`.
Rows run in order in one frame and stop at the first exception. Files are names inside the mod's data folder
(`cs2map.py put`), except for the two height commands, which take a full path. Tab separated, decimal point, UTF-8.
That folder is shared by all maps: begin your file names with the map's name. Names beginning with `tool_` belong to `cs2map.py`, and `prefabs.tsv` to the mod.
Objects ordered with `net`, `trees`, `outadd` appear a few frames later: wait a few seconds before `dumpnet`.

| Command | Does |
|---|---|
| `ping`, `status` | alive; trees queued, shots queued, trees in map, fps |
| `maps`, `loadmap NAME`, `savemap NAME`, `newgame NAME` | use the `cs2map.py` versions, which wait until done |
| `autosaveoff` | done automatically after `newgame` |
| `sim N`, `watersim N` | game speed 0-4; water speed 0-64. Loading a map resets `watersim` |
| `heightmap PATH`, `worldmap PATH` | import 4096 x 4096 16-bit PNG; changes the ground only |
| `prefabs` | writes `prefabs.tsv`: every road, track, line with width, slope limit, piece length |
| `net FILE` | lay pieces: prefab, bezier a b c d (x y z each), elevation at start, middle, end (0 = on ground) |
| `dumpnet FILE` | all nodes (N) and edges (E). Node: id, prefab, x y z, elevation, edges, OUT = outside connection |
| `clearnet PART` | remove nets whose prefab name contains PART; `"*"` (quoted in the shell) = everything |
| `roadnames FILE` | rows x z length name; the name covering most of a road wins |
| `icons` | warning icons with positions, e.g. "Powerline Not Connected" |
| `trees FILE`, `treesdel`, `treelist` | rows prefab x z rotation(rad) age(0-1); delete ALL free-standing trees; names |
| `cleartrees x0 z0 x1 z1 r` | remove trees within r m of a segment |
| `waterdump` | sources: id, x y z, height, radius ... |
| `wateradd x z h r` | new source, h = metres above the ground there; works on an empty map too |
| `waterset x z h r`, `waterdel x z d` | change the source within 60 m; delete sources within d m |
| `sealevel [M]` | read or set the sea level; saved with the map. The sea fills at once |
| `waterreset` | empty all water, sources refill it |
| `measure IN OUT` | rows x z -> x z ground waterdepth |
| `flow IN OUT` | rows x z -> x z ground depth vx vz |
| `fertility FILE`, `oreoil FILE` | 256 x 256 rows, south->north, west->east, two columns 0-10000 |
| `resources`, `wind FILE` | totals in km2; wind at points |
| `outlist`, `outprefabs`, `outadd FILE`, `outname FILE` | outside connection objects; rows prefab x z name, exactly on the edge |
| `outdel NAME` | remove air connections with that name, `"*"` = all |
| `starttilelist` | show the start tiles |
| `starttiles FILE` | set them: exactly 9 rows x z of tile centres. Without a file it fails with `IndexOutOfRangeException` |
| `prereqs` | which used prefabs need a DLC or other content |
| `camera x y z zoom pitch yaw` | move; without arguments reports. Yaw 0 looks north |
| `tour FILE` | screenshots; use `cs2map.py shots` |
| `trains FILE` | use `cs2map.py trains`, which notices a paused game; append one row per train car: frame, car, train, x y z, speed, prefab |
| `components x z` | component names of the nearest edge and its nodes, for debugging the mod |

## Changing the mod

One file, `mod/CS2MapTool.cs`, compiled straight against the game's own dlls. Lessons that cost time:

- Net, tree and object definitions are temporary entities (`CreationDefinition` with `Permanent`, plus `Updated` and `Deleted`)
  and must exist before `GenerateObjectsSystem` in `Modification1`. Later in the frame nothing is created and there is no error.
- `NameSystem.SetCustomName` only works in `UIUpdate`, hence the small queue system.
- Set `DisableMerge` and give the existing node entity for ends that should join; otherwise the game merges or splits nodes.
- To learn a game system, decompile `Game.dll` locally (ilspycmd). Do not commit or publish decompiled game code.
- A changed dll needs a restart of the game.
