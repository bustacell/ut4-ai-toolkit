# UT4 editor workflow

**Experimental.** The installed editor reached engine initialization and Windows Smart App Control blocked an unsigned PhysX DLL (see [the test report](verification.md#engine-status) for how to check whether your PC has the same block). The import and match commands below need validation on an approved, compatible installation. Keep Windows protections enabled.

## Prepare a build

Use the editor distributed for UT4, available from [UT4ever](https://ut4ever.org/downloads). A general-purpose modern Unreal Editor is not compatible. Check that the selected installation contains Engine/Binaries/Win64/UE4Editor.exe and UnrealTournament/UnrealTournament.uproject. Set editorRoot in config.json. Close unrelated editing sessions and use a short repository path without spaces or commas for automatic import.

```powershell
python tools/mapgen/forge.py
python tools/mapgen/editor.py build DM-Parallax
```

The adapter uses a copy of the editor's empty Entry package under UnrealTournament/Content/Maps/AI. It requests MAP IMPORTADD, MAP REBUILD, BUILDPATHS, MAP CHECK and OBJ SAVEPACKAGE in a separate editor process. Existing levels must match the last generated hash. The adapter backs them up in output/mapgen/backups. Choose a new name to preserve manual changes. If an unchanged seed survives a failed run, the adapter restores the original or removes its own blank seed. An uncertain partial save is left for inspection.

Inspect output/logs/DM-Parallax-build.log. A changed package and actor names are preliminary checks. Confirm that the editor can reopen the level and inspect the actor list, material assignments, ramp collision, spawns, pickups and navigation. In particular, verify Blueprint root component names and the imported bounds brush. If the editor does not recognize an actor or a command, fix it before calling the result playable.

## Manual import alternative

In a **new empty level**, copy the actor text from output/mapgen/DM-Parallax.t3d, focus the editor viewport and paste. Verify 397 mesh actors, 15 lights, 6 player starts, 15 pickups and one navigation volume for the default design. Build paths, inspect navigation coverage and check for map errors. Save under /Game/Maps/AI/DM-Parallax in the UT4 project. Avoid overwriting an existing map.

## Test in the engine

```powershell
python tools/mapgen/editor.py open DM-Parallax
python tools/mapgen/editor.py play DM-Parallax --bots 2
python tools/mapgen/editor.py play DM-Parallax --player --bots 1
```

Run one session at a time. The play action uses the editor's standalone -game mode and a local deathmatch URL. Check the named level in the log, observe bots leaving starts, changing elevations, using items and scoring, and record any stuck positions. Confirm manual movement and respawn behavior. The optional tools/film/Record-Window.ps1 accepts -GamePid, -Seconds and -Take and requires FFmpeg with gfxcapture. It targets one window and omits audio. This capture helper was not tested against a running UT match.

Cook or share through the matching UT4 editor only after these checks. Validate the resulting pak in a clean local client session. A T3D, a saved umap and a cooked client pak are separate milestones.
