<p align="right">English | <a href="CONTRIBUTING.ko.md">한국어</a></p>

# Contributing

Bug reports, ideas and fixes are all welcome.

## Reporting a bug

Open a GitHub issue with these:

- The tool and its version (Claude Code, Codex or Gemini CLI)
- What you said, what happened, and what you expected
- The `vault.json` settings that matter for the problem
- The output of `python3 .vault/check_vault.py .`, run in the docs folder

Remove keys, tokens, passwords, personal paths and private doc contents before you post.

## Suggesting a feature

Open an issue first and describe the case: what you were doing, what you said to the AI, and what you wanted to see. A case is easier to judge than a feature name.

## Where things are

| Path | What it holds |
|---|---|
| `skills/notes-into-orbit/SKILL.md` | The instructions the AI reads when it uses the skill |
| `skills/notes-into-orbit/references/` | Longer steps for setup, saving, moving in a folder and capturing a session |
| `skills/notes-into-orbit/templates/` | The files that setup copies into a docs folder |
| `scripts/` | The scripts. Setup also copies them into the docs folder's `.vault/` |
| `hooks/` | Hook settings for Claude Code (`claude.json`) and Codex (`codex.json`). Gemini CLI's are in `skills/notes-into-orbit/templates/gemini-settings.json`, which setup writes into the vault. All of them call `vault_hooks.py`. Keep `hooks/hooks.json` out: Claude reads it and refuses events it does not know |
| `assets/` | README images. The SVG files are made by the Python files next to them |

## Making a change

- Scripts use only the Python standard library. Do not add packages.
- Keep `SKILL.md` short. The AI reads it every time it uses the skill, so each extra line costs tokens in every session.
- If a change touches a hook, make it work in all three tools, or say in the pull request which tool it leaves out.
- Change `README.md` and `README.ko.md` together.
- Do not edit the SVG files by hand. Change `make_header.py` or `make_svgs.py` and run them in `assets/`:

```bash
python3 make_header.py header.svg
```

```bash
python3 make_svgs.py .
```

```bash
python3 make_svgs.py . en
```

The plugin icon (`.claude-plugin/icon.png`) comes from `make_icon.py`:

```bash
python3 make_icon.py ../.claude-plugin/icon.png
```

## Checking a change

Make a test docs folder, open the AI there and say `set up the vault`. Then run these in the folder:

```bash
python3 .vault/check_vault.py .
```

```bash
python3 .vault/vault_sync.py . --dry-run
```

`check_vault.py` should report no errors. If you changed `SKILL.md`, a reference or a hook, also try a short chat in at least one of the three tools and say in the pull request which ones you tried.

## Pull requests

- One change per pull request.
- Say in one line why the change is needed.
- Contributions are released under the MIT license, the same as the rest of the project.
