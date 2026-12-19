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


def run_editor(args, log, wait=True, exe=None):
    LOGS.mkdir(parents=True,exist_ok=True)
    for path in (EXE,UPROJECT):
        if not path.is_file():
            raise FileNotFoundError(f'Check editorRoot in config.json. Missing {path}')
    cmd = [str(exe or EXE),str(UPROJECT),*args,*FLAGS,f'-abslog={log}']
    print(subprocess.list2cmdline(cmd),flush=True)
    proc = subprocess.Popen(cmd,cwd=BIN)
    print(f'Editor PID {proc.pid}',flush=True)
    # The engine often crashes while it shuts down, after the work is saved and reported.
    if wait and proc.wait() and not re.search(r'Success - 0 error\(s\)|LogExit: Exiting\.',read_log(log)):
        raise RuntimeError(f'Editor exited {proc.returncode}. See {log}')
    return proc


def read_log(log):
    return log.read_text(encoding='utf8',errors='replace') if log.is_file() else ''


def commands(name,target,t3d,pre=()):
    # The template brings a floor, a sun and a sky: the plan replaces them all.
    return [*pre,'ACTOR SELECT ALL','ACTOR DELETE',f'MAP IMPORTADD FILE="{t3d.as_posix()}"',
            'MAP REBUILD', 'BUILDPATHS', 'MAP CHECK DONTDISPLAYDIALOG',
            f'OBJ SAVEPACKAGE PACKAGE=/Game/Maps/AI/{name} FILE="{target.as_posix()}" SILENT=1',
            'QUIT_EDITOR']


def build(name,pre=None):
    """pre: text file with editor commands to run before the import, for example to import your own pictures."""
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
    # Not Maps/Entry.umap: brushes added to that old level never receive their baked light.
    seed=EDITOR/'Engine/Content/Maps/Templates/Template_Default.umap'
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
    script.write_text('\n'.join(commands(name,target,t3d,pre.read_text(encoding='utf8').split('\n') if pre else ()))+'\n',encoding='utf8')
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


def generated(name):
    """The saved level, its record file and the record. Refuses levels changed since the last step."""
    target=MAPS/(name+'.umap')
    record=OUT/(name+'.build.json')
    if not target.is_file():
        raise FileNotFoundError('Build the level first.')
    previous=json.loads(record.read_text()) if record.exists() else {}
    if digest(target)!=previous.get('sha256'):
        raise FileExistsError(f'Edited or unrelated map at {target}. Finish it in the editor instead.')
    return target,record,previous


def paths(name):
    """Build the bots' navigation in the saved level. A level that was only just imported has none yet."""
    target,record,previous=generated(name)
    log=LOGS/(name+'-paths.log')
    script=OUT/(name+'.paths.exec')
    script.write_text('\n'.join(['BUILDPATHS',
        f'OBJ SAVEPACKAGE PACKAGE=/Game/Maps/AI/{name} FILE="{target.as_posix()}" SILENT=1','QUIT_EDITOR'])+'\n',encoding='utf8')
    run_editor([f'/Game/Maps/AI/{name}',f'-ExecCmds=EXECFILE {script.as_posix()}'],log)
    data=target.read_bytes()
    previous.update(sha256=digest(target),navigation=b'UTRecastNavMesh' in data,tiles=data.count(b'VAND'))
    record.write_text(json.dumps(previous,indent=2))
    print(target,previous)
    if not previous['tiles']:
        raise RuntimeError(f'No navigation saved. Open the level, use Build > Build Paths and save. Log: {log}')


def light(name,quality='Production'):
    """Bake the level's light with Epic's own commandlet. Light lands in NAME_BuiltData.umap: both files make the map."""
    target,record,previous=generated(name)
    baked=MAPS/(name+'_BuiltData.umap')
    log=LOGS/(name+'-light.log')
    # Never kill this process halfway: it can stay behind and lock the map until the next restart.
    run_editor(['-run=ResavePackages',f'-map={name}','-projectonly','-buildlighting','-allowcommandletrendering',
                f'-quality={quality}'],log,exe=BIN/'UE4Editor-Cmd.exe')
    text=read_log(log)
    unbuilt=sum(map(int,re.findall(r'with unbuilt interactions: (\d+)',text)))
    mappings=re.findall(r'\[(\d+/\d+) mappings\]',text)
    if not baked.is_file() or not mappings or unbuilt:
        raise RuntimeError(f'Light incomplete: {mappings[-1:]} mappings, {unbuilt} unbuilt. Inspect {log}')
    previous.update(state='lit',sha256=digest(target),builtData=baked.stat().st_size,mappings=mappings[-1],unbuilt=unbuilt)
    record.write_text(json.dumps(previous,indent=2))
    print(target,baked,previous)


MODES={'DM':'DM','CTF':'CTF','FR':'FLAGRUN'}


def play(name,bots,player,width,skill=4):
    if not (MAPS/(name+'.umap')).is_file():
        raise FileNotFoundError('Build the level before starting a match.')
    url=f'/Game/Maps/AI/{name}?Game={MODES[name.split('-')[0]]}?BotFill={bots+int(player)}?Difficulty={skill}?TimeLimit=5?GoalScore=25'
    if not player:
        url+='?SpectatorOnly=1'
    return run_editor([url,'-game','-windowed',f'-ResX={width}',f'-ResY={width*9//16}',
                       '-WinX=16','-WinY=32','-NoLoadingScreen','-ExecCmds=t.MaxFPS 60'],
                      LOGS/(name+'-play.log'),False)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=['build','light','paths','play','open'])
    p.add_argument('name')
    p.add_argument('--pre',type=Path,help='build: editor commands to run before the import')
    p.add_argument('--bots',type=int,default=2,choices=range(0,17))
    p.add_argument('--skill',type=int,default=4,choices=range(0,8),help='bots: 0 to 7 (Godlike), for play and for matches inside the opened editor')
    p.add_argument('--player',action='store_true')
    p.add_argument('--width',type=int,default=1280,choices=[960,1280,1600,1920])
    args=p.parse_args()
    if not re.fullmatch(r'(DM|CTF|FR)-[A-Za-z0-9_]{1,42}',args.name):
        p.error('Invalid map name')
    if args.action=='build':
        build(args.name,args.pre)
    elif args.action=='light':
        light(args.name)
    elif args.action=='paths':
        paths(args.name)
    elif args.action=='play':
        play(args.name,args.bots,args.player,args.width,args.skill)
    else:
        # the editor refuses SET while a match runs; this is its own setting for extra match options
        run_editor(['/Game/Maps/AI/'+args.name,f'-ini:Engine:[/Script/UnrealEd.EditorEngine]:InEditorGameURLOptions=?Difficulty={args.skill}'],LOGS/(args.name+'-open.log'),False)
