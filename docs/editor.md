# UT4 editor workflow

Checked with the final UT4 editor (UE 4.15) on Windows 11 with Smart App Control off: import, baked light, navigation and a bot CTF match inside the editor. Windows Smart App Control blocks the editor's unsigned DLLs; see [the test report](verification.md#engine-status). Whether to switch it off is the PC owner's decision.

## Prepare a build

Use the editor distributed for UT4, available from [UT4ever](https://ut4ever.org/downloads). A general-purpose modern Unreal Editor is not compatible. Check that the selected installation contains Engine/Binaries/Win64/UE4Editor.exe and UnrealTournament/UnrealTournament.uproject. Set editorRoot in config.json. Close unrelated editing sessions and use a short repository path without spaces or commas for automatic import.

```powershell
python tools/mapgen/forge.py
python tools/mapgen/editor.py build DM-Parallax
python tools/mapgen/editor.py light DM-Parallax
python tools/mapgen/editor.py paths DM-Parallax
```

`build` copies the engine's `Template_Default` level under UnrealTournament/Content/Maps/AI, clears it, and runs MAP IMPORTADD, MAP REBUILD, BUILDPATHS, MAP CHECK and OBJ SAVEPACKAGE in a separate editor process. Existing levels must match the last generated hash. The adapter backs them up in output/mapgen/backups. Choose a new name to preserve manual changes. If an unchanged seed survives a failed run, the adapter restores the original or removes its own blank seed. An uncertain partial save is left for inspection.

`light` bakes the light with Epic's own commandlet (several minutes; the first run is the slowest). Never stop it halfway: a stopped process can stay behind and lock the map until the next restart.

`paths` reopens the level, builds the bots' navigation, saves it and counts the navigation tiles in the file. The import run cannot do this: it saves before the engine has made any navigation. Without it UT4 bots have nothing to walk on.

Inspect output/logs/DM-Parallax-build.log. A changed package and actor names are preliminary checks. Confirm that the editor can reopen the level and inspect the actor list, material assignments, ramp collision, spawns, pickups and navigation.

## What UE 4.15 does differently

- **Start level.** Brushes added to a copy of the game's old `Maps/Entry.umap` never receive baked light: every surface stays "unbuilt", however often light is built. A copy of `Engine/Content/Maps/Templates/Template_Default.umap` works.
- **Two files make a map.** Baked light is saved in `NAME_BuiltData.umap` next to `NAME.umap`. Saving only the current level loses it. From the console: `OBJ SAVEPACKAGE PACKAGE=/Game/Maps/AI/NAME_BuiltData FILE="..." SILENT=1`. Copy both files when you move a map.
- **Light is built in the background.** `BUILDLIGHTING` returns at once and swallows commands typed meanwhile. Wait for "Map check complete" in the log, then build paths and save. Check the file time afterwards.
- **Steps.** A player walks up 48 cm at most. Geometry converted from an older game at player scale (x 2.3 from UT99) turns a 24 unit step into 55 cm, which is a wall. Split such steps in two.
- **Stone that smears.** Many stock tomb materials are projected from one direction in the world. Use a wall material on upright faces and a floor material on flat ones.
- **A background window is throttled.** Start the editor with `-ini:EditorSettings:[/Script/UnrealEd.EditorPerformanceSettings]:bThrottleCPUWhenNotForeground=False` for unattended work.

## Your own picture in a map

`build NAME --pre commands.txt` runs editor commands before the import. These two bring in a picture as a texture:

```
NEW STANDALONE TextureFactory PACKAGE=/Game/Maps/AI/MyLogo NAME=MyLogo FILE=C:/pictures/logo.png
OBJ SAVEPACKAGE PACKAGE=/Game/Maps/AI/MyLogo FILE="<project>/Content/Maps/AI/MyLogo.uasset" SILENT=1
```

- Only one flag word is allowed after `NEW`. `SET TextureFactory bCreateMaterial True` has no effect here, so make the material once by hand: right-click the texture, Create Material. For a picture that keeps its own brightness, connect the texture to Emissive Color and set the shading model to Unlit.
- An editor started with `-unattended` compiles the material when you press Save but writes no file. Save it from the console with the same `OBJ SAVEPACKAGE` line, then check that the file exists. Later builds find it by name.
- In `solid()` a face takes `(right, down)` instead of a tile size, two world directions: the picture then covers the face exactly once. Looking along +x on a floor, right is `(0,1,0)` and down is `(-1,0,0)`.
- The stock materials `M_Shell_Anc_*` carry a faint letter U in their texture. It shows on large plain faces.
- The tone mapping brightens an unlit picture: a dark red of 164 came out as 236. Darken the picture first and compare a screenshot with the original.

## Manual import alternative

In a **new empty level**, copy the actor text from output/mapgen/DM-Parallax.t3d, focus the editor viewport and paste. Verify 397 mesh actors, 15 lights, 6 player starts, 15 pickups and one navigation volume for the default design. Build paths, inspect navigation coverage and check for map errors. Save under /Game/Maps/AI/DM-Parallax in the UT4 project. Avoid overwriting an existing map.

## Test in the engine

The quickest bot match runs inside the editor. Open the level, press **Play**, and type in the console (Output Log window or the key below Esc):

```text
addbots 8
slomo 0.35
```

F8 leaves the player and frees the camera, F11 fills the screen with the viewport, F1/F3 switch between wireframe and lit. Alt+S simulates the match without a player. "No BotCharacters defined" in the log is harmless: the bots still appear. Their skill is 3 unless the editor was opened with `editor.py open NAME --skill 7` (0 to 7, 7 is Godlike): the editor refuses `set` commands. `getall UTBot Skill` shows what they really have. Watch them leave the starts, change levels, use items and carry the flag, and record any place where they get stuck.

```powershell
python tools/mapgen/editor.py open DM-Parallax --skill 7
python tools/mapgen/editor.py play DM-Parallax --bots 2
python tools/mapgen/editor.py play DM-Parallax --player --bots 1
```

`play` uses the editor's standalone -game mode with a local URL (DM, CTF and FR names pick the mode). On its first start this mode shows Epic's licence dialog, which you have to answer yourself. Run one session at a time.

`BugItGo x y z pitch yaw roll` places the editor camera exactly and `HighResShot 2560x1440` saves the picture, so a camera flight can be rendered frame by frame. The optional tools/film/Record-Window.ps1 accepts -GamePid, -Seconds and -Take and requires FFmpeg with gfxcapture. It targets one window and omits audio.

Cook or share through the matching UT4 editor only after these checks. Validate the resulting pak in a clean local client session. A T3D, a saved umap and a cooked client pak are separate milestones.
