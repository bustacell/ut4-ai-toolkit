"""Regression cases for actor orientation and safe site updates."""
import io
import json
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools' / 'atlas'))
from actors import _rot_local_to_world
import site_export


class OrientationTests(unittest.TestCase):
    def test_unreal_axes(self):
        for rotation, vector, expected in [
            ((90, 0, 0), (1, 0, 0), (0, 0, 1)),
            ((0, 90, 0), (1, 0, 0), (0, 1, 0)),
            ((0, 0, 90), (0, 1, 0), (0, 0, -1)),
            ((90, 90, 90), (0, 1, 0), (0, 1, 0)),
        ]:
            with self.subTest(rotation=rotation):
                actual = _rot_local_to_world((0, 0, 0), rotation, vector)
                for a, b in zip(actual, expected):
                    self.assertAlmostEqual(a, b)

    def test_scale_then_rotate_then_translate(self):
        actual = _rot_local_to_world((100, 200, 300), (90, 0, 0), (1, 0, 1), (2, 1, 3))
        for a, b in zip(actual, (97, 200, 302)):
            self.assertAlmostEqual(a, b)


class ExportTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.cat = self.root / 'data/catalog.json'
        self.cat.parent.mkdir()
        self.detail = self.root / 'data/test.json'
        self.detail.write_bytes(b'old detail')
        self.cat.write_bytes(b'{"game":"UT4","maps":[]}')
        self.old = self.cat.read_bytes()
        pak = self.enterContext(patch.object(site_export, 'Pak')).return_value
        pak.maps = ['DM-A.umap', 'DM-B.umap']
        self.export = self.enterContext(patch.object(site_export, 'export_map'))
        self.enterContext(redirect_stderr(io.StringIO()))
        self.enterContext(redirect_stdout(io.StringIO()))

    def run_export(self, *args):
        site_export.main([str(self.root), *args])

    def test_unknown_selection_is_rejected_before_render(self):
        for args in [('--only',), ('--only', 'DM-A', 'DM-Oops')]:
            with self.assertRaises(SystemExit) as error:
                self.run_export(*args)
            self.assertNotEqual(error.exception.code, 0)
        self.export.assert_not_called()
        self.assertEqual(self.cat.read_bytes(), self.old)

    def test_failed_map_preserves_prior_site(self):
        def generate(name, raw, path, stage):
            if name == 'DM-B':
                raise OSError('simulated error')
            (stage / 'data').mkdir()
            (stage / 'data/test.json').write_bytes(b'new detail')
            return {'id': 'dm-a', 'name': name}

        self.export.side_effect = generate
        with self.assertRaisesRegex(SystemExit, 'DM-B'):
            self.run_export()
        self.assertEqual(self.detail.read_bytes(), b'old detail')
        self.assertEqual(self.cat.read_bytes(), self.old)
        self.assertFalse(list(self.root.glob('.atlas-*')))

    def test_partial_refresh_retains_other_maps(self):
        def generate(name, raw, path, stage):
            return dict(name=name, id=site_export.map_id(name), mode='DM', edition='Meshed',
                        levels=1, navPolys=3, floors=2, thingsTotal=5, weapons=1, lifts=0,
                        navLinks=4, meshEdges=3, specialMoves=0, svgs=[])

        self.export.side_effect = generate
        self.run_export()
        self.export.side_effect = None
        self.export.return_value = dict(generate('DM-B', None, None, None), lifts=3)
        self.run_export('--only', 'DM-B')
        updated = json.loads(self.cat.read_bytes())
        self.assertEqual([m['id'] for m in updated['maps']], ['dm-a', 'dm-b'])
        self.assertEqual(updated['totals']['lifts'], 3)
        self.assertEqual(updated['totals']['maps'], 2)
