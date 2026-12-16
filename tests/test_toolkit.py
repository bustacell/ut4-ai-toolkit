import math
import os
from pathlib import Path
import tempfile
import unittest

import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/'tools'/d) for d in ('atlas','mapgen')]
import arena
from actors import Package
from bot_graph import graph
from query import report
from atlas import build, DEFAULT, Pak
from site_export import build_m3d


class ToolkitTest(unittest.TestCase):
    def test_arena(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            arena.export(root)
            obj = (root/'DM-Switchyard.obj').read_text().splitlines()
            t3d = (root/'DM-Switchyard.t3d').read_text()
            self.assertEqual(t3d.count('Begin Actor'),22)
            self.assertEqual(t3d.count('End Actor'),22)
            self.assertEqual(t3d.count('Engine.PlayerStart'),6)
            self.assertEqual(sum(l.startswith('v ') for l in obj),128)
            self.assertEqual(sum(l.startswith('f ') for l in obj),96)
            for name,(x,y,z),(w,d,h),pitch in arena.blocks:
                if name == 'Ramp':
                    a = math.radians(pitch)
                    self.assertLess(abs(pitch),25)
                    direction = 1 if pitch>0 else -1
                    for sign,height in [(-direction,0),(direction,384)]:
                        self.assertAlmostEqual(z+sign*w/2*math.sin(a)+h/2*math.cos(a),height)

    @unittest.skipUnless(Path(os.getenv('UT4_PAK',DEFAULT)).is_file(),'local UT4 pak required')
    def test_stock(self):
        pak = Pak(os.getenv('UT4_PAK',DEFAULT))
        names = {Path(n).stem:n for n in pak.maps}
        for name in ['DM-Chill','CTF-Face','FR-Fort','CTF-Pistola']:
            raw = pak.read(names[name])
            atlas = build(name,raw,pak_path=names[name])
            paths = graph(Package(raw))
            self.assertGreater(len(paths['links']),1000)
            for e in paths['links']:
                self.assertIn(e['a'],paths['nodes'][str(e['start'])]['polys'])
                self.assertIn(e['b'],paths['nodes'][str(e['end'])]['polys'])
            nearest = report(atlas,'spawn',(0,0,0),2)['markers']
            self.assertEqual(len(nearest),2)
            self.assertLessEqual(nearest[0]['straight_line_cm'],nearest[1]['straight_line_cm'])
            self.assertGreater(len(atlas['floors']),500)
            self.assertGreater(len(atlas['nav']['links']),500)
            self.assertTrue(all(3 <= len(f['v']) <= 6 for f in atlas['floors']))
            for f in atlas['floors']:
                self.assertEqual(sum(l['z0']<=f['z']<l['z1'] for l in atlas['levels']),1)
            self.assertTrue(atlas['info'].get('Author'))
            if name=='DM-Chill':
                self.assertEqual(atlas['info'].get('Edition'),'Meshed')
                self.assertGreaterEqual(len(atlas['movers']),1)
            if name=='CTF-Face':
                self.assertEqual(sorted(t['team'] for t in atlas['things'] if t['cat']=='flag'),[0,1])
                self.assertTrue(any(t.get('dest') for t in atlas['things'] if t['cat']=='teleporter'))
                with tempfile.TemporaryDirectory() as tmp:
                    out = Path(tmp)/'ctf-face.m3d.gz'
                    self.assertTrue(build_m3d(atlas['floors'],atlas['movers'],out))
                    self.assertGreater(out.stat().st_size,1024)
            if name=='CTF-Pistola':
                targets = {tuple(round(v) for v in t['dest']) for t in atlas['things']
                           if t['cat']=='jumppad' and 'dest' in t}
                for sign in (-1, 1):
                    self.assertIn((sign*1712, sign*7210, 1265), targets)
                    self.assertIn((sign*710, sign*8212, 1265), targets)
            if name=='FR-Fort':
                cats = {t['cat'] for t in atlas['things']}
                self.assertTrue({'flag','goal','controlpoint'}.issubset(cats))
                self.assertTrue(any(t.get('dest') for t in atlas['things'] if t['cat']=='jumppad'))


if __name__ == '__main__':
    unittest.main()
