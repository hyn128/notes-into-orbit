# Vault guide

This folder is a vault for <purpose>. People start at `INDEX.md`. AI reads only what the question needs, in the order below.

## To answer a question

1. `ANSWERS.md`, if it has rows: answer from a row that fits, unless it starts with `NEEDS REVIEW:`. Say it is a saved answer.
2. A question about a specific event or detail (a value, a cause, a date, a setting, a decision): run `python3 .vault/vault_find.py . <word> <word>` with two or three specific words from the question (`a|b` for alternatives, `--in <folder>` to narrow). It ranks the docs and shows their best lines with line numbers. Read those lines and a few around them. Use it instead of a plain text search.
3. A broad question (what this project, a part of it or a term is, what changed lately, what docs exist on a topic), or when step 2 found nothing that fits: `INDEX.md`, then the `CONTEXT.md` of the folder its row points to. The Summary cell often answers; a cell that starts with `NEEDS REVIEW:` may be out of date. For what changed lately, `RECENT.md`.
4. Open a doc only for exact values, details or the current state, and read only the part you need. Do not scan the whole vault.
5. Give the paths of the docs you used.

## Before writing

Before you create, edit, move or save anything here, read `RULES.md`. It has the writing rules, the save table, the image rules and the to-do list rules.
