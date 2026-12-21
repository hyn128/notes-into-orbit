---
name: notes-into-orbit
description: Keeps a folder of markdown docs (an Obsidian vault or any docs folder) easy to search for both people and AI. The AI finds a specific detail with a ranked search that shows only the matching lines, and a broad question through INDEX.md and the folder's CONTEXT.md, reading only the docs it needs; it saves what is worth keeping from the conversation (decisions, errors and fixes, questions worth asking again, references, images) into the right doc; it flags summaries and saved answers that no longer match the docs; it reuses saved answers for repeated questions; it keeps the user's to-do list by priority; it commits saved docs to git when asked to; it brings the index back in line after the user wrote, renamed, moved or deleted docs by hand; it turns a whole session into docs from the session file the tool keeps (Claude Code, Codex, Gemini CLI), including what was said before a compaction, also when there is no vault yet. Use it for "set up the vault", "find what we decided", "save this", "turn auto save on/off", "check the vault", "sync the vault", "tidy the vault", "capture this session", "save this whole conversation", "turn this conversation into docs", "vault report", "reorganize the vault", "graph view links", "what is left to do", "restore an old version", and whenever you work in a folder with a vault.json.
---

# notes-into-orbit

People and AI find things by following the index and reading only the docs they need. What is worth keeping from a conversation is saved into the vault, so the index never falls behind and the user does not have to write docs by hand. When a doc changes, its summary and any saved answer that relies on it are marked for review. Questions that come back are answered from a saved answer.

## Find the rules

Look in the working folder (the top of the vault) for `vault.json` and for a `## Save table` section in `RULES.md` (in `AGENTS.md` for vaults set up before `RULES.md` existed).

- Both there: the vault is set up. Follow the steps for answering in its `AGENTS.md`, and the writing rules, save table and image rules in its `RULES.md` (read it before writing). The vault's own files win over this skill.
- Not there: look one level down (`*/vault.json`, for example `notes/`) and in the folders above. A vault found there is the vault: run its scripts with its path (`python3 <vault>/.vault/vault_sync.py <vault>`). The hooks act only in sessions opened inside the vault folder.
- No vault anywhere, and the user asked to save or capture something: do not go through the whole setup. Use "Quick setup" in [setup.md](references/setup.md), which asks one question.
- Otherwise run [setup](references/setup.md) first.

## Commands

The phrases below are examples. Match by meaning, in any wording or language. The Korean README uses these: "문서 폴더 설정해 줘" is `set up the vault`, "이거 저장해 줘" is `save this`, "이 대화 전부 문서로 옮겨 줘" is `capture this session`, "직접 고친 문서 정리해 줘" is `tidy the vault`, "폴더 다시 정리해 줘" is `reorganize the vault`, "문서 폴더 검사해 줘" is `check the vault`, "찾기 리포트 보여 줘" is `vault report`.

| The user says | What to do | Read |
|---|---|---|
| `set up the vault` | Look at the folder, ask with choices, then write the vault rules and config | [setup.md](references/setup.md) |
| `reorganize the vault` | Plan a new layout for an existing folder, show it, then move docs in steps | [adopt.md](references/adopt.md) |
| `save this`, `note this down` | Go over the conversation with the save table and save into docs | [save-rules.md](references/save-rules.md) |
| `capture this session`, `save this whole conversation`, `turn everything here into docs` | Export the tool's session file with `session_export.py`, read it in parts, and write docs from all of it, as in "Capturing a whole session" below. Works without a vault | [capture.md](references/capture.md) |
| `capture the session from <when>`, `list my sessions` | Run `session_export.py --list` (`--all` for any folder), let the user pick, then capture as above | [capture.md](references/capture.md) |
| `auto save on`, `auto save off`, `every N turns` | Set `auto_save` and `save_every` in `vault.json`. Applies from the next turn | |
| a request to find something | Read as in "When finding" below | |
| `check the vault`, `sync the vault` | Run `python3 .vault/vault_sync.py .`. It fixes doc tables, `RECENT.md`, review marks and graph links, then checks. Fix what is left | |
| `tidy the vault`, `I edited docs by hand, sort it out` | Run `python3 .vault/vault_tidy.py . --apply`, then finish what it leaves, as in "Tidying after hand edits" below | |
| `tidy auto`, `tidy ask`, `tidy off` | Set `tidy` in `vault.json`. Applies from the next session | |
| `vault report` | Run `python3 .vault/vault_report.py .`, show the result, then follow "Fixing the index from the report" | |
| `read log on`, `read log off` | Set `trace` in `vault.json`. Applies from the next question | |
| `graph view tree`, `graph view mesh`, `graph view off` | Set `graph` in `vault.json`, then run `python3 .vault/vault_sync.py .` | |
| `what is left to do`, `to-do` | Read `TODO.md` and give the open items by section, Now first | |
| `version history git`, `version history obsidian`, `version history off` | Set `versioning` in `vault.json` and do step 7 of setup for it | [setup.md](references/setup.md) |
| `restore <doc>`, `undo the last save` | git: show `git log -- <doc>`, let the user pick, write the old text back and commit (never rewrite history). Obsidian file recovery: give the user the restore steps. Off: say there is no older copy apart from `HISTORY.md` | |
| `install obsidian plugins` | Show the list from `python3 <plugin>/scripts/obsidian_plugins.py list`, ask which, then run its `install`. End with the steps it prints for the user | [setup.md](references/setup.md) |

## When finding

1. If the hook handed you a saved answer, follow its note: answer from the row when its sources did not change, and read only the changed sources when they did.
2. A question about a specific event or detail (a value, a cause, a date, a setting, a decision): run `python3 .vault/vault_find.py . <word> <word>` with two or three specific words from the question. It ranks the docs (rarer words count more, archived and attached files count less) and shows each doc's best lines with line numbers. Read only those lines and a few around them. Use it instead of a plain text search.
3. A broad question (what the project, a part of it or a term is, what changed lately, what docs exist on a topic), or when step 2 found nothing that fits: find the row in the index's task table, then the doc table in that folder's `CONTEXT.md`. If the Summary and Status cells answer, do not open the doc. A cell that starts with `NEEDS REVIEW:` may be out of date: open the doc. For what changed lately, read `RECENT.md`.
4. Open a doc only for exact values, details or the current state: header lines first, then only the part you need.
5. If the index did not lead to the doc and you found it another way, answer, then add a row to the index's task table in the words the user asked.
6. Give the paths of the docs you read, so the user can open the same doc.

If you find a doc that is in no doc table and was not made in this conversation, the user made it by hand: see "Tidying after hand edits" below.

## When saving

1. Sort the conversation with the save table: what to save, what not to save, what to ask about.
2. For each thing to save, find its doc through the index and the doc tables. Add to that doc if one fits, else make a new doc in the topic folder.
3. Bring the doc's Summary and Status up to date and set Updated to today. If you change only the body, the doc table keeps the old summary and the doc is marked for review. List a new doc in its folder's doc table. Add a row to `HISTORY.md` for each decision and new doc.
4. Run `python3 .vault/vault_sync.py .`. It fills the doc tables, recent changes and graph links, marks what needs review, and prints the check. Fix what is left.
5. Name each doc you saved on its own line. Ask the open questions together at the end.

Details and edge cases: [save-rules.md](references/save-rules.md).

## Capturing a whole session

`save this` saves from what you remember, and after a compaction you remember the summary. The tools keep the full conversation in a session file on this computer: Claude Code in `~/.claude/projects/`, Codex in `~/.codex/sessions/`, Gemini CLI in `~/.gemini/tmp/`. Compaction does not shorten that file. `session_export.py` reads it and writes, into a folder outside the vault, an outline of the user's messages, a list of facts (files written, calls that failed, pages fetched, questions asked) and the conversation in parts of about 12,000 characters: every message of the user, every reply, one line per tool call.

1. Export: `python3 .vault/session_export.py --export --tool <claude|codex|gemini> --match "<words of the user's latest message>" --vault .` Without a vault, run the copy in this plugin's `scripts/` and leave `--vault` out. Check the last user message it prints.
2. Say how large it is. Ask once only when it is large (from a date, or without tool lines) or when there is no vault (where the docs go).
3. Read the parts in order. After each, write what is worth keeping under `## Part <number>` in the export's `notes.md`. That file carries the work across a compaction; `--status <folder>` names the next part.
4. When all parts have notes, sort them: the last word wins, group by topic, add to docs the vault already has.
5. Write the docs as in "When saving", with `HISTORY.md` rows dated by the day things were said, then sync.
6. `--done <folder> --vault .` records how far the session was captured, so the next capture starts after it. `--clean <folder>` removes the export.

Full steps: [capture.md](references/capture.md).

## Tidying after hand edits

The user can write straight into docs, rename them, move them between folders, delete them or make new folders, with no thought for the index. `vault_tidy.py` finds what changed since the index was last in line: it knows each doc from the fingerprints of the last sync and from the doc table rows, so a renamed or moved doc is followed instead of being taken for one doc removed and one new.

- `python3 .vault/vault_tidy.py .` shows the plan and changes nothing.
- `python3 .vault/vault_tidy.py . --apply` does the part that needs no judgement: links and doc table rows follow renamed and moved docs and renamed folders, new docs get a row in their folder's doc table, a new top folder gets a `CONTEXT.md`, a new subfolder is named in the guide above, and rows of removed docs go. Then it syncs and prints what is left.
- What is left needs a reader, and that is you: write header lines for docs that have none, review the summary of docs edited by hand, move a doc left at the top level into a folder (`--move "<doc>" "<folder>/"`, the script names the folder whose guide shares the most words), add a new folder to the index, and settle links to removed docs. The steps are in the vault's `RULES.md`.

`tidy` in `vault.json` sets what the hooks do when they find such changes at session start (or at the first answer in Gemini CLI):

- `ask` (default): after answering the request, tell the user what changed and ask once whether to tidy. Each state of the vault is brought up once, so a user who said no is not asked again until something else changes.
- `auto`: run `--apply` before answering, finish what is left after answering, and say in a line or two what was tidied. A doc at the top level is moved only when one folder clearly fits; otherwise ask.
- `off`: the hooks say nothing. Tidy only when the user asks.

A doc that already sits in a folder is never moved by a tidy. The script changes no doc text apart from link targets.

A vault set up before this existed has no `.vault/vault_tidy.py`. When the user asks to tidy there, show them the change first, then copy this plugin's `scripts/check_vault.py`, `scripts/vault_sync.py` and `scripts/vault_tidy.py` into `.vault/` and replace the "Docs the user made" section of the vault's `RULES.md` with "Tidying after hand edits" from [templates/RULES.md](templates/RULES.md).

## To-do list

With `todo` set in `vault.json` (usually `TODO.md`), keep the user's to-do list as in the vault's `RULES.md`: one checkbox line per thing the user has to do, verb first, under `Now`, `Next` or `Later`. Add items without asking when the user mentions something they still have to do or when you leave them a step to do by hand. Check an item when they say it is done; sync moves checked items to `Done`. Never delete items. The session start hook tells you how many are open.

## Version history

`versioning` in `vault.json`:

- `git`: the stop hook commits the docs written in an answer and the guide files sync updates, once the check has no errors for them. The message is `notes: <first new HISTORY.md row>` and lists the files. It never pushes and never commits files the user changed by hand, except the docs a tidy settled (new, moved and removed docs), which go into the commit made after that tidy. If a commit fails (no repository, no git user name, a merge in progress), the user is told once. In tools without hooks run `python3 .vault/vault_commit.py .` after saving.
- `obsidian`: Obsidian's File recovery keeps snapshots. You cannot read them; for an old version give the user the steps in `RULES.md`.
- `off`: no version history apart from `HISTORY.md`.

## Saved answers

`ANSWERS.md` holds questions that come back, each with a short answer and links to the docs it rests on.

- The prompt hook matches each new question against it. A close match is handed to you with a note on whether its sources changed since the row was written.
- When the read log shows the same question for the third time, the hook asks you to add a row after answering. `vault report` lists such questions too.
- A row whose sources changed gets `NEEDS REVIEW:` in front of its answer at the next sync. Reread the sources, then rewrite the answer or remove the mark. Either counts as a review.
- Keep answers short and true to the sources. If an answer needs more than two sentences, it belongs in a doc, and the row links to it.

## Out of date summaries

`vault_sync.py` keeps a fingerprint of each doc's body, summary and date in `.vault/state.json`. When the body changes and the summary and date stay the same, the summary may no longer be true:

- the doc table shows `NEEDS REVIEW:` in front of its summary,
- the check warns `stale summary`,
- the stop hook sends you back when you were the one who edited the body.

Reread the doc, fix Summary and Status if they no longer hold, and set Updated to today. Changing the summary or the date counts as a review, and the next sync clears the mark.

## Graph view links

With `"graph": "tree"` or `"mesh"` in `vault.json`, sync keeps a short links block at the end of each doc, between `<!-- vault-links -->` and `<!-- /vault-links -->`. Do not edit inside it; sync rewrites it.

- `tree`: one `Up:` link from each doc to its folder guide, and from each guide to the guide above or the index. Obsidian's graph view shows a tree rooted at the index.
- `mesh`: the same plus up to five `Related:` links: docs whose title the doc mentions, docs read together for the same question at least twice (needs the read log), and docs cited by the same saved answer.
- `off`: no block. Blocks made earlier are removed at the next sync.

## Fixing the index from the report

With `trace` true, the hooks log the docs read and the searches for each question. The report reads that log. Without a log it says so.

1. Run `python3 .vault/vault_report.py .` and show the summary at the top as it is (share found through the index, characters read per question, weekly table).
2. Go through "Questions that fell back to searching". Check from the doc header that the doc found still answers the question.
   - The index does not reach the doc: add a row to the index's task table, in the words the user asked.
   - The index reaches it, yet it searched: add a row in the words of the question. If the doc's summary does not answer the question, ask whether to rewrite it.
   - No doc found: the vault does not cover it. Ask only whether something should have been saved.
3. Go through "Asked 3 times or more, no saved answer": draft a row for `ANSWERS.md` for each.
4. Show all rows to add or change at once, and change them after the user agrees.
5. Ask about "Split candidates". Only mention "Docs never read": do not move or delete a doc because nobody read it.
6. Add a row to `HISTORY.md` and run `python3 .vault/vault_sync.py .`.

## What the hooks do

Installed as a plugin in Claude Code and Codex, or as an extension in Gemini CLI, the hooks come with it. In a folder without `vault.json` they do nothing.

| When | What | Claude Code | Codex | Gemini CLI |
|---|---|---|---|---|
| A session opens or resumes | States the reading order and the auto save setting. Says what was changed by hand since the index was last in line, and has it tidied as `tidy` says (ask, auto, off). Names summaries marked for review. Once after setup, has the AI ask whether the Obsidian plugins were turned on | SessionStart | SessionStart | none (`GEMINI.md` loads `AGENTS.md`) |
| A question arrives | Hands over a matching saved answer and whether its sources changed. With the read log on, names the docs that answered the same question before, and asks for a saved answer the third time | UserPromptSubmit | UserPromptSubmit | BeforeAgent |
| Right after a file in the vault is written | Reports broken links in that doc | PostToolUse | PostToolUse | AfterTool |
| Right after the vault is read or searched | With the read log on, logs the docs read, their size and the search words | PostToolUse | PostToolUse | AfterTool |
| An answer ends | Has check errors in the docs written this turn fixed. With `versioning` git, commits what was written. Sends back a doc whose body you changed without reviewing its summary. A new doc no tool wrote is handled as `tidy` says. With auto save on, every `save_every` turns has the conversation checked against the save table | Stop | Stop | AfterAgent |
| Just before and after compaction | Asks for an 'Unsaved' list in the summary, then has it saved (auto save on) | PreCompact, SessionStart | none | none |

The read log is written when an answer ends. Codex reads docs through shell commands, so the docs read are taken from the `.md` paths in the command. A read without a path (such as `cat *.md`) is not seen.

Codex and Gemini CLI have no save around compaction; only the save every N turns runs. Gemini CLI has no session start hook, so docs changed by hand are looked for when the first answer ends.

In a tool without these hooks only the rules in `AGENTS.md` and `RULES.md` apply. Save when the user says `save this`, and run `python3 .vault/vault_sync.py .` yourself after writing.

## What it never does

- Send anything out of this computer. The hooks and scripts run locally. The only download is the Obsidian plugin install, when the user picks plugins.
- Read session files unless the user asks for a capture. The export goes into a folder outside the vault (`~/.cache/notes-into-orbit/capture/`) and is removed when the capture is done. Strings that look like keys, tokens or passwords are replaced with `[hidden]` in it.
- Keep doc text or answers in the read log. It keeps the first 120 characters of the question, the paths and sizes of docs read, and search words, in a folder outside the vault (`~/.cache/notes-into-orbit/traces/`), and only in vaults with `trace` true.
- Delete docs. Move a doc the user made without asking, except with `tidy` set to `auto`, and then only a doc left at the top level that clearly fits one folder. Reorganizing asks first whether to back up the whole folder.
- Push to a remote, or commit files the user changed by hand, apart from the docs a tidy settled.
- Change vault files from a hook. Doc tables, recent changes, review marks, graph links and the Done section of the to-do list change only when `vault_sync.py` or `vault_tidy.py` runs. The only thing a hook writes is a git commit, with `versioning` git.
- Save secrets or personal data.
- Rewrite what the user wrote without asking. When adding to their doc, say where.
