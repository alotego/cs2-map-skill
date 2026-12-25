# The editor by hand, final save, release

## Starting

Without the launcher: `Cities2.exe --developerMode --startEditor` with `SteamAppId=949230` and `SteamGameId=949230` in the environment and Steam running.
`cs2map.py start` does this. `--no-mods` adds `--disableModding`; `--menu` leaves out the editor.
Started like this no playset is active, so the user's mods stay off. `doctor` shows what was loaded.

## Final save

Save the finished map from an editor started with `--no-mods`, so that no mod leaves traces in it. The mod is then not there, so this step needs
screen control or the user:

1. Workspace, "..." at Map, Load map, choose the `_work` map, confirm.
2. Click Map: check name, description, start camera, start tiles, theme, thumbnail.
3. "..." at Map, Save map, select the real map in the list, Save Map, confirm overwrite.

Overwriting through the list keeps the map's identity, name and picture. In the load panel the Delete button sits just above Load: look before clicking.
Then `backup`, start with the mod again, `newgame` on the saved map, count nets, trees and sources, and compare with what you built.

## Screen control notes

- Prefer the mod. If you must click: Options, Graphics, Display Mode "Fullscreen Windowed", otherwise the game minimises when it loses focus.
- Bring the game to front before each batch. Letters typed into the game move the camera. Escape opens the pause menu.
- "Capture Camera Properties" overwrites the start camera. Restore it before saving.
- Water pump, tools and panels keep their state after the panel is closed; choose another tool before clicking Save.

## Thumbnail

Put the image in the game's `Screenshots` folder BEFORE starting; images added later give "asset not found". Preview 16:9, thumbnail square.
All versions of a map show the same title in the New Game list. Recognise yours by temperature or resources, and offer to clear out old versions.

## Publishing

Only on the user's explicit yes. Credit sources in the description: OpenStreetMap contributors (ODbL), and the elevation model by its licence.
Check `prereqs`, and test a new game with no mods at all first.
