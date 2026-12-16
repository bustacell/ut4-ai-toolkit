"""Build a UT4 map atlas from local cooked game data."""
import argparse
import json
import math
import re
import struct
from pathlib import Path

from actors import Package
from pak import Pak
from levels import split_levels
from atlas_draw import draw_sheet

import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ut4config import SERVER_PAK as DEFAULT


def mesh(pkg, refs=None):
    """Detour v7 tile header, float vertices and 32-byte dtPoly records."""
    floors, points, links, edges = [], {}, [], {}
    tiles = 0
    for i, (_, _, start, size) in pkg.exports.items():
        if pkg.cls(i) != 'UTRecastNavMesh':
            continue
        data = pkg.data[start:start+size]
        for match in re.finditer(rb'VAND\x07\x00\x00\x00', data):
            pos = match.start()
            fields = struct.unpack_from('<15i10f4i', data, pos)
            count, nv = fields[6:8]
            if not (0 < count <= 65535 and 3 <= nv <= 65535):
                raise ValueError('Invalid tile dimensions')
            tile_ref, = struct.unpack_from('<Q', data, pos-52)
            tiles += 1
            base = pos + 116
            verts = [(-x,-z,y) for x,y,z in struct.iter_unpack(
                '<3f', data[base:base+12*nv])]
            for j in range(count):
                row = struct.unpack_from('<I13HBB', data, base+12*nv+32*j)
                n = row[-2]
                if row[-1] >> 6:
                    continue
                if not 3 <= n <= 6:
                    raise ValueError('Unexpected polygon size')
                v = [verts[k] for k in row[1:1+n]]
                center = [round(sum(axis)/n, 2) for axis in zip(*v)]
                key = str(len(floors))
                if refs is not None:
                    refs[tile_ref | j] = int(key)
                points[key] = dict(loc=center)
                floors.append(dict(v=v,z=center[2],slope=int(max(t[2] for t in v)-min(t[2] for t in v)>5)))
                for k, (a,b) in enumerate(zip(v,v[1:]+v[:1])):
                    if not row[7+k]:
                        continue
                    edge = tuple(sorted((a,b)))
                    other = edges.get(edge)
                    if other is not None:
                        distance = round(math.dist(center,points[other]['loc']))
                        links.append([other,key,0,distance])
                    edges[edge] = key
    return floors, dict(points=points,links=links,pruned=[]), tiles


def edition_from_path(pak_path):
    if not pak_path:
        return ''
    low = str(pak_path).lower()
    if '/maps/wip/' in low:
        return 'Shell / WIP'
    if '/epicinternal/' in low:
        return 'Community'
    return 'Meshed'


def build(name, data, cuts=None, pak_path=None):
    pkg = Package(data)
    floors, nav, tiles = mesh(pkg)
    if not floors:
        raise ValueError('No baked navigation polygons')
    things = list(pkg.things())
    movers = list(pkg.movers())
    info = pkg.summary()
    edition = edition_from_path(pak_path)
    if edition:
        info['Edition'] = edition
    axes = list(zip(*(v for f in floors for v in f['v'])))
    bounds = [fn(a) for fn in (min,max) for a in axes]
    return dict(map=name,game='UT4',bounds=bounds,levels=split_levels(floors,cuts),
                floors=floors,walls=[],things=things,movers=movers,nav=nav,info=info,
                stats=dict(tiles=tiles,polygons=len(floors),markers=len(things),
                           lifts=sum(1 for m in movers if m['lift'])),
                notes=['Bot navigation surface. Links require exact shared edges and omit special traversal.'])


def render(atlas, root, width, paths=False):
    name = atlas['map']
    out = root/name
    out.mkdir(parents=True, exist_ok=True)
    (out/(name+'.atlas.json')).write_text(json.dumps(atlas,allow_nan=False),encoding='utf8')
    multi = len(atlas['levels']) > 1
    for i in range(len(atlas['levels'])):
        suffix = f'_L{i+1}' if multi else ''
        draw_sheet(atlas,i,str(out/(name+suffix)),width,paths)
    if multi:
        draw_sheet(atlas,0,str(out/(name+'_all')),width,paths,overview=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('maps',nargs='*')
    parser.add_argument('--pak',type=Path,default=DEFAULT)
    parser.add_argument('--out',type=Path,default=Path('output/atlas'))
    parser.add_argument('--width',type=int,default=2048)
    parser.add_argument('--paths',action='store_true')
    parser.add_argument('--cuts',type=float,nargs='+')
    parser.add_argument('--list',action='store_true')
    parser.add_argument('--all',action='store_true')
    args = parser.parse_args()
    pak = Pak(args.pak)
    maps = {Path(n).stem:n for n in pak.maps}
    if args.list:
        print(*sorted(maps),sep='\n')
        return
    names = sorted(n for n in maps if n.startswith(('DM-','CTF-','FR-'))) if args.all else args.maps
    if not names:
        parser.error('Specify a map name, --all or --list')
    failed = []
    for name in names:
        try:
            if not re.fullmatch(r'[\w -]+',name) or name not in maps:
                raise ValueError('Unknown map, see --list')
            atlas = build(name,pak.read(maps[name]),args.cuts,pak_path=maps[name])
            render(atlas,args.out,args.width,args.paths)
            print(name,atlas['stats'],len(atlas['levels']),'levels',flush=True)
        except Exception as exc:
            print(name,repr(exc),flush=True)
            failed.append(name)
    if failed:
        raise SystemExit('Failed: '+', '.join(failed))


if __name__ == '__main__':
    main()
