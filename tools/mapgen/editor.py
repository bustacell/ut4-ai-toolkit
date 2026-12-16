"""Import T3D into the matching UT4 editor, save and play a local match."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from ut4config import EDITOR, PROJECT, OUTPUT
from check_layout import check

BIN = EDITOR/'Engine/Binaries/Win64'
EXE = BIN/'UE4Editor.exe'
UPROJECT = PROJECT/'UnrealTournament.uproject'
MAPS = PROJECT/'Content/Maps/AI'
OUT = OUTPUT/'mapgen'
LOGS = OUTPUT/'logs'
FLAGS = ['-unattended','-nosplash','-nosound','-NoSteam','-NoMCP','-NoP4','-EpicPortal']


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run_editor(args, log, wait=True):
    LOGS.mkdir(parents=True,exist_ok=True)
    for path in (EXE,UPROJECT):
        if not path.is_file():
            raise FileNotFoundError(f'Check editorRoot in config.json. Missing {path}')
    cmd = [str(EXE),str(UPROJECT),*args,*FLAGS,f'-abslog={log}']
    print(subprocess.list2cmdline(cmd),flush=True)
    proc = subprocess.Popen(cmd,cwd=BIN)
    print(f'Editor PID {proc.pid}',flush=True)
    if wait and proc.wait():
        raise RuntimeError(f'Editor exited {proc.returncode}. See {log}')
    return proc


def commands(name,target,t3d):
    return [f'MAP IMPORTADD FILE="{t3d.as_posix()}"',
            'MAP REBUILD', 'BUILDPATHS', 'MAP CHECK DONTDISPLAYDIALOG',
            f'OBJ SAVEPACKAGE PACKAGE=/Game/Maps/AI/{name} FILE="{target.as_posix()}" SILENT=1',
            'QUIT_EDITOR']


def build(name):
    t3d = OUT/(name+'.t3d')
    layout = json.loads((OUT/(name+'.layout.json')).read_text(encoding='utf8'))
    result = check(layout['actors'],OUT/(name+'.layout.png'))
    print(result,flush=True)
    if result['issues'] or layout['name']!=name:
        raise ValueError('Resolve the layout report before importing')
    for path in (t3d,UPROJECT,EXE):
        if not path.is_file():
            raise FileNotFoundError(path)
    MAPS.mkdir(parents=True,exist_ok=True)
    target=MAPS/(name+'.umap')
    record=OUT/(name+'.build.json')
    seed=EDITOR/'Engine/Content/Maps/Entry.umap'
    backup=None
    if target.exists():
        previous=json.loads(record.read_text()) if record.exists() else {}
        if digest(target)!=previous.get('sha256'):
            raise FileExistsError(f'Edited or unrelated map at {target}. Use a fresh name.')
        backup=OUT/'backups'/f'{name}-{time.time_ns()}.umap'
        backup.parent.mkdir(exist_ok=True)
        shutil.copyfile(target,backup)
    log=LOGS/(name+'-build.log')
    script=OUT/(name+'.exec')
    script.write_text('\n'.join(commands(name,target,t3d))+'\n',encoding='utf8')
    shutil.copyfile(seed,target)
    try:
        # ExecCmds uses a token as its file argument. Use a short path for this experimental adapter.
        if any(c in str(script) for c in (' ',',')):
            raise ValueError('Use a repository path without spaces or commas for automatic import')
        run_editor([f'/Game/Maps/AI/{name}',f'-ExecCmds=EXECFILE {script.as_posix()}'],log)
        data=target.read_bytes()
        if digest(seed)==digest(target) or b'AI_' not in data:
            raise RuntimeError(f'No generated actors saved. Inspect {log}')
    except Exception:
        if target.is_file() and digest(target)==digest(seed):
            if backup:
                shutil.copyfile(backup,target)
            else:
                target.unlink()
        raise
    summary=dict(state='imported',sha256=digest(target),bytes=len(data),
                 navigation=b'UTRecastNavMesh' in data,tiles=data.count(b'VAND'))
    record.write_text(json.dumps(summary,indent=2))
    print(target,summary)


def play(name,bots,player,width):
    if not (MAPS/(name+'.umap')).is_file():
        raise FileNotFoundError('Build the level before starting a match.')
    url=f'/Game/Maps/AI/{name}?Game=DM?BotFill={bots+int(player)}?Difficulty=4?TimeLimit=5?GoalScore=25'
    if not player:
        url+='?SpectatorOnly=1'
    return run_editor([url,'-game','-windowed',f'-ResX={width}',f'-ResY={width*9//16}',
                       '-WinX=16','-WinY=32','-NoLoadingScreen','-ExecCmds=t.MaxFPS 60'],
                      LOGS/(name+'-play.log'),False)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=['build','play','open'])
    p.add_argument('name')
    p.add_argument('--bots',type=int,default=2,choices=range(0,17))
    p.add_argument('--player',action='store_true')
    p.add_argument('--width',type=int,default=1280,choices=[960,1280,1600,1920])
    args=p.parse_args()
    if not re.fullmatch(r'(DM|CTF|FR)-[A-Za-z0-9_]{1,42}',args.name):
        p.error('Invalid map name')
    if args.action=='build':
        build(args.name)
    elif args.action=='play':
        play(args.name,args.bots,args.player,args.width)
    else:
        run_editor(['/Game/Maps/AI/'+args.name],LOGS/(args.name+'-open.log'),False)
