# Reorganize an existing folder

For `reorganize the vault`, or choice 3 when setting up an existing folder. The goal is a layout where every doc sits in one topic folder with a guide, without losing a doc or breaking a link. Nothing moves before the user has seen the whole plan.

## 1. Survey (read only)

- List every `.md` file with its folder, size and first heading. Read only the first lines.
- Find what is not a doc: images, attachments, exports, `.excalidraw.md`. They move with the docs that link to them.
- Find hub docs (many links in) and orphan docs (no links in), from the links in the docs.
- Find docs with the same name in different folders: moving them can make links ambiguous.
- Run `python3 .vault/check_vault.py .` if the scripts are already copied, and keep the error count as the baseline.

## 2. Plan

Propose a layout of at most about ten top-level topic folders, each with a `CONTEXT.md`. When the vault holds one project, name the folders after that project's own parts (design, operations, components and so on), not one folder per project. For each doc give one line: current path, new path, and why in a few words. Mark:

- docs that stay where they are (the more the better),
- docs that look out of date or duplicated: never delete them; propose moving them to an archive folder (`archive_dir` in `vault.json`, skipped by the check),
- docs you cannot place: ask about them instead of guessing.

Show the plan as a table, with counts: how many move, stay, go to the archive, and are unclear. Ask the user to approve it, change lines, or stop. Change the plan until approved.

## 3. Ask about a backup

After the plan is approved and before the first move, ask once, with choices:

| Question | Choices | Recommended |
|---|---|---|
| Make a backup of the whole folder first | 1. yes, next to the folder. 2. yes, in another folder (type it). 3. no | 1 |

Add one line: the backup is a zip of every file in the folder (hidden folders such as `.obsidian/` included, `.git/` left out), checked file by file, and the folder itself is not changed.

For 1 or 2:

```bash
python3 <plugin>/scripts/vault_backup.py .                  # 1: next to the folder
python3 <plugin>/scripts/vault_backup.py . <other folder>   # 2
```

It writes `<folder name>-backup-<date>-<time>.zip` and checks that every file is in it with the same size. Tell the user the path and the file count. If it fails, stop and ask again; do not move anything.

For 3, say once that there will be no copy to restore from, and go on.

## 4. Move in steps

One topic folder per step, so each step can be checked and undone on its own:

1. Make the folder and its `CONTEXT.md`.
2. Move the docs (and the images they link to) with a file move, not by rewriting them.
3. Fix every link that pointed at a moved doc, in the whole vault, as relative markdown links (spaces as `%20`). Obsidian wiki links that resolve by name keep working if the name is unique.
4. List the moved docs in the folder's doc table.
5. Add one row to `HISTORY.md`: date, "moved N docs to <folder>", why, and the old location.
6. Run `python3 .vault/vault_sync.py .`. Broken links must be 0 before the next step.

With `"versioning": "git"`, commit after each step: `python3 .vault/vault_commit.py .`. Otherwise do not commit.

## 5. Finish

- Add a row to `INDEX.md` for each topic folder, in words a person would use to look for it.
- Docs without header lines: ask whether to add them now, or leave it to setup choice 2 (added when each doc is next edited).
- Run the check one last time and give the user: docs moved, docs kept in place, docs archived, errors before and after, and where the backup is. Say that they can delete the backup once they have looked through the new layout.
- If `graph` is on, the next sync builds the links block for the new layout.
