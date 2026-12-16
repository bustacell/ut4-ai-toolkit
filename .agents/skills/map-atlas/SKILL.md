---
name: map-atlas
description: Generate UT4 navigation floor plans and a local interactive gallery, query heights and pickups, or inspect UTPathNode traversal data from a local UT4 pak.
---

# UT4 atlas

Work from the repository root. Check config.json against config.example.json. The server pak is sufficient for the stock atlas. Use python tools/atlas/atlas.py --list to find the exact name.

```powershell
python tools/atlas/atlas.py DM-Chill --width 2560
python tools/atlas/query.py DM-Chill --category spawn --limit 4
python tools/atlas/gallery.py
python tools/atlas/site_export.py output/site/map-atlas-ut4
python tools/atlas/verify_gallery.py
```

For the full set run python tools/atlas/refresh.py then python tools/atlas/bot_graph.py and rebuild the gallery. Use the same pak for both passes. Custom --cuts take world Z heights. Send experiments to --out output/review to avoid overwriting gallery sheets.

Review the overview and level sheets. Teal to gold maps lower to higher ground. The polygon surface already accounts for bot clearance and omits visual detail. Distinguish shared edges in --paths from directed UTPathNode links in .paths.json. Check unresolved counts. Nearest markers use straight-line distance. The drawings are local outputs and stay out of source releases.
