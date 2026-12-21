#!/usr/bin/env python3
"""Vault tidy. Brings the index back in line after docs were written, renamed, moved or removed by hand.

Usage
  python3 vault_tidy.py <vault>              show what changed by hand and what tidying would do. Changes nothing
                                             (exit code 1 if there is something to tidy)
  python3 vault_tidy.py <vault> --apply      do the part that needs no judgement, sync, then print what is left
  python3 vault_tidy.py <vault> --move <doc> <folder/ or new path>
                                             move one doc, then tidy as with --apply
  --json   print the plan as JSON instead of text
  This script must sit next to check_vault.py and vault_sync.py.

What it finds
  - moved or renamed docs: a doc known from the last sync (.vault/state.json) or from a doc table row is no
    longer at its path, and a doc that appeared since has the same text, the same file name, or mostly the
    same lines. Renamed folders are found from the docs in them.
  - new docs: docs in no doc table. Docs at the top level, which belong in a folder
  - new folders: a top folder without a guide, a subfolder the guide above does not name
  - removed docs: known before, gone now, and nothing took their place
  - docs edited by hand: the body changed after the summary was confirmed (the check's stale summary)

What --apply does
  - gives each new top folder a guide with a doc table, and names new subfolders in the guide above
  - follows moved docs: rewrites the links that point at the old path, fixes the relative links inside a doc
    that changed folder, moves its doc table row to the guide of the new folder, keeps its fingerprint
  - takes out the doc table rows of removed docs
  - adds a row for each new doc to the doc table of the nearest guide
  - runs vault_sync.py, which fills the Summary and Status cells from the header lines
  - with "versioning": "git", notes the docs it settled in .vault/tidied, so that the commit made after this
    tidy holds them together with the index: the new docs, both paths of a moved doc, the removed docs

What it never does
  - Change the text of a doc, apart from link targets. Header lines and summaries are for whoever reads the doc.
  - Move or delete a doc, except the one named with --move.
  - Pick a folder for a doc at the top level. It names the folder whose guide shares the most words with the
    doc and prints the --move command; a reader decides.
  - Touch links to removed docs outside doc tables. They are listed under "Left for you".
"""
import json
import math
import os
import re
import sys
from urllib.parse import unquote

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True                  # leave no __pycache__ in the vault's .vault/
import check_vault as cv  # noqa: E402
import vault_sync as vs  # noqa: E402

MD = re.compile(r"(!?\[)([^\]\n]*)(\]\()(<[^>\n]+>|[^)\s]+)((?:\s+\"[^\"\n]*\")?\))")
INLINE = re.compile(r"(`[^`\n]*`)")
WORD = re.compile(r"[^\W\d_]{2,}|\d{2,}")
SIMILAR = 0.5           # share of lines a renamed doc must keep to count as the same doc
UNLIKE = 0.2            # below this a doc with the same file name is a different doc
MIN_BODY = 40           # shorter bodies are not matched by text
HEAD_LINES = 60         # lines of a top-level doc read to suggest a folder
MAX_SHOWN = 20
CMD = "python3 .vault/vault_tidy.py ."


def norm(p):
    return os.path.normpath(p).replace(os.sep, "/")


def stem(p):
    return os.path.splitext(os.path.basename(p))[0]


def find_tables(lines):
    """[{'head': cells, 'head_line': line number, 'rows': [(line number, cells)]}]. Code blocks are skipped."""
    out, cur, fence, prev = [], None, None, None
    for i, line in enumerate(lines):
        m = cv.FENCE.match(line)
        if m:
            fence = None if fence == m.group(1) else (fence or m.group(1))
            cur = prev = None
            continue
        if fence:
            continue
        cells = cv.split_row(line)
        if cells is None:
            cur = prev = None
            continue
        if cur is None:
            if prev is not None and cv.is_sep(cells):
                cur = {"head": prev[1], "head_line": prev[0], "rows": []}
                out.append(cur)
            prev = (i, cells)
            continue
        cur["rows"].append((i, cells))
    return out


def first_link(cells, here):
    """(column, vault path as written, label) of the first relative markdown link in a row, or None."""
    for col, cell in enumerate(cells):
        for m in MD.finditer(cell):
            raw = m.group(4).strip("<>")
            if m.group(1).startswith("!") or cv.SCHEME.match(raw) or raw.startswith(("#", "/")):
                continue
            path = unquote(raw.split("#")[0])
            if path:
                return col, norm(os.path.join(here, path)), m.group(2)
    return None


def as_doc(path):
    """The doc a link target names: with .md when the link left it out. None for other kinds of file."""
    ext = os.path.splitext(path)[1]
    return path if ext == ".md" else path + ".md" if not ext else None


def to_url(target, here, ext=True, slash=False, angle=False):
    rel = os.path.relpath(target, here or ".").replace(os.sep, "/")
    if not ext and rel.endswith(".md"):
        rel = rel[:-3]
    if slash:
        rel += "/"
    if angle:
        return "<" + rel + ">"
    return cv.link_path(rel)


def label_of(doc):
    return stem(doc).replace("[", "(").replace("]", ")").replace("|", "\\|")


class Tidy:
    def __init__(self, root, forced=None):
        self.root = os.path.abspath(root)
        self.cfg = cv.load_config(self.root, None)
        self.skipped = cv.skipper(self.cfg)
        self.state = cv.load_state(self.root)
        self.forced = dict(forced or {})
        self.made = []                          # guides made in this run
        self.removed = set()                    # docs found gone in this run
        self.relinked = {}                      # doc -> (body print before, after, sketch after) of a link rewrite
        self.dropped = []                       # cells of a moved row that the new table has no column for
        self.load()

    def load(self):
        self.v = cv.Vault(self.root)
        _, self.out, _ = cv.check(self.root)

    # ------------------------------------------------------------ small helpers

    def exists(self, p):
        return p in self.v.files or p in self.v.dirs

    def docs(self):
        """Every markdown file that is checked."""
        return sorted(f for f in self.v.files if f.endswith(".md") and not self.skipped(os.path.dirname(f)))

    def content(self):
        return [f for f in self.docs() if cv.is_content(self.cfg, f)]

    def guides(self):
        return vs.guides(self.v, self.cfg, self.skipped)

    def guide_of(self, doc):
        d = os.path.dirname(doc)
        return self.v.nearest(d, self.cfg["folder_doc"]) if d else None

    def prints(self, doc):
        text = self.v.read(doc)
        return dict(cv.doc_prints(text, self.cfg), sig=cv.sketch(text, self.cfg),
                    size=len(cv.body_of(text, self.cfg)))

    # ------------------------------------------------------------ what changed

    def orphans(self):
        """[(guide, doc path)] for table rows of guides whose doc link points at nothing."""
        out = []
        for fd in self.guides():
            here = os.path.dirname(fd)
            for t in find_tables(self.v.read(fd).splitlines()):
                for _, cells in t["rows"]:
                    hit = first_link(cells, here)
                    if not hit or "<" in hit[1] or hit[1].startswith("../"):
                        continue
                    doc = as_doc(hit[1])
                    if doc and not self.exists(hit[1]) and doc not in self.v.files and (fd, doc) not in out:
                        out.append((fd, doc))
        return out

    def known_gone(self, orphans):
        """{old path: fingerprint or None} for docs known before that are no longer at their path."""
        known = {}
        for src in (self.state["docs"], self.state["gone"]):
            for f, p in src.items():
                if (f not in self.v.files and isinstance(p, dict) and cv.is_content(self.cfg, f)
                        and not self.skipped(os.path.dirname(f))):
                    known.setdefault(f, p)
        for _, old in orphans:
            known.setdefault(old, None)
        for old in self.forced:
            known.setdefault(old, None)
        return known

    def match(self, known, loose):
        """{old: (new, how)}: which doc now in the vault each gone doc became."""
        content = self.content()
        sdocs = self.state["docs"]
        cur = {}

        def now(c):
            if c not in cur:
                cur[c] = self.prints(c)
            return cur[c]

        def cands(p):
            since = (p or {}).get("n", 0)
            return [c for c in content if c not in used and (
                c in loose or c not in sdocs or (since and sdocs[c].get("n", 0) >= since))]

        moved = {o: (n, "as asked") for o, n in self.forced.items()}
        used = set(self.forced.values())
        olds = [o for o in sorted(known) if o not in moved]
        for o in olds:                          # 1. the same text
            p = known[o]
            if not p or not p.get("body"):
                continue
            hits = [c for c in cands(p) if now(c)["body"] == p["body"] and now(c)["size"] >= MIN_BODY]
            if len(hits) > 1:
                hits = [c for c in hits if os.path.basename(c) == os.path.basename(o)]
            if len(hits) == 1:
                moved[o] = (hits[0], "same text")
                used.add(hits[0])
        for o in olds:                          # 2. the same file name
            if o in moved:
                continue
            p = known[o] or {}
            hits = [c for c in cands(p) if os.path.basename(c) == os.path.basename(o)]
            if len(hits) == 1 and not (p.get("sig") and cv.alike(p["sig"], now(hits[0])["sig"]) < UNLIKE):
                moved[o] = (hits[0], "same file name")
                used.add(hits[0])
        for o in olds:                          # 3. mostly the same lines
            p = known[o] or {}
            if o in moved or not p.get("sig"):
                continue
            scored = sorted(((cv.alike(p["sig"], now(c)["sig"]), c) for c in cands(p)), reverse=True)
            if scored and scored[0][0] >= SIMILAR and (len(scored) == 1 or scored[0][0] - scored[1][0] >= 0.15):
                moved[o] = (scored[0][1], f"{scored[0][0]:.0%} of the lines are the same")
                used.add(scored[0][1])
        return moved

    def dir_map(self, pairs):
        """{old folder: new folder} for folders that were renamed, read from the docs that moved with them."""
        out, bad = {}, set()
        for o, n in pairs.items():
            a, b = o.split("/")[:-1], n.split("/")[:-1]
            while a and b and a[-1] == b[-1]:
                a.pop()
                b.pop()
            od, nd = "/".join(a), "/".join(b)
            if not od or not nd or od in self.v.dirs or nd not in self.v.dirs:
                continue
            if out.setdefault(od, nd) != nd:
                bad.add(od)
        return {k: v for k, v in out.items() if k not in bad}

    def suggest(self, doc):
        """(top folder, clear) for the folder whose guide shares the most words with the doc, or (None, False)."""
        FD = self.cfg["folder_doc"]
        tops = [d for d in sorted(self.v.dirs) if "/" not in d and not self.skipped(d) and f"{d}/{FD}" in self.v.files]
        if not tops:
            return None, False
        prof = {}
        for d in tops:
            text = d + "\n" + self.v.read(f"{d}/{FD}") + "\n" + "\n".join(
                stem(f) for f in self.v.files if f.startswith(d + "/") and f.endswith(".md"))
            prof[d] = set(WORD.findall(text.lower()))
        text = stem(doc) + "\n" + "\n".join(self.v.read(doc).splitlines()[:HEAD_LINES])
        words = set(WORD.findall(text.lower()))
        df = {w: sum(1 for d in tops if w in prof[d]) for w in words}
        score = {d: sum(math.log((len(tops) + 1) / df[w]) for w in words if w in prof[d]) for d in tops}
        only = {d: sum(1 for w in words if w in prof[d] and df[w] < max(2, len(tops))) for d in tops}
        best = sorted(tops, key=lambda d: (-score[d], d))
        if score[best[0]] <= 0:
            return None, False
        second = score[best[1]] if len(best) > 1 else 0.0
        return best[0], only[best[0]] >= 2 and score[best[0]] >= 1.5 * second

    def unindexed(self, dirmap=None):
        """Top folders with a guide that the index does not link to, in a vault whose index links to the others."""
        idx, FD = self.cfg["index"], self.cfg["folder_doc"]
        if idx not in self.v.files:
            return []
        here = os.path.dirname(idx)
        linked = set()
        for target, md in self.v.links(idx):
            if md:
                linked.add(norm(os.path.join(here, unquote(target))))
            else:
                linked.update(self.v.resolve(target, idx, False)[1])
        for od, nd in (dirmap or {}).items():   # links into a renamed folder will follow it
            linked |= {nd + l[len(od):] for l in linked if l == od or l.startswith(od + "/")}
        tops = [d for d in sorted(self.v.dirs) if "/" not in d and not self.skipped(d) and f"{d}/{FD}" in self.v.files]
        out = [d + "/" for d in tops if d not in linked and f"{d}/{FD}" not in linked and f"{d}/{FD}"[:-3] not in linked]
        return out if len(out) < len(tops) else []

    def plan(self):
        v, cfg, out = self.v, self.cfg, self.out
        unlisted = [line.split(" (see: ")[0] for line in out["unlisted doc"]]
        top = list(out["doc at top level"])
        orphans = self.orphans()
        known = self.known_gone(orphans)
        moved = self.match(known, set(unlisted) | set(top)) if known else {}
        pairs = {o: n for o, (n, _) in moved.items()}
        dirmap = self.dir_map(pairs)
        fixed = self.relink(pairs, dirmap, dry=True)
        targets = set(pairs.values())
        left_out = cfg["unlisted_ok"]
        no_header = sorted({line.split(": no ")[0] for line in out["header"] if ": no " in line})
        no_header = [f for f in no_header if not any(f == x or (x.endswith("/") and f.startswith(x)) for x in left_out)]

        p = {"moved": [], "folders_renamed": [], "new": [], "top": [], "folders": [], "subfolders": [],
             "gone": [], "edited": [], "no_header": no_header, "links": [], "other": [], "quiet": [],
             "empty_folders": [], "unindexed": []}
        with_folder = {}                        # old doc -> the renamed folder it moved with
        for o, n in pairs.items():
            for od in sorted(dirmap, key=len, reverse=True):
                if o.startswith(od + "/") and n == dirmap[od] + o[len(od):]:
                    with_folder[o] = od
                    break
        for o, (n, how) in sorted(moved.items()):
            rows = [fd for fd, old in orphans if old == o]
            links = sum(1 for _, _, old in fixed if old == o)
            item = {"from": o, "to": n, "how": how, "rows": rows, "links": links}
            loud = rows or links or n in unlisted or n in top or o in self.forced
            (p["moved"] if loud and o not in with_folder else p["quiet"]).append(item)
        for od, nd in sorted(dirmap.items()):
            links = sum(1 for _, _, old in fixed if old == od or old.startswith(od + "/"))
            docs = sum(1 for o in with_folder if with_folder[o] == od)
            if links:
                p["folders_renamed"].append({"from": od + "/", "to": nd + "/", "docs": docs, "links": links})
        handled = {(src, lit) for src, lit, _ in fixed}
        for fd, old in orphans:
            handled |= {(fd, old), (fd, old[:-3])}
        gone = sorted(o for o in known if o not in moved)
        broken = []
        for line in out["broken link"]:
            src, _, target = line.partition(" → ")
            lit = norm(os.path.join(os.path.dirname(src), unquote(target)))
            if (src, lit) in handled or (src, target) in handled or src == cfg["recent_file"]:
                continue
            was = as_doc(lit) if as_doc(lit) in known else as_doc(target) if as_doc(target) in known else None
            if was is None:
                was = next((x for x in (as_doc(lit), as_doc(target)) if x in self.removed), None)
            broken.append({"doc": src, "target": target, "gone": was in gone or was in self.removed, "was": was})
        p["links"] = broken
        for o in gone:
            rows = [fd for fd, old in orphans if old == o]
            links = sum(1 for b in broken if b["was"] == o)
            (p["gone"] if rows or links else p["quiet"]).append({"doc": o, "rows": rows, "links": links})
        for d in unlisted:
            if d not in targets:
                p["new"].append({"doc": d, "guide": self.guide_of(d), "header": d not in no_header})
        for d in top:
            fits, clear = self.suggest(d)
            p["top"].append({"doc": d, "fits": fits and fits + "/", "clear": clear, "header": d not in no_header})
        for line in out["top folder without guide"]:
            d = line.rstrip("/")
            n = sum(1 for f in v.files if f.startswith(d + "/") and f.endswith(".md"))
            (p["folders"] if n else p["empty_folders"]).append({"folder": d + "/", "docs": n})
        for line in out["unlisted subfolder"]:
            d, _, rest = line.partition("/ (see: ")
            p["subfolders"].append({"folder": d + "/", "guide": rest.rstrip(")")})
        p["edited"] = [line.split(": the body changed")[0] for line in out["stale summary"]]
        p["unindexed"] = self.unindexed(dirmap)
        skip = ("broken link", "unlisted doc", "doc at top level", "top folder without guide",
                "unlisted subfolder", "table differs from header", "recent changes")
        p["other"] = [f"{k}: {line}" for k in cv.ERR if k not in skip for line in out[k]]
        self._moved, self._orphans, self._known = moved, orphans, known
        return p

    # ------------------------------------------------------------ links

    def relink(self, pairs, dirmap, dry):
        """Rewrite links that point at a moved doc or into a renamed folder, and the relative links of a doc
        that changed folder. Returns [(doc, target as written, old vault path)] for every link rewritten."""
        if not pairs:
            return []
        new_of = {n: o for o, n in pairs.items()}
        fixed = []
        for src in self.docs():
            if src.endswith(".excalidraw.md"):
                continue
            fixed += self.relink_doc(src, new_of.get(src), pairs, dirmap, dry)
        return fixed

    def retarget(self, bases, t, pairs, dirmap):
        """(new vault path, old vault path, whether the link named the extension) for a link target that no
        longer holds, or None to leave it. bases: the folder of the doc, then the folder it came from."""
        first = norm(os.path.join(bases[0], t))
        if first in (".", "..") or first.startswith("../") or self.exists(first) or first + ".md" in self.v.files:
            return None
        for b in bases:
            lit = norm(os.path.join(b, t))
            for c, ext in ((lit, True), (lit + ".md", False)):
                if c in pairs:
                    return pairs[c], c, ext
                for od in sorted(dirmap, key=len, reverse=True):
                    if c == od or c.startswith(od + "/"):
                        n = dirmap[od] + c[len(od):]
                        if self.exists(n):
                            return n, c, ext
                if b != bases[0] and self.exists(c):
                    return c, c, ext
        return None

    def relink_doc(self, src, old_src, pairs, dirmap, dry):
        try:
            raw = vs.read_raw(self.v.real[src])
        except (OSError, UnicodeDecodeError):
            return []
        here = os.path.dirname(src)
        bases = [here]
        if old_src is not None and os.path.dirname(old_src) != here:
            bases.append(os.path.dirname(old_src))
        fixed = []

        def fix_md(m):
            url = m.group(4)
            rawurl = url.strip("<>")
            if cv.SCHEME.match(rawurl) or rawurl.startswith(("#", "/")):
                return m.group(0)
            path, sep, frag = rawurl.partition("#")
            t = unquote(path)
            if not t:
                return m.group(0)
            hit = self.retarget(bases, t, pairs, dirmap)
            if not hit:
                return m.group(0)
            new, old, ext = hit
            label = m.group(2)
            if label == stem(old) and stem(new) != stem(old):
                label = label_of(new)
            for od, nd in dirmap.items():
                if label == os.path.basename(od) and (old == od or old.startswith(od + "/")):
                    label = os.path.basename(nd)
            fixed.append((src, norm(os.path.join(here, t)), old))
            return (m.group(1) + label + m.group(3)
                    + to_url(new, here, ext, t.endswith("/"), url.startswith("<")) + sep + frag + m.group(5))

        def fix_wiki(m):
            inner = m.group(1)
            mt = re.match(r"^(.*?)((?:\\?\||#|\^).*)?$", inner, re.S)
            t, rest = mt.group(1), mt.group(2) or ""
            if not t.strip() or self.v.resolve(t, src, False)[0] != "missing":
                return m.group(0)
            want = cv.nfc(t).strip().lstrip("/")
            ext = want.endswith(".md")
            c = want if ext else want + ".md"
            new = next((pairs[x] for x in (norm(os.path.join(b, c)) for b in bases + [""]) if x in pairs), None)
            if new is None and "/" not in c:
                olds = [o for o in pairs if os.path.basename(o) == c]
                new = pairs[olds[0]] if len(olds) == 1 else None
            if new is None:
                return m.group(0)
            short = "/" not in want and len(self.v.by_name.get(os.path.basename(new), [])) == 1
            name = os.path.basename(new) if short else new
            fixed.append((src, t, next(o for o, n in pairs.items() if n == new)))
            return m.group(0)[:m.group(0).index("[[")] + "[[" + (name if ext else name[:-3]) + rest + "]]"

        out, fence = [], None
        for line in raw.splitlines(keepends=True):
            m = cv.FENCE.match(line)
            if m:
                fence = None if fence == m.group(1) else (fence or m.group(1))
                out.append(line)
                continue
            if fence:
                out.append(line)
                continue
            parts = INLINE.split(line)
            for i in range(0, len(parts), 2):
                parts[i] = cv.WIKI.sub(fix_wiki, MD.sub(fix_md, parts[i]))
            out.append("".join(parts))
        new_text = "".join(out)
        if new_text != raw and not dry:
            vs.write_raw(self.v.real[src], new_text)
            self.v.cache.pop(src, None)
            self.relinked[src] = (cv.digest(cv.body_of(raw, self.cfg)), cv.digest(cv.body_of(new_text, self.cfg)),
                                  cv.sketch(new_text, self.cfg))
        return fixed

    # ------------------------------------------------------------ doc tables

    def doc_table(self, fd, lines):
        """The table of a guide that lists its docs, with the column that holds the link, or None."""
        here = os.path.dirname(fd)
        best, top = None, 0
        tabs = find_tables(lines)
        for t in tabs:
            cols = []
            for _, cells in t["rows"]:
                hit = first_link(cells, here)
                doc = as_doc(hit[1]) if hit else None
                if doc in self.v.files and self.guide_of(doc) == fd:
                    cols.append(hit[0])
            if len(cols) > top:
                best, top = t, len(cols)
                t["link_col"] = max(set(cols), key=cols.count)
        if best is None:
            keys = set(self.cfg["table_keys"])
            best = next((t for t in tabs if keys & {cv.norm_cell(h) for h in t["head"]}), None)
            if best is not None:
                best["link_col"] = 0
        return best

    def shape(self):
        """(header cells, heading line) of the doc tables in this vault, so that new ones look the same."""
        heads, headings = [], []
        for fd in self.guides():
            if fd in self.made:
                continue
            lines = self.v.read(fd).splitlines()
            t = self.doc_table(fd, lines)
            if t is None:
                continue
            heads.append(tuple(t["head"]))
            above = next((l for l in reversed(lines[:t["head_line"]]) if l.strip()), "")
            if re.match(r"^#{1,6}\s", above):
                headings.append(above.strip())
        head = list(max(set(heads), key=heads.count)) if heads else ["Doc"] + (
            self.cfg["table_keys"] or ["Summary", "Status"])
        return head, (max(set(headings), key=headings.count) if headings else "## Docs")

    def add_row(self, fd, doc, carry=None, carry_dir=None):
        """Add a row for a doc to the doc table of a guide. carry: (header cells, cells) of its old row."""
        raw = vs.read_raw(self.v.real[fd])
        nl = "\r\n" if "\r\n" in raw else "\n"
        lines, ends = vs.split_keep(raw)
        here = os.path.dirname(fd)
        link = f"[{label_of(doc)}]({to_url(doc, here)})"
        t = self.doc_table(fd, lines)
        if t is None:
            head, heading = self.shape()
            block = [heading, "", "| " + " | ".join(head) + " |", "|" + "---|" * len(head),
                     "| " + " | ".join([link] + [""] * (len(head) - 1)) + " |"]
            if lines and lines[-1].strip():
                block = [""] + block
            if ends and ends[-1] == "":
                ends[-1] = nl
            lines += block
            ends += [nl] * len(block)
        else:
            cells = [""] * len(t["head"])
            col = min(t["link_col"], len(cells) - 1)
            cells[col] = link
            if carry:
                names = [cv.norm_cell(h) for h in carry[0]]
                for j, h in enumerate(t["head"]):
                    k = names.index(cv.norm_cell(h)) if cv.norm_cell(h) in names else -1
                    if j != col and 0 <= k < len(carry[1]) and MD.search(carry[1][k]) is None:
                        cells[j] = carry[1][k]
                    elif j != col and 0 <= k < len(carry[1]):
                        cells[j] = cv.relink(carry[1][k], carry_dir or "", here)
            if carry:
                have = {cv.norm_cell(h) for h in t["head"]}
                self.dropped += [f"{doc}: {cv.norm_cell(h)} was \"{carry[1][k]}\" (no such column in {fd})"
                                 for k, h in enumerate(carry[0]) if k < len(carry[1]) and carry[1][k].strip()
                                 and cv.norm_cell(h) not in have and first_link([carry[1][k]], "") is None]
            at = (t["rows"][-1][0] if t["rows"] else t["head_line"] + 1) + 1
            first = lines[t["head_line"]]
            indent = first[:len(first) - len(first.lstrip())]
            if at - 1 < len(ends) and ends[at - 1] == "":
                ends[at - 1] = nl
            lines.insert(at, indent + "| " + " | ".join(cells) + " |")
            ends.insert(at, nl)
        vs.write_raw(self.v.real[fd], vs.join_keep(lines, ends))
        self.v.cache.pop(fd, None)

    def take_row(self, fd, targets):
        """Remove the row of a guide whose doc link is one of targets. Returns (header cells, cells) or None."""
        raw = vs.read_raw(self.v.real[fd])
        lines, ends = vs.split_keep(raw)
        here = os.path.dirname(fd)
        for t in find_tables(lines):
            for i, cells in t["rows"]:
                hit = first_link(cells, here)
                if hit and (hit[1] in targets or as_doc(hit[1]) in targets):
                    del lines[i], ends[i]
                    vs.write_raw(self.v.real[fd], vs.join_keep(lines, ends))
                    self.v.cache.pop(fd, None)
                    return t["head"], cells
        return None

    def lists(self, fd, doc):
        here = os.path.dirname(fd)
        return any(first_link(cells, here) and as_doc(first_link(cells, here)[1]) == doc
                   for t in find_tables(self.v.read(fd).splitlines()) for _, cells in t["rows"])

    # ------------------------------------------------------------ folders

    def make_guide(self, top):
        head, heading = self.shape()
        text = "\n".join([f"# {top}", "", heading, "", "| " + " | ".join(head) + " |", "|" + "---|" * len(head)])
        rel = f"{top}/{self.cfg['folder_doc']}"
        with open(os.path.join(self.root, rel), "w", encoding="utf-8", newline="") as fh:
            fh.write(text + "\n")
        self.made.append(rel)

    def name_subfolder(self, fd, d):
        rel = os.path.relpath(d, os.path.dirname(fd) or ".").replace(os.sep, "/")
        raw = vs.read_raw(self.v.real[fd])
        nl = "\r\n" if "\r\n" in raw else "\n"
        lines, ends = vs.split_keep(raw)
        for i, line in enumerate(lines):
            m = re.match(r"^(\s*Subfolders?\s*:\s*)(.*)$", line, re.I)
            if m:
                rest = m.group(2)
                none = re.match(r"^none\b", rest, re.I)
                lines[i] = m.group(1) + (f"`{rel}/`" + rest[none.end():] if none else f"`{rel}/`, " + rest)
                break
        else:
            if lines and lines[-1].strip():
                lines.append("")
                ends[-1] = ends[-1] or nl
                ends.append(nl)
            if ends and ends[-1] == "":
                ends[-1] = nl
            lines.append(f"Subfolders: `{rel}/`.")
            ends.append(nl)
        vs.write_raw(self.v.real[fd], vs.join_keep(lines, ends))
        self.v.cache.pop(fd, None)

    # ------------------------------------------------------------ apply

    def apply(self):
        """Do the part of the plan that needs no judgement. Returns (what was done, what is left)."""
        before = self.plan()
        done = {k: before[k] for k in ("moved", "folders_renamed", "new", "folders", "subfolders", "gone")}
        moved, orphans, known = self._moved, self._orphans, self._known
        pairs = {o: n for o, (n, _) in moved.items()}

        for item in before["folders"]:          # 1. guides for new folders, names for new subfolders
            self.make_guide(item["folder"].rstrip("/"))
        if before["folders"]:
            self.load()
        for line in self.out["unlisted subfolder"]:
            d, _, rest = line.partition("/ (see: ")
            self.name_subfolder(rest.rstrip(")"), d)
        done["subfolders"] = [{"folder": l.partition("/ (see: ")[0] + "/", "guide": l.partition("/ (see: ")[2].rstrip(")")}
                              for l in self.out["unlisted subfolder"]]

        self.relink(pairs, self.dir_map(pairs), dry=False)    # 2. moved docs: links, then rows
        FD = self.cfg["folder_doc"]
        for fd, old in orphans:
            if old not in pairs:
                self.take_row(fd, {old})        # 3. rows of removed docs
                continue
            new = pairs[old]
            ng = self.guide_of(new)
            if ng and ng != fd:
                row = self.take_row(fd, {new})
                if not self.lists(ng, new):
                    self.add_row(ng, new, row, os.path.dirname(fd))
        keep = ("body", "summary", "date", "sig", "stale")
        for old in known:
            p = self.state["docs"].pop(old, None) or self.state["gone"].pop(old, None)
            self.state["gone"].pop(old, None)
            if old in pairs and isinstance(p, dict):
                self.state["docs"][pairs[old]] = dict({k: p[k] for k in keep if k in p}, n=p.get("n", 0))
        for src, (was, now, sig) in self.relinked.items():   # a rewritten link target is not an edit of the doc
            p = self.state["docs"].get(src)
            if isinstance(p, dict) and p.get("body") == was:
                p.update(body=now, sig=sig)
        self.removed = {o for o in known if o not in pairs}
        for a in self.state["answers"].values():
            if isinstance(a, dict) and isinstance(a.get("src"), dict):
                a["src"] = {pairs.get(k, k): v for k, v in a["src"].items()}

        self.load()                             # 4. rows for docs in no doc table
        listed = []
        for line in self.out["unlisted doc"]:
            doc, _, rest = line.partition(" (see: ")
            self.add_row(rest.rstrip(")"), doc)
            listed.append(doc)
        if self.cfg["versioning"] == "git":     # the next commit takes the docs this tidy settled
            paths = list(known) + list(pairs.values()) + listed + list(self.relinked) + self.made
            if paths:
                with open(os.path.join(self.root, cv.TIDIED), "a", encoding="utf-8") as fh:
                    fh.write("".join(p + "\n" for p in dict.fromkeys(paths)))

        path = os.path.join(self.root, cv.STATE)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(self.state, fh, ensure_ascii=False, indent=1, sort_keys=True)
        vs.sync(self.root)                      # 5. cells, recent changes, marks, graph links
        self.state = cv.load_state(self.root)
        self.forced = {}
        self.load()
        left = self.plan()
        left["made"] = list(self.made)
        left["dropped"] = list(self.dropped)
        return done, left


# ---------------------------------------------------------------- output

def count(p):
    """How many things in a plan the script would tidy or a reader has to place."""
    return sum(len(p[k]) for k in ("moved", "folders_renamed", "new", "top", "folders", "subfolders", "gone"))


def summary(p):
    """The plan in one line, for the hooks."""
    folders = len(p["folders"]) + len(p["subfolders"])
    parts = [(len(p["moved"]) + len(p["folders_renamed"]), "moved or renamed"), (len(p["new"]), "new"),
             (len(p["top"]), "at the top level"), (folders, "new folder" if folders == 1 else "new folders"),
             (len(p["gone"]), "removed"), (len(p["edited"]), "edited without a summary review")]
    return ", ".join(f"{n} {what}" for n, what in parts if n)


def key(p):
    """Changes when the plan does, so that the hooks bring up each state of the vault once."""
    seen = {k: p[k] for k in ("moved", "folders_renamed", "new", "top", "folders", "subfolders", "gone", "edited")}
    return cv.digest(json.dumps(seen, ensure_ascii=False, sort_keys=True))


def plural(n, word):
    return f"{n} {word}" + ("" if n == 1 else "s")


def shown(lines, out):
    out += ["  " + l for l in lines[:MAX_SHOWN]]
    if len(lines) > MAX_SHOWN:
        out.append(f"  and {len(lines) - MAX_SHOWN} more (--json lists all)")


def part_one(p, verbs):
    """Lines for the part the script does. verbs: (will, done) wording picked by the caller."""
    out = []

    def head(n, what, effect):
        out.append(f"{what} ({n}): {effect[verbs]}")

    if p["moved"]:
        head(len(p["moved"]), "Moved or renamed", ("links and doc table rows will follow",
                                                   "links and doc table rows now follow"))
        shown([f"{m['from']} → {m['to']} ({m['how']}" + (f", {plural(m['links'], 'link')}" if m["links"] else "") + ")"
               for m in p["moved"]], out)
    if p["folders_renamed"]:
        head(len(p["folders_renamed"]), "Renamed folders", ("links into them will follow", "links into them now follow"))
        shown([f"{m['from']} → {m['to']} ({plural(m['docs'], 'doc')}, {plural(m['links'], 'link')})"
               for m in p["folders_renamed"]], out)
    if p["new"]:
        head(len(p["new"]), "New docs", ("each gets a row in its folder's doc table", "listed in their folder's doc table"))
        shown([f"{m['doc']}" + ("" if m["header"] else " (no header lines)") for m in p["new"]], out)
    if p["folders"]:
        head(len(p["folders"]), "New folders", ("each gets a guide that lists its docs", "each got a guide that lists its docs"))
        shown([f"{m['folder']} ({plural(m['docs'], 'doc')})" for m in p["folders"]], out)
    if p["subfolders"]:
        head(len(p["subfolders"]), "New subfolders", ("named in the guide above", "named in the guide above"))
        shown([f"{m['folder']} (in {m['guide']})" for m in p["subfolders"]], out)
    if p["gone"]:
        head(len(p["gone"]), "Removed docs", ("their doc table rows go", "their doc table rows were taken out"))
        shown([m["doc"] + (f" ({plural(m['links'], 'link')} still to it)" if m["links"] else "") for m in p["gone"]], out)
    return out


def part_two(p):
    """Lines for what needs a reader: the script does none of these."""
    out = []
    if p["top"]:
        out.append(f"Docs at the top level ({len(p['top'])}): read the first lines and move each into a folder")
        lines = []
        for m in p["top"]:
            if m["fits"]:
                lines.append(f"{m['doc']}: " + ("fits " if m["clear"] else "a guess, ") + m["fits"]
                             + f". {CMD} --move \"{m['doc']}\" \"{m['fits']}\"")
            else:
                lines.append(f"{m['doc']}: no folder stands out")
        shown(lines, out)
    if p["no_header"]:
        out.append(f"Docs without header lines ({len(p['no_header'])}): read each and write the header lines under its "
                   "title. Change nothing else in it")
        shown(p["no_header"], out)
    if p["edited"]:
        out.append(f"Docs edited by hand ({len(p['edited'])}): reread each, fix its summary and status if they no "
                   "longer hold, set the date to today")
        shown(p["edited"], out)
    if p["unindexed"]:
        out.append(f"Folders the index does not name ({len(p['unindexed'])}): add a row for each to the task table of "
                   "the index, in the words someone would ask for it")
        shown(p["unindexed"], out)
    made = p.get("made") or []
    if made:
        out.append(f"New guides ({len(made)}): say in each what the folder is for")
        shown(made, out)
    if p.get("dropped"):
        out.append(f"Cells of moved rows left out ({len(p['dropped'])}): add the column to the new table if it matters")
        shown(p["dropped"], out)
    if p["empty_folders"]:
        out.append(f"Top folders without docs ({len(p['empty_folders'])}): add each to skip_dirs in vault.json, or "
                   "give it a guide")
        shown([m["folder"] for m in p["empty_folders"]], out)
    if p["links"]:
        out.append(f"Broken links ({len(p['links'])}): point each at the doc that took its place, or keep the words "
                   "and drop the link")
        shown([f"{m['doc']} → {m['target']}" + (" (the doc was removed)" if m["gone"] else "") for m in p["links"]], out)
    if p["other"]:
        out.append(f"Other check errors ({len(p['other'])})")
        shown(p["other"], out)
    return out


def left_count(p):
    return sum(len(p[k]) for k in ("top", "no_header", "edited", "unindexed", "empty_folders", "links", "other")) + len(p.get("dropped") or [])


def text_plan(p):
    one, two = part_one(p, 0), part_two(p)
    if not one and not two:
        return ["Nothing to tidy."]
    out = ["Changed by hand since the index was last in line (nothing is changed yet)."] if one else []
    out += one
    if one:
        out += ["", f"`{CMD} --apply` does the part above."]
    if two:
        out += ["" if one else None, "Left for a reader (--apply does not do these):"]
        out += two
    return [l for l in out if l is not None]


def text_done(done, left):
    one = part_one(done, 1)
    out = (["Tidied."] + one) if one else ["Nothing to tidy by script."]
    two = part_two(left) + part_one({**left, "top": []}, 0)
    if two:
        out += ["", "Left for you:"] + two
        out += ["", "Then add one row to the changelog saying what was tidied, and run `python3 .vault/vault_sync.py .` "
                "until it shows 0 errors."]
    elif one:
        out += ["", "Add one row to the changelog saying what was tidied, then run `python3 .vault/vault_sync.py .`."]
    return out


def plan(root):
    """The plan for a vault, without changing anything. Used by the hooks."""
    return Tidy(root).plan()


def move(root, src, dst):
    """Move one doc. Returns (old, new) as vault-relative paths, or raises ValueError with the reason."""
    root = os.path.abspath(root)
    v = cv.Vault(root)

    def rel(p):
        full = os.path.abspath(p if os.path.isabs(p) else os.path.join(root, p))
        r = cv.nfc(os.path.relpath(full, root)).replace(os.sep, "/")
        if r.startswith("../") or r == ".":
            raise ValueError(f"{p} is outside the vault")
        return r

    old = rel(src)
    if old not in v.files or not old.endswith(".md"):
        raise ValueError(f"{old} is not a doc in the vault")
    is_dir = dst.endswith(("/", os.sep)) or os.path.isdir(os.path.join(root, dst))
    new = rel(dst)
    new = f"{new}/{os.path.basename(old)}" if is_dir else new if new.endswith(".md") else new + ".md"
    if new == old:
        raise ValueError("it is already there")
    if os.path.exists(os.path.join(root, new)):
        raise ValueError(f"{new} already exists")
    os.makedirs(os.path.dirname(os.path.join(root, new)) or root, exist_ok=True)
    os.rename(v.real[old], os.path.join(root, new))
    return old, new


def main():
    args = sys.argv[1:]
    flags = {a for a in args if a in ("--apply", "--json")}
    forced = None
    if "--move" in args:
        i = args.index("--move")
        if len(args) < i + 3:
            print(__doc__)
            return 2
        pair = args[i + 1:i + 3]
        args = args[:i] + args[i + 3:]
    else:
        pair = None
    args = [a for a in args if a not in flags]
    if not args or args[0] in ("-h", "--help"):
        print(__doc__)
        return 2
    root = args[0]
    if pair:
        try:
            old, new = move(root, *pair)
        except ValueError as e:
            print(f"not moved: {e}")
            return 2
        forced = {old: new}
    t = Tidy(root, forced)
    if pair or "--apply" in flags:
        done, left = t.apply()
        if "--json" in flags:
            print(json.dumps({"done": done, "left": left}, ensure_ascii=False, indent=1))
        else:
            print("\n".join(text_done(done, left)))
        return 1 if left_count(left) or count(left) else 0
    p = t.plan()
    if "--json" in flags:
        print(json.dumps(p, ensure_ascii=False, indent=1))
    else:
        print("\n".join(text_plan(p)))
    return 1 if count(p) or left_count(p) else 0


if __name__ == "__main__":
    sys.exit(main())
