# Save rules

The save table and the image rules in the vault's `RULES.md` (in `AGENTS.md` for older vaults) decide. This page covers the cases where applying them is not obvious.

## Order

1. Go over the conversation from the start (with auto save, from the last save) and list what could be saved.
2. Find the save table row for each item. If none fits, do not save it: put it on the list of questions.
3. Group items by topic. Seven items can make two or three docs.
4. Write. Bring each doc's Summary and Status up to date and set Updated to today. List new docs in their doc table, and add a `HISTORY.md` row per decision and new doc. Run `python3 .vault/vault_sync.py .`.
5. Report: one line per doc saved, then the questions together.

## Unclear cases

| Case | What to do |
|---|---|
| The decision changed during the conversation | Write only the last decision as current. Put the old one in the new `HISTORY.md` row under rejected options, with the reason |
| Only discussed, nothing decided | Not a decision. If the comparison is worth reading again, write it in the topic doc as "not decided" |
| An error fixed after many tries | Write symptom, cause and fix. Keep a failed try only if it narrowed down the cause, in one line |
| An error not fixed | Save it. Status "unresolved", with what was checked so far |
| The same question asked again | Save the answer once. If it keeps coming back, add a row to `ANSWERS.md` with a short answer and links to its docs |
| The user pasted a secret | Copy it nowhere. Write `<secret>` in the doc and tell the user there was a secret in the conversation |
| A long log | Keep only the lines that show the cause, in a code block |
| Something already saved came up again | Do not write it again. Change only what is different |
| Adding would push the doc over the limit (12,000 characters by default) | Split it by topic. Leave the summary and links to the parts in the original, and list the parts in the doc table |
| The conclusion of a doc changed | Change Summary in its header. Sync updates the doc table and clears the review mark |
| You fixed a typo or wording only | The summary still holds: set Updated to today so the change counts as reviewed |
| A saved answer is marked NEEDS REVIEW | Reread its sources, then rewrite the answer or remove the mark |
| The doc has no header lines (existing folder) | With setup choice 2 add them now. Otherwise leave the doc as it is |
| The user says they still have to do something, or you leave them a step | One line in `TODO.md`, verb first, under Now, Next or Later, with a link to the doc. Not if the same item is already there |
| The user says a to-do item is done | Check it (`- [x]`). Sync moves it to Done |
| The user wants the whole session saved, or what they want lies before a compaction | Do not save from memory. Capture the session from its file: [capture.md](capture.md) |
| Saving from a captured session | Date each `HISTORY.md` row with the day it was said, not today. The last word in the session is the current decision |

## Images

Go down the image rules in order.

| Image | What to do |
|---|---|
| Attached to a decision or error you are saving | Save it with that record |
| Diagram, settings screen, hand drawing, chart | Save it. Write the values read from it as text too |
| A photo of terminal output or an error message | Copy the text into a code block. Save the image too if it belongs to a saved record |
| The same screen sent again | Do not save. If the content changed, save it under a new name and update the link |
| Food, scenery, jokes, anything unrelated to the work | Do not save |
| Someone else's screen, reference pictures not tied to a record | Do not save; ask once and add the answer to the save table |

File name `YYYY-MM-DD-what.ext` in the topic folder's `assets/`. In the doc: `![one line on what it shows](assets/file)`.
