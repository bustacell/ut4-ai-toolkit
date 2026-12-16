# UT4 AI Toolkit

Run from the repository root. Read README.md and the matching .claude/skills guide. Keep the matching .agents/skills copy synchronized. Use the local config.json for machine paths. Never put game content or generated assets into the source release.


## Map generation

Use tools/mapgen/forge.py with a trusted Python generator. Check generated T3D, marker placement, clearance PNG and route counts. Add a regression test when a layout check exposes a bug. Run python -m unittest -v. Separate standalone trials, editor imports, in-engine bot matches and cooked package tests in reports. Read docs/editor.md before invoking an editor.

## Atlas

Start with python tools/atlas/query.py DM-Chill. Use --out output/review for experiments. For a complete refresh use python tools/atlas/refresh.py, python tools/atlas/bot_graph.py, python tools/atlas/gallery.py and python tools/atlas/verify_gallery.py in that order. For rendering changes force a full redraw with python tools/atlas/atlas.py --all --width 2560.
