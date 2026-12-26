# Cities and complex interchanges

Learned on Panama City (2026-12). The skill does small towns well. In a city some interchanges come out wrong: find them, repair what is worth it,
and tell the user about the rest. "Not proven" below means exactly that.

## Before starting

`fetch_osm.py` prints ramp pieces and bridges inside the map. Panama City had 530 ramp pieces and 151 bridges on larger
roads in 14 x 14 km, and 21 areas needed attention. With numbers like that, tell the user before going on that interchanges will be simplified and
some will need work by hand, and offer another cut. There is no tested limit; a few dozen is already worth a word.

## Working order

1. Back up data, scripts and map. Repair the data, never the roads in the game by mouse.
2. `python scripts/check_paper.py ROADS.tsv --heightmap PNG --osm OSM.json --out problems.json`: the WHOLE net, not samples. Keep the printout as the baseline.
3. `python scripts/draw_areas.py problems.json ROADS.tsv close.png --osm OSM.json --pick 1,2,3` and look at it. Some hits are normal, e.g. overlap where a ramp joins.
4. Repair one thing at a time in the line data, then make ground and roads again from the same lines. General rules first, then single places.
5. Run the check again and redraw every changed area: a repair can move a fault or make a new one, and the numbers alone do not show it.
6. Compare the new heightmap with the old: only the changed areas may differ. Redo trees and power lines, which depend on the roads.
   Keep every generating command WITH its arguments in a script in the project. The choice of tree species was once only typed on the command line, and had to be worked out from the old tree file.
7. In the game, on the `_work` copy: photograph every changed place, every bridge and every ramp end (see roads-and-rail.md), then a test game.

Do not aim for zero hits. Stop when the MUST list is empty or named to the user, and nothing lies in anything else.

## Faults, causes, rules

| Seen as | Cause | Rule |
|---|---|---|
| Pavement across an exit, lane lines running into the street | ramp leaves the street almost parallel, as in OSM; the road bodies lie on each other for 30-60 m | Follow the ramp until it lies clear of the street (half of both widths + 3 m), and turn it in there at about 60 degrees, radius 30 m. The junction moves along the street; do not bend the ramp outwards from the old junction, or it hits its neighbours. `steepen` in `examples/panama/edits.py` does this, between joining the lines and solving the heights. Ramps that share a junction must move together. Against a motorway, which has no pavement, a flat angle looks good: keep it. Under 20 degrees is broken for certain; 20-30 also overlap, but one left at 23 degrees was still used by cars. Done on one map (11 to 0 under 20 degrees) and looked at in the game: all clean |
| Pillar in the road under a bridge | the game puts a pillar at every joint between two raised pieces, never in the middle of one (seen on pieces up to 88 m) | `roads.py` moves the joints. A `WARNING pillar` means it could not: move the line or a junction |
| Road lying on itself | out and back became one line | cut the line at the turning point |
| Parallel carriageways in each other | only opposite ones were kept apart | push apart all nearly parallel lines to half of both widths + 1 m, whatever their direction |
| Street inside a motorway | in reality it runs under it | put it beside, about 24 m |
| Ramps in each other | the main road's two carriageways became one middle line, the ramps still follow the old ones | let the road follow the free side, drop ramps that belonged only to the other |
| Entry that begins in an exit | two ramp ends near each other became one node | one connection per ramp, about 50 m apart. Not visible in pictures: look at `wrong way` and at the list of forks |
| Motorway without exits | the ramps lead to small streets that were left out | a simplified interchange: a street on a bridge to the nearest main road, and four ramps. Adding all the small streets gave few ramps and new collisions |
| Two roads on different levels, no link | roundabout or cloverleaf in reality | bridge and one link road, below |
| Three carriageways into one road | reversible middle lane in OSM | keep one each way |

- Point out a line by its name and a point it passes, never by number: numbers change with every new selection. Ramps need two points.
- When pushing lines apart, decide the side once, smooth only the shift and not the road's own shape, and fade it out near junctions and shared ends.
  Deciding the side again each round made lines swap places and climb 48 %.
- Take street names from OSM; do not invent them. Unnamed roads get invented English names from the game. The game joins roads that continue each other
  and shows one name, so check names in the pictures.

## Crossings that are grade separated in reality

Always warn about those that came out flat. The check compares OSM `bridge`, `tunnel` and `layer` with the net and lists them as
`flat, separated in reality`. Look at the drawing first: some hits are a ramp that merges, or two roads laid side by side.
A place can also leave the list as `crossing changed` just because a junction moved: compare with the baseline and keep it on the user's list.
For each place choose: bridge with ramps, bridge with one link road, or flat. Flat is allowed, but it goes on the user's list with "expect queues".

Bridge with a link road:

1. Count the arms. It only helps when the two through roads have their arms alternately around the place (four arms). With three arms the same T-junction
   just moves. Extend the street along OSM to the next main road or the map edge, or leave it flat and warn.
2. Make each through road one single line. Two lines ending in the crossing become a shared node whatever the level says.
3. Choose the upper road from OSM, but near sea level build a bridge instead of a tunnel.
4. One two-way link road in a free corner, not four ramps: each connection to a main road brings a crossing and a stop line. Join it at least 150 m
   from the bridge, since 9 m of height at 7 % takes 130 m.
5. Compare the drive between all arms before and after (`examples/panama/check_detour.py`). A lost turn or a detour of kilometres breaks nothing in the net, so the other checks miss it.
6. Check again: an extended street can make a new flat crossing where it ends.

`examples/panama/` has the scripts that did these repairs. They are written for that map; adapt, do not run as they are.
Cloverleaves, roundabouts on several levels and three-way splits have no general rule yet.

## What the user gets

Always hand over, together with the map, a numbered list and the overview picture
(`draw_areas.py problems.json ROADS.tsv overview.png --heightmap PNG`). Look at the heaviest areas in the game first (`shots`, one view from above and one close):
in Panama that changed the verdict for two of six. For each place give street name, coordinates, what is wrong, how urgent, a suggestion, and whether it was
seen in the game or only on paper. Say that levels and bridges come from OpenStreetMap, not from a visit.
