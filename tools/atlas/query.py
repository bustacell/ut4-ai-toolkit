"""Compact atlas reports for a coding agent, with optional nearest-marker search."""
import argparse
from collections import Counter
import json
from pathlib import Path
import math


def report(atlas, category=None, origin=None, limit=8):
    levels = atlas['levels']
    def band(z):
        return next(i+1 for i,l in enumerate(levels) if l['z0'] <= z < l['z1'])

    polygon_counts = Counter(band(f['z']) for f in atlas['floors'])
    things = atlas['things']
    result = dict(map=atlas['map'], bounds=atlas['bounds'],
                  marker_counts=Counter(t['cat'] for t in things),
                  levels=[dict(level=i+1, polygons=polygon_counts[i+1],
                               lower_z=l['z0'] if i else None,
                               upper_z=l['z1'] if i+1<len(levels) else None)
                          for i,l in enumerate(levels)])
    if category or origin:
        matches = [dict(t,level=band(t['loc'][2]-48)) for t in things
                   if not category or t['cat']==category]
        if origin:
            for t in matches:
                t['straight_line_cm'] = round(math.dist(t['loc'],origin),1)
            matches.sort(key=lambda t:t['straight_line_cm'])
        result.update(matches=len(matches), markers=matches[:limit])
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('map', help='Map name or path to an atlas JSON file')
    parser.add_argument('--category')
    parser.add_argument('--near', type=float, nargs=3, metavar=('X','Y','Z'))
    parser.add_argument('--limit',type=int,default=8)
    args = parser.parse_args()
    path = Path(args.map)
    if path.suffix != '.json':
        path = Path('output/atlas') / args.map / (args.map+'.atlas.json')
    atlas = json.loads(path.read_text(encoding='utf8'))
    print(json.dumps(report(atlas,args.category,args.near,args.limit),indent=2))
