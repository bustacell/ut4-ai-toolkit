---
name: map-gen
description: Design or revise an original Unreal Tournament pre-alpha (UT4) arena from a prompt. Generate UE4 T3D, check movement, run a standalone 3D trial, and attempt an editor build and local bot match with the UT4 AI Toolkit.
---

# UT4 map generation

Run from the repository root. Read README.md and docs/editor.md. The project targets the final UT4 editor. A playable client map needs its own editor build and cooking step.

## Turn the brief into geometry

1. Extract player count, circulation, theme, landmark and constraints. For a new duel map choose an original DM-Name and make a generator under tools/mapgen using t3d.Level. Use parallax.py as a working design example. Change the structure to suit the prompt. The example's --name, --upper and --radius options are useful for controlled variants.
2. Start with a floor, enclosing walls, multiple approaches to contested items, sightline breaks and an upper route. Coordinates are centimeters, Z up. box uses center, full dimensions and degrees. ramp takes points on the walking surface. spawn and pickup take the floor Z. Cover the level with bounds. Use the existing material and pickup aliases or validate new paths in the local editor. Keep decorative strips nonblocking. Allow 216 cm clearance and 46 cm on either side of the movement center.
3. Write the level using level.write(Path('output/mapgen')). This produces a matched T3D and layout JSON. Regenerate both from Python after each edit. The preview does not read manual T3D changes.

For a signed Parallax variant, pass --logo with the path to a user-provided high-contrast square mark to forge.py. For another design, adapt badge() to the new wall transform. Keep the image local. Verify orientation, actor count and routes after adding the mark. The geometry reproduces the artwork in both outputs.

## Check the design

Run python tools/mapgen/forge.py for the default example, or use --design PATH with a trusted Python module exposing build() and returning a Level. This runs the checks and validates local asset paths if configured. Add --preview for an interactive route trial. For individual steps use these commands, substituting your generator and map name for new levels.

```powershell
python tools/mapgen/parallax.py
python tools/mapgen/check_layout.py output/mapgen/DM-Parallax.layout.json
python tools/mapgen/playtest.py output/mapgen/DM-Parallax.layout.json --test
python tools/mapgen/playtest.py output/mapgen/DM-Parallax.layout.json
```

Inspect the PNG for disconnected markers and the JSON for failures. Fix the source layout and rerun. Test walking up both ends of each slope. The 40 cm grid approximates static clearance. The preview uses its own materials, controller and marker tokens. A route count is not evidence that UT bots can traverse the map.

## Test in UT4

Use editor.py build only with a matching installed editor. Inspect the log and output for actual actors, missing packages and navigation. If automated import fails, see docs/editor.md for the blank-level clipboard workflow. Never present an unchanged Entry template as the generated arena. Preserve unrelated maps and edited levels.

Open a successfully saved level and run editor.py play with two bots. Look for actual loading of the named level, progress through the match, scoring, spawn safety and use of the upper lanes. Report failures directly. Record the exact map name, seed or generator options, tested layers, log and local deliverable paths. Keep generated content outside Git. Only claim a packaged map after cooking and loading that package successfully.
