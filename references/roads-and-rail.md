# Roads and rail

`scripts/roads.py LINES.json HEIGHTMAP.png OUT.tsv` makes the file for `net`, with shared nodes, level crossings, bridges and
outside connections, and OUT_names.tsv for `roadnames`. It prints every crossing and the maximum slope: read that list against reality.
It also warns about ends that stop just short of another road or of the map edge. Fix those in the data: a gap of a few metres looks
joined in an overview picture but is a dead end in the game.

## Prefabs that worked (game 1.7.0; run `prefabs` for the current list)

| Need | Prefab | Width |
|---|---|---|
| Main road | `Small Road` | 16 m |
| Motorway, one carriageway | `Highway Oneway - 2 lanes` (two of them, about 8 m each side of the middle) | |
| Ramp | `Highway Oneway - 1 lane` | |
| Double track | `Double Train Track` | 12 m |
| Single track, both ways | `Twoway Train Track` | 8 m |

`Highway Twoway - 2 lanes` is one lane each way, not a motorway.

## Rules learned the hard way

- **Same lines for ground and road.** If the terrain was shaped along one line and the road is laid along another, it floats.
- **Few, long pieces.** Fit beziers to a smooth curve and use the longest piece that follows it. Many short straight pieces look
  kinked and make bridges fail.
- **Ends exactly on +-7168** become outside connections. A metre short gives a dead end.
- **Crossings:** within 3 m of height, make a shared node. Rail + road then gets a level crossing with barriers. For a bridge aim for
  8-10 m between surfaces, with the ramps built into the ground.
- **Ask what the crossing is in reality.** OSM tags `bridge` and `layer` tell which one is on top, and `railway=level_crossing` marks real
  ones. Do not turn every crossing into a bridge, nor miss one because both lines have the same height.
- **Double track is better for play** even where reality has one track, since trains can only meet on double track or at passing loops. Say so
  and let the user choose. Check space along the whole line first: rivers, lakes, parallel roads.
- **Never raise a road to get past an "In water" warning.** It makes a ramp nobody asked for. Move the points or shape the ground.
- Interchanges: ramps from the OSM `motorway_link` shape, joined at nodes on the carriageways, with a gentle first and last part.
- Rivers under roads: one long bridge piece over the whole bed. Short pieces give "Clearance too low".

## Checking

1. `python scripts/check_net.py`: median height above ground should be near 0.1-0.3 m; look at every listed outlier.
2. `cs2map.py shots`: each bridge from the side (zoom 160, pitch 12-25) and from above (zoom 230, pitch 80), each crossing, each end at the map edge.
3. `icons`: only warnings you can explain.
4. `newgame` + `trains 60`: spawned through traffic needs no city. Expect trains both ways on double track, none standing still.
