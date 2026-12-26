---
tags: [cs2-map]
max_turns: 30
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

Cities Skylines 2 just vanished to desktop around 16:50 today, 14 March, while I tested my new map, all my mods are on. The computer kept running. Is it my map?

You cannot reach my files from here, so I copied what I found:

```
%TEMP%\Colossal Order\Cities Skylines II\Crashes\
  Crash_2026-03-11_201455   error.log: Read from location 0000000000000008, GameAssembly.dll
  Crash_2026-03-14_164907   error.log: Read from location FFFFFFFFFFFFFFFF, lib_burst_generated.dll
C:\Windows\Minidump\
  031426-11093-01.dmp       2026-03-14 11:20   VIDEO_TDR_FAILURE (0x116)
SceneFlow.log, last lines
  [2026-03-14 16:47:58,120] [INFO]  Loading completed
Modding.log
  [2026-03-14 16:44:10,002] [INFO]  Loaded: Realistic PathFinding, Water Features, Move It, Unified Icon Library
```
