# Setup (set up the vault)

Run this when the user asks to set up the vault, or when the working folder has no `vault.json`. Once per vault. The answers fit the vault to its user; say that they can change them later in `AGENTS.md` and `vault.json`.

When there is no vault and the user asked for something else (to save, or to capture a session), use "Quick setup" at the end of this page instead of sections 2 and 3. On a vault made that way, `set up the vault` goes through the questions of section 2 with the current values marked, and applies what the user changes.

## 1. Look first (without asking)

- What the folder holds: top-level folders and file names, the number of `.md` files. Do not read the docs.
- Whether `AGENTS.md`, `CLAUDE.md` or `GEMINI.md` exist. If so, read them; you will only add sections.
- Whether files already work as an index or folder guide (`INDEX.md`, `index.md`, `README.md` per folder, `CONTEXT.md`). If so, keep their names.
- Whether there is a `.obsidian/` folder. Obsidian is not required.
- Whether the folder is in a git repository (`git rev-parse --show-toplevel`), whether `git` is installed, and whether `.obsidian/plugins/obsidian-git/` exists (the Obsidian Git plugin, which commits by itself).
- Whether docs already have header lines (a date, a status, a one-line summary) under other names, for example `기준일`, `상태`, `결론`. If so, keep those names.

The folder is **new** when it has no `.md` files apart from rule docs, else it is **existing**.

## 2. Ask with choices

Do not ask what you can find out yourself. Then:

1. Show one table of the questions that apply to this folder (leave out rows whose condition does not hold): question, choices, recommended. It tells the user how many things there are to decide. Decide nothing in this step.
2. Ask one question at a time, in table order. Later questions depend on earlier answers, so never ask two at once. With a tool that shows choices, put each question in its own call, with the recommended choice marked and the line of each choice from the notes below. Without one, ask in a message with numbered choices and their lines, and let the user answer with a number.
3. Each question also offers "the rest as recommended". If the user picks it, stop asking and use the recommended values for the rows left.
4. Skip a question an earlier answer makes moot: no turn count when auto save is off, no graph view links or plugins when Obsidian is not used. Skip "What is this vault for" when the folder or the conversation already makes it clear, and say what you took it to be.

| Question | Choices | Recommended |
|---|---|---|
| (existing folder) How to bring it in | 1. keep the layout, add the index on top. 2. keep the layout, add the index, and add header lines to each doc the first time it is edited. 3. reorganize the layout (see [adopt.md](adopt.md)) | 1 |
| What is this vault for | study notes, project docs, work notes, other (type it) | none |
| (new folder) Folder layout | fit to this project, by topic, numbered topics (`01 Name`), PARA | fit to this project when the vault is for one project (purpose is project docs, or the vault sits inside a project); else by topic |
| Auto save | on, off | on |
| (on) Check every how many turns | 3, 5, 10 | 5 |
| Read log | on, off | on |
| Saved answers (`ANSWERS.md`) | on, off | on |
| To-do list (`TODO.md`) | on, off | on |
| Docs you change by hand | ask before tidying, tidy without asking, only when asked | ask before tidying |
| Version history | git, Obsidian file recovery (Obsidian found, or the user uses it), off | git if the folder is already a git repository; else Obsidian file recovery if Obsidian is used; else off |
| (Obsidian found, or the user uses it) Graph view links | tree, mesh, off | tree |
| (Obsidian found, or the user uses it) Obsidian plugins to install | any of the four below, or none (pick any) | none |
| Save without asking | decisions, errors and fixes, questions worth asking again, references (pick any) | all |
| Images | by the image rules, save all, save none | by the image rules |
| Language and tone of docs | the language of this conversation, other (type it) | the language of this conversation |

What each choice changes, to show with it:

Folder layout:
- fit to this project: the vault holds one project. Look at that project first (its README, top-level folders, existing docs and what this conversation is about) and propose up to about eight top-level folders named after its own parts, such as `Design/`, `Operations/`, `Troubleshooting/` or one folder per component. Show the list and create the folders only after the user confirms. Do not make a folder per project.
- by topic: one folder per subject. Use it when one vault holds several projects or subjects; each project then gets its own folder.
- numbered topics: as by topic, with `01 Name` folders kept in a set order.
- PARA: `Projects/`, `Areas/`, `Resources/`, `Archive/`.

How to bring in an existing folder:
- 1: nothing moves and no doc is edited. `INDEX.md`, `HISTORY.md` and a `CONTEXT.md` per folder are added, and each doc table lists the docs already there. Summary cells stay empty until docs get header lines.
- 2: as 1. Whenever the AI edits a doc that has no header lines, it adds them. Summaries fill in over time.
- 3: the AI proposes a new layout, shows every move before making it, asks whether to back up the whole folder first, and moves docs in small steps with links fixed. Takes longest. See [adopt.md](adopt.md).

Auto save:
- on: every N turns the AI goes over the conversation with the save table and saves without asking. In Claude Code it also saves around compaction. Each saved doc is named in one line. Uses more tokens.
- off: saves only when the user says `save this`. Docs written are still checked.

Read log:
- on: for each question the AI logs the vault docs read and their size, search words and the first 120 characters of the question, in a folder outside the vault on this computer. No doc text and no answers. `vault report` uses it to show where the index fails, and repeated questions are spotted.
- off: nothing is logged. No `vault report`, and repeated questions are matched only against `ANSWERS.md`.

Saved answers:
- on: questions that come back are kept in `ANSWERS.md` with the docs they rest on. A matching question is answered from the row without reading the vault, unless its sources changed.
- off: no `ANSWERS.md`.

To-do list:
- on: what the user still has to do (steps left to them, things they mention) goes into `TODO.md` as one checkbox line each, under Now, Next or Later. Checked items move to Done at the next sync.
- off: no `TODO.md`.

Docs you change by hand:
- ask before tidying: when you wrote, renamed, moved or deleted docs yourself, the next session says what changed and asks once whether to tidy: list the new docs, follow the moved ones, fix the links.
- tidy without asking: the next session does it and says what it did. A doc left at the top level is moved into a folder only when one clearly fits. The AI reads the docs you edited to bring their summaries up to date, which uses tokens.
- only when asked: nothing is said. Say `tidy the vault` when you want it.

Version history:
- git: after each answer that saved something, the docs it wrote are committed with the new `HISTORY.md` row as the message. Nothing is pushed. Changes the user makes by hand are left for them to commit, except the docs a tidy settles, which are committed with that tidy. If the folder is not a git repository yet, `git init` runs at setup. If the Obsidian Git plugin is there, say it also commits, and recommend off here to avoid two kinds of commits.
- Obsidian file recovery: Obsidian keeps snapshots of each note (by default at least 5 minutes apart, kept 7 days, outside the vault) and restores them from Settings > File recovery. No git. Snapshots exist only while Obsidian is in use, and AI cannot read them.
- off: only `HISTORY.md` records what changed.

Graph view links:
- tree: each doc links up to its folder guide, each guide up to the guide above or the index. The graph view shows one tree from the index. Clean, but does not show how topics relate across folders.
- mesh: the tree plus up to five links to related docs (titles mentioned, docs read together, docs cited by the same saved answer). Shows cross-folder links; busier.
- off: no links added. The graph shows only links people wrote.
The links sit in a block at the end of each doc, between `<!-- vault-links -->` and `<!-- /vault-links -->`. Switching to off removes them.

Obsidian plugins (show each with its line, from `python3 <plugin>/scripts/obsidian_plugins.py list`):
- Excalidraw: draw and edit Excalidraw diagrams inside Obsidian and save them in the vault.
- VSCode Editor: open and edit files Obsidian does not open by itself (code, config), chosen by file extension.
- Show Hidden Files: show hidden folders and files, such as `.vault/`, in the file list. Desktop only. Not reviewed by Obsidian staff yet.
- Note Width Changer: set the width of the note text with a slider. Not reviewed by Obsidian staff yet.
Say that they are downloaded from each plugin's own GitHub release, and that Obsidian keeps them off until the user turns them on once.

## 3. Show before writing

Show the files and their content, and write them after the user agrees. Never overwrite a file that exists.

1. `vault.json` from [templates/vault.json](../templates/vault.json): `auto_save`, `save_every`, `trace`, `graph`, `versioning` (`"git"`, `"obsidian"` or `"off"`), `tidy` (`"ask"`, `"auto"` or `"off"`) from the answers. `answers` is `"ANSWERS.md"` or `null`; `todo` is `"TODO.md"` or `null`. If index, guide or changelog files already exist under other names, set `index`, `folder_doc`, `changelog` to them. If docs already use other header names, set `header_keys`, `date_keys`, `summary_key`, `table_keys` to those names. For docs in another language, also set `recent_heading`, `stale_mark` and `todo_sections` in that language (keep the file names `RECENT.md`, `TODO.md` in English) (for example `"최근 바뀐 것"`, `"확인 필요: "` and `["지금", "다음", "나중", "완료"]`), and use the same section names in `TODO.md`.
2. `AGENTS.md` from [templates/AGENTS.md](../templates/AGENTS.md) (how to find things, kept short because tools load it every session) and `RULES.md` from [templates/RULES.md](../templates/RULES.md) (writing rules, save table, image rules, to-do list, version history; read only before writing), with each `<...>` filled in. In `RULES.md`, keep only the Version history paragraph for the chosen setting. Without a to-do list, remove its section and save table row. Turn rows the user does not want saved into "Do not save". If `AGENTS.md` exists, append only the missing sections. With choice 2 for an existing folder, keep the line on adding header lines when editing; otherwise remove it.
3. `CLAUDE.md`, `GEMINI.md`: if missing, make each with the single line `@AGENTS.md`; if present, add that line. Claude Code and Gemini CLI load `AGENTS.md` through it. Codex reads `AGENTS.md` directly.
4. `INDEX.md`, `RECENT.md`, `HISTORY.md`, `ANSWERS.md` (if on), `TODO.md` (if on), a `CONTEXT.md` in each folder, from [templates](../templates/). In folders that already have docs, read only titles and first lines, and add a link row per doc. Leave Summary and Status empty; sync fills them from header lines. Leave no `<...>` placeholder rows.
5. `.vault/check_vault.py`, `.vault/vault_sync.py`, `.vault/vault_tidy.py`, `.vault/vault_report.py`, `.vault/vault_commit.py`, `.vault/vault_find.py`, `.vault/session_export.py`, `.vault/vault_hooks.py`: copy from this plugin's `scripts/` (two folders above this skill's `SKILL.md`), so that sync, the check, the tidy, the ranked search and the session capture also run in tools without hooks.
   `.gemini/settings.json` from [templates/gemini-settings.json](../templates/gemini-settings.json): Gemini CLI runs the hooks from it, with the copy in `.vault/`. If the file exists, add only its `hooks` entries. Gemini CLI asks once to allow them the first time it opens the folder.
6. Obsidian plugins the user picked: run `python3 <plugin>/scripts/obsidian_plugins.py install . <id> ...` (ids from `list`). It downloads them into `.obsidian/plugins/`, turns them on in `.obsidian/community-plugins.json`, records them in `vault.json` under `obsidian_plugins`, and keeps plugin folders that already exist. Keep the "Left for you" lines it prints for the end.
7. Version history:
   - git: if the folder is not in a git repository, run `git init` (the user chose it). If `.obsidian/` exists, add `.obsidian/workspace.json` and `.obsidian/workspace-mobile.json` to `.gitignore` (they change every time Obsidian opens). Then commit the files this setup wrote: `python3 .vault/vault_commit.py . <the files>`. If git has no user name or email, say so and give the two `git config` commands; do not set them yourself.
   - Obsidian file recovery: run `python3 <plugin>/scripts/obsidian_plugins.py file-recovery .`, which turns the core plugin on in `.obsidian/core-plugins.json` when that file exists.

For an existing folder, also:
- Docs without header lines cannot fill the Summary column. With choice 1, ask once whether to add header lines now to all docs; if not, set `table_keys` to `[]`.
- If a doc table already exists with other column names, ask before adding Summary and Status columns.
- With choice 3, stop here and follow [adopt.md](adopt.md) before step 4.

## 4. Check

Run `python3 .vault/vault_sync.py .`. A new vault must have 0 errors. For an existing folder with many docs, give the number of errors and ask whether to fix them now or as docs get edited. The hooks only ask to fix errors related to docs written in the conversation, so leftover errors do not get in the way.

## 5. When done

Say briefly:

- Whether auto save is on, and every how many turns. To change: `auto save off`, `every 3 turns`.
- To save now: `save this`.
- Whether the to-do list is on, and that checking an item off moves it to Done at the next sync.
- Which version history is on: git (commits after each save, never pushes), Obsidian file recovery (how to restore), or off.
- Whether the read log is on. Once it fills, `vault report` shows how often the index led to the doc and what to fix. To stop: `read log off`.
- Which graph view links are on. To change: `graph view tree`, `graph view mesh`, `graph view off`.
- To find things: open `INDEX.md`, or ask. Each folder's `CONTEXT.md` has one summary line per doc.
- They can write, rename, move and delete docs by hand without touching the index. The next session tidies as chosen (asks first, does it, or waits for `tidy the vault`). To change: `tidy auto`, `tidy ask`, `tidy off`.
- To change what gets saved, edit the save table in `RULES.md`.
- To turn a whole session into docs, also one from before the last compaction: `capture this session`.

If Obsidian plugins were installed, end with the "Left for you" lines the install script printed, as their own block, so they are not lost among the other lines. The next session start asks once whether the plugins were turned on.

## Quick setup

For a user who has no vault and asked to save or to capture a session. They want the result, so ask one question and take the recommended values for the rest.

1. Ask where the docs go, with choices, and name the files that will be made (`vault.json`, `AGENTS.md`, `RULES.md`, `INDEX.md`, `RECENT.md`, `HISTORY.md`, `ANSWERS.md`, `TODO.md`, a `CONTEXT.md` per folder, `.vault/`, `.gemini/settings.json`):
   - a new `notes/` folder in the working folder (recommended when the working folder holds code or other files),
   - the working folder itself (recommended when it is empty or holds only notes),
   - another path the user types,
   - a vault they already have elsewhere (then there is nothing to set up: use it).
2. Look at the chosen folder as in section 1. If it already holds docs, bring it in with choice 1: nothing moves and no doc is edited.
3. Do not ask the questions of section 2. Use: the purpose and the first topic folders from the conversation (for a `notes/` folder inside a project, folders named after that project's own parts, as in "fit to this project"), auto save on every 5 turns, read log on, saved answers on, to-do list on, `tidy` ask, save table and image rules as in the template, docs in the language of the conversation. Version history off, whatever the folder is: a quick setup never runs `git init` and never commits. Graph view links `tree` when the folder has `.obsidian/`, else off. No Obsidian plugins.
4. Write the files as in section 3, steps 1 to 5, without showing each file first: the user agreed to the list in step 1. Never overwrite a file that exists. `CLAUDE.md` and `GEMINI.md` are made only when the vault is the working folder itself.
5. When the vault is a subfolder of the working folder and the working folder has an `AGENTS.md`, `CLAUDE.md` or `GEMINI.md`, ask once whether to add one line to it: `Notes for this project are in notes/. To find or save something there, follow notes/AGENTS.md.` Without that line a later session does not know the notes exist.
6. Run `python3 <vault>/.vault/vault_sync.py <vault>`: 0 errors.
7. Go on with what the user asked for. At the end, add two lines to your report: the vault was set up with default settings and where it is, and `set up the vault` goes through the choices. For a vault in a subfolder, also say that the hooks act only in sessions opened inside it, so in this folder nothing is saved by itself: `capture this session` at the end of a working session saves what is new since the last capture.
