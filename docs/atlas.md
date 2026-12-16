# Map atlas

## Quick start on Windows

Open output/atlas/index.html in your browser for the local gallery. Select a thumbnail for the vector overview or L1, L2, etc. for height bands. Choose Explore 3D to tilt the mesh and increase vertical separation. Shift-drag rotates, drag pans, and the wheel zooms. Hover over markers for world coordinates. The viewer uses world axes, so its orientation may differ from the rotated sheets. It draws higher polygons last and leaves markers visible through other levels. Select one height band for clarity.

Use the same Windows Python installation for the following commands.

```powershell
python -m pip install -r requirements.txt
python tools/atlas/atlas.py --list
python tools/atlas/atlas.py DM-Chill CTF-Face
python tools/atlas/atlas.py DM-Chill --cuts 0 450 --paths --out output/custom
python tools/atlas/atlas.py --all --width 2560
python tools/atlas/bot_graph.py
python tools/atlas/gallery.py
python tools/atlas/site_export.py output/site/map-atlas-ut4
python tools/atlas/query.py DM-Chill --category health --near 0 0 0 --limit 3
python -m unittest -v
```

The default pak is WindowsServer/UnrealTournament/Content/Paks/UnrealTournament-WindowsServer.pak under ut4Root. Use --pak PATH for another local v3 pak and UT4_PAK for integration tests. Use trusted local files. The reader is specific to the final UT4 binary layouts. The smaller server pak contains baked navigation and gameplay actors, which avoids processing client graphics. The --all option selects DM, CTF and FR maps, including prototypes. Entry screens and training packages are excluded. Some packages have no baked navigation.

For a full refresh, run `python tools/atlas/refresh.py` from the toolkit directory. It compares JSON with existing sheets, renders changed maps at 2560 pixels with four workers, checks file structure and rebuilds the gallery. Use the sequential --all command to force a new render after changing drawing code. Use a separate --out directory for custom cuts to keep the default gallery intact.

## Reading the plans

- Teal indicates low ground and gold indicates high ground within a sheet. The automatic bands use gaps and overlapping floors. Ramps can join stories. Explicit --cuts values are world Z coordinates in centimeters.
- Display rotation follows the main axis, with red on the left for two-flag maps. For world axes run `python tools/atlas/atlas_draw.py output/atlas/DM-Chill/DM-Chill.atlas.json output/atlas/DM-Chill --no-rotate`.
- A polygon represents the clearance available to a bot's center. Edges are inset from walls. Some unreachable surfaces can survive baking and some ledges, jumps and moving platforms are absent. An empty area does not prove a wall exists.
- Markers come from selected actor classes and root transforms, including Flag Run objectives (flag spawner, delivery base, forward rally points), teleporter destinations (`TeleportTarget`), jump-pad targets (`JumpTarget`), and vertical lifts (`Generic_Lift_C`, `Lea_LiftNew_C` in `movers`). `info` carries `UTLevelSummary` metadata (`Title`, `Author`, `Description`, optimal player counts) plus the archive tier (`Meshed`, `Community`, `Shell / WIP`). Attached actors and omitted defaults can still be missing.
- JSON follows the UT2004 atlas structure. `floors[].v` holds XYZ vertices, `z` is mean height and `slope` flags a height change. `things[].loc` uses world coordinates (UE4 centimeters, `100 cm = 1 m`). `nav.points` are polygon centers. Each link describes a single shared edge with matching 3D endpoints, both sides marked as connected, and center distance. Treat links as undirected. Partial tile seams, traversal mechanics and UT path costs are missing. This graph cannot certify reachability. `walls` is empty; `movers` holds extracted lifts.
- `site_export.py` writes the static Map Atlas web layout (`data/catalog.json`, `data/maps/<id>.json`, `data/m3d/<id>.m3d.gz` WebGL 3D NavMesh slab meshes, and `svg/<id>/*.svg`), matching the UT99 and UT2004 AI Toolkits.

## Refreshing a web atlas

Use `python tools/atlas/site_export.py output/site/map-atlas-ut4` for the whole stock set. Add `--only CTF-Pistola DM-Temple` to replace two entries while keeping the other maps and recomputing totals. Use a fresh destination if you want a smaller catalog containing only those two maps.

The exporter rejects empty or unknown selections. It renders all requested maps in a temporary directory on the destination volume before replacing individual files. It replaces the catalog last. A rendering error exits with a nonzero status and leaves the previous export in place. If the final file transfers are interrupted, rerun the same command to refresh the affected assets.

## Native bot paths

Run python tools/atlas/bot_graph.py after generating the stock atlas, then python tools/atlas/gallery.py. For another installation, pass its server pak as the first positional argument to bot_graph.py. Pair path data only with the atlas generated from the same package. Use query.py for compact marker and height reports. Its optional distance sort uses straight-line distances.

The separate *.paths.json files describe actual UTPathNode records. Each node ID is the original package export number. Its polys list refers to zero-based entries in atlas.floors and retains null for unmatched references to preserve position. Each directed link has start and end node IDs, a and b polygon indices, raw ReachFlags, the traversal class (spec), and the serialized Distances array. The unresolved count covers omitted links whose polygon references could not be matched or disagreed with node membership. No guessed connections are inserted.

Explore 3D can show lift, pad, wall-dodge and teleport links where present. Arrows join polygon centers for links starting on the selected band. They show direction and endpoints, without simulating movement. Basic and high-jump links remain available in the JSON. These are stored navigation candidates. Actual traversal depends on gameplay, movement state and game rules.

## Implementation and credits

- The UT2004 AI Toolkit (public export commit 1523ecb) supplied atlas_draw.py and levels.py under the included MIT license. The UT4 reader replaces the UE2 BSP and mesh pipeline.
- pak.py checks SHA-1 against the pak index and entries. actors.py reads 28-byte imports, 104-byte exports and tagged properties. atlas.py reads Detour v7 tiles within UTRecastNavMesh, with a 116-byte header and 32-byte polygon records. Recast coordinates become Unreal (-x, -z, y).
- Format references include [CUE4Parse navigation structures](https://github.com/FabianFG/CUE4Parse/tree/master/CUE4Parse/UE4/Assets/Exports/NavigationSystem) and [Gildor's UModel](https://www.gildor.org/projects/umodel/readme). UModel's -game=ut4 override is useful for future client mesh work. Neither is required to run this code.
- [UT4ever stock files](https://ut4ever.org/downloads) and [manual setup](https://ut4ever.org/manual_installation). Game assets and trademarks belong to their respective owners. This project has no affiliation with Epic Games.
