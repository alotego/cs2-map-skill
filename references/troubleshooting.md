# Troubleshooting

**Match the time first.** Compare the user's "it just happened" with timestamps before believing a log. A machine can have an old, unrelated fault
(blue screens from the graphics driver) next to today's crash.

| Sign | Look at |
|---|---|
| Only the game window vanished | `%TEMP%/Colossal Order/Cities Skylines II/Crashes`, `Player.log` (after a restart `Player-prev.log`), `Logs/SceneFlow.log`, `Logs/Modding.log`, the mods' own logs |
| Whole computer froze or restarted | Windows event log (bugcheck, Kernel-Power 41), graphics driver; not the map |
| Crash in `lib_burst_generated.dll` | a job in the game's own code got bad data. Often a mod that replaces game systems; the stack rarely names it |
| "playset configuration files are invalid" | zero-filled json in the game's `.cache/Mods` after a hard crash. Move them away, do not edit |
| Game closes at once when started directly | Steam not running or not signed in, or `--disablePdxSdk` was used |
| Crash window just after Claude stopped the game | the forced stop itself. Compare the time with `stop`; still read the crash log before saying so |
| Slow start, "not ready", or water unlike the last time | the user's playset was loaded: `doctor` lists it. See "Starting" in [editor-and-release.md](editor-and-release.md) |
| `INCORRECT_HEIGHTMAP` | not 4096 x 4096 or not 16-bit |
| No reply from the mod | wrong start flags, game loading, or the dll built for an older game version: rebuild |

To find a guilty mod: test the map with no mods, then with all but the prime suspect (mods that replace pathfinding, simulation or water systems), then halve.
Say "suspected" until both the crash with it and the calm without it are repeated.

After a game update: `build` again, run `prefabs` and compare the names used, try everything on a `_test` map first.
If a mod hangs the game at start, delete its folder under `Mods` in the game's data folder.
