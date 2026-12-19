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

For capture the flag name the level CTF-Name and use flag(team), team spawns (spawn with a team) and banner. Keep the map the same after a half turn, give each base two exits and break the straight line of sight between the flags. solid() makes real brushes (convex shapes, wedges for ramps), which receive baked light; mesh() places stock sculpture, blueprint() stock actors. tests/test_mapgen.py has a small CTF sample. Keep steps at 48 cm or less.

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

Read docs/editor.md first: it lists what UE 4.15 does differently. Run editor.py build, then editor.py light (several minutes, never stop it halfway), then editor.py paths (bot navigation). For a logo or other picture of your own, see "Your own picture in a map" in docs/editor.md. Inspect the log for missing packages, unbuilt objects and navigation. Preserve unrelated maps and edited levels. A map is two files: NAME.umap and NAME_BuiltData.umap.

Open the level, press Play in the editor and type addbots 8 in the console: that is the quickest real bot match. Look for spawn safety, use of every level of the map, flag runs and stuck bots. Look at the level itself too: pure team-coloured light flattens a base, so mix in neutral light; keep at least one landmark visible from every room. Report failures directly. Record the exact map name, generator options, tested layers, log and local deliverable paths. Keep generated content outside Git. Only claim a packaged map after cooking and loading that package successfully.
