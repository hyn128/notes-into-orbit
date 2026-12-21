#!/usr/bin/env python3
"""Vault report. Shows from the read log how well the index actually works. Changes no file in the vault.

Usage: python3 vault_report.py <vault path> [config file] [--days N] [--json]
  --days N  only the last N days of the log (default 30).
  --json    the same as JSON.

The read log
  In a vault with "trace": true in vault.json, the hooks (vault_hooks.py) write one line per question:
  the time, the tool, the first 120 characters of the question, the vault docs read and their size in characters,
  search words, docs written, and whether a saved answer was offered. No doc text and no answers.
  Long strings of letters and digits in the question (anything that looks like a key or token) are hidden.
  The log lives outside the vault, in ~/.cache/notes-into-orbit/traces/ on this computer ($VAULT_TRACE_HOME
  moves it). Claude Code, Codex and Gemini CLI write to the same file. Delete the file to delete the log.

What it shows
  - questions, the share found through the index, characters read per question (median), weekly trend
  - questions answered from the saved answers doc
  - questions that fell back to searching and the docs they found: rows to add to or fix in the index
  - questions asked three times or more without a saved answer: rows to add to the answers doc
  - docs read most, large docs read often (split candidates), docs never read

Questions fall into six kinds
  answer  answered from a saved answer, no other doc read
  find    the ranked search `.vault/vault_find.py` was run, and no plain search
  guide   only the index and folder guides were read (the summary in the doc table was enough)
  index   a guide was read, then a doc, no search
  direct  a doc was opened without a guide (the user named it, or the AI knew the path)
  search  something was searched or a folder listed (grep, glob, find, ls and the like)
Found without a plain search = (answer + guide + index + find) / (answer + guide + index + find + search)
"""
import hashlib
import json
import os
import re
import statistics
import sys
import time
import unicodedata

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import check_vault as cv  # noqa: E402

NAME = "notes-into-orbit"
DAY = 86400
MIN_FOR_UNREAD = 20     # docs never read are shown once this many questions read the vault
MAX_ROWS = 15
REPEAT = 3              # a question asked this many times is a candidate for the answers doc
SIMILAR = 0.4           # same measure as the prompt hook
KINDS = ("answer", "guide", "index", "find", "direct", "search")
REACH = {"direct": "the index links to it", "folder": "the index reaches it through a folder guide",
         None: "the index does not reach it"}


def trace_home():
    return os.environ.get("VAULT_TRACE_HOME") or os.path.join(os.path.expanduser("~"), ".cache", NAME)


def trace_paths(root):
    """(log file, meta file), named after the real path of the vault."""
    key = hashlib.sha1(os.path.realpath(root).encode("utf-8")).hexdigest()[:16]
    d = os.path.join(trace_home(), "traces")
    return os.path.join(d, key + ".jsonl"), os.path.join(d, key + ".meta.json")


def append_record(root, rec):
    path, _ = trace_paths(root)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")


def read_meta(root):
    try:
        with open(trace_paths(root)[1], encoding="utf-8") as fh:
            d = json.load(fh)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def write_meta(root, **kw):
    d = read_meta(root)
    d.update(kw)
    path = trace_paths(root)[1]
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(d, fh)


def load_records(root, since=0):
    """One record per question. When a question was written more than once, the last line wins."""
    by_id = {}
    try:
        with open(trace_paths(root)[0], encoding="utf-8") as fh:
            for line in fh:
                try:
                    r = json.loads(line)
                except ValueError:
                    continue
                if isinstance(r, dict) and r.get("id") and isinstance(r.get("ev"), list):
                    by_id[r["id"]] = r
    except OSError:
        pass
    return sorted((r for r in by_id.values() if r.get("t", 0) >= since), key=lambda r: r.get("t", 0))


def guide_docs(cfg):
    names = set(cfg["rule_docs"]) | {cfg["index"]}
    for k in ("changelog", "answers"):
        if cfg[k]:
            names.add(cfg[k])
    return names


def is_guide(cfg, rel):
    return rel in guide_docs(cfg) or os.path.basename(rel) == cfg["folder_doc"]


def classify(cfg, rec):
    """(kind, content docs read, content docs read after a search, search words, characters read).
    kind is None when the question did not touch the vault."""
    docs, after, words = [], [], []
    seen_guide = searched = answered = found = False
    kind_direct = False
    chars = 0
    for ev in rec["ev"]:
        if not isinstance(ev, list) or len(ev) < 2:
            continue
        k, what = ev[0], ev[1]
        n = ev[2] if len(ev) > 2 and isinstance(ev[2], (int, float)) else 0
        if k == "a":
            answered = True
        elif k == "r":
            chars += n
            if not what.endswith(".md"):
                continue
            if is_guide(cfg, what):
                seen_guide = True
            else:
                if not docs and not seen_guide and not searched and not found:
                    kind_direct = True
                if what not in docs:
                    docs.append(what)
                if searched and what not in after:
                    after.append(what)
        elif k == "f":
            chars += n
            found = True
        elif k == "s":
            chars += n
            searched = True
            if what and what not in words:
                words.append(what)
    if searched:
        kind = "search"
    elif answered and not docs:
        kind = "answer"
    elif found:
        kind = "find"
    elif docs:
        kind = "direct" if kind_direct else "index"
    elif seen_guide:
        kind = "guide"
    else:
        kind = None
    return kind, docs, after, words, int(chars)


def vault_docs(root, cfg):
    """(Vault, content docs {path: characters}, characters in the whole vault, reach function)."""
    v = cv.Vault(root)
    skipped = cv.skipper(cfg)
    sizes, total = {}, 0
    for f in sorted(v.files):
        if not f.endswith(".md") or skipped(os.path.dirname(f)):
            continue
        n = len(v.read(f))
        total += n
        if not is_guide(cfg, f) and not f.endswith(".excalidraw.md"):
            sizes[f] = n
    linked = set()
    if cfg["index"] in v.files:
        for target, md in v.links(cfg["index"]):
            state, hits = v.resolve(target, cfg["index"], md)
            if state == "ok":
                linked.update(hits)

    def reach(doc):
        """How the index leads to a doc: 'direct' (the index links to it), 'folder' (the index links to its
        nearest folder guide), or None."""
        if doc in linked:
            return "direct"
        d = os.path.dirname(doc)
        while d:
            if f"{d}/{cfg['folder_doc']}" in v.files:
                return "folder" if f"{d}/{cfg['folder_doc']}" in linked else None
            d = os.path.dirname(d)
        return None
    return v, sizes, total, reach


def rate(c):
    hit = c["answer"] + c["guide"] + c["index"] + c["find"]
    den = hit + c["search"]
    return round(100 * hit / den) if den else None


def qnorm(s):
    return re.sub(r"[\W_]+", "", unicodedata.normalize("NFC", s or "").lower())


def alike(a, b):
    A = {a[i:i + 2] for i in range(len(a) - 1)}
    B = {b[i:i + 2] for i in range(len(b) - 1)}
    return 2 * len(A & B) / (len(A) + len(B)) if A and B else 0.0


def repeats(cfg, v, recs):
    """Groups of alike questions asked REPEAT times or more that have no row in the answers doc yet."""
    saved = [qnorm(r["q"]) for r in cv.answer_rows(v, cfg)]
    groups = []
    for r in recs:
        q = qnorm(r.get("q"))
        if len(q) < 6:
            continue
        for g in groups:
            if alike(q, g["key"]) >= SIMILAR:
                g["n"] += 1
                g["docs"].update(classify(cfg, r)[1])
                if r["q"] not in g["questions"]:
                    g["questions"].append(r["q"])
                break
        else:
            groups.append({"key": q, "n": 1, "questions": [r["q"]], "docs": set(classify(cfg, r)[1])})
    out = []
    for g in sorted(groups, key=lambda g: -g["n"]):
        if g["n"] >= REPEAT and not any(alike(g["key"], s) >= SIMILAR for s in saved):
            out.append({"times": g["n"], "questions": g["questions"][:3], "docs": sorted(g["docs"])[:5]})
    return out


def analyze(root, cfg_path=None, days=30, now=None):
    root = os.path.abspath(root)
    cfg = cv.load_config(root, cfg_path)
    now = now or time.time()
    recs = load_records(root, now - days * DAY)
    v, sizes, total, reach = vault_docs(root, cfg)

    counts = {k: 0 for k in KINDS}
    chars, weeks, misses, read_in = [], {}, {}, {}
    tools = {}
    for r in recs:
        kind, docs, after, words, n = classify(cfg, r)
        if not kind:
            continue
        counts[kind] += 1
        chars.append(n)
        tools[r.get("tool", "?")] = tools.get(r.get("tool", "?"), 0) + 1
        w = int((now - r.get("t", now)) // (7 * DAY))
        wk = weeks.setdefault(w, {"counts": {k: 0 for k in KINDS}, "chars": []})
        wk["counts"][kind] += 1
        wk["chars"].append(n)
        for d in docs:
            read_in[d] = read_in.get(d, 0) + 1
        if kind == "search":
            found = after or docs               # docs opened after the search, else docs opened for the question
            key = tuple(found) or ("", r.get("q") or r["id"])     # the same docs found: one row
            m = misses.setdefault(key, {"docs": found, "questions": [], "words": [], "n": 0, "last": 0})
            m["n"] += 1
            m["last"] = max(m["last"], r.get("t", 0))
            if r.get("q") and r["q"] not in m["questions"]:
                m["questions"].append(r["q"])
            for x in words:
                if x not in m["words"]:
                    m["words"].append(x)

    n_vault = sum(counts.values())
    out = {
        "days": days, "records": len(recs), "vault_questions": n_vault, "counts": counts, "tools": tools,
        "index_rate": rate(counts),
        "median_chars": int(statistics.median(chars)) if chars else None,
        "vault_chars": total,
        "weeks": [], "misses": [], "repeats": [], "top": [], "split": [], "unread": None,
        "unread_needs": max(0, MIN_FOR_UNREAD - n_vault),
        "answers": cfg["answers"],
    }
    for w in sorted(sorted(weeks)[:4], reverse=True):      # the last four weeks, oldest first
        wk = weeks[w]
        end = now - w * 7 * DAY
        out["weeks"].append({
            "from": time.strftime("%m-%d", time.localtime(end - 6 * DAY)),
            "to": time.strftime("%m-%d", time.localtime(end)),
            "questions": sum(wk["counts"].values()), "index_rate": rate(wk["counts"]),
            "median_chars": int(statistics.median(wk["chars"])),
        })
    for m in sorted(misses.values(), key=lambda m: (-m["n"], -m["last"])):
        docs = [{"doc": d, "exists": d in v.files, "reach": reach(d)} for d in m["docs"]]
        live = [d for d in docs if d["exists"]]
        if not live:
            todo = "no doc found. If the vault does not cover it, leave it"
        elif any(not d["reach"] for d in live):
            todo = "the index does not reach a doc it found: add a row to the index's task table"
        else:
            todo = ("the index reaches these docs, yet it searched: add a row in the words of this question, "
                    "or rewrite the doc's summary so it answers the question")
        out["misses"].append({"times": m["n"], "questions": m["questions"][:3], "words": m["words"][:3],
                              "docs": docs, "todo": todo})
    if cfg["answers"]:
        out["repeats"] = repeats(cfg, v, [r for r in recs if r.get("q")])
    for d, n in sorted(read_in.items(), key=lambda x: (-x[1], x[0])):
        if n >= 2 and d in sizes:
            out["top"].append({"doc": d, "questions": n, "chars": sizes[d], "reach": reach(d)})
        if cfg["max_doc_chars"] and n >= 3 and sizes.get(d, 0) > cfg["max_doc_chars"]:
            out["split"].append({"doc": d, "questions": n, "chars": sizes[d]})
    out["top"] = out["top"][:5]
    if n_vault >= MIN_FOR_UNREAD:
        out["unread"] = sorted(d for d in sizes if d not in read_in)
    return out


def pending_misses(root, cfg_path=None):
    """Questions that fell back to searching since the last report or notice."""
    cfg = cv.load_config(os.path.abspath(root), cfg_path)
    meta = read_meta(root)
    since = max(meta.get("reported", 0), meta.get("nudged", 0))
    return sum(1 for r in load_records(root, since) if classify(cfg, r)[0] == "search")


def num(n):
    return f"{n:,}"


def render(d):
    L = []
    if not d["vault_questions"]:
        L.append(f"No read log yet (last {d['days']} days). It needs \"trace\": true in `vault.json` and questions "
                 "that read the vault in a tool where the hooks run.")
        return "\n".join(L)
    c = d["counts"]
    tools = ", ".join(f"{k} {v}" for k, v in sorted(d["tools"].items()))
    L.append(f"# Vault report (last {d['days']} days)")
    L.append("")
    L.append(f"- Questions that read the vault: {d['vault_questions']} ({tools})")
    if d["index_rate"] is not None:
        L.append(f"- Found without a plain search: {d['index_rate']}% (saved answer {c['answer']}, guides only "
                 f"{c['guide']}, through the index {c['index']}, vault_find {c['find']}, searched {c['search']})")
    L.append(f"- Opened a doc directly without a guide: {c['direct']}")
    if d["median_chars"] is not None and d["vault_chars"]:
        pct = 100 * d["median_chars"] / d["vault_chars"]
        L.append(f"- Read per question (median): {num(d['median_chars'])} characters, {pct:.1f}% of the "
                 f"{num(d['vault_chars'])} in the vault")
    if len(d["weeks"]) > 1:
        L += ["", "## By week", "", "| Week | Questions | Found without a plain search | Read (median) |",
              "|---|---:|---:|---:|"]
        for w in d["weeks"]:
            r = "-" if w["index_rate"] is None else f"{w['index_rate']}%"
            L.append(f"| {w['from']} to {w['to']} | {w['questions']} | {r} | {num(w['median_chars'])} |")
    L += ["", "## Questions that fell back to searching", ""]
    if not d["misses"]:
        L.append("None.")
    for i, m in enumerate(d["misses"][:MAX_ROWS], 1):
        q = " / ".join(f"\"{x}\"" for x in m["questions"]) or "(no question text)"
        L.append(f"{i}. {q}" + (f" ({m['times']} times)" if m["times"] > 1 else ""))
        if m["words"]:
            L.append("   - Searched for: " + ", ".join(f"`{x}`" for x in m["words"]))
        for x in m["docs"]:
            note = "no longer exists" if not x["exists"] else REACH[x["reach"]]
            L.append(f"   - Found: `{x['doc']}` ({note})")
        L.append(f"   - {m['todo'][0].upper() + m['todo'][1:]}.")
    if len(d["misses"]) > MAX_ROWS:
        L.append(f"- {len(d['misses']) - MAX_ROWS} more")
    if d["answers"]:
        L += ["", f"## Asked {REPEAT} times or more, no saved answer", ""]
        if not d["repeats"]:
            L.append("None.")
        for x in d["repeats"][:MAX_ROWS]:
            q = " / ".join(f"\"{y}\"" for y in x["questions"])
            docs = ", ".join(f"`{y}`" for y in x["docs"]) or "no doc read"
            L.append(f"- {q} ({x['times']} times). Read: {docs}. Add a row to `{d['answers']}`.")
    if d["top"]:
        L += ["", "## Docs read most", ""]
        for x in d["top"]:
            note = "" if x["reach"] else ", " + REACH[None]
            L.append(f"- `{x['doc']}`: {x['questions']} questions, {num(x['chars'])} characters{note}")
    if d["split"]:
        L += ["", "## Split candidates (over the size limit and read often)", ""]
        for x in d["split"]:
            L.append(f"- `{x['doc']}`: {num(x['chars'])} characters, {x['questions']} questions")
    L += ["", "## Docs never read", ""]
    if d["unread"] is None:
        L.append(f"Shown after {MIN_FOR_UNREAD} questions that read the vault ({d['unread_needs']} to go).")
    elif not d["unread"]:
        L.append("None.")
    else:
        L += [f"- `{x}`" for x in d["unread"][:MAX_ROWS]]
        if len(d["unread"]) > MAX_ROWS:
            L.append(f"- {len(d['unread']) - MAX_ROWS} more")
        L.append("Not being read is no reason to delete a doc. First check that a row of the index leads to it.")
    return "\n".join(L)


def main():
    args = list(sys.argv[1:])
    as_json = "--json" in args
    days = 30
    if "--days" in args:
        try:
            days = max(1, int(args[args.index("--days") + 1]))
        except (IndexError, ValueError):
            print(__doc__)
            return 2
        del args[args.index("--days"):args.index("--days") + 2]
    pos = [a for a in args if not a.startswith("--")]
    if not pos:
        print(__doc__)
        return 2
    root = pos[0]
    d = analyze(root, pos[1] if len(pos) > 1 else None, days)
    print(json.dumps(d, ensure_ascii=False, indent=1) if as_json else render(d))
    if d["vault_questions"]:
        write_meta(root, reported=time.time())
    return 0


if __name__ == "__main__":
    sys.exit(main())
