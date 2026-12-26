# The editor, final save, release

## Starting

Without the launcher: `Cities2.exe --developerMode --startEditor` with `SteamAppId=949230` and `SteamGameId=949230` in the environment and Steam running.
`cs2map.py start` does this. `--no-mods` adds `--disableModding`; `--menu` leaves out the editor.
**Do not assume that the user's mods are off.** The playset last chosen in the launcher can load anyway: once all of its some 45 mods did, among them one that changes water.
`start` warns, and `doctor` shows what was loaded in the last run. Ask the user to choose an empty playset in the Paradox launcher; the game then also starts much faster. Afterwards
remind them to switch back **before they open a saved city that needs those mods**.
- `--disableModding` (`--no-mods`) turns off everything, the helper mod too: no commands work then.
- `--disablePdxSdk` crashes the game at start (1.7.0). Do not use it to get rid of mods.

## Final save: Claude does all of it

The finished map is saved from an editor started with `--no-mods`, so that no mod leaves traces in it, and because the mod's `savemap` writes area, connections and
resources as zero in the map's metadata. The mod is then not there, so this takes screen control (computer-use). **Claude does every step.** The user only gives
permission: to start the game in full screen, access to `Cities2.exe`, and control of the screen. Never hand over a list of clicks, and never ask the user to load, fill in,
pick or save anything.

**Only if screen control is missing or refused**, say so and let the user choose. Either they do the steps themselves: go through the table with them one row at a time, say what they
should see, and check the file afterwards with `check_map.py`. Or they keep the map saved by the mod: it can be played, but it is not fit for publishing.


1. Make the pictures (preview 16:9, thumbnail square; `examples/panama/images.py` draws them from the map's data) and write name and description.
   Put the pictures in the game's `Screenshots` folder BEFORE starting.
2. Close the game, `cs2map.py start --no-mods`.
3. `request_access` for **`Cities2.exe`** while the game runs ("Cities: Skylines II" is not found). Background clicks do not work on the game's panels, so full control is needed.
4. Do the clicks below. Take a screenshot before each panel.
5. Release control, `backup` the saved map, `stop`.
6. Check the file without the game: `python scripts/check_map.py NEW.cok OLD.cok` lists what changed. When replacing a map, only forest, buildable land and other things you
   meant to change may differ. By hand: a `.cok` is a zip. `NAME.MapMetadata` is JSON with theme, temperature, connections and resources (not zero), and `contentPrerequisites` null.
   `NAME_en-US.loc` has name and description.
7. Start with the mod, `newgame` on the final map: count nets, trees and sources, compare with what you built, and read `camera`. Do it on the final file, since climate and camera were set after the test game.
   A new game soon gets dark: compare road shapes with pictures taken in the editor, in daylight.
8. `stop`, and with the user's yes move the `_work` map out of the game's folder so that only the finished one shows.

Positions are hints in a 1568 x 656 screenshot of a 3440 x 1440 screen. **They move** with the screen and when the System Errors panel is open. Text fields: click, ctrl+a, type, Return.

| Step | Click | Check |
|---|---|---|
| Load | Workspace, "..." on the row Map (198,71), **Load map** (221,104). In Select Map click the map, then **Load Map** (1358,605) | the right map is orange. **Delete Map sits just above** |
| Confirm | "All unsaved progress will be lost": YES (711,345), only if nothing is unsaved | wait about 20 s |
| Details | click the row **Map** itself (100,71): Map Inspector | |
| Name, description | Map Name (1462,107), Map Description (1462,180). Accents work | a long text looks cut off but is saved whole |
| Start time | Starting Time (1524,323), e.g. `09:00`. 07:00 was dark in one climate; that 09:00 is lighter is not proven | |
| Start camera | type Pivot X/Y/Z, Angle, Zoom as numbers: x east, y height, z north. "Capture Camera Properties" takes the current view instead | `camera` in the test game |
| Theme | Europe (1400,515), North America (1447,515) | chosen one is orange |
| Preview | click the picture under Preview, click the image, **Select** (1335,605) | shows at once |
| Thumbnail | click the picture under Thumbnail, **type the file name in the search field** (1415,41): the list has over 700 images. Click the image, Select | shows at once |
| Climate | Workspace, **Climate** (54,89), list Climate prefab. `TemperateSunshinePeninsulaClimate` has summer all year and suits the tropics | read the name back |
| Save | "...", **Save map** (221,121). Click the real map in the list, or type a new File Name. **Zoom in and read the name**, Save Map, confirm overwrite | the file in `Maps/` is new |

- **File Name is filled in with the loaded map's name.** A missed click leaves it, and the working copy is overwritten. The field moves up when the error panel is open.
- **Do not click Share map** here, in the same menu: it is the way to publishing, which needs its own yes (see Publishing).
- Overwriting through the list keeps the map's identity, name and picture. Details and climate follow along when a finished map was loaded, saved as `_work` and rebuilt: check, do not retype.
- Avoid "Select from disk" for pictures: it shows a placeholder and logs "Asset not found" at first, and opens in a folder that may belong to another project.

## Screen control notes

- Prefer the mod for everything but the final save. Options, Graphics, Display Mode "Fullscreen Windowed", otherwise the game minimises when it loses focus.
- Bring the game to front before each batch. Letters typed into the game move the camera. Escape opens the pause menu.
- Water pump, tools and panels keep their state after the panel is closed; choose another tool before clicking Save.
- All versions of a map show the same title in the New Game list. Recognise yours by temperature or resources, and offer to clear out old versions.

## Publishing

Only on the user's explicit yes, each time. Show the user the exact description and change note first, and get the yes to those texts.
Credit sources in the description: OpenStreetMap contributors (ODbL), and the elevation model by its licence.
Check `prereqs`, and test a new game with no mods at all first.

**Updating a map that is already published** (done once, 1.7.0). Same screen control as the final save, editor started with `--no-mods`:

1. Read the public page first, `https://mods.paradoxplaza.com/mods/ID/Windows`: which version is out, and are the sources credited?
2. Load the finished map. "...", **Share map** (222,138). The panel is called Save Map and Share: check the file name, **Save and Share**, confirm overwrite. This saves the map again on the
   computer, so have a backup. Nothing is published yet.
3. In Upload Asset, tick **Update previously shared asset**, then choose the map by its ID under Existing asset. **Without this a second page is created.** The old descriptions are filled in.
4. Fill in Version (new number, required), Changelog (required) and Long Description. The fields move when the red messages disappear: one field at a time, with a screenshot between.
5. Before sending: scroll down, open Additional Assets (only the map's own files should be there), read all texts, and compare the newly saved file with the backup (`check_map.py`).
6. **Submit** publishes at once, with no further question. Wait for "Upload Complete!" and check that the Asset ID is the right one.
7. The page says "pending publication" and shows the old text and version for some minutes, possibly longer. Not finished until the page shows the new version number.

If the game asks for a login or for terms to be accepted, stop and leave that to the user. Subscribers' saved cities keep the old map: say in the change note that a new city is needed.
Not tried here: publishing a map for the first time.
