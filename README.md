# UT4 AI Toolkit

> **New here? Read [START-HERE.md](START-HERE.md)**: from zero to your first generated arena in about 15 minutes,
> no coding needed.
>
> **Download:** the [latest release](../../releases/latest) has the whole toolkit as one ZIP (a new one is published
> with every update), or clone the repository.
>
> **Status: early public preview.** The UT4 sister of the UT99 and UT2004 AI Toolkits, built with AI coding agents.
> Expect rough edges: building a generated map in the UT4 editor, baked light and a bot match inside the editor are
> tested on one PC; cooking a map into a pak for other players is not (see [docs/verification.md](docs/verification.md)).
>
> **No game content is included.** You need your own copy of Unreal Tournament (the 2014-2017 pre-alpha, "UT4") and
> its matching editor. Maps are read from *your* install at run time and never redistributed. Unreal Tournament is
> © Epic Games, Inc. This is an unofficial fan project, not affiliated with or endorsed by Epic Games. See
> [NOTICE.md](NOTICE.md).

An unofficial companion to the UT99 and UT2004 AI Toolkits, for Unreal Tournament pre-alpha (UT4, Unreal Engine 4).

Make a new arena from Python, explore its layout in first person, or turn the stock game's navigation meshes into a map atlas (the interactive web version is linked on the project website in this repository's description). The release includes source code only. See [NOTICE.md](NOTICE.md).

| Module | What works | Limits |
| --- | --- | --- |
| Map generation | Generate original DM and CTF arenas as UE4 actor text with layout checks, then import them, bake the light and build navigation in the UT4 editor | Import, baked light and a bot CTF match inside the editor are tested. Cooking a pak is not. Windows Smart App Control blocks the editor, see the [test report](docs/verification.md) |
| Layout trial | Walk the same design with a standalone OpenGL renderer | Approximate walking, custom visuals and markers. No combat or Unreal physics |
| Map atlas | 32 local maps, 95 PNG/SVG pairs, WebGL 3D site export, `UTLevelSummary` metadata, lifts, Flag Run objectives, and native bot link data on the tested install | Baked bot surfaces omit architectural detail |

The [test report](docs/verification.md) explains what ran. No packaged UT4 level is included.

## Quick start on Windows

**New to coding agents?** Follow [START-HERE.md](START-HERE.md): install Claude Code, open this folder
and type `/start` (`$start` in Codex). The agent checks your setup and builds your first arena with you.
`python tools/start.py` runs the same check without an agent.

Use Python 3.12 from the repository root. Generation and layout checks run without Unreal Tournament. The optional first-person trial needs OpenGL 3.3.

```powershell
python -m pip install -r requirements-preview.txt
python tools/mapgen/forge.py
python tools/mapgen/forge.py --preview
```

Open **Play-Parallax.cmd** to start the trial again. Use WASD to move, the mouse to look, Shift to run, Tab to change starts, R to reset and Escape to leave. Reach all 15 markers. The title bar tracks your time and count.

For data tools without the preview, install requirements.txt. Copy config.example.json to config.json and set ut4Root to the folder containing Engine and WindowsServer, and editorRoot to the editor folder containing Engine and UnrealTournament. Keep personal settings in config.json.

## From prompt to level

Open this folder in your coding agent. Claude Code uses `/start`, `/map-gen` and `/map-atlas`. Codex uses `$start`, `$map-gen` and `$map-atlas`. The prompts are instructions for an agent working on the Python source. There is no separate AI service or API key in the generator.

> /map-gen Build a sci-fi duel map for UT4. Suspend a reactor above an open crossing, connect two high routes with four ramps and give six starts a reason to risk the central floor. Check each start against every pickup, then show me the layout.

[DM-Parallax](tools/mapgen/parallax.py) is the example. [t3d.py](tools/mapgen/t3d.py) provides geometry, materials, lights, starts, pickups and a navigation volume. Create an original generator with a build() function returning a Level, then run forge.py --design PATH with your own trusted Python file. For a variation of the example, try the following.

```powershell
python tools/mapgen/forge.py --name DM-ParallaxHigh --upper 600 --radius 740
python tools/mapgen/playtest.py output/mapgen/DM-ParallaxHigh.layout.json --test
```

Inspect the files under output/mapgen. The T3D is editable source for the [experimental UT4 Editor workflow](docs/editor.md). The layout JSON drives the simulation. The earlier DM-Switchyard OBJ and T3D experiment is available with `python tools/mapgen/arena.py`.

## A signature on the east pier

Run `python tools/mapgen/forge.py --logo mark.jpg --preview` with a square, light-on-dark mark you own. To use it every time you open Play-Parallax.cmd, set `brandLogo` in your local config.json to the image path. Omit the key for the plain arena.

The 3D preview uses the full-resolution image with mipmapping and anisotropic filtering when the local file matches the artwork hash. The T3D export and portable fallback use geometry so they can be opened without the original image. The generator samples a 64 × 64 grid and builds the light areas from non-colliding strips on a red plate. High contrast and simple shapes keep actor counts down. Both the T3D and layout JSON contain the recognizable design as geometry. Share them only if you intend to share the artwork.

## Map atlas

```powershell
python tools/atlas/atlas.py --list
python tools/atlas/atlas.py DM-Chill CTF-Face
python tools/atlas/query.py DM-Chill --category health --near 0 0 0 --limit 3
python tools/atlas/refresh.py
python tools/atlas/bot_graph.py
python tools/atlas/gallery.py
python tools/atlas/site_export.py output/site/map-atlas-ut4
python tools/atlas/verify_gallery.py
```

Open output/atlas/index.html. Select Explore 3D for an interactive view. The [atlas notes](docs/atlas.md) describe height bands, custom packages, map orientation and two different sources of path data.

## Characters and maps to Blender (glTF)

`tools\unrealizer.py` exports characters (with skeleton and every animation) and whole maps of your own UT4 install
to glTF, which Blender and most 3D programs open. It runs [Unrealizer](https://github.com/urpackage-org/Unrealizer), a
separate GPL-3.0 program by other authors that is not part of this toolkit: download its Windows `.zip` from its
releases page, unpack it anywhere and set `"unrealizer"` in `config.json` to the path of `unrealizer.exe`.

```
python tools\unrealizer.py check
python tools\unrealizer.py list characters
python tools\unrealizer.py character malcolm_3p --preview
python tools\unrealizer.py map DM-Lea --preview
```

Files go to `output\unrealizer\`; `--preview` also renders a still with Blender (`"blender"` in `config.json`). The
exports are made from the game's own assets: keep them for your own projects, never commit or publish them.

## Development

Run `python -m unittest -v`. The stock integration test skips itself if the pak is unavailable, the preview test if moderngl is not installed. See [CONTRIBUTING.md](CONTRIBUTING.md) for the privacy hook.

