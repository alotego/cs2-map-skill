# Forest, resources, start area

- **Trees:** `cs2map.py trees FILE`. 450 000 trees took about a minute and cost 3 fps on a mid-range card. Keep them off roads, rail, water and
  steep rock; dense at forest edges and near the start, sparse far away; clearings and clumps rather than an even spread. Species by
  terrain: pine on dry hills, spruce in moist ground, birch and alder at edges and shores. That is for northern Europe; choose
  species for the climate elsewhere. `treelist` gives names. Run `prereqs`:
  a tree from a DLC would make the map unusable for others.
- **Fertile land and groundwater** (`fertility`): open flat low land; groundwater in valley floors. **Ore and oil** (`oreoil`): a few smooth fields
  away from lakes and start tiles. Compare totals with the game's own maps. Values are cell sums, not square metres.
- **Start tiles** (`starttiles`): 9 tiles, connected, mostly flat, with a road to the edge, water intake upstream and outlet downstream.
  A narrow river is hard for the surface water pump, which reaches the far bank: check that some bend is wide enough. Groundwater pumps
  are available from the start.
- **Power:** a `High-voltage Line` from the map edge towards the start area gives import. The open end shows "Powerline Not Connected"; expected.
  Keep spans under 180 m (`edgeMax` in `prefabs`): the game took 230 m without a word, so check the lengths in the file.
- **Air** (`outadd`): connection objects exactly on the edge give flights with no road; name them after real airports. The player builds the airport.
- **Shipping lane** (`Medium Seaway`, laid with `net`): 210 m wide and flattens the ground. Keep its middle over 105 m from land. `examples/panama/seaway.py` finds such a line.
- **Climate** is chosen by Claude in the editor (Climate panel, see editor-and-release.md). The list scrolls; read the name back afterwards.
