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
from t3d import Level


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
            seed=root/'Engine/Content/Maps/Templates/Template_Default.umap'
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

    def ctf(self):
        m=Level('CTF-Test')
        def box(a,b,tile=256):
            (x0,y0,z0),(x1,y1,z1)=a,b
            q=[(x0,y0),(x1,y0),(x1,y1),(x0,y1)]
            side=[[(*p,z0),(*r,z0),(*r,z1),(*p,z1)] for p,r in zip(q,q[1:]+q[:1])]
            m.solid([(f,'plate',tile) for f in side+[[(*p,z0) for p in q],[(*p,z1) for p in q]]])
        box((-1500,-800,-60),(1500,800,0),512)
        for a,b in (((-1560,-800,0),(-1500,800,700)),((1500,-800,0),(1560,800,700)),((-1500,-860,0),(1500,-800,700)),((-1500,800,0),(1500,860,700))):
            box(a,b)
        for team,s in ((0,-1),(1,1)):
            m.flag(team,s*1200,0,0)
            m.spawn(s*900,300,0,90,team=team)
        m.pickup('flak',0,0,0)
        m.light((0,0,500),(255,220,180),20000,3000,baked=True)
        m.bounds((0,0,350),(3200,1800,900))
        return m

    def test_ctf_brush_level(self):
        m=self.ctf()
        self.assertEqual(Routes(m.actors).verify()['routes'],6)          # two starts to both flags and the gun
        with tempfile.TemporaryDirectory() as tmp:
            text=m.write(Path(tmp)).read_text()
        for part in ('UTRedFlagBase','UTBlueFlagBase','UTTeamPlayerStart','BrushType=Brush_Add','LightmassImportanceVolume','LightGuid=','Mobility=Static'):
            self.assertIn(part,text)
        faces=[f for a in m.actors if a['kind']=='brush' for f in a['faces']]
        self.assertEqual({t for *_,t in faces},{256,512})
        for a in m.actors:                                               # every face looks away from its brush
            if a['kind']=='brush':
                pts=[p for f in a['faces'] for p in f[0]]
                mid=[sum(p[i] for p in pts)/len(pts) for i in range(3)]
                for v,*_ in a['faces']:
                    x,y=[q-p for p,q in zip(v[0],v[1])],[q-p for p,q in zip(v[0],v[2])]
                    n=(x[1]*y[2]-x[2]*y[1],x[2]*y[0]-x[0]*y[2],x[0]*y[1]-x[1]*y[0])
                    self.assertGreater(sum(k*(p-c) for k,p,c in zip(n,v[0],mid)),0)

    def test_picture_covers_a_face_once(self):
        import re
        from t3d import polygon
        # a floor plate seen while looking along +x: right is +y, down is -x
        corners=[(300,-200,64),(300,200,64),(-100,200,64),(-100,-200,64)]
        rows={k:[float(x) for x in v.split(',')] for k,v in re.findall(r'(Origin|TextureU|TextureV)\s+(\S+)','\n'.join(polygon(corners,'/Game/X',((0,1,0),(-1,0,0)))))}
        def at(p,k):                                                     # the engine repeats a texture every 100
            return round(sum((a-o)*d for a,o,d in zip(p,rows['Origin'],rows[k]))/100,4)
        self.assertEqual([(at(p,'TextureU'),at(p,'TextureV')) for p in corners],[(0,0),(1,0),(1,1),(0,1)])

    def test_own_commands_run_first(self):
        self.assertEqual(editor.commands('CTF-Test',Path('a.umap'),Path('a.t3d'),['NEW X'])[0],'NEW X')

    def test_light_keeps_edited_maps(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            with patch.multiple(editor,OUT=root,MAPS=root):
                with self.assertRaises(FileNotFoundError):
                    editor.light('CTF-Test')
                (root/'CTF-Test.umap').write_bytes(b'changed by hand')
                with self.assertRaises(FileExistsError):
                    editor.light('CTF-Test')

    def test_invalid_args(self):
        with self.assertRaises(ValueError):
            build(name='../oops')
        with self.assertRaises(ValueError):
            build(upper=980)
