#!/usr/bin/env python3
"""Find the docs that best match a few words, with their best lines and line numbers.

    python3 .vault/vault_find.py <vault> <word> [<word> ...] [--in <folder>] [--top N]

The best docs come first: path, the doc's summary line if it has one, and up to two lines that
match the most words, with their line numbers. Read only those lines next, or a few around them.

- Words match as plain text, case ignored. `a|b` means a or b.
- Short ASCII words (up to 4 letters, such as io, db, ota) match whole words only.
- Rarer words count more. A word in the path or the title counts double.
- Docs in an archive folder and in attachment folders rank lower.
- `--in <folder>` searches one folder. The name alone is enough ("01 design"); every folder
  with that name is searched.

It reads vault.json when there is one (index, folder doc, rule docs, recent file, archive dir,
skip dirs, summary key). The guide files (rules, index, folder docs, recent changes) are not
searched: they are read through the reading order instead. Only reads; changes nothing."""
import json
import math
import os
import re
import sys
import unicodedata

SKIP_DIRS = {".git", ".obsidian", ".trash", ".vault", "node_modules"}
ARCHIVE = re.compile(r"(^|/)[^/]*(archive|old|deprecated|보관)[^/]*/", re.I)
ATTACH = re.compile(r"(^|/)(assets|attachments?|_attachments|images|첨부)/", re.I)


def nfc(s):
    return unicodedata.normalize("NFC", s)


def load_cfg(root):
    cfg = {"index": "INDEX.md", "folder_doc": "CONTEXT.md", "rule_docs": ["AGENTS.md", "CLAUDE.md", "GEMINI.md"],
           "recent_file": None, "archive_dir": None, "skip_dirs": ["assets"], "summary_key": "Summary"}
    path = os.path.join(root, "vault.json")
    if os.path.isfile(path):
        try:
            with open(path, encoding="utf-8") as fh:
                cfg.update({k: v for k, v in json.load(fh).items() if k in cfg})
        except (OSError, ValueError):
            pass
    return cfg


def skipped_files(cfg):
    names = set(cfg.get("rule_docs") or []) | {"RULES.md"}
    for k in ("index", "recent_file"):
        if cfg.get(k):
            names.add(nfc(cfg[k]))
    return names


def summary_of(lines, key):
    rx = re.compile(r"\s*[-*]\s*(" + re.escape(key) + r"|Summary)\s*:\s*(.+)", re.I)
    for line in lines[:12]:
        m = rx.match(line)
        if m:
            return m.group(2).strip()
    return ""


def word_rx(word):
    alts = []
    for x in word.split("|"):
        if not x:
            continue
        e = re.escape(x)
        if re.fullmatch(r"[A-Za-z0-9_.-]{1,4}", x):
            e = r"(?<![A-Za-z0-9])" + e + r"(?![A-Za-z0-9])"
        alts.append(e)
    return re.compile("|".join(alts) or "(?!)", re.I)


def find(root, words, subs=(".",), top=5, per_doc=2, width=130):
    cfg = load_cfg(root)
    skip_names = skipped_files(cfg)
    folder_doc = nfc(cfg.get("folder_doc") or "CONTEXT.md")
    skip_dirs = SKIP_DIRS | {nfc(x) for x in cfg.get("skip_dirs") or [] if x != "assets"}
    archive = nfc(cfg["archive_dir"]).rstrip("/") + "/" if cfg.get("archive_dir") else None
    pats = [word_rx(w) for w in words]
    found = []
    for sub in subs:
        for d, ds, fs in os.walk(os.path.join(root, sub)):
            ds[:] = sorted(x for x in ds if nfc(x) not in skip_dirs and not x.startswith("."))
            for f in sorted(fs):
                if not f.endswith(".md"):
                    continue
                rel = nfc(os.path.relpath(os.path.join(d, f), root)).replace(os.sep, "/")
                if rel in skip_names or nfc(f) == folder_doc or ("/" not in rel and nfc(f) in skip_names):
                    continue
                try:
                    with open(os.path.join(d, f), encoding="utf-8", errors="replace") as fh:
                        lines = fh.read().split("\n")
                except OSError:
                    continue
                in_name = {i for i, rx in enumerate(pats) if rx.search(rel)}
                terms, hits = set(in_name), []
                for n, line in enumerate(lines, 1):
                    hit = {i for i, rx in enumerate(pats) if rx.search(line)}
                    if hit:
                        terms |= hit
                        hits.append((hit, n, line))
                if terms:
                    found.append({"rel": rel, "lines": lines, "hits": hits, "terms": terms, "name": in_name})
    if not found:
        return "No doc matches. Try other words, or read INDEX.md."
    # rarer words count more (idf); a word in the path or title counts double
    df = [sum(1 for x in found if i in x["terms"]) for i in range(len(pats))]
    idf = [math.log(1 + len(found) / (1 + n)) for n in df]
    for x in found:
        title = x["lines"][0] if x["lines"] else ""
        named = x["name"] | {i for i, rx in enumerate(pats) if rx.search(title)}
        score = sum(idf[i] for i in x["terms"]) + sum(idf[i] for i in named) + 0.15 * math.log(1 + len(x["hits"]))
        if ARCHIVE.search(x["rel"]) or (archive and x["rel"].startswith(archive)):
            score *= 0.5
        if ATTACH.search(x["rel"]):
            score *= 0.5
        x["score"] = score
    found.sort(key=lambda x: (-x["score"], x["rel"]))
    out = []
    for x in found[:top]:
        out.append(f"{x['rel']}  ({len(x['terms'])}/{len(pats)} words, {len(x['hits'])} matching lines of {len(x['lines'])})")
        summ = summary_of(x["lines"], cfg.get("summary_key") or "Summary")
        if summ:
            out.append(f"  Summary: {summ[:width]}")
        name = os.path.splitext(os.path.basename(x["rel"]))[0]
        best, seen = [], set()
        for hit, n, line in sorted(x["hits"], key=lambda h: (-sum(idf[i] for i in h[0]), h[1])):
            t = line.strip().lstrip("#").strip()
            if not t or t in seen or t in name or (n <= 2 and line.startswith("# ")):
                continue
            seen.add(t)
            best.append((n, line))
            if len(best) == per_doc:
                break
        for n, line in sorted(best):
            out.append(f"  L{n}: {line.strip()[:width]}")
    if len(found) > top:
        out.append(f"... {len(found) - top} more docs match; add a word or use --in <folder>.")
    return "\n".join(out)


def main(argv):
    if len(argv) < 2 or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 2
    root, rest = argv[0], list(argv[1:])
    for i, a in enumerate(list(rest)):
        if a.startswith("--in=") or a.startswith("--top="):
            k, v = a.split("=", 1)
            rest[i:i + 1] = [k, v]
    top, subs = 5, ["."]
    if "--top" in rest:
        i = rest.index("--top")
        top = int(rest[i + 1])
        rest = rest[:i] + rest[i + 2:]
    if "--in" in rest:
        i = rest.index("--in")
        want = nfc(rest[i + 1]).strip("/") or "."
        rest = rest[:i] + rest[i + 2:]
        if os.path.isdir(os.path.join(root, want)):
            subs = [want]
        else:
            subs = [os.path.relpath(d, root) for d, ds, fs in os.walk(root)
                    if not os.path.relpath(d, root).startswith(".")
                    and nfc(os.path.relpath(d, root)).replace(os.sep, "/").endswith(want)]
            if not subs:
                print(f"No folder named {want}.")
                return 1
    words = [nfc(w) for w in rest if w.strip()]
    if not words:
        print("Give at least one word.")
        return 2
    print(find(root, words, subs, top))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
