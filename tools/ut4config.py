"""Repository-relative paths, shared by the atlas, editor and film tools."""
import json
from pathlib import Path
import os

ROOT = Path(__file__).resolve().parents[1]
config = ROOT / 'config.json'
settings = json.loads((config if config.exists() else ROOT / 'config.example.json').read_text(encoding='utf-8-sig'))
GAME = Path(os.path.expandvars(settings['ut4Root'])).resolve()
EDITOR = Path(os.path.expandvars(settings['editorRoot'])).resolve()
PROJECT = EDITOR / 'UnrealTournament'
SERVER_PAK = GAME / 'WindowsServer/UnrealTournament/Content/Paks/UnrealTournament-WindowsServer.pak'
CLIENT_PAK = GAME / 'UnrealTournament/Content/Paks/UnrealTournament-WindowsNoEditor.pak'
OUTPUT = ROOT / 'output'
