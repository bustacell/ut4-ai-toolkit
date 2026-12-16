"""Refresh changed stock sheets, then validate the gallery and every generated pair."""
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
import xml.etree.ElementTree as ET
from PIL import Image
from atlas import build, render, Pak, DEFAULT
from gallery import gallery

ROOT = Path('output/atlas')


def update(pair):
    name, data = pair
    atlas = build(name,data)
    folder = ROOT/name
    path = folder/(name+'.atlas.json')
    suffixes = [''] if len(atlas['levels'])==1 else ['_all']+[
        f'_L{i+1}' for i in range(len(atlas['levels']))]
    if not path.exists() or json.loads(path.read_text()) != json.loads(json.dumps(atlas)) or not all(
        (folder/(name+s+'.png')).exists() for s in suffixes):
        render(atlas, ROOT, 2560)
        print('Updated',name,flush=True)
    for s in suffixes:
        ET.parse(folder/(name+s+'.svg'))
        with Image.open(folder/(name+s+'.png')) as im:
            assert im.width == 2560
            im.verify()
    return len(suffixes),len(atlas['floors']),len(atlas['things'])


if __name__ == '__main__':
    import sys
    pak = Pak(sys.argv[1] if len(sys.argv)>1 else DEFAULT)
    names = sorted(n for n in pak.maps if Path(n).stem.startswith(('DM-','CTF-','FR-')))
    with ProcessPoolExecutor(4) as pool:
        results = list(pool.map(update, ((Path(n).stem,pak.read(n)) for n in names)))
    print('Sheets, polygons, markers:',list(map(sum,zip(*results))))
    gallery(ROOT)
