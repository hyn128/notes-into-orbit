#!/usr/bin/env python3
"""Vault check. Reads only; changes nothing.

Usage: python3 check_vault.py <vault path> [config file]
  Without a config file it reads <vault path>/vault.json, and falls back to defaults.
  Other scripts call check(vault path, config file).

Errors (exit code 1 if there is any)
  - broken link: [[wiki link]], ![[image]], [text](path), ![image](path). Spaces as %20 or in <>.
  - unlisted doc: no link in the nearest folder guide points exactly at the file
    (docs and folders named in unlisted_ok are skipped)
  - unlisted subfolder: it has no guide of its own and the guide above does not name it as `name` or `name/`
    (folders named in unlisted_ok are skipped)
  - top folder without guide, doc at top level (only rule docs, the index, the changelog, the
    answers doc and the to-do list may sit at the top), missing changelog
  - table differs from header (vaults with table_keys): in a folder guide's doc table, the cells for a doc
    differ from the values in that doc's header lines, or the column is missing
  - recent changes (vaults with recent): the "Recent changes" section of the index differs from the last
    lines of the changelog
Warnings
  - ambiguous link: two or more files share the name (or path ending) and none is in the same folder
  - header: a header line is missing in the first 15 lines, is empty, or a date is not YYYY-MM-DD
  - unreadable
  - large doc (vaults with max_doc_chars): more characters than the limit. The index, folder guides,
    rule docs, the changelog and the answers doc are not counted
  - stale summary: the body of a doc changed after its summary was last confirmed, and neither the
    summary nor the date in its header changed since. Its summary may no longer be true
  - stale answer: a doc that a row of the answers doc cites changed after the row was written

vault_sync.py fixes doc tables and recent changes, and marks stale summaries and answers. vault_tidy.py lists new
docs, follows docs moved by hand and gives new folders a guide. This script only reports.
Links inside code blocks and inline code are ignored. File names and links are compared in NFC.
Docs under skip_dirs and archive_dir are not read or checked, but links into them are still resolved.

Fingerprints
  vault_sync.py keeps .vault/state.json. For each doc it holds a fingerprint of the body (the text without
  the header lines and without the generated links block), of the summary line and of the date line, taken
  when the summary was last written or confirmed. A doc is stale when the body differs and the other two
  do not. Changing the summary or the date counts as a review, and the next sync takes a new fingerprint.
  The state also keeps a sketch of each doc's lines and the fingerprints of docs that are no longer at their
  path ("gone"), which vault_tidy.py uses to follow docs that were renamed or moved by hand.
"""
import hashlib
import json
import os
import re
import sys
import unicodedata
from urllib.parse import unquote

DEFAULT = {
    "index": "INDEX.md",                       # the index, at the top
    "folder_doc": "CONTEXT.md",                # the guide in each folder
    "rule_docs": ["AGENTS.md", "CLAUDE.md", "GEMINI.md", "RULES.md"],
    "changelog": "HISTORY.md",                 # null for none
    "answers": None,                           # saved answers doc, e.g. "ANSWERS.md". null for none
    "archive_dir": None,
    "skip_dirs": [],                           # folder names (at any depth) or vault-relative paths
    "header_keys": ["Updated", "Status", "Summary"],   # empty list: no header check
    "date_keys": ["Updated"],                  # header lines whose value must start with YYYY-MM-DD
    "no_header": [],                           # docs kept without header lines (vault-relative paths)
    "table_keys": [],                          # doc table columns kept equal to header lines, e.g. ["Summary", "Status"]
    "summary_key": "Summary",                  # the header line that fingerprints guard
    "stale_mark": "NEEDS REVIEW: ",            # put in front of a stale summary or answer
    "recent": 0,                               # lines of recent changes kept in the index. 0 for none
    "recent_heading": "Recent changes",
    "recent_file": None,                       # keep recent changes in their own doc, e.g. "RECENT.md". null: in the index
    "max_doc_chars": 0,                        # 0: no limit
    "unlisted_ok": [],                         # docs or folders (ending in /) left out of doc tables on purpose
    "graph": "off",                            # "tree" or "mesh": vault_sync.py keeps a links block in each doc
    "todo": None,                              # to-do list, e.g. "TODO.md". null for none
    "todo_sections": ["Now", "Next", "Later", "Done"],  # priority sections, the done section last
    "versioning": "off",                       # "git": the stop hook commits what the AI saved. "obsidian": File recovery
    "tidy": "ask",                             # docs changed by hand: "ask" before tidying, "auto", or "off" (only on request)
}
ERR = ("broken link", "unlisted doc", "unlisted subfolder", "top folder without guide",
       "doc at top level", "missing changelog", "table differs from header", "recent changes")
WARN = ("ambiguous link", "header", "unreadable", "large doc", "stale summary", "stale answer")

WIKI = re.compile(r"!?\[\[([^\]\n]+?)\]\]")
MDLINK = re.compile(r"!?\[[^\]\n]*\]\((<[^>\n]+>|[^)\s]+)(?:\s+\"[^\"\n]*\")?\)")
SCHEME = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*:")
STATE = ".vault/state.json"
TIDIED = ".vault/tidied"        # docs a tidy settled, one path per line, waiting for the next commit (versioning git)
LINKS_OPEN, LINKS_CLOSE = "<!-- vault-links -->", "<!-- /vault-links -->"
LINKS_BLOCK = re.compile(r"\n*^[ \t]*" + re.escape(LINKS_OPEN) + r"[ \t]*\n.*?^[ \t]*" + re.escape(LINKS_CLOSE) + r"[ \t]*$\n?", re.S | re.M)


def nfc(s):
    return unicodedata.normalize("NFC", s)


def strip_code(text):
    text = re.sub(r"^[ \t]*```.*?^[ \t]*```[^\n]*$", "", text, flags=re.S | re.M)
    text = re.sub(r"^[ \t]*~~~.*?^[ \t]*~~~[^\n]*$", "", text, flags=re.S | re.M)
    return re.sub(r"`[^`\n]*`", "", text)


def load_config(root, path):
    cfg = dict(DEFAULT)
    path = path or os.path.join(root, "vault.json")
    if os.path.exists(path):
        with open(path, encoding="utf-8") as fh:
            cfg.update(json.load(fh))
    for k in ("index", "folder_doc", "changelog", "answers", "archive_dir", "todo", "recent_file"):
        cfg[k] = nfc(cfg[k]) if cfg[k] else None
    for k in ("rule_docs", "skip_dirs", "header_keys", "date_keys", "no_header", "table_keys", "unlisted_ok",
              "todo_sections"):
        cfg[k] = [nfc(x) for x in (cfg[k] or [])]
    cfg["recent_heading"] = nfc(cfg["recent_heading"] or "Recent changes")
    cfg["summary_key"] = nfc(cfg["summary_key"] or "Summary")
    if cfg["header_keys"] and cfg["summary_key"] not in cfg["header_keys"]:
        cfg["summary_key"] = cfg["header_keys"][-1]     # e.g. header lines named in another language
    cfg["stale_mark"] = cfg["stale_mark"] or "NEEDS REVIEW: "
    cfg["graph"] = cfg["graph"] if cfg["graph"] in ("tree", "mesh") else "off"
    cfg["versioning"] = cfg["versioning"] if cfg["versioning"] in ("git", "obsidian") else "off"
    cfg["tidy"] = cfg["tidy"] if cfg["tidy"] in ("auto", "off") else "ask"
    if len(cfg["todo_sections"]) < 2:
        cfg["todo_sections"] = list(DEFAULT["todo_sections"])
    for k in ("recent", "max_doc_chars"):
        try:
            cfg[k] = max(0, int(cfg[k] or 0))
        except (TypeError, ValueError):
            cfg[k] = 0
    return cfg


def special_docs(cfg):
    """Docs that are not content: rule docs, the index, the changelog, the answers doc, the to-do list."""
    return set(cfg["rule_docs"]) | {x for x in (cfg["index"], cfg["changelog"], cfg["answers"], cfg["todo"],
                                                cfg["recent_file"]) if x}


def is_content(cfg, rel):
    return (rel.endswith(".md") and not rel.endswith(".excalidraw.md") and rel not in special_docs(cfg)
            and os.path.basename(rel) != cfg["folder_doc"])


def skipper(cfg):
    skip = set(cfg["skip_dirs"]) | ({cfg["archive_dir"]} if cfg["archive_dir"] else set())

    def skipped(d):             # d: vault-relative folder
        while d:
            if d in skip or os.path.basename(d) in skip:
                return True
            d = os.path.dirname(d)
        return False
    return skipped


# ---------------------------------------------------------------- tables and header lines (shared with vault_sync.py)

FENCE = re.compile(r"^[ \t]*(```|~~~)")
SEP_CELL = re.compile(r"^:?-+:?$")


def split_row(line):
    """Cells of a table row, or None when the line is not one. An escaped \\| does not split."""
    s = line.strip()
    if not s.startswith("|"):
        return None
    parts = re.split(r"(?<!\\)\|", s)[1:]
    if parts and not parts[-1].strip():
        parts = parts[:-1]
    return [p.strip() for p in parts]


def is_sep(cells):
    return bool(cells) and all(SEP_CELL.match(c.replace(" ", "")) for c in cells)


def tables(lines):
    """[(header cells, [(line number, cells)])]. Tables inside code blocks are skipped."""
    out, cur, fence, prev = [], None, None, None
    for i, line in enumerate(lines):
        m = FENCE.match(line)
        if m:
            fence = None if fence == m.group(1) else (fence or m.group(1))
            cur = prev = None
            continue
        if fence:
            continue
        cells = split_row(line)
        if cells is None:
            cur = prev = None
            continue
        if cur is None:
            if prev is not None and is_sep(cells):
                cur = (prev, [])
                out.append(cur)
            prev = cells
            continue
        cur[1].append((i, cells))
    return out


def norm_cell(s):
    """A cell as compared: \\| as |, runs of blanks as one."""
    return re.sub(r"\s+", " ", nfc(s).replace("\\|", "|")).strip()


def to_cell(s):
    """A header value as written into a cell: | as \\|."""
    return re.sub(r"(?<!\\)\|", r"\\|", re.sub(r"\s+", " ", s).strip())


def header_re(key):
    return re.compile(rf"^\s*[-*]?\s*\**{re.escape(key)}\**\s*:")


def header_values(text, keys):
    """Header lines in the first 15 lines of a doc: {key: value}. A missing key gives None."""
    top = text.splitlines()[:15]
    out = {}
    for k in keys:
        line = next((l for l in top if header_re(k).match(l)), None)
        out[k] = None if line is None else line.split(":", 1)[1].strip()
    return out


def link_path(path):
    """A file path as written in a markdown link: the characters that would end or split the link are encoded."""
    for a, b in (("%", "%25"), (" ", "%20"), ("(", "%28"), (")", "%29"), ("#", "%23")):
        path = path.replace(a, b)
    return path


def relink(cell, src_dir, dst_dir):
    """Rewrite relative markdown links in a cell copied from a doc in src_dir to a doc in dst_dir."""
    if src_dir == dst_dir:
        return cell

    def fix(m):
        url = m.group(1)
        raw = url.strip("<>")
        if SCHEME.match(raw) or raw.startswith("#") or raw.startswith("/"):
            return m.group(0)
        path, _, frag = raw.partition("#")
        new = os.path.relpath(os.path.normpath(os.path.join(src_dir, unquote(path))), dst_dir or ".")
        new = link_path(new.replace(os.sep, "/")) + ("#" + frag if frag else "")
        return m.group(0).replace("(" + url, "(" + new, 1)
    return MDLINK.sub(fix, cell)


def recent_lines(cl_text, n, cl_dir, idx_dir):
    """The last n lines of the changelog, newest first, as lines for the index.
    From a table it takes the first cell, the second cell and the last cell (the doc link).
    Without a table it copies list lines."""
    lines = cl_text.splitlines()
    rows = [c for _, body in tables(lines) for _, c in body if len(c) >= 2 and any(c)]
    if rows:
        out = []
        for c in reversed(rows[-n:]):
            link = relink(c[-1], cl_dir, idx_dir) if len(c) >= 3 else ""
            out.append(f"- {c[0]}: {c[1]}" + (f" ({link})" if link else ""))
        return out
    items = [l.strip() for l in strip_code(cl_text).splitlines() if re.match(r"^[-*] \S", l.strip())]
    return [relink(l, cl_dir, idx_dir) for l in reversed(items[-n:])]


def section(lines, heading):
    """(heading line number, end of body) of the section with this heading, or None.
    The body is the blank lines and list lines under the heading. Other text, a table or the next heading ends it."""
    for i, line in enumerate(lines):
        m = re.match(r"^(#{1,6})\s+(.*?)\s*$", line)
        if m and nfc(m.group(2)) == heading:
            end = last = i + 1
            while end < len(lines) and (not lines[end].strip() or re.match(r"^\s*[-*] ", lines[end])):
                end += 1
                if lines[end - 1].strip():
                    last = end
            return i, last
    return None


def row_doc(v, fd, cells):
    """The doc a table row is about: the first markdown link in the row that goes to a doc in the vault."""
    docs = row_docs(v, fd, [" | ".join(cells)])
    return docs[0] if docs else None


def row_docs(v, src, cells):
    """Every vault doc that the markdown links in these cells point at, in order."""
    out = []
    for m in MDLINK.finditer(" | ".join(cells)):
        url = m.group(1).strip("<>")
        if SCHEME.match(url) or url.startswith("#"):
            continue
        state, hits = v.resolve(url.split("#")[0], src, True)
        if state == "ok" and len(hits) == 1 and hits[0].endswith(".md") and hits[0] not in out:
            out.append(hits[0])
    return out


# ---------------------------------------------------------------- fingerprints (shared with vault_sync.py and the hooks)

def digest(s):
    return hashlib.sha1(s.encode("utf-8")).hexdigest()[:12]


def body_of(text, cfg):
    """The text of a doc without its header lines and without the generated links block."""
    text = LINKS_BLOCK.sub("\n", nfc(text).replace("\r\n", "\n"))
    lines = text.split("\n")
    pats = [header_re(k) for k in cfg["header_keys"]]
    keep = [l for i, l in enumerate(lines) if not (i < 15 and any(p.match(l) for p in pats))]
    return "\n".join(l.rstrip() for l in keep).strip()


def doc_prints(text, cfg):
    """{'body', 'summary', 'date'}: fingerprints of a doc as it is now."""
    date_key = cfg["date_keys"][0] if cfg["date_keys"] else None
    vals = header_values(nfc(text), [cfg["summary_key"]] + ([date_key] if date_key else []))
    return {"body": digest(body_of(text, cfg)), "summary": digest(norm_cell(vals[cfg["summary_key"]] or "")),
            "date": digest(vals[date_key] or "") if date_key else ""}


SKETCH = 24             # line hashes kept per doc


def sketch(text, cfg):
    """A short sketch of the lines of a doc's body (the smallest line hashes). Two sketches tell how many lines
    two texts share, so that vault_tidy.py can tell a renamed and edited doc from a new one."""
    seen = {hashlib.sha1(l.encode("utf-8")).hexdigest()[:5]
            for l in (x.strip() for x in body_of(text, cfg).split("\n")) if len(l) >= 4}
    return "".join(sorted(seen)[:SKETCH])


def alike(a, b):
    """Share of lines two sketches have in common, 0 to 1."""
    A = {a[i:i + 5] for i in range(0, len(a or ""), 5)}
    B = {b[i:i + 5] for i in range(0, len(b or ""), 5)}
    if not A or not B:
        return 0.0
    low = sorted(A | B)[:SKETCH]
    return sum(1 for h in low if h in A and h in B) / len(low)


def load_state(root):
    try:
        with open(os.path.join(root, STATE), encoding="utf-8") as fh:
            d = json.load(fh)
    except (OSError, ValueError):
        d = {}
    if not isinstance(d, dict):
        d = {}
    for k in ("docs", "answers", "gone"):
        if not isinstance(d.get(k), dict):
            d[k] = {}
    return d


def stale_docs(v, cfg, state):
    """Docs whose body changed after the summary was confirmed, with the summary and the date left as they were."""
    out = []
    for rel, old in sorted(state["docs"].items()):
        if rel not in v.files or not is_content(cfg, rel) or not isinstance(old, dict):
            continue
        now = doc_prints(v.read(rel), cfg)
        if now["body"] != old.get("body") and now["summary"] == old.get("summary") and now["date"] == old.get("date"):
            out.append(rel)
    return out


def unmark(cell, cfg):
    s = cell.strip()
    mark = cfg["stale_mark"].strip()
    return (s[len(mark):].strip(), True) if s.startswith(mark) else (s, False)


def answer_rows(v, cfg):
    """Rows of the answers doc: [{'line', 'cells', 'q', 'a', 'marked', 'sources', 'key', 'a_col'}].
    The first three columns are the question, the answer and the sources."""
    rel = cfg["answers"]
    if not rel or rel not in v.files:
        return []
    out = []
    for head, body in tables(v.read(rel).splitlines()):
        if len(head) < 3:
            continue
        for i, cells in body:
            if len(cells) < 3 or not norm_cell(cells[0]):
                continue
            a, marked = unmark(cells[1], cfg)
            q = norm_cell(cells[0])
            out.append({"line": i, "cells": cells, "q": q, "a": norm_cell(a), "marked": marked, "a_col": 1,
                        "sources": row_docs(v, rel, [cells[2]]), "key": digest(q.lower())})
    return out


def source_prints(v, cfg, sources):
    return {s: digest(body_of(v.read(s), cfg)) for s in sources if s in v.files}


def stale_answers(v, cfg, state):
    """[(row, [changed source docs])] for rows whose sources changed after the answer was written.
    A row that was marked and no longer is has been reviewed, and is not stale."""
    out = []
    for row in answer_rows(v, cfg):
        old = state["answers"].get(row["key"])
        if not isinstance(old, dict) or old.get("row") != digest(row["a"]):
            continue
        if old.get("marked") and not row["marked"]:
            continue
        now = source_prints(v, cfg, row["sources"])
        changed = sorted(s for s in set(now) | set(old.get("src", {})) if now.get(s) != old.get("src", {}).get(s))
        if changed:
            out.append((row, changed))
    return out


# ---------------------------------------------------------------- the vault

class Vault:
    def __init__(self, root):
        self.root = root
        self.real = {}          # NFC relative path -> real path
        self.dirs = set()
        self.unread = []
        for d, dirs, names in os.walk(root):
            dirs[:] = sorted(x for x in dirs if not x.startswith("."))
            rd = nfc(os.path.relpath(d, root))
            if rd != ".":
                self.dirs.add(rd.replace(os.sep, "/"))
            for n in names:
                if n == ".DS_Store":
                    continue
                p = os.path.join(d, n)
                self.real[nfc(os.path.relpath(p, root)).replace(os.sep, "/")] = p
        self.files = set(self.real)
        self.by_name = {}
        for f in self.files:
            self.by_name.setdefault(os.path.basename(f), []).append(f)
        self.cache = {}

    def read(self, rel):
        if rel not in self.cache:
            try:
                with open(self.real[rel], encoding="utf-8") as fh:
                    self.cache[rel] = nfc(fh.read())
            except (OSError, UnicodeDecodeError, KeyError):
                self.unread.append(rel)
                self.cache[rel] = ""
        return self.cache[rel]

    def resolve(self, target, src, markdown=False):
        """('ok'|'ambiguous'|'missing', [paths]). Like Obsidian: by path, then path ending, then name."""
        t = nfc(unquote(target) if markdown else target).strip().lstrip("/")
        if not t:
            return "ok", []
        here = os.path.dirname(src)
        cands = [t] if t.endswith(".md") else [t, t + ".md"]
        for c in cands:
            paths = [os.path.normpath(os.path.join(here, c))] if here else []
            paths.append(os.path.normpath(c))
            for p in (x.replace(os.sep, "/") for x in paths):
                if p in self.files:
                    return "ok", [p]
                if markdown and p in self.dirs:
                    return "ok", []
        for c in cands:
            if "/" in c:
                hits = [f for f in self.files if f.endswith("/" + c)]
            else:
                hits = self.by_name.get(c, [])
            if len(hits) == 1:
                return "ok", hits
            if len(hits) > 1:
                same = [h for h in hits if os.path.dirname(h) == here]
                if len(same) == 1:
                    return "ok", same
                return "ambiguous", sorted(hits)
        return "missing", []

    def links(self, rel):
        """Links in a doc: (target, is a markdown link)."""
        text = self.read(rel)
        if rel.endswith(".excalidraw.md"):
            text = text.split("%%")[0]
        body = strip_code(text)
        out = []
        for m in WIKI.finditer(body):
            raw = m.group(1).replace("\\|", "|")
            out.append((raw.split("|")[0].split("#")[0].split("^")[0].rstrip("\\"), False))
        for m in MDLINK.finditer(body):
            url = m.group(1).strip("<>")
            if SCHEME.match(url) or url.startswith("#"):
                continue
            out.append((url.split("#")[0], True))
        return out

    def nearest(self, d, folder_doc):
        """The nearest folder guide at or above folder d, or None."""
        while True:
            cand = f"{d}/{folder_doc}" if d else folder_doc
            if cand in self.files:
                return cand
            if not d:
                return None
            d = os.path.dirname(d)


def check(root, cfg_path=None):
    """Check a vault. Returns (number of docs, {kind: [lines]}, [(kind, line, {related files})])."""
    root = os.path.abspath(root)
    cfg = load_config(root, cfg_path)
    v = Vault(root)
    FD, INDEX = cfg["folder_doc"], cfg["index"]
    skipped = skipper(cfg)
    out = {k: [] for k in ERR + WARN}
    items = []

    def add(kind, line, *files):
        out[kind].append(line)
        items.append((kind, line, {f for f in files if f}))

    docs = sorted(f for f in v.files if f.endswith(".md") and not skipped(os.path.dirname(f)))

    # 1. links
    for f in docs:
        for target, md in v.links(f):
            state, hits = v.resolve(target, f, md)
            if state == "missing":
                add("broken link", f"{f} → {target}", f)
            elif state == "ambiguous":
                add("ambiguous link", f"{f} → {target} ({', '.join(hits)})", f)

    # 2. folder guides list their docs (the nearest guide above, exact links only)
    cache = {}

    def listed(fd):
        if fd not in cache:
            got = set()
            for target, md in v.links(fd):
                state, hits = v.resolve(target, fd, md)
                if state == "ok":
                    got.update(hits)
            cache[fd] = (got, v.read(fd))
        return cache[fd]

    for top in sorted(d for d in v.dirs if "/" not in d and not skipped(d)):
        if f"{top}/{FD}" not in v.files:
            add("top folder without guide", f"{top}/")
    top_ok = special_docs(cfg) | {FD}
    leave = cfg["unlisted_ok"]
    for f in docs:
        d = os.path.dirname(f)
        if os.path.basename(f) == FD or f == INDEX:
            continue
        if any(f == x or (x.endswith("/") and f.startswith(x)) for x in leave):
            continue
        if not d:
            if f not in top_ok:
                add("doc at top level", f, f)
            continue
        fd = v.nearest(d, FD)
        if fd and f not in listed(fd)[0]:
            add("unlisted doc", f"{f} (see: {fd})", f, fd)
    for d in sorted(v.dirs):
        if "/" not in d or skipped(d) or f"{d}/{FD}" in v.files:
            continue
        if any(x.endswith("/") and (d + "/").startswith(x) for x in leave):
            continue
        fd = v.nearest(os.path.dirname(d), FD)
        if fd is None:
            continue
        rel = os.path.relpath(d, os.path.dirname(fd) or ".").replace(os.sep, "/")
        text = listed(fd)[1]
        if f"`{rel}`" not in text and f"`{rel}/`" not in text:
            add("unlisted subfolder", f"{d}/ (see: {fd})", fd)
    if cfg["changelog"] and cfg["changelog"] not in v.files:
        add("missing changelog", cfg["changelog"])

    # 3. header lines
    keys = cfg["header_keys"]
    exempt = set(cfg["no_header"])
    for f in docs if keys else []:
        if f in exempt or not is_content(cfg, f):
            continue
        top = v.read(f).splitlines()[:15]
        found = {k: next((l for l in top if header_re(k).match(l)), None) for k in keys}
        miss = [k for k, l in found.items() if l is None]
        if miss:
            add("header", f"{f}: no {', '.join(miss)}", f)
        for k, line in found.items():
            if line is None:
                continue
            val = line.split(":", 1)[1].strip()
            if not val:
                add("header", f"{f}: {k} is empty", f)
            elif k in cfg["date_keys"] and not re.match(r"\d{4}-\d{2}-\d{2}", val):
                add("header", f"{f}: {k} is not YYYY-MM-DD ({val})", f)

    # 4. stale summaries and answers (fingerprints in .vault/state.json)
    state = load_state(root)
    stale = set(stale_docs(v, cfg, state))
    for f in sorted(stale):
        add("stale summary", f"{f}: the body changed after its {cfg['summary_key']} was last confirmed", f)
    for row, changed in stale_answers(v, cfg, state):
        add("stale answer", f"{cfg['answers']}: \"{row['q']}\" cites {', '.join(changed)}, changed since",
            cfg["answers"], *changed)

    # 5. doc table cells equal the header lines (table_keys). A stale summary carries the mark.
    tkeys = cfg["table_keys"]
    rows_of = {}

    def doc_rows(fd):
        """{doc: [(header cells, cells)]} from the tables of a guide, grouped by the doc each row links to."""
        if fd not in rows_of:
            got = {}
            for head, body in tables(v.read(fd).splitlines()):
                for _, cells in body:
                    doc = row_doc(v, fd, cells)
                    if doc:
                        got.setdefault(doc, []).append((head, cells))
            rows_of[fd] = got
        return rows_of[fd]

    for f in docs if tkeys else []:
        d = os.path.dirname(f)
        if not d or f in exempt or not is_content(cfg, f):
            continue
        fd = v.nearest(d, FD)
        if not fd or f not in listed(fd)[0]:
            continue                            # an unlisted doc was reported above
        vals = header_values(v.read(f), tkeys)
        rows = doc_rows(fd).get(f, [])
        bad = []
        for k in tkeys:
            if not vals[k]:
                continue                        # a missing header line was reported above
            want = table_value(cfg, k, vals[k], d, os.path.dirname(fd), f in stale)
            ok = False
            for head, cells in rows:
                names = [norm_cell(h) for h in head]
                if k in names and names.index(k) < len(cells) and norm_cell(cells[names.index(k)]) == norm_cell(want):
                    ok = True
            if not ok:
                bad.append(k)
        if bad:
            add("table differs from header", f"{f}: {', '.join(bad)} (see: {fd})", f, fd)

    # 6. recent changes in the index (recent)
    cl = cfg["changelog"]
    rdoc = cfg["recent_file"] or INDEX
    if cfg["recent"] and cl and cl in v.files and (rdoc in v.files or cfg["recent_file"]):
        want = recent_lines(v.read(cl), cfg["recent"], os.path.dirname(cl), os.path.dirname(rdoc))
        ilines = v.read(rdoc).splitlines() if rdoc in v.files else []
        sec = section(ilines, cfg["recent_heading"])
        have = [l.strip() for l in ilines[sec[0] + 1:sec[1]] if l.strip()] if sec else None
        if have is None:
            add("recent changes", f"{rdoc}: no '{cfg['recent_heading']}' section", rdoc, cl)
        elif [norm_cell(x) for x in have] != [norm_cell(x) for x in want]:
            add("recent changes", f"{rdoc}: '{cfg['recent_heading']}' differs from the last lines of {cl}", rdoc, cl)

    # 7. large docs (max_doc_chars)
    limit = cfg["max_doc_chars"]
    for f in docs if limit else []:
        if f in exempt or not is_content(cfg, f):
            continue
        n = len(v.read(f))
        if n > limit:
            add("large doc", f"{f}: {n:,} characters (limit {limit:,})", f)

    for f in sorted(set(v.unread)):
        add("unreadable", f, f)

    return len(docs), out, items


def table_value(cfg, key, value, doc_dir, guide_dir, stale):
    """What a doc table cell should hold for a header value. A stale summary carries the mark."""
    cell = to_cell(relink(value, doc_dir, guide_dir))
    return cfg["stale_mark"] + cell if stale and key == cfg["summary_key"] else cell


HINTS = {
    "table differs from header": "vault_sync.py fixes it. If it stays, the doc table has no column of that name: add the column",
    "recent changes": "vault_sync.py fixes it",
    "unlisted doc": "if you made the doc in this conversation, add it to that folder's doc table. If the user made it by hand, see `python3 .vault/vault_tidy.py .`",
    "large doc": "split it by topic and leave the summary and links to the parts in the original",
    "stale summary": "reread the doc, fix its summary and status if they no longer hold, set the date to today, then run vault_sync.py",
    "stale answer": "reread the cited doc and rewrite the answer, or remove the mark if it still holds, then run vault_sync.py",
}


def report(root, cfg_path=None):
    ndocs, out, _ = check(root, cfg_path)
    for k in ERR:
        for line in out[k]:
            print(f"error {k}: {line}")
    for k in WARN:
        for line in out[k]:
            print(f"warning {k}: {line}")
    ne = sum(len(out[k]) for k in ERR)
    nw = sum(len(out[k]) for k in WARN)
    print(f"{ndocs} docs checked, {ne} errors, {nw} warnings")
    for k in ERR + WARN:
        if out[k]:
            print(f"  {k}: {len(out[k])}" + (f". {HINTS[k]}" if k in HINTS else ""))
    return 1 if ne else 0


def main():
    args = sys.argv[1:]
    if not args:
        print(__doc__)
        return 2
    return report(args[0], args[1] if len(args) > 1 else None)


if __name__ == "__main__":
    sys.exit(main())
