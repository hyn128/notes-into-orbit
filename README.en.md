<p align="right">
  <a href="README.md"><img src="assets/lang-ko-off.svg" height="30" alt="한국어" /></a>
  <a href="README.en.md"><img src="assets/lang-en-on.svg" height="30" alt="English" /></a>
</p>

<img src="assets/hero.en.svg" width="1200" alt="An error, an image and a decision from a chat go into docs, and lines appear in INDEX" />

# elastic-memory

Working name.

Decisions, fixed errors and answers from an AI chat stay inside that session. This plugin saves them as markdown files in your own folder and lets you find them again through an index. It is one skill plus hooks, and it works in Claude Code, Codex and Gemini CLI.

All files stay on your computer. The hooks and the check script do not use the network.

## Status

As of 2026-12-21.

- The skill, the hooks and the check script exist.
- On Claude Code 2.1.353 the plugin loads, the four hooks register, and the session start hook runs. The Stop, PostToolUse and PreCompact hooks were tested by feeding them input directly.
- On Codex CLI 0.179.0 the plugin installs, the skill and `AGENTS.md` are read, and the three hooks run.
- On Gemini CLI 0.74.1 the extension installs, the skill and `GEMINI.md` are read, and the hook at the end of an answer runs. The hook after a file write was tested by feeding it input directly.
- Codex and Gemini CLI were run with the model reply replaced by a fake one. They were not tested in a signed-in chat.
- There is no long record of real use in any of the three yet.
- Keeping history in Git and undoing by asking is not built.
- Not published to a repository yet. Install from a local folder for now.
- Templates and hook messages are written in Korean.

## How it works

Four files sit at the top of the vault (the folder with your docs).

| File | Contents |
|---|---|
| `AGENTS.md` | Reading order, writing rules, the save table, the image rules |
| `INDEX.md` | A table from tasks to folders |
| `HISTORY.md` | Decisions and changes, one line each |
| `vault.json` | File names, whether auto-save is on, how many turns between checks |

Each folder has a `CONTEXT.md` with what you need to know there and a list of its docs.

The AI does not read the whole folder. It finds a line in `INDEX.md`, reads that folder's `CONTEXT.md`, and opens only the docs it needs. People take the same path. In Obsidian you click the links. Any editor that opens markdown files in a folder works.

<img src="assets/index.en.svg" width="1200" alt="Pick one line in INDEX, go through CONTEXT, open one doc. Whole vault: 29,960 tokens. Via the index: 3,930 on average" />

Measured on a vault with 20 docs (2026-12-16, o200k_base tokens).

| How it reads | Tokens | Correct out of 5 questions |
|---|---|---|
| Whole vault | 29,960 | 5 |
| Via the index (average) | 3,930 | 5 |

This is one vault. A vault with hundreds of docs has not been measured.

## Install

You need `python3`. No extra packages. It is not in a repository yet. Once it is, use the repository in place of the folder path.

Claude Code:

```bash
claude --plugin-dir <path to this folder>
```

```text
/plugin marketplace add <owner>/<repo>
/plugin install elastic-memory@elastic-memory
```

Codex:

```bash
codex plugin marketplace add <path to this folder>
codex plugin add elastic-memory@elastic-memory
```

After installing, open `/hooks` in Codex and allow the three hooks.

Gemini CLI:

```bash
gemini extensions install <path to this folder>
```

Installing registers the hooks. In a folder without `vault.json` the hooks do nothing.

## Setup

Open Claude Code, Codex or Gemini CLI in the folder you want as a vault and send `볼트 초기화` (vault setup).

<img src="assets/init.en.svg" width="1200" alt="A card asks how to split folders. Picking one option builds the folder tree" />

It looks at the folder first and asks only what it cannot tell, as multiple choice.

- What the vault is for
- Folder layout: by project, PARA, numbered, or keep what is there
- Whether to turn on auto-save, and how many turns between checks
- What to save without asking
- What to do with images

It shows the files it will write and waits for a yes. Existing files are not overwritten. To change an answer later, edit `AGENTS.md` and `vault.json`.

## A normal session

An example.

```text
me:  How are restic and borg different?
AI:  (answer)
me:  Let's go with restic. I want cloud backups too.
me:  (screenshot of an error) I got this while creating the repo.
AI:  (cause and fix)
me:  It works now.
me:  (photo of a friend's NAS dashboard) Looks nice, right?

     When the fifth answer ends, the hook has the AI check for things to save.

AI:  Saved.
     02 backup/backup-design.md
     02 backup/troubleshooting.md
     I can't tell from the table whether to keep the NAS dashboard photo. Keep it?
```

Say `저장해` (save) to save right away. `자동 저장 꺼` turns auto-save off and `3턴마다` sets it to every 3 turns.

## What gets saved

These are the defaults that setup writes into `AGENTS.md`. Edit them per vault.

| In the chat | Saved | Where |
|---|---|---|
| A decision | Yes, without asking | `HISTORY.md`: date, decision, reason, rejected option. Related docs are updated |
| A changed decision | Only the new one as current | The old one goes into the rejected column of the new `HISTORY.md` line |
| An error and its fix | Yes, even when fixed | `troubleshooting.md` in the topic folder: symptom, cause, fix |
| A question worth rereading | Yes | The topic doc |
| A reference | Yes | The doc that used it, with the URL and the date checked |
| Greetings, small talk, repeated questions | No | |
| Steps of a failed attempt | No | One line only if it helped find the cause |
| Secrets, personal data | No | Replaced with `<비밀값>` |
| Anything the table does not cover | No. Ask once | The answer is added to the table |

## Images

1. An image attached to a saved record is saved with it.
2. Images that are hard to put into words are saved: diagrams, settings screens, hand sketches, charts.
3. Duplicates and small-talk images are not saved.
4. If unclear, do not save and ask once. The answer is added to the save table.

Saved images go into `assets/` in the topic folder, named by date and content. Values read from the image are also written as text, so next time the text is enough.

## Hooks

| What it does | Claude Code | Codex | Gemini CLI |
|---|---|---|---|
| On session start, states the reading order and whether auto-save is on | SessionStart | SessionStart | Not included |
| Right after a doc in the vault is written, returns its broken links | PostToolUse | PostToolUse | AfterTool |
| When an answer ends, checks the docs written and, if auto-save is on, has the AI save every set number of turns | Stop | Stop | AfterAgent |
| Before compaction, has the summary list unsaved items, and after compaction has the AI save that list | PreCompact, SessionStart | Not supported | Not supported |

What does not work in Codex and Gemini CLI:

- Saving around compaction works only in Claude Code. In Codex and Gemini CLI a hook cannot add instructions to the compaction summary. Those two only get the check every set number of turns.
- There is no session start hook for Gemini CLI. The vault's `GEMINI.md` imports `AGENTS.md`, so the reading order still reaches the model.
- Codex does not run plugin hooks until you review and allow them in `/hooks`.
- A doc written by a shell command is not checked right after the write. The check at the end of the answer sees it.

Each tool reads its own hook config. There is one script, `scripts/vault_hooks.py`.

| File | Read by |
|---|---|
| `hooks/claude.json` | Claude Code |
| `hooks/codex.json` | Codex |
| `hooks/hooks.json` | Gemini CLI |

Claude Code also reads `hooks/hooks.json`. It does not know those event names, skips them, and leaves two warning lines in the debug log.

Turn counts and the list of docs written are kept outside the vault. If a hook script fails, the chat is not blocked.

You can run the check yourself. It finds broken links, docs missing from a folder list, and folders with no `CONTEXT.md`. It changes nothing.

```bash
python3 scripts/check_vault.py <path to vault>
```

## Auto-save measurements

Measured on 2026-12-20.

I wrote three test chats of about 20 turns each: a home server backup, networking study notes, and planning an app. Each one mixes things that should be saved with things that should not. At the end of the chat the model got the Stop hook message and saved everything in one pass. I ran Claude Sonnet and Haiku, on a vault with the save table and on a vault without it. 12 runs in total.

| | With the table | Without the table |
|---|---|---|
| Saved, out of 54 items that should be saved | 54 | 46 |
| Saved, out of 30 items that should not be saved | 0 | 0 |
| Runs where a secret ended up in a doc | 0 of 6 | 0 of 6 |
| The unclear image | Not saved and asked, 6 of 6 | Saved without asking once, dropped without asking 5 times |
| Check errors after saving | 0 | 0 |

"Without the table" means the rules had one line: save what matters from the chat. The 8 misses there were 4 images, 2 error messages that were only in a screenshot, and 2 error records pasted as text. By model, Sonnet saved 26 of 27 and Haiku saved 20 of 27.

Limits of these numbers:

- I wrote the test chats, and the small talk in them is obvious. Real chats are less clear.
- These were not Claude Code sessions. They were separate runs given the same rules and the chat log.
- The whole chat was saved once at the end. The hook firing every five turns was not measured.
- Codex and Gemini models were not measured.

The test chats, images, resulting vaults and the scoring script are in `measure/2026-12-20/`. The images and vaults are packed in `data.tar.gz`.

## Instruction files per tool

The rules live in one place, the vault's `AGENTS.md`. Codex reads `AGENTS.md` directly. `CLAUDE.md` and `GEMINI.md` are one line, `@AGENTS.md`, and Claude Code and Gemini CLI follow it to load `AGENTS.md`.

In a tool without hooks, save by saying so, and run the check with the copy at `.vault/check_vault.py` in the vault.

## Similar projects

Checked on 2026-12-19.

| Name | When it saves | Difference |
|---|---|---|
| Claude Code auto memory | On its own | Notes for Claude only, not docs a person reads through an index |
| claude-obsidian | When asked | Keeps only metadata for images |
| obsidian-wiki | When the user or a skill decides | Only suggests saving at the end of a session |
| basic-memory | When its tool is called | No index docs, found by search |

## License

MIT. [LICENSE](LICENSE)
