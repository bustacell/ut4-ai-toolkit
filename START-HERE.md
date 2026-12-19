# Start here

New to AI coding agents? This page takes you from nothing to your first generated UT4 arena in about 15 minutes.
You type ideas in plain English; the agent runs the tools.

## What you need

- A Windows 10 or 11 PC.
- An AI coding agent: **Claude Code** (needs a paid Claude plan or an API account) or **Codex** (OpenAI). The
  steps below use Claude Code; Codex works the same way.
- **Optional:** your own install of Unreal Tournament pre-alpha (UT4) and its editor. Building and walking an
  arena works without the game. Only the map atlas reads your install.

## 1. Get the toolkit

Download the ZIP from the [latest release](../../releases/latest) and unzip it to a short path without spaces, for
example `C:\UT4Toolkit`.

## 2. Install Claude Code

Get the Claude desktop app and use its **Code** tab, or install the command-line version: open **PowerShell**
(press Start, type `powershell`, press Enter) and run:

```powershell
irm https://claude.ai/install.ps1 | iex
```

Sign in when it asks. The [Claude Code page](https://claude.com/claude-code) has the details.

## 3. Open the toolkit and type /start

In the desktop app, pick the toolkit folder as the project. On the command line:

```powershell
cd C:\UT4Toolkit
claude
```

Then type:

```
/start
```

The agent checks your PC, installs Python and its packages if they are missing, looks for UT4 on your PC, builds the example arena DM-Parallax and opens
a small 3D walk-through of it. It asks before it installs anything. In Codex, type `$start` instead.

## 4. Make your own arena

Describe what you want. Some prompts to copy:

- `/map-gen Build a small duel arena around a frozen waterfall with one high route and a hidden armor.`
- `/map-gen Build a sci-fi duel map with a reactor above an open crossing and four ramps to two high routes.`
- `/map-gen Make DM-Parallax bigger and add a second level, then let me walk it.`
- `/map-atlas Show me DM-Chill and tell me where the strongest items are.`
- `Explain what the files in output/mapgen are and which one I would open in the UT4 editor.`
- `Something went wrong. Read the last error and fix it.`

The agent writes the map as a small Python program, checks that every start point reaches every item, and shows
you a picture and the walk-through. Ask for changes in plain words ("wider ramps", "less open in the middle").

## Without an agent

Every step also runs by hand. Install Python first (`winget install Python.Python.3.12` in PowerShell, then open a new
PowerShell window). `python tools/start.py` checks your setup and prints the next commands. The
[README](README.md) lists them all.

## When something goes wrong

| Problem | Fix |
| --- | --- |
| `python` opens the Microsoft Store or is "not recognized" | Type `/start`: the agent installs Python for you. Just installed? Close and reopen the agent or PowerShell once. |
| `pip install` fails for moderngl or pygame-ce | The 3D walk-through is optional. Everything else still works. |
| The walk-through window stays black | It needs OpenGL 3.3: update your graphics driver. |
| UT4 or its editor will not start | Windows Smart App Control can block the old engine ([test report](docs/verification.md)). Whether to change that setting is your decision. |
| The agent did something you did not want | Say so. It is your PC: ask it to undo, or to explain first and wait. |

## Words you will see

- **Agent**: an AI that can read files and run commands on your PC, with your permission.
- **Skill**: a written recipe the agent follows, started with `/name` (`/start`, `/map-gen`, `/map-atlas`).
- **T3D**: the text format of Unreal maps. The generator writes one you can open in the UT4 editor.
- **config.json**: your local settings (where UT4 is installed). It stays on your PC.
