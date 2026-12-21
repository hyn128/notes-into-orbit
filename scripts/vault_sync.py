#!/usr/bin/env python3
"""Vault sync. Brings the generated parts of a vault in line with the docs, then runs the check.

Usage: python3 vault_sync.py <vault path> [config file] [--dry-run]
  --dry-run shows what would change and changes nothing (exit code 1 if something would change).
  The config is <vault path>/vault.json. This script must sit next to check_vault.py.

What it changes (only when the config asks for it)
  - table_keys: in each folder guide, the doc table cells whose column name is in table_keys are set to the
    values in that doc's header lines, so the table alone tells what each doc concluded and where it stands.
    A doc whose body changed after its summary was confirmed gets the stale mark in front of its summary.
  - recent: the "Recent changes" section of the index is rewritten from the last lines of the changelog,
    newest first. Without the section it is made before the first table or second-level heading of the index.
  - answers: a row of the answers doc whose cited docs changed since the row was written gets the stale mark
    in front of its answer. Removing the mark (or rewriting the answer) counts as a review.
  - graph: a links block at the end of each doc, between <!-- vault-links --> and <!-- /vault-links -->,
    so that Obsidian's graph view shows how the vault hangs together.
      tree  one "Up:" link from each doc to its folder guide, and from each guide to the guide above
            (or to the index). The graph becomes a tree rooted at the index.
      mesh  the same, plus "Related:" links (at most 5) to docs whose title the doc mentions, docs read
            together for the same question at least twice (read log), and docs cited in the same saved answer.
      off   blocks made earlier are removed.
  - todo: in the to-do list, checked items (`- [x]`) under the priority sections move to the top of the
    done section (the last name in todo_sections). Nothing is deleted.
  - fingerprints: .vault/state.json records a fingerprint of each doc's body, summary and date, and of the
    docs each saved answer cites. See check_vault.py.

What it never changes
  - The body or header lines of a doc, the changelog, the text of an answer.
  - It does not move docs or add them to a doc table. vault_tidy.py does that for docs changed by hand.
  - It does not add a missing column to a table. The check reports it.

After syncing it runs the same check as check_vault.py and exits with its code (1 if there is an error).
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True                  # leave no __pycache__ in the vault's .vault/
import check_vault as cv  # noqa: E402

MAX_RELATED = 5
MIN_TITLE = 4           # shorter titles are not looked for in other docs


def read_raw(path):
    with open(path, encoding="utf-8", newline="") as fh:
        return fh.read()


def write_raw(path, text):
    with open(path, "w", encoding="utf-8", newline="") as fh:
        fh.write(text)


def split_keep(text):
    """(lines, line ends). Line ends are kept as they were."""
    lines, ends = [], []
    for raw in text.splitlines(keepends=True):
        body = raw.rstrip("\r\n")
        lines.append(body)
        ends.append(raw[len(body):])
    return lines, ends


def join_keep(lines, ends):
    return "".join(l + e for l, e in zip(lines, ends))


def put_row(lines, i, cells):
    indent = lines[i][:len(lines[i]) - len(lines[i].lstrip())]
    lines[i] = indent + "| " + " | ".join(cells) + " |"


def guides(v, cfg, skipped):
    FD = cfg["folder_doc"]
    return sorted(f for f in v.files if os.path.basename(f) == FD and not skipped(os.path.dirname(f)))


def sync_tables(v, cfg, skipped, stale, dry):
    """Set the table_keys cells of every doc table to the header values of the doc in that row."""
    keys, FD = cfg["table_keys"], cfg["folder_doc"]
    notes = []
    if not keys:
        return notes
    for fd in guides(v, cfg, skipped):
        try:
            raw = read_raw(v.real[fd])
        except (OSError, UnicodeDecodeError):
            continue
        lines, ends = split_keep(raw)
        changed = False
        for head, body in cv.tables(lines):
            names = [cv.norm_cell(h) for h in head]
            cols = {k: names.index(k) for k in keys if k in names}
            if not cols:
                continue
            for i, cells in body:
                doc = cv.row_doc(v, fd, cells)
                if not doc or os.path.basename(doc) == FD or v.nearest(os.path.dirname(doc), FD) != fd:
                    continue
                vals = cv.header_values(v.read(doc), list(cols))
                old = list(cells) + [""] * (len(head) - len(cells))
                new = list(old)
                for k, c in cols.items():
                    if not vals[k]:
                        continue
                    want = cv.table_value(cfg, k, vals[k], os.path.dirname(doc), os.path.dirname(fd), doc in stale)
                    if cv.norm_cell(new[c]) != cv.norm_cell(want):
                        notes.append(f"{fd}: {k} of {os.path.basename(doc)}")
                        new[c] = want
                if new != old:
                    put_row(lines, i, new)
                    changed = True
        if changed and not dry:
            write_raw(v.real[fd], join_keep(lines, ends))
            v.cache.pop(fd, None)
    return notes


def sync_recent(v, cfg, dry):
    """Rewrite the 'Recent changes' section of the index from the last lines of the changelog."""
    n, cl, heading = cfg["recent"], cfg["changelog"], cfg["recent_heading"]
    idx = cfg["recent_file"] or cfg["index"]
    if not n or not cl or cl not in v.files:
        return []
    want = cv.recent_lines(v.read(cl), n, os.path.dirname(cl), os.path.dirname(idx))
    if idx not in v.files:
        if not cfg["recent_file"]:
            return []
        # a separate recent-changes doc that does not exist yet
        if not dry:
            full = os.path.join(v.root, idx)
            os.makedirs(os.path.dirname(full) or ".", exist_ok=True)
            with open(full, "w", encoding="utf-8", newline="") as fh:
                fh.write("\n".join([f"# {heading}", ""] + want) + "\n")
            v.files.add(idx)
            v.real[idx] = full
        return [f"{idx}: made with '{heading}' ({len(want)} lines)"]
    try:
        raw = read_raw(v.real[idx])
    except (OSError, UnicodeDecodeError):
        return []
    nl = "\r\n" if "\r\n" in raw else "\n"
    lines, ends = split_keep(raw)
    sec = cv.section(lines, heading)
    if sec:
        have = [l.strip() for l in lines[sec[0] + 1:sec[1]] if l.strip()]
        if [cv.norm_cell(x) for x in have] == [cv.norm_cell(x) for x in want]:
            return []
        block = [""] + want
        lines[sec[0] + 1:sec[1]] = block
        ends[sec[0] + 1:sec[1]] = [nl] * len(block)
        if ends[sec[0]] == "":
            ends[sec[0]] = nl
        after = sec[0] + 1 + len(block)
        if after < len(lines) and lines[after].strip():
            lines.insert(after, "")
            ends.insert(after, nl)
        note = f"{idx}: rewrote '{heading}' ({len(want)} lines)"
    else:
        at = len(lines)
        fence = None
        for i, line in enumerate(lines):
            m = cv.FENCE.match(line)
            if m:
                fence = None if fence == m.group(1) else (fence or m.group(1))
                continue
            if not fence and (line.lstrip().startswith("|") or line.startswith("## ")):
                at = i
                break
        block = [f"## {heading}", ""] + want + [""]
        if at == len(lines):
            if lines and lines[-1].strip():
                block = [""] + block
            if ends and ends[-1] == "":
                ends[-1] = nl
        lines[at:at] = block
        ends[at:at] = [nl] * len(block)
        note = f"{idx}: made '{heading}' ({len(want)} lines)"
    if not dry:
        write_raw(v.real[idx], join_keep(lines, ends))
        v.cache.pop(idx, None)
    return [note]


def sync_answers(v, cfg, state, dry):
    """Mark saved answers whose cited docs changed. Record new, rewritten and reviewed rows."""
    rel = cfg["answers"]
    rows = cv.answer_rows(v, cfg)
    if not rows:
        state["answers"] = {}
        return []
    stale = {row["key"]: changed for row, changed in cv.stale_answers(v, cfg, state)}
    try:
        raw = read_raw(v.real[rel])
    except (OSError, UnicodeDecodeError):
        return []
    lines, ends = split_keep(raw)
    notes, keep, changed_file = [], {}, False
    for row in rows:
        old = state["answers"].get(row["key"])
        fresh = {"row": cv.digest(row["a"]), "src": cv.source_prints(v, cfg, row["sources"]), "marked": row["marked"]}
        if row["key"] in stale:
            keep[row["key"]] = dict(old, marked=True)
            if not row["marked"]:
                cells = list(row["cells"])
                cells[row["a_col"]] = cfg["stale_mark"] + cells[row["a_col"]].strip()
                put_row(lines, row["line"], cells)
                changed_file = True
                notes.append(f"{rel}: marked \"{row['q']}\" ({', '.join(stale[row['key']])} changed)")
        elif isinstance(old, dict) and old.get("row") == fresh["row"] and old.get("src") == fresh["src"] \
                and old.get("marked") == fresh["marked"]:
            keep[row["key"]] = old
        else:
            keep[row["key"]] = fresh
            if isinstance(old, dict) and old.get("marked") and not row["marked"]:
                notes.append(f"{rel}: \"{row['q']}\" reviewed")
    state["answers"] = keep
    if changed_file and not dry:
        write_raw(v.real[rel], join_keep(lines, ends))
        v.cache.pop(rel, None)
    return notes


MAX_GONE = 500          # fingerprints kept for docs that are no longer at their path


def sync_prints(v, cfg, skipped, state):
    """Fingerprint docs that are new, or whose summary or date changed (a review). Stale docs keep their old print.
    Each print carries the number of the sync run that first saw the doc. The print of a doc that is no longer
    at its path moves to "gone" with the number of the run that missed it, until vault_tidy.py settles it."""
    docs, n_new, reviewed = {}, 0, []
    run = state["run"] = int(state.get("run") or 0) + 1
    for f in sorted(v.files):
        if not cv.is_content(cfg, f) or skipped(os.path.dirname(f)) or f in cfg["no_header"]:
            continue
        old = state["docs"].get(f)
        now = cv.doc_prints(v.read(f), cfg)
        if not isinstance(old, dict):
            docs[f] = dict(now, sig=cv.sketch(v.read(f), cfg), n=run)
            n_new += 1
        elif now["summary"] != old.get("summary") or now["date"] != old.get("date"):
            if now["body"] != old.get("body") and old.get("stale"):
                reviewed.append(f)
            docs[f] = dict(now, sig=cv.sketch(v.read(f), cfg), n=old.get("n", 0))
        else:
            docs[f] = dict(old)
            if now["body"] != old.get("body"):
                docs[f]["stale"] = True
            elif "sig" not in old:
                docs[f]["sig"] = cv.sketch(v.read(f), cfg)
    gone = {f: p for f, p in state["gone"].items() if f not in v.files and isinstance(p, dict)}
    for f, old in state["docs"].items():
        if f not in docs and f not in v.files and isinstance(old, dict) and cv.is_content(cfg, f):
            gone.setdefault(f, dict(old, n=run))
    state["gone"] = dict(sorted(gone.items(), key=lambda x: -x[1].get("n", 0))[:MAX_GONE])
    state["docs"] = docs
    notes = [f"{f}: summary reviewed" for f in reviewed]
    if n_new:
        notes.append(f"fingerprinted {n_new} new docs")
    return notes


# ---------------------------------------------------------------- graph links

def md_link(label, target, src_dir):
    path = cv.link_path(os.path.relpath(target, src_dir or ".").replace(os.sep, "/"))
    return f"[{label.replace('[', '(').replace(']', ')')}]({path})"


def title(rel, cfg):
    if os.path.basename(rel) == cfg["folder_doc"]:
        return os.path.basename(os.path.dirname(rel)) or "Index"
    if rel == cfg["index"]:
        return "Index"
    return os.path.splitext(os.path.basename(rel))[0]


def co_read(root, cfg, docs):
    """{doc: {other doc: number of questions that read both}} from the read log, if there is one."""
    try:
        import vault_report as vr
    except ImportError:
        return {}
    pairs = {}
    for r in vr.load_records(root):
        read = sorted({e[1] for e in r["ev"] if isinstance(e, list) and len(e) > 1 and e[0] == "r" and e[1] in docs})
        for a in read:
            for b in read:
                if a != b:
                    pairs.setdefault(a, {}).setdefault(b, 0)
                    pairs[a][b] += 1
    return pairs


def plan_links(v, cfg, skipped, root):
    """{doc: [link lines]} for every doc that gets a links block."""
    FD, INDEX = cfg["folder_doc"], cfg["index"]
    has_index = INDEX in v.files
    targets = {}
    for f in sorted(v.files):
        d = os.path.dirname(f)
        if not f.endswith(".md") or f.endswith(".excalidraw.md") or skipped(d) or f in cv.special_docs(cfg):
            continue
        if os.path.basename(f) == FD:
            up = v.nearest(os.path.dirname(d), FD) if d else None
            up = up or (INDEX if has_index and f != INDEX else None)
        else:
            up = v.nearest(d, FD) or (INDEX if has_index else None)
        targets[f] = {"up": up, "related": []}
    if cfg["graph"] == "mesh":
        content = [f for f in targets if cv.is_content(cfg, f)]
        bodies = {f: cv.body_of(v.read(f), cfg).lower() for f in content}
        reads = co_read(root, cfg, set(content))
        together = {}
        for row in cv.answer_rows(v, cfg):
            for a in row["sources"]:
                for b in row["sources"]:
                    if a != b:
                        together.setdefault(a, []).append(b)
        for f in content:
            got = []
            for g in content:                   # titles the doc mentions
                t = title(g, cfg).lower()
                if g != f and len(t) >= MIN_TITLE and t in bodies[f]:
                    got.append(g)
            got += [g for g, n in sorted(reads.get(f, {}).items(), key=lambda x: (-x[1], x[0])) if n >= 2]
            got += together.get(f, [])
            seen, rel = {targets[f]["up"]}, []
            for g in got:
                if g not in seen and g in targets:
                    seen.add(g)
                    rel.append(g)
            targets[f]["related"] = rel[:MAX_RELATED]
    out = {}
    for f, t in targets.items():
        d = os.path.dirname(f)
        lines = []
        if t["up"]:
            lines.append("Up: " + md_link(title(t["up"], cfg), t["up"], d))
        if t["related"]:
            lines.append("Related: " + ", ".join(md_link(title(g, cfg), g, d) for g in t["related"]))
        if lines:
            out[f] = lines
    return out


def sync_graph(v, cfg, skipped, root, dry):
    plan = plan_links(v, cfg, skipped, root) if cfg["graph"] != "off" else {}
    notes = []
    for f in sorted(v.files):
        if not f.endswith(".md") or skipped(os.path.dirname(f)):
            continue
        text = v.read(f)
        if f not in plan and cv.LINKS_OPEN not in text:
            continue
        try:
            raw = read_raw(v.real[f])
        except (OSError, UnicodeDecodeError):
            continue
        nl = "\r\n" if "\r\n" in raw else "\n"
        base = cv.LINKS_BLOCK.sub("\n", raw.replace("\r\n", "\n")).rstrip("\n")
        new = base + "\n"
        if f in plan:
            new = base + "\n\n" + "\n".join([cv.LINKS_OPEN] + plan[f] + [cv.LINKS_CLOSE]) + "\n"
        new = new.replace("\n", nl)
        if new != raw:
            notes.append(f"{f}: links block " + ("updated" if f in plan else "removed"))
            if not dry:
                write_raw(v.real[f], new)
                v.cache.pop(f, None)
    return notes


# ---------------------------------------------------------------- to-do list

TODO_ITEM = re.compile(r"^- \[([ xX])\] ")


def sync_todo(v, cfg, dry):
    rel = cfg["todo"]
    if not rel or rel not in v.files:
        return []
    path = os.path.join(v.root, rel)
    text = read_raw(path)
    lines, ends = split_keep(text)
    names = [cv.nfc(n).strip().lower() for n in cfg["todo_sections"]]
    heads = {}                                  # line number -> section name
    for i, line in enumerate(lines):
        m = re.match(r"^##\s+(.+?)\s*#*\s*$", line)
        if m and cv.nfc(m.group(1)).strip().lower() in names:
            heads[i] = cv.nfc(m.group(1)).strip().lower()
    done_name = names[-1]
    done_at = [i for i, n in heads.items() if n == done_name]
    if not done_at:
        return []
    moved, keep_l, keep_e, section, i = [], [], [], None, 0
    while i < len(lines):
        line = lines[i]
        if i in heads or line.startswith("#"):
            section = heads.get(i)
        m = TODO_ITEM.match(line)
        if m and m.group(1) in "xX" and section and section != done_name:
            j = i + 1                           # continuation lines go with the item
            while j < len(lines) and lines[j].startswith((" ", "\t")) and lines[j].strip():
                j += 1
            moved.append((lines[i:j], ends[i:j]))
            i = j
            continue
        keep_l.append(line)
        keep_e.append(ends[i])
        i += 1
    if not moved:
        return []
    k = next(n for n, line in enumerate(keep_l) if re.match(r"^##\s+", line)
             and cv.nfc(re.sub(r"^##\s+|\s*#*\s*$", "", line)).strip().lower() == done_name)
    at = k + 1
    while at < len(keep_l) and not keep_l[at].strip():
        at += 1
    nl = ends[0] or "\n"
    add_l, add_e = [], []
    for ls, es in moved:
        add_l += ls
        add_e += [e or nl for e in es]
    if at == len(keep_l) and keep_e and not keep_e[-1]:
        keep_e[-1] = nl
    if at <= k + 1:                             # keep a blank line under the heading
        add_l, add_e = [""] + add_l, [nl] + add_e
    keep_l[at:at] = add_l
    keep_e[at:at] = add_e
    for n in range(len(keep_l) - 1, 0, -1):    # a moved item leaves no double blank line behind
        if not keep_l[n].strip() and not keep_l[n - 1].strip():
            del keep_l[n], keep_e[n]
    if not dry:
        write_raw(path, join_keep(keep_l, keep_e))
    return [f"{rel}: {len(moved)} done items moved to '{cfg['todo_sections'][-1]}'"]


# ---------------------------------------------------------------- run

def sync(root, cfg_path=None, dry=False):
    root = os.path.abspath(root)
    cfg = cv.load_config(root, cfg_path)
    v = cv.Vault(root)
    skipped = cv.skipper(cfg)
    state = cv.load_state(root)
    stale = set(cv.stale_docs(v, cfg, state))
    notes = sync_graph(v, cfg, skipped, root, dry)
    notes += sync_tables(v, cfg, skipped, stale, dry)
    notes += sync_recent(v, cfg, dry)
    notes += sync_answers(v, cfg, state, dry)
    notes += sync_todo(v, cfg, dry)
    notes += sync_prints(v, cfg, skipped, state)
    if not dry:
        path = os.path.join(root, cv.STATE)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(state, fh, ensure_ascii=False, indent=1, sort_keys=True)
    return notes


def main():
    args = [a for a in sys.argv[1:] if a != "--dry-run"]
    dry = "--dry-run" in sys.argv[1:]
    if not args:
        print(__doc__)
        return 2
    notes = sync(args[0], args[1] if len(args) > 1 else None, dry)
    word = "would change" if dry else "changed"
    for line in notes:
        print(f"{word}: {line}")
    print(f"{len(notes)} {word}")
    if dry:
        return 1 if any(not n.startswith("fingerprinted") for n in notes) else 0
    return cv.report(args[0], args[1] if len(args) > 1 else None)


if __name__ == "__main__":
    sys.exit(main())
