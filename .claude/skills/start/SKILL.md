---
name: start
description: First steps with the UT4 AI Toolkit for a newcomer. Check Python, packages and the UT4 folders, write config.json, build and walk the example arena, then suggest prompts to try. Use when someone opens the toolkit for the first time, asks how to begin, or says it does not work yet.
---

# Getting started with the UT4 AI Toolkit

The person may never have used a coding agent, a terminal or Python. Speak plainly, one step at a time, and say
what each command does before you run it. No jargon without a one-line explanation. Keep every reply short.

## 1. Say what this is

In two or three sentences: this toolkit lets an AI agent build new arenas for Unreal Tournament pre-alpha ("UT4")
from a description, walk them in a small 3D preview, and draw floor plans of the stock maps. The map generator and
the preview need no game at all; the atlas reads your own UT4 install. Building a generated map in
the UT4 editor needs their own editor and works, but packing it for other players is untested (docs/verification.md).

## 2. Check the computer

Run `python tools/start.py` and read its output to the person in plain words.

- `python` not found, or the Microsoft Store opens: Python is missing. Install it for them; they should not have to
  type anything. Say what it is and that it is free, ask once for Python and the packages together, then run
  `winget install -e --id Python.Python.3.12 --source winget --scope user --accept-package-agreements --accept-source-agreements`
  (only for this Windows user, no admin rights; the two last options accept the package's terms, so say that too).
  This session does not see the new PATH yet. Don't make them restart now: use the full path
  `%LOCALAPPDATA%\Programs\Python\Python312\python.exe` wherever a guide says `python`, and say at the end that plain
  `python` works once they reopen the agent. If winget is missing or fails, open https://www.python.org/downloads/ with
  them and have them tick "Add python.exe to PATH" in the installer.
- Missing packages: ask, then run the `python -m pip install -r ...` line the check printed. If pip fails on
  `moderngl` or `pygame-ce`, the walk-through is optional: continue without it.
- `[found]` folder: show the path and ask whether it is right, then run the `--game` / `--editor` line it printed.
- `[not found]`: ask where UT4 is installed only if they want the atlas. Never download the game for them, never
  search their whole disk, and never change Windows security settings (Smart App Control is their decision).
- Ask for their in-game name only when a later step needs it (`--player`).

Run the check again until everything they need says `[ok]`.

## 3. First result in a few minutes

Run `python tools/mapgen/forge.py`. It builds the example arena DM-Parallax and checks every route. Show the
clearance picture (`output/mapgen/*.png`) and explain it in one sentence. If the preview packages are there, start
`python tools/mapgen/forge.py --preview` and tell them the keys: WASD to move, mouse to look, Shift to run, Tab for
another start point, R to reset, Escape to quit, and that the goal is to touch all 15 markers.

If the UT4 game folder is set, also run `python tools/atlas/atlas.py DM-Chill` and show the floor plan.

## 4. Hand over

Offer three or four prompts they can type next, adapted to what worked:

- "/map-gen Build a small duel arena around a frozen waterfall with one high route and a hidden armor."
- "/map-gen Make DM-Parallax bigger and add a second level, then let me walk it."
- "/map-atlas Show me DM-Chill and tell me where the strongest items are."
- "Explain what the files in output/mapgen are and which one I would open in the UT4 editor."

Point them to START-HERE.md for the full list and the README for the details. Finish with one line on what is now
set up and what is still missing.
