"""First-run check for the UT4 AI Toolkit: Python, packages, game folders, config.json, and what to run next.

    python tools/start.py                         check everything and look for UT4 on this PC
    python tools/start.py --game DIR --editor DIR store the folders in config.json

Without options it only reads. --game, --editor and --player write config.json in this folder (an existing one is
copied to config.json.bak first) and nothing else. The /start skill runs this script; it also works on its own.
"""
import argparse
import importlib.util
import json
import os
import shutil
import string
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / 'config.json'
EXAMPLE = ROOT / 'config.example.json'
MIN_PYTHON = (3, 12)
# import name -> pip name
CORE = {'numpy': 'numpy', 'PIL': 'Pillow', 'shapely': 'shapely'}
PREVIEW = {'moderngl': 'moderngl', 'pygame': 'pygame-ce'}
# config key -> (label, marker files below the folder, any one is enough)
FOLDERS = {
    'ut4Root': ('UT4 game', [
        'UnrealTournament/Content/Paks/UnrealTournament-WindowsNoEditor.pak',
        'WindowsServer/UnrealTournament/Content/Paks/UnrealTournament-WindowsServer.pak']),
    'editorRoot': ('UT4 editor', ['Engine/Binaries/Win64/UE4Editor.exe']),
}
HINTS = ('unreal', 'ut4')


def is_folder(key, path):
    return any((Path(path) / m).is_file() for m in FOLDERS[key][1])


def search_bases():
    drives = [Path(f'{d}:/') for d in string.ascii_uppercase[2:] if os.path.isdir(f'{d}:\\')] if os.name == 'nt' else [Path('/')]
    for d in drives:
        yield d
        for sub in ('Games', 'GOG Games', 'Program Files/Epic Games', 'Program Files (x86)/Epic Games',
                    'Program Files (x86)/Steam/steamapps/common', 'Program Files/Steam/steamapps/common',
                    'SteamLibrary/steamapps/common'):
            yield d / sub
    yield Path.home() / 'Games'


def subdirs(path):
    try:
        return [Path(e.path) for e in os.scandir(path) if e.is_dir()]
    except OSError:
        return []


def find(key, bases=None):
    """Folders that look like `key`: game-like names in the usual places, plus one level below them."""
    hits = []
    for base in bases if bases is not None else search_bases():
        for d in subdirs(base):
            if not any(h in d.name.lower() for h in HINTS):
                continue
            for c in [d] + subdirs(d):
                if is_folder(key, c) and c.resolve() not in hits:
                    hits.append(c.resolve())
    return hits


def load_config():
    if not CONFIG.exists():
        return None
    return json.loads(CONFIG.read_text(encoding='utf-8-sig'))


def write_config(changes):
    if CONFIG.exists():
        shutil.copyfile(CONFIG, CONFIG.with_name('config.json.bak'))
        cfg = load_config()
    else:
        cfg = json.loads(EXAMPLE.read_text(encoding='utf-8-sig'))
    cfg.update(changes)
    CONFIG.write_text(json.dumps(cfg, indent=2) + '\n', encoding='utf-8')


def missing(packages):
    return [pip for mod, pip in packages.items() if importlib.util.find_spec(mod) is None]


def line(state, text, fix=None):
    print(f'  [{state}] {text}')
    if fix:
        print(f'        {fix}')


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--game', help='UT4 folder (the one with Engine, UnrealTournament and WindowsServer)')
    ap.add_argument('--editor', help='UT4 editor folder (the one with Engine and UnrealTournament)')
    ap.add_argument('--player', help='your in-game name')
    ap.add_argument('--force', action='store_true', help='store a folder even if it does not look like UT4')
    a = ap.parse_args(argv)

    changes = {}
    for key, value in (('ut4Root', a.game), ('editorRoot', a.editor)):
        if value:
            if not is_folder(key, value) and not a.force:
                sys.exit(f'{value} does not look like the {FOLDERS[key][0]} folder '
                         f'(expected {FOLDERS[key][1][0]}). Check the path, or add --force.')
            changes[key] = Path(value).resolve().as_posix()
    if a.player:
        changes['player'] = a.player
    if changes:
        write_config(changes)
        print(f'config.json updated: {", ".join(changes)}\n')

    print('UT4 AI Toolkit: first-run check\n')
    ok = sys.version_info >= MIN_PYTHON
    line('ok' if ok else 'old', f'Python {sys.version.split()[0]}',
         None if ok else 'The toolkit is tested with Python 3.12: winget install Python.Python.3.12')
    gone = missing(CORE)
    line('ok' if not gone else 'missing', 'packages for map generation and the atlas: ' + (', '.join(gone) or 'all there'),
         None if not gone else 'python -m pip install -r requirements.txt')
    gone_preview = missing(PREVIEW)
    line('ok' if not gone_preview else 'missing', 'packages for the 3D walk-through: ' + (', '.join(gone_preview) or 'all there'),
         None if not gone_preview else 'python -m pip install -r requirements-preview.txt')

    cfg = load_config()
    line('ok' if cfg else 'not yet', 'config.json' if cfg else 'config.json (only needed for the atlas and the editor)')
    found = {}
    for key, (label, _) in FOLDERS.items():
        value = (cfg or {}).get(key)
        if value and is_folder(key, os.path.expandvars(value)):
            line('ok', f'{label}: {value}')
            found[key] = True
            continue
        hits = find(key)
        option = '--game' if key == 'ut4Root' else '--editor'
        if hits:
            line('found', f'{label}: {hits[0]}' + (f' (and {len(hits) - 1} more)' if len(hits) > 1 else ''),
                 f'python tools/start.py {option} "{hits[0]}"')
        else:
            line('not found', f'{label}' + (f' (config.json says {value})' if value else ''),
                 f'python tools/start.py {option} "<folder>"   (optional: map generation and the walk-through work without it)')

    print('\nNext:')
    if not gone and not gone_preview:
        print('  python tools/mapgen/forge.py --preview       build the example arena and walk it (no game needed)')
    elif not gone:
        print('  python tools/mapgen/forge.py                 build the example arena and its checks (no game needed)')
    else:
        print('  install the packages above, then run this check again')
    if found.get('ut4Root') and not gone:
        print('  python tools/atlas/atlas.py DM-Chill         floor plan of a stock map from your install')
    print('  in Claude Code: /map-gen <your idea>        design your own arena (see START-HERE.md for prompts)')
    return 0


if __name__ == '__main__':
    sys.exit(main())
