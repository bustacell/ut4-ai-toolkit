"""Decode UTPathNode groups and directed edges, retaining native flags and costs."""
import io
import json
import struct
from collections import Counter
from pathlib import Path
from atlas import DEFAULT, Pak, Package, mesh
from pak import unpack


def array(raw,fmt):
    count, = struct.unpack_from('<i',raw)
    if count*struct.calcsize('<'+fmt)+4 != len(raw):
        raise ValueError('Unexpected array length')
    return [v for v, in struct.iter_unpack('<'+fmt,raw[4:])]


def graph(pkg):
    refs = {}
    mesh(pkg,refs)
    nodes,links = {},[]
    for i in pkg.exports:
        if pkg.cls(i) != 'UTPathNode':
            continue
        props = {k:v for k,_,v in pkg.tags(pkg.stream(i))}
        polys = [refs.get(r) for r in array(props['Polys'],'Q')]
        nodes[str(i)] = dict(polys=polys)
        if 'Paths' not in props:
            continue
        f = io.BytesIO(props['Paths'])
        count, = unpack(f,'i')
        # Array count followed by the inner UTPathLink struct property tag.
        f.seek(53)
        for _ in range(count):
            values = {k:v for k,_,v in pkg.tags(f)}
            def number(k):
                return int.from_bytes(values.get(k,b''),'little')
            spec = number('Spec')
            links.append(dict(start=number('Start'),end=number('End'),
                              a=refs.get(number('StartEdgePoly')),b=refs.get(number('EndPoly')),
                              flags=number('ReachFlags'),spec=pkg.cls(spec) if spec else '',
                              distances=array(values['Distances'],'i') if 'Distances' in values else []))
        if f.tell()!=len(props['Paths']):
            raise ValueError('Trailing path bytes')
    resolved = []
    for edge in links:
        if None in (edge['a'],edge['b']):
            continue
        if edge['a'] not in nodes[str(edge['start'])]['polys']:
            continue
        if edge['b'] not in nodes[str(edge['end'])]['polys']:
            continue
        resolved.append(edge)
    return dict(nodes=nodes,links=resolved,unresolved=len(links)-len(resolved))


if __name__ == '__main__':
    import sys
    pak = Pak(sys.argv[1] if len(sys.argv)>1 else DEFAULT)
    counts = Counter()
    total = 0
    for path in pak.maps:
        name = Path(path).stem
        if not name.startswith(('DM-','CTF-','FR-')):
            continue
        data = graph(Package(pak.read(path)))
        total += data['unresolved']
        counts.update(e['spec'] or 'basic' for e in data['links'])
        out = Path('output/atlas')/name
        out.mkdir(exist_ok=True,parents=True)
        (out/(name+'.paths.json')).write_text(json.dumps(data),encoding='utf8')
        print(name,len(data['nodes']),len(data['links']),data['unresolved'])
    print(counts, sum(counts.values()), 'resolved,', total, 'excluded')
