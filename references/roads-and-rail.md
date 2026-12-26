# Roads and rail

`scripts/roads.py LINES.json HEIGHTMAP.png OUT.tsv` makes the file for `net`, with shared nodes, level crossings, bridges and
outside connections, and OUT_names.tsv for `roadnames`. It prints every crossing and the maximum slope: read that list against reality.
It also warns about ends that stop just short of another road or of the map edge. Fix those in the data: a gap of a few metres looks
joined in an overview picture but is a dead end in the game. It moves bridge joints so that no pillar stands in a road below; act on every `WARNING`.
Then run `scripts/check_paper.py` on the result, see Checking. Motorways, ramps, a city: read [interchanges.md](interchanges.md) too.

## Prefabs that worked (game 1.7.0; run `prefabs` for the current list)

| Need | Prefab | Width |
|---|---|---|
| Main road | `Small Road` | 16 m |
| Large main road | `Medium Road` | 24 m |
| Motorway, one carriageway | `Highway Oneway - 2 lanes` (two of them, 17 m between their middles, also when they run the same way) | 12 m |
| Ramp | `Highway Oneway - 1 lane` | 8 m |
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
- Interchanges: ramps from the OSM `motorway_link` shape, joined at nodes on the carriageways. Gentle where they meet a motorway; where they
  meet a street with pavements they must leave it at a clear angle, or the two roads lie on each other.
- **Pillars** stand at the joints between raised pieces. A joint above a road below puts a pillar in its lanes.
- Rivers under roads: one long bridge piece over the whole bed. Short pieces give "Clearance too low".

## Checking

1. On paper, before the game: `python scripts/check_paper.py ROADS.tsv --heightmap PNG --osm OSM.json --out problems.json`. Fix the MUST list or put it on the user's list.
2. `python scripts/check_net.py`: median height above ground should be near 0.1-0.3 m; look at every listed outlier.
3. `cs2map.py shots`, rows `name x z zoom pitch yaw`: each bridge obliquely across it from BOTH sides (zoom 130, pitch 30) looking for pillars in the road below, and from above
   (zoom 230, pitch 80); each ramp end close from above (zoom 130, pitch 60-75); each crossing; each end at the map edge.
4. `icons`: only warnings you can explain.
5. `newgame` + `trains 60`: spawned through traffic needs no city. Expect trains both ways on double track, none standing still.
   0 trains is probably normal if the railway meets the map edge only once and has no station. If the game stood still, `trains` says so: a window such as
   "Milestone unlocked" pauses it, twice seen soon after `newgame` (frame 4835). Look at a picture; once the window is closed, run `trains` again, or run `newgame` again.
   Few cars in an empty city: take 3-4 series of the same views some seconds apart, and say which ramps no car was seen on.
   `cars` in the printout stayed 0 while road traffic was visible: it says nothing about road traffic, use pictures.
