# Capture a whole session (capture this session)

Run this when the user wants a whole conversation turned into docs: `capture this session`, `save this whole conversation`, `turn everything we did here into docs`, `capture yesterday's session`. It also fits a user who has no vault yet and starts by asking for this.

`save this` works from what you still remember. After a long session that is little, and after a compaction it is the summary. Claude Code, Codex and Gemini CLI each keep the whole conversation in a file on this computer, and compaction does not shorten that file. `session_export.py` turns it into text you read in parts, so the docs come from everything that was said, not from what is left in your context.

The script is `.vault/session_export.py` in a vault. Without a vault, run it from this plugin's `scripts/` folder (two folders above this skill's `SKILL.md`). It needs no vault.

## 1. Export the session

```
python3 <script> --export --tool <claude|codex|gemini> --match "<a few words of the user's latest message>"
```

- Add `--vault <vault>` when a vault exists. A session captured before is then exported only from where the last capture stopped.
- Check the `Last user message` line it prints. If it is not this conversation, run `--list`, pick the row, and export again with `--session <number>`.
- For a session that ended, or one from another folder: `--list` (`--list --all` for any folder), show the rows to the user, and export the one they pick.
- No session file found: say so. Chat apps and cloud sessions keep no such file on this computer. Offer `save this` from what you remember instead.

## 2. Say what was found, and ask at most once

Tell the user in two lines: from when to when, how many messages of theirs, how many compactions, about how many tokens there are to read.

- Up to about 60,000 tokens, and a vault exists: go on without asking.
- More than that: say that it takes a while, and ask once with choices: everything (recommended), only from a date (`--since "YYYY-MM-DD"`), or only what was said, without the tool lines (`--no-tools`).
- No vault: ask where the docs go in the same message, as in "Quick setup" of [setup.md](setup.md). That is the only setup question.

## 3. Read the parts and take notes

Read `outline.md` and `facts.md` in the export folder, then `part-001.md` and on, in order. After each part, before the next one, add to `notes.md` in that folder:

```
## Part 3
- Decision (U41, 2026-12-18): keep backups 14 days. Why: the disk holds 600 GB. Rejected: 30 days.
- Changed (U58 replaces U41): 30 days after all, the user got a larger disk.
- Error and fix (U44 to U47): restore failed with "permission denied"; cause the key file mode; fix chmod 600.
- To do for the user (U52): run the restore drill next week.
```

- Keep the heading as `## Part <number>`; write the notes in the language of the docs.
- Note what the save table of the vault's `RULES.md` saves (with no vault yet, the table in [templates/RULES.md](../templates/RULES.md)): decisions with their reason and rejected options, changed decisions, errors with cause and fix, questions and answers worth reading again, references, things the user still has to do, files made and what they are for, what an attached image was said to show. Give the message number and the date with each.
- Take notes only. Write no doc yet: a later part can overturn an earlier one.
- `notes.md` is what survives if your context is compacted on the way. When you no longer know where you are, run `python3 <script> --status <folder>`; it names the next part.
- A message cut in a part that matters: `python3 <script> --message U12 <folder>`.
- Lines marked `[hidden]` were secrets. Do not ask for them and do not look them up in the session file.
- If your tool can run subagents and the user agrees to the extra cost, hand each subagent a few parts and the note format above, and append what they return under the same headings.

## 4. Sort the notes

Read `notes.md` from top to bottom once all parts have notes.

- The last word wins. A decision changed later is saved as the later one; the earlier one goes into the `HISTORY.md` row as a rejected option.
- A to-do the user later did, or dropped, is not a to-do.
- A question that came up twice or more goes to `ANSWERS.md` as well, when the vault has it.
- Group by topic. Many notes make few docs.
- Look in the vault first (the index, then the doc tables) for a doc on each topic. Add what is new to it instead of writing a second doc, and leave out what it already says.

## 5. Write the docs

Write as in "When saving" of the skill and the vault's `RULES.md`.

- Each doc gets the three header lines; Updated is today.
- `HISTORY.md`: one row per decision and new doc, in the order things happened, each dated with the day it was said in the conversation, not today. End with one row dated today: `Captured session <tool> <first 8 characters of the id> (U<first> to U<last>)`.
- End each doc you wrote or added to with a line under `References`: `Session <tool> <first 8 characters of the id>, U12 to U88, captured <today>`.
- `TODO.md`: one line per thing the user still has to do.
- An image is not in the export, only the fact that one was attached and what was said about it. Write what was said; ask once for the files the user wants kept.
- Run `python3 .vault/vault_sync.py .` (from the vault) until it shows 0 errors.

## 6. Finish

```
python3 <script> --done <folder> --vault <vault>
python3 <script> --clean <folder>
```

`--done` records how far this session was captured, in `.vault/captured.json`, so the next capture of the same session starts after it. `--clean` removes the export folder.

Report:

- one line per doc written or added to,
- how many decisions, errors, to-dos and answers were saved,
- what could not be recovered: images (only their mention), tool results that were left out, the number of hidden secrets, anything skipped by the user's choice in step 2,
- open questions, together at the end.

## Limits

- It reads only session files on this computer: Claude Code under `~/.claude/projects/`, Codex under `~/.codex/sessions/`, Gemini CLI under `~/.gemini/tmp/`. The tools remove old session files after a while (Claude Code after 30 days unless set otherwise), so capture a session you care about before then.
- The model's private reasoning, the tool's own system text and hook output are not exported. Tool results are left out unless the call failed (`--results 300` keeps the first 300 characters of each).
- The secret filter catches common key and token shapes and `password=...` style values, not everything. Reread what you write before saving it.
- In a vault that is a subfolder of the folder the session runs in, the hooks do not act. Capture at the end of a working session instead; `--vault` makes each capture start where the last one stopped.
