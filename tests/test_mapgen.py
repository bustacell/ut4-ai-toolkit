"""Regression checks independent of a UT4 install."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools/mapgen'))
import editor
from forge import generate
from parallax import build
from check_layout import check
from playtest import Routes


class LayoutTests(unittest.TestCase):
    def test_pier_badge(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as tmp:
            image=Image.new('RGB',(64,64),'red')
            image.paste('white',(4,8,24,16))
            logo=Path(tmp)/'mark.png'
            image.save(logo)
            level=build(logo=logo)
            tiles=[a for a in level.actors if a.get('group')=='Badge']
            self.assertEqual(len(tiles),3)
            self.assertTrue(all(not a['solid'] for a in tiles))
            self.assertEqual(tiles[-1]['size'],(30,1,12))
            self.assertEqual(tiles[-1]['loc'][2],314)
            self.assertEqual(Routes(level.actors).verify(),Routes(build().actors).verify())
            content=level.write(Path(tmp)).read_text('ascii')
            self.assertNotIn(logo.name,content)
            self.assertEqual(content.count('Begin Actor'),len(level.actors))

    def test_texture_identity(self):
        from PIL import Image
        try:
            from render3d import artwork_image
        except ModuleNotFoundError as e:
            if e.name!='moderngl':
                raise
            self.skipTest('Optional 3D preview is not installed')
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'mark.png'
            Image.new('RGB',(800,800),'red').save(path)
            actors=build(logo=path).actors
            self.assertEqual(artwork_image(actors,path).size,(800,800))
            self.assertIsNone(artwork_image(build().actors,path))
            Image.new('RGB',(800,800),'blue').save(path)
            self.assertIsNone(artwork_image(actors,path))
            self.assertIsNone(artwork_image(actors,Path(tmp)/'missing.png'))

    def test_connections(self):
        level=build()
        with tempfile.TemporaryDirectory() as tmp:
            report=generate(level,Path(tmp))
            self.assertEqual(report['routes'],90)
            self.assertEqual(report['issues'],[])
            self.assertEqual(report.get('missingAssets',[]),[])
            t3d=(Path(tmp)/'DM-Parallax.t3d').read_text()
            self.assertEqual(t3d.count('Begin Actor'),len(level.actors))
            self.assertEqual(t3d.count('End Actor'),len(level.actors))
            self.assertEqual(t3d.count('Class=/Script/Engine.PlayerStart'),6)
            self.assertEqual(t3d.count('Begin Polygon'),6)

    def test_blocked_health(self):
        level=build()
        for a in level.actors:
            if a.get('item')=='health' and a['loc'][2]==80:
                a['loc']=(2740 if a['loc'][0]>0 else -2740,50,80)
        self.assertEqual(len(check(level.actors)['issues']),2)

    def test_ramp_motion(self):
        for height in (400,480,600):
            trial=Routes(build(upper=height).actors)
            pos=(2320,-360,0)
            for _ in range(160):
                pos=trial.advance(pos,0,10)
            self.assertEqual(pos[2],height)
            for _ in range(160):
                pos=trial.advance(pos,0,-10)
            self.assertEqual(pos[2],0)

    def test_failed_import_does_not_leave_blank_map(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            seed=root/'Engine/Content/Maps/Entry.umap'
            seed.parent.mkdir(parents=True)
            seed.write_bytes(b'blank')
            build().write(root)
            with patch.multiple(editor,OUT=root,EDITOR=root,UPROJECT=seed,EXE=seed,MAPS=root/'maps'), patch.object(
                    editor,'run_editor',side_effect=RuntimeError('test interruption')):
                with self.assertRaises(RuntimeError):
                    editor.build('DM-Parallax')
                target=root/'maps/DM-Parallax.umap'
                self.assertFalse(target.exists())
                target.write_bytes(b'user work')
                with self.assertRaises(FileExistsError):
                    editor.build('DM-Parallax')
                self.assertEqual(target.read_bytes(),b'user work')

    def test_invalid_args(self):
        with self.assertRaises(ValueError):
            build(name='../oops')
        with self.assertRaises(ValueError):
            build(upper=980)
