#!/usr/bin/env python3
"""Commit vault changes to git, for vaults with "versioning": "git" in vault.json.

  python3 .vault/vault_commit.py <vault> [file ...]

With files, commits only those (vault-relative paths). Without, commits every change under the vault folder.
Other staged changes in the repository are left alone. Nothing is pushed.

The message comes from the rows added to the changelog since the last commit:
  notes: <What of the first new row> (+N more)
and otherwise names the docs:
  notes: update Backup plan, Restore test

The stop hook calls commit() after an answer that wrote vault docs, with the docs written in that answer and the
guide files sync updates (index, folder guides, changelog, answers, to-do list, .vault/state.json).
Docs changed by hand are not in that list. The exception is a tidy: vault_tidy.py notes the docs it settled in
.vault/tidied (new docs, both paths of a moved doc, removed docs), and the next commit takes them along, so
that the index and the docs it names land in one commit. The note is removed once they are committed.
"""
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_vault as cv  # noqa: E402

PREFIX = "notes: "


def git(root, *args):
    return subprocess.run(["git", "--literal-pathspecs", "-C", root, *args], capture_output=True, text=True,
                          timeout=60)


def repo_ok(root):
    """None if commits can be made here, else the reason."""
    try:
        r = git(root, "rev-parse", "--git-dir")
    except (OSError, subprocess.TimeoutExpired):
        return "git is not installed"
    if r.returncode != 0:
        return "the vault is not in a git repository"
    gd = r.stdout.strip()
    gd = gd if os.path.isabs(gd) else os.path.join(root, gd)
    for f in ("MERGE_HEAD", "REBASE_HEAD", "CHERRY_PICK_HEAD", "rebase-merge", "rebase-apply"):
        if os.path.exists(os.path.join(gd, f)):
            return "a merge or rebase is in progress"
    return None


def changed(root, paths=None):
    """Vault-relative paths that differ from the last commit (or are new), within `paths` if given."""
    r = git(root, "status", "--porcelain", "-z", "--untracked-files=all", "--", *(paths or ["."]))
    if r.returncode != 0:
        return []
    top = git(root, "rev-parse", "--show-toplevel").stdout.strip()
    out, parts, i = [], r.stdout.split("\0"), 0
    while i < len(parts):
        e = parts[i]
        i += 1
        if len(e) < 4:
            continue
        if e[0] in "RC":                        # a rename carries the old path next
            i += 1
        full = os.path.join(top, e[3:])
        rel = cv.nfc(os.path.relpath(full, root)).replace(os.sep, "/")
        if not rel.startswith("../"):
            out.append(rel)
    return out


def new_history_rows(root, cfg):
    """'What' cells of rows added to the changelog since the last commit."""
    cl = cfg.get("changelog")
    if not cl:
        return []
    r = git(root, "diff", "HEAD", "--no-color", "-U0", "--", cl)
    if r.returncode != 0:                       # no commit yet
        r = git(root, "diff", "--no-color", "-U0", "--no-index", "/dev/null", cl)
    rows, was = [], set()
    for line in r.stdout.splitlines():
        if line.startswith("-|"):               # an old row that was touched (a link to a removed doc) is not new
            cells = [c.strip() for c in line[1:].strip().strip("|").split("|")]
            was.add(tuple(cells[:2]))
        if line.startswith("+|") and not re.match(r"^\+\|[\s:|-]+\|?\s*$", line):
            cells = [c.strip() for c in line[1:].strip().strip("|").split("|")]
            if len(cells) >= 2 and not re.match(r"^<.*>$", cells[1]) and cells[1] != "What" \
                    and tuple(cells[:2]) not in was:
                rows.append(cells[1])
    return rows


def message(root, cfg, files):
    rows = new_history_rows(root, cfg)
    if rows:
        head = PREFIX + rows[0] + (f" (+{len(rows) - 1} more)" if len(rows) > 1 else "")
    else:
        docs = [os.path.splitext(os.path.basename(f))[0] for f in files if f.endswith(".md")]
        docs = list(dict.fromkeys(docs)) or [os.path.basename(f) for f in files]
        head = PREFIX + "update " + ", ".join(docs[:3]) + (f" and {len(docs) - 3} more" if len(docs) > 3 else "")
    if len(head) > 100:
        head = head[:97] + "..."
    return head + "\n\n" + "\n".join(f"- {f}" for f in files) + "\n"


def guide_files(root, cfg):
    out = [x for x in (cfg.get("index"), cfg.get("changelog"), cfg.get("answers"), cfg.get("todo"),
                       cfg.get("recent_file")) if x]
    fd = cfg.get("folder_doc")
    if fd:
        for d, dirs, files in os.walk(root):
            dirs[:] = [x for x in dirs if not x.startswith(".")]
            if fd in files:
                out.append(cv.nfc(os.path.relpath(os.path.join(d, fd), root)).replace(os.sep, "/"))
    return out + [cv.STATE]


def commit(root, cfg, files=None):
    """Commit `files` (vault-relative) or every change in the vault. Returns (sha or None, note)."""
    try:
        return _commit(root, cfg, files)
    except subprocess.TimeoutExpired:
        return None, "git took too long"


def _commit(root, cfg, files):
    why = repo_ok(root)
    if why:
        return None, why
    note = os.path.join(root, cv.TIDIED)
    try:
        with open(note, encoding="utf-8") as fh:
            tidied = [l.strip() for l in fh if l.strip()]
    except OSError:
        tidied = None
    if files is not None and tidied:
        files = list(dict.fromkeys(list(files) + tidied))
    files = [f for f in changed(root, files) if f != cv.TIDIED]
    if not files:
        if tidied is not None:
            os.remove(note)
        return None, "nothing to commit"
    a = git(root, "add", "--", *files)
    if a.returncode != 0:
        return None, a.stderr.strip().splitlines()[-1] if a.stderr.strip() else "git add failed"
    c = git(root, "commit", "-q", "-m", message(root, cfg, files), "--", *files)
    if c.returncode != 0:
        err = (c.stderr or c.stdout).strip().splitlines()
        return None, err[-1] if err else "git commit failed"
    if tidied is not None:
        os.remove(note)
    sha = git(root, "rev-parse", "--short", "HEAD").stdout.strip()
    return sha, f"{len(files)} file" + ("" if len(files) == 1 else "s")


def main():
    args = sys.argv[1:]
    if not args or args[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    root = os.path.abspath(args[0])
    cfg = cv.load_config(root, None)
    sha, note = commit(root, cfg, args[1:] or None)
    if sha:
        print(f"committed {sha}: {git(root, 'log', '-1', '--format=%s').stdout.strip()} ({note})")
        return 0
    print(f"not committed: {note}")
    return 0 if note == "nothing to commit" else 1


if __name__ == "__main__":
    sys.exit(main())
