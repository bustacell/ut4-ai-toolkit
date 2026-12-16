# Contributing

Thanks for looking. This is a small fan project; issues and pull requests are welcome.

- **Never include game content** (paks, umaps, uassets, extracted textures or sounds) or rendered floor plans of
  stock maps. The repository ships code and documentation only; `output/` stays local.
- **Never include other people's names** or your own private paths. Enable the privacy hook once per clone:
  `git config core.hooksPath .githooks`, and add your private terms to `config.json` (`"privateTerms": [...]`).
- Keep UT4 code here; UT99 and UT2004 have their own toolkits (different engines and file formats).
- Run `python -m unittest -v`. Describe how you tested: which maps, generator settings, game build, and whether the
  result was a standalone trial, an editor import, a saved level, a cooked package or a bot match (separate
  milestones, see `docs/verification.md`).
- Keep `.agents/skills` (Codex) and `.claude/skills` (Claude Code) in sync.
