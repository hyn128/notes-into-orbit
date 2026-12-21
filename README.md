<p align="right">English | <a href="README.ko.md">한국어</a></p>

<div align="center">

<img src="assets/header.svg" width="100%" alt="A pixel note mascot sends a small note up into orbit, where INDEX, HISTORY, TODO and ANSWERS ride a turning ring">

<h1>notes-into-orbit</h1>

<p>A skill that keeps the docs folder you write with AI easy to find and read, for both people and AI.<br>It works the same way in Claude Code, Codex and Gemini CLI.</p>

<p><a href="#install">Install</a> | <a href="#what-can-it-do">What it does</a> | <a href="#who-is-it-for">Who it is for</a> | <a href="#features-in-detail">Features</a> | <a href="#results">Results</a> | <a href="#how-it-works">How it works</a> | <a href="#faq">FAQ</a> | <a href="#license-and-contributing">Contributing</a></p>

</div>

## Install

All you need is `python3`. There are no packages or servers to install. Run the commands for the tool you use.

Claude Code (in the chat)

```bash
/plugin marketplace add hyn128/notes-into-orbit
```

```bash
/plugin install notes-into-orbit@notes-into-orbit
```

Codex

```bash
codex plugin marketplace add hyn128/notes-into-orbit
```

```bash
codex plugin add notes-into-orbit@notes-into-orbit
```

Gemini CLI

```bash
gemini extensions install https://github.com/hyn128/notes-into-orbit
```

In Codex, open `/hooks` after installing and allow the four hooks.

In Gemini CLI, setup writes the hooks into the docs folder (`.gemini/settings.json`). Gemini CLI asks before it runs them the first time.

Then open the AI in your docs folder and say `set up the vault`. It is fine if you have no docs folder yet.

## What can it do?

![A question is answered from two lines, and the decision, error and to-do from the chat go to the docs they belong in](assets/hero.en.svg)

| Feature | What it does |
|---|---|
| Reads only what it needs | Follows the index and folder guides to the right doc and the right lines. It does not read the whole folder |
| Saves conversations | Puts decisions, fixed errors, answers worth keeping and images from the chat into the right docs |
| Turns a session into docs | Reads a long chat you already had from the start, including what came before compaction, and turns it into docs |
| Flags stale records | Marks a summary when its doc changed but the summary did not. Also catches broken links and docs missing from the index |
| Tidies hand edits | Write, move or delete docs without thinking about the index. The next session fixes the index and links |
| Saved answers | Answers frequent questions from a saved answer instead of reading the folder again |
| To-do list | Keeps the things you need to do in `TODO.md`, as checkboxes grouped by priority |
| Version history | Commits to git on every save, or uses Obsidian File recovery. Can be turned off |
| Several AIs together | Claude Code, Codex and Gemini CLI use the same folder with the same rules |

## Who is it for?

![Six cases this skill fits, each with what you would say](assets/who.en.svg)

<details>
<summary>You have trouble finding what you discussed with AI</summary>

When decisions and fixes live only in the chat, they are lost when the session ends or the chat gets compacted.

- With auto save on, it picks what to keep every few turns and writes it to docs. To save right away, say `save this`.
- If you already have a long chat, say `capture this session`. It reads the chat file your tool keeps on your computer from the start, so the early part the AI forgot after compaction goes in too.
- Later, just ask. "How many days did we decide to keep backups?"

</details>

<details>
<summary>Your docs folder got messy and you want to reorganize it</summary>

- Say `reorganize the vault`. It first shows the new structure and the list of moves.
- When you confirm, it asks whether to back up the whole folder, then moves one folder at a time and fixes links. It deletes nothing; unused docs go to an archive folder.
- You can also keep the structure as it is and only add the index.

</details>

<details>
<summary>You switch between AIs and keep working on the same topic</summary>

- All three tools read the same `AGENTS.md`. What you decided in Codex, Claude Code picks up from the index.
- Recent changes are collected in `RECENT.md`, so a new session catches up quickly.

</details>

<details>
<summary>You shape ideas and keep revising docs</summary>

- When a decision changes, `HISTORY.md` keeps the old decision and why it changed.
- When a doc's body changes but its summary does not, a `NEEDS REVIEW:` mark is added, so the AI does not answer from an outdated summary.
- Even if you edit and move docs yourself, the next session fixes the index.

</details>

<details>
<summary>You want to record why things were decided in a code project</summary>

- Keep a folder such as `notes/` inside the project. Its folders follow the parts of that project.
- Errors and fixes go into the topic folder's `Troubleshooting.md` as symptom, cause and fix.
- With git versioning on, it commits on every save. It does not push.

</details>

<details>
<summary>You study and ask the same questions again</summary>

- When the same question comes up a third time, it offers to save a short answer and its source docs in `ANSWERS.md`. From then on it answers without reading the folder again.
- When a source doc changes, the saved answer is marked too.

</details>

It is not a good fit for these cases.

- It does not catch docs that are wrong or contradict each other. It only catches summaries that no longer match their doc.
- It uses no embeddings or search server. It finds by matching words, so it is weaker when a question uses different words for the same thing.

## Features in detail

![The five main features: find, save, flag, tidy and capture](assets/features.en.svg)

### First setup

When you say `set up the vault`, it looks at the folder first and only asks what it cannot work out: what the folder is for, folder structure, how often to auto save, the to-do list, version history, which images to keep. It first shows all of them in one table with the recommended choices, then asks one at a time, skipping what an earlier answer settles. "The rest as recommended" ends the questions at any point. It shows the files it will make and writes them after you confirm. It never overwrites existing files.

For a new folder, the recommended layout fits the folders to the project. The AI looks at the project's code folders and existing docs and proposes folders for its own parts, such as `Design/`, `Operations/` and `Troubleshooting/`. If one folder will hold several projects or subjects, pick the by-topic layout instead.

If the folder already has docs, it first asks how to bring them in.

| Choice | What it does |
|---|---|
| Keep the structure, add an index (recommended) | Moves and edits nothing. Only adds the index and folder guides |
| Keep the structure, add headers over time | Same as above, and adds a summary header the next time the AI edits a doc |
| Reorganize | Shows a new structure, asks whether to back up, then moves one folder at a time and fixes links |

If you already have a chat with AI, you can start with `capture this session` instead of setup. It asks only where to put the docs, sets up the rest with defaults, then turns that chat into docs from the start. Say `set up the vault` later to pick the settings again.

![The four folder layouts at setup, each picked in turn with its folder tree](assets/init.en.svg)

### What to say when

The phrases in the table are examples. Any words that say what you want will do.

| When | Say | What it does |
|---|---|---|
| First use | `set up the vault` | Looks at the folder and asks for settings |
| You want to keep this chat | `save this` | Picks what to keep from the chat and writes it to docs |
| Changing auto save | `auto save on`, `auto save off`, `every 3 turns` | Sets how many turns between saves |
| Moving a long chat over in full | `capture this session` | Reads it from the start, including what came before compaction, and writes docs |
| Looking something up | Just ask | Searches saved answers, ranked search, then the index, and tells you which docs it read |
| After editing docs by hand | `tidy the vault` | Follows moved or renamed docs and fixes the index and links |
| Seeing what is left | `what is left to do` | Shows the to-dos in `TODO.md` by priority |
| Going back to an old version | `restore <doc>` | Picks a version from git history and restores it |
| Reorganizing the folder | `reorganize the vault` | Shows a new structure and moves things step by step |
| Checking | `check the vault` | Syncs doc tables, recent changes and marks, and lists what is left |
| Seeing how well the AI finds things | `vault report` | Collects what was read for each question and shows where the index needs fixing |

### What does it save?

These are the defaults written to `RULES.md` at setup. You can change them per folder.

| From the chat | Saved | Where |
|---|---|---|
| Decisions | Saved without asking | `HISTORY.md` with date, decision, reason, rejected options. Related docs are updated too |
| Changed decisions | Only the new decision as current content | The old decision goes in the rejected options of a new `HISTORY.md` row |
| Errors and fixes | Saved even when fixed | The topic folder's `Troubleshooting.md` |
| Questions and answers worth keeping | Saved | In the topic doc. Also in `ANSWERS.md` if asked often |
| References | Saved | In the doc that used them, with the address and the date checked |
| Things you need to do | Saved without asking | `TODO.md` |
| Greetings, small talk | Not saved | |
| Secrets, personal data | Never saved | Replaced with `<secret>` |
| Anything the rules cannot decide | Not saved, asks once | The answer is added to the table as a row |

Images are kept when they belong to a saved record or are hard to put into words (diagrams, settings screens, hand drawings, graphs). When unsure, it asks once.

## Results

![Bars comparing tokens read per question and items saved](assets/effect.en.svg)

How much was read per question when answering 10 unseen questions in a real project folder with 470 docs.

| How it searches | Tokens read (average) | Correct |
|---|---|---|
| Search and listing only | 6,745 | 9/10 |
| Index first | 4,530 | 10/10 |
| notes-into-orbit | 2,406 | 10/10 |

How many items were saved in test chats, with and without the save table.

| | With save table | Without |
|---|---|---|
| Of 54 items that should be saved | 54 | 46 |
| Of 30 items that should not be saved | 0 | 0 |

Measurement conditions: test runs with Claude Sonnet and Haiku. Codex and Gemini models were not measured.

## How it works

![Each kind of question takes one path: saved answer, ranked search, index or recent changes](assets/how.en.svg)

Eight files sit at the top of the folder.

| File | Contents |
|---|---|
| `AGENTS.md` | The order the AI searches in. Read every session, so it stays short |
| `RULES.md` | Writing rules, the save table, image rules. Read only when writing docs |
| `INDEX.md` | A table that links what you want to do to the folder to look in |
| `RECENT.md` | Recent changes |
| `HISTORY.md` | Decisions and changes, one row each |
| `ANSWERS.md` | Frequent questions with short answers and source docs |
| `TODO.md` | Your to-dos |
| `vault.json` | Settings |

Each folder has a `CONTEXT.md` with a doc table: one row per doc with its summary and status. The summary is copied from the header line at the top of each doc.

```markdown
| Doc | Summary | Status |
|---|---|---|
| [Backup plan](Backup%20plan.md) | Nightly restic to S3, kept 30 days. | decided |
| [Restore test](Restore%20test.md) | NEEDS REVIEW: Restore takes 12 minutes. | in progress |
```

The AI searches in this order.

1. If the question was asked before, it answers from the saved answer in `ANSWERS.md`.
2. For specific facts such as numbers, names and dates, ranked search finds the matching lines and only the lines around them are read.
3. For broad questions, it finds the folder in `INDEX.md` and opens a doc only when the summaries in that folder's `CONTEXT.md` are not enough.
4. For recent events, it looks at `RECENT.md`.

People take the same path as step 3 by following the links in `INDEX.md` in an editor such as Obsidian.

Hooks run when a session opens, when a question comes in, right after a doc is written and when an answer ends. They catch what to save and check the docs that were written. The `python3 .vault/vault_sync.py .` script keeps doc tables and marks in sync.

## FAQ

### Do I need Obsidian?

![The same markdown files open as text in any editor and as a graph in Obsidian](assets/obsidian.en.svg)

No. The skill makes only markdown files and links, so any editor can open them. Obsidian helps in these ways.

- Follow links from `INDEX.md` to find docs along the same path the AI takes.
- If you pick graph links at setup, a short block of links goes at the end of each doc, so docs show up connected in graph view.
- If you pick them at setup, the Excalidraw, VSCode Editor, Show Hidden Files and Note Width Changer plugins are put in place ahead of time. You turn them on once in Obsidian yourself.

### How is it different from similar tools?

| Name | What it does | Difference |
|---|---|---|
| Claude Code auto memory | Writes notes on its own | Notes only Claude sees, not docs a person finds through an index |
| claude-obsidian | Saves when asked | Keeps only metadata for images |
| obsidian-wiki | Saves when the user or a skill decides | Only suggests saving at the end of a session |
| basic-memory | Saves when a tool is called | No index doc; finds by search |
| obsidian-second-brain | Loads notes in stages | No check for whether summaries still match the doc |

None of these READMEs describes marking a summary or saved answer when its source doc changes, or measuring how much is read per question in your own folder.

### Do my docs leave my computer?

The skill sends your docs nowhere. The scripts run on your computer, and the read log and the temporary files made when capturing a chat stay on your computer in `~/.cache/notes-into-orbit/`. Git versioning does not push. Docs the AI tool reads are sent to the model that tool uses.

### Will it break a folder I already use?

By default it moves and edits nothing; it only adds the index and folder guides. It does not overwrite existing files. If you pick reorganize, it first asks whether to back up, and it moves docs to an archive folder instead of deleting them.

### Does the AI edit docs without asking?

Things the save table marks "saved without asking", such as decisions, fixed errors and to-dos, are written without asking. Before tidying docs you made or moved yourself, it asks once, unless you picked tidying without asking at setup. The save table is in `RULES.md`, so you can edit it.

### Does it work the same in all three tools?

The rules for finding and saving are the same. Codex and Gemini CLI have no hooks that run around compaction, so auto save right before compaction works only in Claude Code. In those two tools, `capture this session` can still bring over what came before compaction.

### Which languages does it support?

There is no fixed language. Docs and what you say to the AI can be in any language; only file names such as `INDEX.md` stay in English. Table column names and marks can be changed in `vault.json`. The languages tested are Korean and English.

### How do I stop using it?

To stop only auto save, say `auto save off`. If you remove the plugin, the folder keeps only markdown files and links, so it still reads fine. The `.vault/` folder holds scripts and state files and can be deleted.

## License and contributing

![Open an issue, make the fix, run the checks, send a pull request, and it gets merged](assets/contribute.en.svg)

MIT license. Bugs and ideas are welcome as GitHub issues, and fixes as pull requests. What to include in a report and how to make and check a change are in [CONTRIBUTING.md](CONTRIBUTING.md).
