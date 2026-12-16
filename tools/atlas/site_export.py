r"""Export UT4 map atlas results as static website data (catalog, maps, SVGs and WebGL 3D .m3d.gz).

  python tools/atlas/site_export.py output/site/map-atlas-ut4 [--pak PATH] [--only DM-Outpost23 CTF-Face]

Writes the same website layout as the UT99 and UT2004 AI Toolkits:
  <out>/data/catalog.json       (map index, stats, weapon list, SVG list, thumbnail outline)
  <out>/data/maps/<id>.json     (levels, merged floors, enriched things, lifts, nav graph, UTPathNode moves)
  <out>/data/m3d/<id>.m3d.gz    (quantized UTM3 WebGL 3D NavMesh slab meshes)
  <out>/svg/<id>/all.svg, L1.svg, ...
"""
import argparse
import datetime
import gzip
import json
import math
import os
import re
import struct
import sys
import tempfile
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))

import atlas_draw
from actors import Package
from atlas import DEFAULT, build, edition_from_path
from bot_graph import graph as bot_graph
from pak import Pak

UU_PER_M = 100.0  # UE4: 1 UU = 1 cm
BAND = 48.0

WEAPON_LONG = {
    'shockrifle': 'Shock Rifle',
    'flakcannon': 'Flak Cannon',
    'rocketlauncher': 'Rocket Launcher',
    'sniper': 'Sniper Rifle',
    'lightningrifle': 'Lightning Rifle',
    'linkgun': 'Link Gun',
    'minigun': 'Stinger Minigun',
    'biorifle': 'Bio-Rifle',
    'grenadelauncher': 'Bio-Grenade Launcher',
    'redeemer': 'Redeemer',
    'enforcer': 'Enforcer',
}

THING_LONG = {
    'health_small': ('Health Vial (+5)', ''),
    'health_medium': ('Health Pack (+25)', ''),
    'health_large': ("Big Keg O' Health (+100)", 'KEG'),
    'armor_small': ('Helmet (+20 Armor)', '+20'),
    'armor_thighpads': ('Thigh Pads (+30 Armor)', 'PADS'),
    'armor_chest': ('Chest Armor (+50)', '+50'),
    'armor_shieldbelt': ('Shield Belt (+100)', 'BELT'),
    'udamage': ('UDamage Amplifier', 'UDAMAGE'),
    'jumpboots': ('Jump Boots', 'BOOTS'),
    'invis': ('Invisibility', 'INVIS'),
    'berserk': ('Berserk', 'BERSERK'),
    'teleporter_new': ('Teleporter', ''),
    'basejumppad': ('Jump Pad', ''),
    'basejumppad_large': ('Large Jump Pad', ''),
    'basejumppad_triggered': ('Triggered Jump Pad', ''),
    'blitzflag': ('Flag Run Flag Spawn', 'FLAG'),
    'blitzdelivery': ('Flag Run Delivery Base', 'GOAL'),
    'rallypoint': ('Forward Rally Point', 'RALLY'),
}

FEATURED = {
    'dm-outpost23': 1,
    'ctf-face': 2,
    'dm-chill': 3,
    'ctf-titanpass': 4,
    'dm-decktest': 5,
    'fr-fort': 6,
    'dm-underland': 7,
    'dm-lea': 8,
}


def map_id(name):
    return re.sub(r'[^a-z0-9]+', '-', name.lower()).strip('-')


def _polygons(geom):
    if geom is None or geom.is_empty:
        return []
    return [g for g in (geom.geoms if hasattr(geom, 'geoms') else [geom]) if g.geom_type == 'Polygon']


def _hole_free(pg, depth=0):
    from shapely.geometry import box
    if not pg.interiors or depth > 8:
        return [pg]
    minx, miny, maxx, maxy = pg.bounds
    mx, my = (minx + maxx) / 2, (miny + maxy) / 2
    out = []
    for b in (box(minx, miny, mx, my), box(mx, miny, maxx, my),
              box(minx, my, mx, maxy), box(mx, my, maxx, maxy)):
        for piece in _polygons(pg.intersection(b)):
            out += _hole_free(piece, depth + 1)
    return out


def merged_floors(floors):
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    bands = {}
    for f in floors:
        try:
            pg = Polygon([(p[0], p[1]) for p in f['v']]).buffer(0)
        except Exception:
            continue
        if pg.area < 16:
            continue
        key = math.floor(f['z'] / BAND)
        bands.setdefault(key, [[], [], []])
        b = bands[key]
        b[0].append(pg.buffer(3, join_style=2))
        b[1].append(f['z'] * pg.area)
        b[2].append((pg.area, f['slope']))
    out = []
    for _, (pgs, zs, areas) in sorted(bands.items()):
        tot = sum(a for a, _ in areas) or 1
        z = round(sum(zs) / tot)
        slope = round(sum(a * s for a, s in areas) / tot, 3)
        try:
            u = unary_union(pgs).buffer(-3, join_style=2).simplify(8)
        except Exception:
            from shapely.validation import make_valid
            u = unary_union([make_valid(g) for g in pgs]).buffer(0).buffer(-3, join_style=2).simplify(8)
        for pg in _polygons(u.buffer(0)):
            try:
                pieces = _hole_free(pg)
            except Exception:
                pieces = [pg]
            for piece in pieces:
                piece = piece.simplify(4)
                if piece.area < 200 or piece.geom_type != 'Polygon':
                    continue
                pts = [[round(x), round(y)] for x, y in list(piece.exterior.coords)[:-1]]
                if len(pts) >= 3:
                    out.append([pts, z, slope])
    return out


def level_entries(atlas):
    out = []
    for i, lev in enumerate(atlas['levels']):
        mine = [f for f in atlas['floors'] if lev['z0'] <= f['z'] < lev['z1']]
        zs = [f['z'] for f in mine] or [0]
        u = atlas_draw.floor_union(mine)
        area = u.area if u is not None else 0
        rings = [[[round(x), round(y)] for x, y in r]
                 for r in atlas_draw.rings(u.simplify(10) if u else None)]
        out.append(dict(
            idx=i, name=lev['name'], z0=round(min(zs)), z1=round(max(zs)),
            cut0=round(max(lev['z0'], -1e7)), cut1=round(min(lev['z1'], 1e7)),
            areaM2=round(area / (UU_PER_M ** 2)), rings=rings,
        ))
    return out


def thing_entry(t):
    cat, cls = t['cat'], t['cls']
    k = cls.lower()
    if cat == 'weapon':
        long = WEAPON_LONG.get(k, cls)
        short = atlas_draw.WEAPON_NAMES.get(k, cls.upper())
    elif k in THING_LONG:
        long, short = THING_LONG[k]
    elif cat == 'ammo':
        long = re.sub(r'(?<!^)(?=[A-Z])', ' ', cls.replace('Pickup', '')).strip()
        short = ''
    elif cat == 'spawn':
        tm = t.get('team', 255)
        long = ['Red Spawn', 'Blue Spawn'][tm] if tm in (0, 1) else 'Player Spawn'
        short = ''
    elif cat == 'flag':
        tm = t.get('team', 0)
        long = ['Red Flag', 'Blue Flag'][tm % 2]
        short = ['RED', 'BLUE'][tm % 2]
    elif cat == 'goal':
        long, short = 'Flag Delivery Base', 'GOAL'
    elif cat == 'controlpoint':
        lbl = t.get('label', 'R')
        long, short = f'Rally Point {lbl}', lbl
    else:
        long, short = cls, ''

    e = dict(c=cat, cls=cls, l=long, s=short,
             x=round(t['loc'][0]), y=round(t['loc'][1]), z=round(t['loc'][2]))
    if cat in ('spawn', 'flag', 'goal'):
        e['tm'] = t.get('team', 255)
    if cat == 'spawn':
        a = t.get('yaw', 0) * math.pi / 32768
        e['dx'], e['dy'] = round(math.cos(a), 3), round(math.sin(a), 3)
    if t.get('dest'):
        e['to'] = [round(v) for v in t['dest']]
    if cat == 'jumppad' and t.get('kick'):
        e['k'] = [round(v) for v in t['kick']]
    return e


def build_thumb(atlas, ang):
    u = atlas_draw.floor_union(atlas['floors'])
    if u is None:
        return dict(paths=[], marks=[])
    u = u.simplify(70)
    c, s = math.cos(ang), math.sin(ang)

    def rot(p):
        return (p[0] * c - p[1] * s, p[0] * s + p[1] * c)

    rings = [[rot(p) for p in r] for r in atlas_draw.rings(u)]
    pts = [p for r in rings for p in r]
    if not pts:
        return dict(paths=[], marks=[])
    minx, maxx = min(p[0] for p in pts), max(p[0] for p in pts)
    miny, maxy = min(p[1] for p in pts), max(p[1] for p in pts)
    sc = min(360 / max(maxx - minx, 1), 200 / max(maxy - miny, 1))
    ox = 20 + (360 - (maxx - minx) * sc) / 2 - minx * sc
    oy = 20 + (200 - (maxy - miny) * sc) / 2 - miny * sc

    def tp(p):
        return round(ox + p[0] * sc), round(oy + p[1] * sc)

    paths = ['M' + 'L'.join(f'{x},{y}' for x, y in q) + 'Z'
             for r in rings if len(q := [tp(p) for p in r]) >= 3]
    marks = []
    for t in atlas['things']:
        cat = t['cat']
        m = ('flag' if cat in ('flag', 'goal') else
             'controlpoint' if cat == 'controlpoint' else
             'powerup' if cat == 'powerup' else
             'weapon' if cat == 'weapon' and t['cls'].lower() == 'redeemer' else None)
        if m:
            x, y = tp(rot(t['loc']))
            marks.append([x, y, m, t.get('team', 0)])
    return dict(paths=paths, marks=marks)


def build_m3d(floors, movers, out_path):
    """Build quantized UTM3 WebGL 3D architectural slab mesh (.m3d.gz) from Detour NavMesh."""
    slab_thick, parapet_h = 58.0, 26.0

    def qk(p):
        return (round(p[0]), round(p[1]), round(p[2]))

    edge_count = Counter()
    poly_verts = []
    for f in floors:
        v = f['v']
        if len(v) < 3:
            continue
        sarea = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(v, v[1:] + v[:1]))
        if sarea > 0:
            v = list(reversed(v))
        poly_verts.append(v)
        for a, b in zip(v, v[1:] + v[:1]):
            ka, kb = qk(a), qk(b)
            if ka != kb:
                edge_count[(ka, kb) if ka < kb else (kb, ka)] += 1

    verts, vmap = [], {}

    def add_v(x, y, z):
        key = (round(x, 1), round(y, 1), round(z, 1))
        idx = vmap.get(key)
        if idx is None:
            idx = len(verts)
            vmap[key] = idx
            verts.append((float(x), float(y), float(z)))
        return idx

    def gl_normal_y(p0, p1, p2):
        ax, az = p1[0] - p0[0], p1[1] - p0[1]
        bx, bz = p2[0] - p0[0], p2[1] - p0[1]
        return az * bx - ax * bz

    def gl_dot_out(p0, p1, p2, ref):
        ax, ay, az = p1[0] - p0[0], p1[2] - p0[2], p1[1] - p0[1]
        bx, by, bz = p2[0] - p0[0], p2[2] - p0[2], p2[1] - p0[1]
        nx, ny, nz = ay * bz - az * by, az * bx - ax * bz, ax * by - ay * bx
        mx = (p0[0] + p1[0] + p2[0]) / 3.0 - ref[0]
        my = (p0[2] + p1[2] + p2[2]) / 3.0 - ref[2]
        mz = (p0[1] + p1[1] + p2[1]) / 3.0 - ref[1]
        return nx * mx + ny * my + nz * mz

    floor_tris, wall_tris, ceil_tris = [], [], []
    for v in poly_verts:
        cx = sum(p[0] for p in v) / len(v)
        cy = sum(p[1] for p in v) / len(v)
        cz = sum(p[2] for p in v) / len(v)
        top_ids = [add_v(p[0], p[1], p[2]) for p in v]
        bot_ids = [add_v(p[0], p[1], p[2] - slab_thick) for p in v]

        for k in range(1, len(v) - 1):
            t0, t1, t2 = top_ids[0], top_ids[k], top_ids[k + 1]
            if gl_normal_y(verts[t0], verts[t1], verts[t2]) < 0:
                t1, t2 = t2, t1
            floor_tris.append((t0, t1, t2))
            b0, b1, b2 = bot_ids[0], bot_ids[k], bot_ids[k + 1]
            if gl_normal_y(verts[b0], verts[b1], verts[b2]) > 0:
                b1, b2 = b2, b1
            wall_tris.append((b0, b1, b2))

        ref = (cx, cy, cz - slab_thick * 0.5)
        for idx_a, (a, b) in enumerate(zip(v, v[1:] + v[:1])):
            ka, kb = qk(a), qk(b)
            if ka == kb or edge_count[(ka, kb) if ka < kb else (kb, ka)] != 1:
                continue
            idx_b = (idx_a + 1) % len(v)
            ta, tb, ba, bb = top_ids[idx_a], top_ids[idx_b], bot_ids[idx_a], bot_ids[idx_b]
            tri1, tri2 = (ta, tb, bb), (ta, bb, ba)
            if gl_dot_out(verts[tri1[0]], verts[tri1[1]], verts[tri1[2]], ref) < 0:
                tri1, tri2 = (ta, bb, tb), (ta, ba, bb)
            wall_tris.extend((tri1, tri2))

            pa = add_v(a[0], a[1], a[2] + parapet_h)
            pb = add_v(b[0], b[1], b[2] + parapet_h)
            pt1, pt2 = (ta, pa, pb), (ta, pb, tb)
            if gl_dot_out(verts[pt1[0]], verts[pt1[1]], verts[pt1[2]], (cx, cy, cz + parapet_h * 0.5)) < 0:
                pt1, pt2 = (ta, pb, pa), (ta, tb, pb)
            ceil_tris.extend((pt1, pt2))

    for mv in movers:
        if not mv.get('lift'):
            continue
        rise = mv['travel'][0][2] if mv.get('travel') else 0
        if abs(rise) < 40:
            continue
        hi_z = max(mv['z'], mv['z'] + rise)
        t0, t1, t2, t3 = [add_v(p[0], p[1], hi_z) for p in mv['poly']]
        if gl_normal_y(verts[t0], verts[t1], verts[t2]) < 0:
            t1, t3 = t3, t1
        floor_tris.extend(((t0, t1, t2), (t0, t2, t3)))

    if not verts or not floor_tris:
        return False

    xs, ys, zs = zip(*verts)
    minx, maxx, miny, maxy, minz, maxz = min(xs), max(xs), min(ys), max(ys), min(zs), max(zs)
    dx, dy, dz = max(maxx - minx, 1.0), max(maxy - miny, 1.0), max(maxz - minz, 1.0)
    all_tris = floor_tris + wall_tris + ceil_tris
    use_u32 = len(verts) > 65535
    buf = bytearray(struct.pack(
        '<4sI6f5I', b'UTM3', 2 if use_u32 else 1,
        minx, miny, minz, maxx, maxy, maxz,
        len(verts), len(all_tris), len(floor_tris), len(wall_tris), len(ceil_tris),
    ))
    qverts = []
    for x, y, z in verts:
        qverts.extend((
            max(0, min(65535, int(round((x - minx) / dx * 65535.0)))),
            max(0, min(65535, int(round((y - miny) / dy * 65535.0)))),
            max(0, min(65535, int(round((z - minz) / dz * 65535.0)))),
        ))
    buf += struct.pack(f'<{len(qverts)}H', *qverts)
    flat_idx = [i for tri in all_tris for i in tri]
    buf += struct.pack(f'<{len(flat_idx)}{"I" if use_u32 else "H"}', *flat_idx)
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(out_path, 'wb', compresslevel=9) as f:
        f.write(buf)
    return True


def export_map(name, raw, pak_path, out_root):
    atlas = build(name, raw, pak_path=pak_path)
    pkg = Package(raw)
    bg = bot_graph(pkg)
    floors, things, movers, nav = atlas['floors'], atlas['things'], atlas['movers'], atlas['nav']
    info = atlas['info']
    edition = info.get('Edition') or edition_from_path(pak_path) or 'UT4'
    title = info.get('Title') or re.sub(r'^(DM|CTF|FR)-', '', name)
    author = info.get('Author') or 'Epic Games'
    desc = info.get('Description', '')
    opt, opt_team = info.get('OptimalPlayerCount'), info.get('OptimalTeamPlayerCount')
    if opt and opt_team and opt != opt_team:
        players = f'{min(opt, opt_team)}-{max(opt, opt_team)}'
    elif opt:
        players = str(opt)
    elif opt_team:
        players = f'{opt_team} (Team)'
    else:
        players = '4-10' if name.startswith('DM-') else '8-10'

    centers = nav['points']
    ut4_moves, spec_counts = [], Counter()
    for edge in bg['links']:
        sp = edge['spec']
        spec_counts[sp or 'basic'] += 1
        if sp in ('UTReachSpec_Lift', 'UTReachSpec_Teleport', 'UTReachSpec_JumpPad', 'UTReachSpec_WallDodge'):
            pa = centers[str(edge['a'])]['loc']
            pb = centers[str(edge['b'])]['loc']
            ut4_moves.append([sp.removeprefix('UTReachSpec_'),
                              [round(v) for v in pa], [round(v) for v in pb]])

    mid = map_id(name)
    svg_dir = out_root / 'svg' / mid
    svg_dir.mkdir(parents=True, exist_ok=True)
    nlev = len(atlas['levels'])
    svgs = []

    def write_svg(lev_idx, dst_svg, overview=False):
        tmp = str(svg_dir / '_tmp')
        atlas_draw.draw_sheet(atlas, lev_idx, tmp, 2048, paths=False, overview=overview)
        os.replace(tmp + '.svg', str(dst_svg))
        if os.path.exists(tmp + '.png'):
            os.remove(tmp + '.png')

    if nlev > 1:
        dst = svg_dir / 'all.svg'
        write_svg(0, dst, overview=True)
        svgs.append(dict(file=f'svg/{mid}/all.svg', download=f'{name}_all.svg',
                         label=f'All {nlev} Levels', level=-1, bytes=dst.stat().st_size))
    for i in range(nlev):
        dst = svg_dir / f'L{i + 1}.svg'
        write_svg(i, dst, overview=False)
        svgs.append(dict(file=f'svg/{mid}/L{i + 1}.svg',
                         download=f'{name}_L{i + 1}.svg' if nlev > 1 else f'{name}.svg',
                         label=f'Level {i + 1}', level=i, bytes=dst.stat().st_size))

    allpts = [p for f in floors for p in f['v']]
    ang = atlas_draw.View(atlas, True, (0, 0, 100, 100), allpts).ang if allpts else 0.0
    levels_out = level_entries(atlas)
    floors_out = merged_floors(floors)
    things_out = [thing_entry(t) for t in things]
    movers_out = [
        dict(p=[[round(x), round(y)] for x, y in mv['poly']], z=round(mv['z']),
             r=round(max((t[2] for t in mv['travel']), key=abs, default=0)), lift=mv['lift'])
        for mv in movers
    ]
    navnames = list(nav['points'])
    nidx = {n: i for i, n in enumerate(navnames)}
    nodes_out = [[round(v) for v in nav['points'][n]['loc']] for n in navnames]
    edges_out = [[nidx[a], nidx[b2], int(d)] for a, b2, _, d in nav['links']]
    if not build_m3d(floors, movers, out_root / 'data' / 'm3d' / f'{mid}.m3d.gz'):
        raise ValueError(f'No 3D geometry for {name}')

    b = atlas['bounds']
    dims = [round(b[3] - b[0]), round(b[4] - b[1]), round(b[5] - b[2])]
    area = sum(lv['areaM2'] for lv in levels_out)
    mode = name.split('-')[0].upper()

    detail = dict(
        id=mid, name=name, game='UT4', mode=mode, edition=edition,
        title=title, author=author, description=desc, players=players,
        ang=round(ang, 4), bounds=[round(v) for v in b], dims=dims, areaM2=area,
        navTiles=atlas['stats']['tiles'], navPolys=len(floors),
        utPathNodes=len(bg['nodes']), utPathLinks=len(bg['links']),
        highJumpLinks=spec_counts.get('UTReachSpec_HighJump', 0),
        wallDodgeLinks=spec_counts.get('UTReachSpec_WallDodge', 0),
        liftLinks=spec_counts.get('UTReachSpec_Lift', 0),
        jumpPadLinks=spec_counts.get('UTReachSpec_JumpPad', 0),
        teleportLinks=spec_counts.get('UTReachSpec_Teleport', 0),
        levels=levels_out, floors=floors_out, things=things_out, movers=movers_out,
        nav=dict(nodes=nodes_out, edges=edges_out), ut4Moves=ut4_moves, svgs=svgs,
    )
    maps_dir = out_root / 'data' / 'maps'
    maps_dir.mkdir(parents=True, exist_ok=True)
    (maps_dir / f'{mid}.json').write_text(json.dumps(detail, separators=(',', ':')), encoding='utf-8')

    def cnt(*cats):
        return sum(1 for t in things if t['cat'] in cats)

    return dict(
        id=mid, name=name, game='UT4', mode=mode, edition=edition,
        title=title, author=author, players=players, levels=nlev, dims=dims, areaM2=area,
        navTiles=atlas['stats']['tiles'], navPolys=len(floors), floors=len(floors_out),
        weapons=cnt('weapon'),
        weaponList=sorted({WEAPON_LONG.get(t['cls'].lower(), t['cls']) for t in things if t['cat'] == 'weapon'}),
        powerupList=sorted({THING_LONG.get(t['cls'].lower(), (t['cls'], ''))[0] for t in things if t['cat'] == 'powerup'}),
        health=cnt('health'), armor=cnt('armor'), ammo=cnt('ammo'), powerups=cnt('powerup'),
        spawns=cnt('spawn'), flags=cnt('flag'), teleporters=cnt('teleporter'),
        jumppads=cnt('jumppad'), lifts=sum(1 for m in movers if m['lift']),
        objectives=cnt('goal', 'controlpoint'), thingsTotal=len(things),
        navNodes=len(nodes_out), navLinks=len(bg['links']), meshEdges=len(edges_out),
        specialMoves=len(ut4_moves), wallDodgeLinks=spec_counts.get('UTReachSpec_WallDodge', 0),
        hasRedeemer=any(t['cls'].lower() == 'redeemer' for t in things),
        hasUDamage=any(t['cls'].lower() == 'udamage' for t in things),
        hasBelt=any(t['cls'].lower() == 'armor_shieldbelt' for t in things),
        hasJumpBoots=any(t['cls'].lower() == 'jumpboots' for t in things),
        featured=FEATURED.get(mid, 99), svgs=svgs, thumb=build_thumb(atlas, ang),
    )


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('out', type=Path)
    ap.add_argument('--pak', type=Path, default=DEFAULT)
    ap.add_argument('--toolkit', default='ut4-ai-toolkit')
    ap.add_argument('--only', nargs='+', help='map names to export (default: all DM/CTF/FR maps)')
    args = ap.parse_args(argv)

    pak = Pak(args.pak)
    selected = sorted(
        (Path(p).stem, p) for p in pak.maps
        if Path(p).stem.startswith(('DM-', 'CTF-', 'FR-'))
        and (not args.only or Path(p).stem in args.only)
    )
    unknown = set(args.only or ()) - {name for name, _ in selected}
    if unknown:
        ap.error('Unknown map(s): ' + ', '.join(sorted(unknown)))
    if not selected:
        ap.error('No eligible maps in this package')

    catalog = Path('data/catalog.json')
    previous = {}
    if args.only and (args.out / catalog).exists():
        old = json.loads((args.out / catalog).read_text(encoding='utf-8'))
        if old.get('game') != 'UT4':
            ap.error('Cannot update a non-UT4 catalog')
        previous = {entry['id']: entry for entry in old['maps']}

    args.out.mkdir(parents=True, exist_ok=True)
    # Render on the destination volume. Keep the existing site intact if any map fails.
    with tempfile.TemporaryDirectory(dir=args.out, prefix='.atlas-') as tmp:
        stage = Path(tmp)
        for name, pak_path in selected:
            try:
                entry = export_map(name, pak.read(pak_path), pak_path, stage)
            except Exception as exc:
                raise SystemExit(f'Export failed for {name}: {exc}') from exc
            previous[entry['id']] = entry
            print('ok  ', name, flush=True)
        entries = sorted(previous.values(), key=lambda entry: entry['name'])
        cat = make_catalog(entries, args.toolkit)
        (stage / 'data').mkdir(exist_ok=True)
        (stage / catalog).write_text(json.dumps(cat, separators=(',', ':'), allow_nan=False),
                                    encoding='utf-8')
        files = [f.relative_to(stage) for f in stage.rglob('*') if f.is_file()]
        for rel in files:
            (args.out / rel).parent.mkdir(parents=True, exist_ok=True)
        for rel in files:
            if rel != catalog:
                os.replace(stage / rel, args.out / rel)
        os.replace(stage / catalog, args.out / catalog)
    print('catalog:', cat['totals'])


def make_catalog(entries, toolkit):
    modes = Counter(e['mode'] for e in entries)
    editions = Counter(e['edition'] for e in entries)
    totals = dict(
        maps=len(entries), modes=dict(sorted(modes.items())), editions=dict(sorted(editions.items())),
        levels=sum(e['levels'] for e in entries), navPolys=sum(e['navPolys'] for e in entries),
        floors=sum(e['floors'] for e in entries), things=sum(e['thingsTotal'] for e in entries),
        weapons=sum(e['weapons'] for e in entries), lifts=sum(e['lifts'] for e in entries),
        navLinks=sum(e['navLinks'] for e in entries), meshEdges=sum(e['meshEdges'] for e in entries),
        specialMoves=sum(e['specialMoves'] for e in entries), svgs=sum(len(e['svgs']) for e in entries),
    )
    return dict(generated=datetime.date.today().isoformat(), toolkit=toolkit,
                game='UT4', uuPerMeter=UU_PER_M, totals=totals, maps=entries)


if __name__ == '__main__':
    main()
