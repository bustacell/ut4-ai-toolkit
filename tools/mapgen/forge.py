"""Generate and check a map from a trusted local Python layout module."""
import argparse
from collections import Counter
import importlib.util
import json
from pathlib import Path
import re
import sys
from check_layout import check
from playtest import Routes
from t3d import Level
from editor import EDITOR, OUT, PROJECT, build as import_level


def references(source):
    packages=sorted(set(re.findall(r'/(?:Game|Engine)/[\w/]+(?=\.)',source)))
    missing=[]
    for package in packages:
        root=PROJECT if package.startswith('/Game/') else EDITOR/'Engine'
        if not (root/'Content'/(package.split('/',2)[-1]+'.uasset')).is_file():
            missing.append(package)
    return packages,missing


def generate(level,out=OUT):
    if not isinstance(level,Level):
        raise TypeError('The generator must return a t3d.Level')
    text=level.write(out)
    layout=text.with_suffix('.layout.json')
    report=check(level.actors,layout.with_suffix('.png'))
    report['actors']=dict(Counter(a['kind'] for a in level.actors))
    report['map']=level.name
    if PROJECT.is_dir():
        packages,missing=references(text.read_text(encoding='ascii'))
        report['assets']=len(packages)
        report['missingAssets']=missing
    if not report['issues']:
        routes=Routes(level.actors).verify()
        report.update(routes)
        layout.with_suffix('.routes.json').write_text(json.dumps(routes,indent=2))
    layout.with_suffix('.check.json').write_text(json.dumps(report,indent=2))
    return report


def load_generator(path):
    spec=importlib.util.spec_from_file_location('arena_design',path)
    mod=importlib.util.module_from_spec(spec)
    sys.modules[spec.name]=mod
    spec.loader.exec_module(mod)
    return mod.build


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--design',type=Path,default=Path(__file__).with_name('parallax.py'),
                   help='Trusted Python file exporting build(**options) returning a Level')
    p.add_argument('--name')
    p.add_argument('--upper',type=int)
    p.add_argument('--radius',type=int)
    p.add_argument('--logo',type=Path,help='Light artwork on a dark square for the Parallax pier')
    p.add_argument('--preview',action='store_true')
    p.add_argument('--editor',action='store_true')
    args=p.parse_args()
    design=load_generator(args.design)
    opts={k:v for k,v in vars(args).items() if k in ('name','upper','radius') and v is not None}
    if args.logo:
        opts['logo']=args.logo
    elif args.design.resolve()==Path(__file__).with_name('parallax.py').resolve():
        from ut4config import settings
        if settings.get('brandLogo'):
            opts['logo']=Path(settings['brandLogo'])
    level=design(**opts)
    result=generate(level)
    print(json.dumps(result,indent=2))
    if result['issues']:
        raise SystemExit('Revise the geometry and rerun. Editor build skipped.')
    if args.preview:
        from playtest import play
        play(level.actors,level.name,logo=opts.get('logo'))
    if args.editor:
        if result.get('missingAssets'):
            raise SystemExit('Resolve missing assets before launching the editor.')
        import_level(level.name)
