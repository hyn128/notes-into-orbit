# Vault writing rules

Read this before you create, edit, move or save anything in this vault. How to find things is in `AGENTS.md`.

## Writing rules

- Docs go in topic folders. Only `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, `INDEX.md`, `HISTORY.md`, `ANSWERS.md`, `TODO.md` and `vault.json` sit at the top.
- A new doc starts with three header lines under its title: `- Updated: YYYY-MM-DD`, `- Status: …`, `- Summary: one sentence`.
- When you make or move a doc, add a link row to the doc table of that folder's `CONTEXT.md`. The Summary and Status cells may stay empty. When you make a folder, give it a `CONTEXT.md` and add a row to `INDEX.md`.
- Write links as relative markdown links: `[text](../folder/doc.md)`, spaces as `%20`.
- When you change a doc's body, reread its Summary and Status in the same task, fix them if they no longer hold, and set Updated to today. The doc table shows that summary, so an old one gives wrong answers. If you change the body only, the doc is marked `NEEDS REVIEW:` until you do this.
- <Keep this line only for setup choice 2: when you edit a doc that has no header lines, add them.>
- Do not edit by hand: the Summary and Status cells of doc tables, `RECENT.md`, `NEEDS REVIEW:` marks you have not reviewed, and the block between `<!-- vault-links -->` and `<!-- /vault-links -->`. Change the doc headers and `HISTORY.md`; the sync command updates the rest.
- A doc stays under 12,000 characters (`max_doc_chars` in `vault.json`). Past that, split it by topic and leave the summary and links to the parts in the original.
- When the index and the doc tables did not lead to a doc you then found another way, add a row for it to the task table of `INDEX.md`, in the words the user asked, so that the index finds it next time.
- Write each fact in one place and link to it elsewhere. Add to an existing doc rather than make a new one.
- Never delete docs. When something changes, edit the doc and add a row to `HISTORY.md` (add rows only).
- Never write secrets (passwords, tokens, keys) or personal data anywhere. Write `<secret>` instead.
- After writing or editing docs, sync and check: `python3 .vault/vault_sync.py .` It updates doc tables, recent changes, review marks and graph links, then prints the check. Fix errors until there are 0.
- `python3 .vault/vault_report.py .` shows how well the index works (with `trace` true in `vault.json`): questions that had to search, the docs they found, and questions asked three times or more. Before changing `INDEX.md` or `ANSWERS.md` from the report, show the rows and get the user's OK.

## Saved answers

`ANSWERS.md` keeps questions that come back, as `| Question | Answer | Sources |`. The answer is one or two sentences; the sources are links to the docs it rests on. Add a row when a question comes up the third time, or when the user asks. When a source changes, sync puts `NEEDS REVIEW:` in front of the answer: reread the sources, then rewrite the answer or remove the mark.

## To-do list

`TODO.md` is the user's to-do list, read by people first. Keep it short and plain.

- When the user says they still have to do something, or you leave them a step to do by hand, add one line under the right section without asking: `- [ ] <verb first, one short line>`, with a link to the doc it concerns if there is one. No explanations in the list; they go in the doc.
- Sections are priorities: `Now` (today or blocking other work), `Next` (soon), `Later` (no date). If unsure, use `Next`. Move an item when the user says its priority changed.
- When the user says it is done, check it: `- [x]`. The sync moves checked items to `Done`. Never delete items.
- Do not add an item twice. Do not add your own work, only what the user has to do.
- Bring the list up only when it bears on the request, or when the user asks what is left.

## Version history

<Keep the paragraph for the setting chosen at setup and delete the others.>

git: after an answer that wrote vault docs, the stop hook commits those docs and the guide files sync updates, with the new `HISTORY.md` row as the message. Never push. Files the user changed by hand are not committed, except the docs a tidy settled (new, moved and removed docs), which go into the commit of that tidy. In tools without hooks, commit after saving: `python3 .vault/vault_commit.py .`. To see or bring back an older version, use `git log -- <doc>` and `git show <commit>:<doc>`; restore by writing the old text back and committing, never by rewriting history.

Obsidian file recovery: Obsidian keeps snapshots of each note (by default at least 5 minutes apart, kept 7 days, outside the vault). To bring back an older version, the user opens Settings > File recovery > Snapshots > View, picks the note and a snapshot, then Copy or Restore. AI cannot read the snapshots: tell the user these steps.

Off: there is no version history apart from `HISTORY.md`. Before a large edit or a move, say so.

## Capturing a whole session

When the user wants a whole conversation turned into docs (`capture this session`), or what they ask to save lies before a compaction, do not save from memory. Claude Code, Codex and Gemini CLI keep the full conversation in a session file on this computer.

1. `python3 .vault/session_export.py --export --tool <claude|codex|gemini> --match "<words of the user's latest message>" --vault .` writes the conversation in parts into a folder outside the vault and prints the session it took. Check its last user message. `--list` shows other sessions.
2. Read `outline.md`, `facts.md`, then the parts in order. After each part, write what the save table saves under `## Part <number>` in that folder's `notes.md`, with the message number and date. Write no doc until all parts have notes. `--status <folder>` names the next part.
3. Sort the notes: the last word wins, group by topic, add to docs that already exist. Write the docs, with `HISTORY.md` rows in the order things happened, dated by the day they were said, and a last row for the capture itself. Sync.
4. `python3 .vault/session_export.py --done <folder> --vault .`, then `--clean <folder>`. Tell the user what was saved and what could not be recovered (images, results left out, hidden secrets).

Lines marked `[hidden]` in the export were secrets; leave them out.

## Tidying after hand edits

The user may write, rename, move or delete docs by hand, with no thought for the index. `python3 .vault/vault_tidy.py .` shows what changed since the index was last in line, and changes nothing. Tidy when the user asks, or when a hook says so. `tidy` in `vault.json` sets what the hooks do: `ask` (tell the user what changed and ask once), `auto` (tidy without asking and say what you did), `off` (only when the user asks).

1. Run `python3 .vault/vault_tidy.py . --apply`. It follows renamed and moved docs (fixes the links that point at them and moves their doc table row), lists new docs in their folder's doc table, gives a new folder a `CONTEXT.md`, and takes out the rows of docs that are gone. It changes no doc text apart from link targets, and moves or deletes no doc.
2. Do what it prints under "Left for you":
   - A doc at the top level: read its first lines, then move it with `python3 .vault/vault_tidy.py . --move "<doc>" "<folder>/"`. With `ask`, name the folder when you ask. With `auto`, move it when one folder clearly fits, and ask when none does.
   - A doc without header lines: read it and write the three header lines under its title. Change nothing else in it.
   - A doc edited by hand: reread it, fix Summary and Status if they no longer hold, and set Updated to today.
   - A folder the index does not name: add a row to the task table of `INDEX.md`, and say in the folder's `CONTEXT.md` what it is for.
   - A link to a doc that was removed: point it at the doc that took its place, or keep the words and drop the link. This is the one case where an old `HISTORY.md` row may be touched.
3. Add one row to `HISTORY.md` saying what was tidied, then run `python3 .vault/vault_sync.py .` until it shows 0 errors.
4. Tell the user in a line or two what was tidied.

A doc that sits in a folder stays in that folder. Do not move it somewhere better unless the user asks. For a doc the user wants left out of the index, add its path to `unlisted_ok` in `vault.json`. A doc you made in this conversation is yours to list right away, without any of this.

## Save table

When the conversation brings up one of these, keep it in a doc. With auto save on, save without asking; with it off, use this table when the user says to save.

| What came up | Save | Where and how |
|---|---|---|
| A decision (what we will do) | Save without asking | One row in `HISTORY.md` (date, decision, why, rejected options). Update the related docs to match |
| A changed decision | Only the new one as current | Update the doc; in a new `HISTORY.md` row, put the old decision under rejected options |
| An error and its fix | Save even when fixed | `Troubleshooting.md` in the topic folder: symptom, cause, fix, how it was confirmed. Only the log lines needed, in a code block |
| A question and answer worth reading again (concept, how-to, comparison) | Save | In the topic doc; a new doc if none fits. If the question keeps coming back, also a row in `ANSWERS.md` |
| References (URLs, doc names) | Save | In the `References` section of the doc that used them, with the date checked |
| Images | By the image rules below | The topic folder's `assets/` |
| Greetings, small talk, asking back, repeating an answer | Do not save | |
| Steps of a failed try | Do not save | Only what helped find the cause, one line in the error record |
| Secrets, personal data | Never save | Replace with `<secret>` |
| Something the user still has to do | Save without asking | One line in `TODO.md` under its priority (see To-do list) |
| Anything this table does not settle | Do not save; ask once | Add the answer to this table as a row |

<Rows added at setup go here>

## Image rules

1. An image attached to a record being saved is saved with it.
2. An image that is hard to put into words (diagram, settings screen, hand drawing, chart) is saved.
3. Duplicates (the same screen sent again) and unrelated images are not saved.
4. When unsure, do not save; ask once and add the answer to the save table.

How: copy it into the topic folder's `assets/` as `YYYY-MM-DD-what.ext` and add `![one line on what it shows](assets/file)` to the doc. Write values read from the image (text, numbers, settings) under it, so the doc reads without opening the image. Do not save an image that shows secrets or personal data; tell the user. For an image pasted into the chat without a file path, write the description in the doc and ask once for the file to be put in the folder.

## History

Only add rows to `HISTORY.md`: one per decision, new doc, moved doc or changed rule. Never edit old rows.
