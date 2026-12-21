#!/usr/bin/env python3
"""Vault hooks. Claude Code, Codex and Gemini CLI call this at set points and pass the hook input (JSON) on stdin.

Usage: python3 vault_hooks.py <session-start|prompt|post-tool-use|stop|pre-compact> [--tool claude|codex|gemini]
  Without --tool it is claude. Input and output differ a little between the tools.

If there is no vault.json in the working folder (or a folder above it) the hook does nothing.
The plugin runs in every folder, so this keeps it to the vaults that were set up.

  session-start  Tells the reading order and the auto save setting in a line or two. Right after a compaction
                 it asks to save what the summary lists as unsaved. When docs were written, renamed, moved or
                 removed by hand since the index was last in line (vault_tidy.py finds them), it says so once:
                 with "tidy": "ask" the AI asks the user whether to tidy, with "auto" it tidies without asking,
                 with "off" nothing is said. Docs whose summary may be out of date are named.
  prompt         The user sent a question. If a row of the answers doc matches it, the row is handed to the
                 model with a note on whether its sources changed. If the read log is on, it opens a record for
                 the question, and when the same question was asked before it names the docs that answered it.
                 The third time a question comes it asks for a row in the answers doc.
  post-tool-use  Notes files written in the vault and reports broken links in the doc just written.
                 With the read log on, adds docs read and searches to the question's record.
  stop           If docs changed this turn, checks the vault and has errors related to those docs fixed.
                 A doc the AI edited whose body changed while its summary and date stayed the same is sent back
                 for a review of its summary. A new doc not in any doc table that no tool wrote was made by
                 the user: it is handled as at session start (ask, auto or off). With auto save on, every
                 save_every turns it has the conversation checked against the save table.
  pre-compact    Asks for an "Unsaved" list in the summary (auto save on, Claude Code only).
                 Codex and Gemini CLI hooks cannot add instructions to the summary.

Per tool
  claude  hooks/claude.json. The written file is tool_input.file_path. Check errors go to stderr with exit code 2.
  codex   hooks/codex.json. Written files are read from the apply_patch text. Otherwise as claude.
  gemini  The vault's .gemini/settings.json, written at setup from templates/gemini-settings.json and run from
          the copy in .vault/. AfterTool is post-tool-use, AfterAgent is stop, BeforeAgent is prompt. Only JSON on stdout.

Read log (only when trace is true in vault.json)
  One line per question: the vault docs read and their size in characters, search words, docs written, and the
  first 120 characters of the question. No doc text and no answers. Written outside the vault when an answer
  ends (see vault_report.py for where and how). Reads done through a shell command are found from the .md paths
  in the command. A read without a path is not seen.

Values read from vault.json: auto_save (default false), save_every (turns, default 5), trace (default false),
answers (the saved answers doc), todo (the to-do list), versioning ("git", "obsidian" or "off"),
tidy ("ask", "auto" or "off", default ask). A vault set up before vault_tidy.py existed has no copy of it in
.vault/: there the hooks ask about new docs one by one, as they did before.
The hooks never change files in the vault. The AI and vault_sync.py do. With "versioning": "git", the stop hook
commits the docs written in that answer and the guide files sync updates (vault_commit.py). It never pushes.
Hook state (turn counts, changed docs, docs already asked about) is kept outside the vault:
$PLUGIN_DATA or $CLAUDE_PLUGIN_DATA, else ~/.cache/notes-into-orbit.
A failing hook never stops the conversation (exit code 0, the error goes to errors.log there).
"""
import hashlib
import json
import os
import re
import shlex
import sys
import time
import traceback
import unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True

NAME = "notes-into-orbit"
CONFIG = "vault.json"
MAX_LINES = 15          # error lines handed back at once
MAX_BLOCKS = 2          # times in a row an answer is held without the user speaking (auto save once, check once)
TOOLS = ("claude", "codex", "gemini")
MAX_NAMES = 10          # doc names listed in one notice
UNLISTED = ("unlisted doc", "doc at top level")
ASK = ("The user may have made it by hand. Read only its header and first few lines, suggest the right folder "
       "for each doc, and ask once for all of them: move it to that folder, leave it where it is and list it in that "
       "folder's doc table, or leave it alone. Do not move or edit anything before the answer. When moving a doc, "
       "fix the links that point at it. For a doc left alone, add its path to `unlisted_ok` in `vault.json` so "
       "nobody asks again.")
TIDY_SECTION = "Tidying after hand edits"
MAX_TOLD = 50           # states of the vault already brought up, kept per vault
AUTO_MAX = 30           # with more changes than this, "tidy": "auto" asks first
PATCH_FILE = re.compile(r"^\*\*\* (?:Add File|Update File|Move to): (.+?)\s*$", re.M)

# read log and saved answers
MAX_EVENTS = 300        # reads and searches kept per question
Q_CHARS = 120           # characters of the question kept
NUDGE_AT = 3            # searches that missed the index before the session start mentions the report
SIMILAR = 0.4           # how alike two questions must be (character pairs in common, 0 to 1)
MIN_Q = 6               # shorter questions are not matched
WRITE_TOOLS = {"Write", "Edit", "MultiEdit", "write_file", "replace", "apply_patch"}
READ_TOOLS = {"Read", "read_file", "read_many_files"}
SEARCH_TOOLS = {"Grep", "Glob", "LS", "grep_search", "search_file_content", "glob", "list_directory"}
SHELL_TOOLS = {"Bash", "run_shell_command", "shell", "shell_command", "exec_command", "local_shell"}
SEARCH_CMD = re.compile(r"(?:^|[\s;|&(])(?:grep|egrep|rg|ag|ack|find|fd|ls|tree)(?=\s|$)")
FIND_CMD = re.compile(r"\S*vault_find\.py(?:\s+(.*))?$")
READ_CMD = re.compile(r"(?:^|[\s;|&(])(?:cat|head|tail|sed|less|more|awk|bat|nl|wc|grep|egrep|rg)(?=\s|$)")
CD_FIRST = re.compile(r"^\s*cd\s+(\"[^\"]+\"|'[^']+'|\S+)\s*(?:&&|;)")
SECRET = re.compile(r"[A-Za-z0-9_\-+/=.]{24,}")
BLOCKED = [False]       # whether this run held the answer (decides if the question record closes)


def nfc(s):
    return unicodedata.normalize("NFC", s)


def data_dir():
    d = (os.environ.get("PLUGIN_DATA") or os.environ.get("CLAUDE_PLUGIN_DATA")
         or os.path.join(os.path.expanduser("~"), ".cache", NAME))
    os.makedirs(os.path.join(d, "sessions"), exist_ok=True)
    return d


def find_vault(*starts):
    """Walk up from the working folder to a vault.json that names an index."""
    for s in starts:
        d = os.path.abspath(s) if s else None
        while d:
            p = os.path.join(d, CONFIG)
            if os.path.isfile(p):
                try:
                    with open(p, encoding="utf-8") as fh:
                        cfg = json.load(fh)
                except (OSError, ValueError):
                    cfg = None
                if isinstance(cfg, dict) and cfg.get("index"):
                    return d, cfg
            up = os.path.dirname(d)
            if up == d:
                break
            d = up
    return None, None


def settings(cfg):
    auto = cfg.get("auto_save") is True
    try:
        every = max(1, int(cfg.get("save_every", 5)))
    except (TypeError, ValueError):
        every = 5
    return auto, every


class State:
    def __init__(self, session):
        safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in str(session or "none"))
        self.name = safe
        self.path = os.path.join(data_dir(), "sessions", safe + ".json")
        self.d = {"turns": 0, "dirty": [], "mine": [], "scan_from": time.time(), "blocks": 0,
                  "started": False}
        try:
            with open(self.path, encoding="utf-8") as fh:
                self.d.update(json.load(fh))
        except (OSError, ValueError):
            pass

    def save(self):
        with open(self.path, "w", encoding="utf-8") as fh:
            json.dump(self.d, fh, ensure_ascii=False)


class Asked:
    """Docs already asked about (or other things already told). One list per vault, kept across sessions."""

    def __init__(self, root, what="docs"):
        key = hashlib.sha1(os.path.realpath(root).encode("utf-8")).hexdigest()[:16]
        d = os.path.join(data_dir(), "vaults")
        os.makedirs(d, exist_ok=True)
        self.path = os.path.join(d, key + ("" if what == "docs" else "." + what) + ".json")
        self.docs = []
        try:
            with open(self.path, encoding="utf-8") as fh:
                self.docs = list(json.load(fh).get("asked", []))
        except (OSError, ValueError, AttributeError):
            pass

    def add(self, docs):
        self.docs = list(dict.fromkeys(self.docs + list(docs)))
        with open(self.path, "w", encoding="utf-8") as fh:
            json.dump({"asked": self.docs}, fh, ensure_ascii=False)


def tidy_mode(root, cfg):
    """'ask', 'auto' or 'off'. None in a vault without .vault/vault_tidy.py, where the AI has nothing to run."""
    if not os.path.isfile(os.path.join(root, ".vault", "vault_tidy.py")):
        return None
    return cfg.get("tidy") if cfg.get("tidy") in ("auto", "off") else "ask"


def tidy_note(root, mode, when):
    """What to do about docs changed by hand, or None when there is nothing new. Each state of the vault is
    brought up once, so a user who said no is not asked again until something else changes."""
    import vault_tidy
    p = vault_tidy.plan(root)
    if not vault_tidy.count(p) and not (mode == "auto" and p["edited"]):
        return None
    told = Asked(root, "tidy")
    k = vault_tidy.key(p)
    if k in told.docs:
        return None
    told.docs = told.docs[-MAX_TOLD:]
    told.add([k])
    head = f"Docs were changed by hand since the index was last in line: {vault_tidy.summary(p)}. "
    rules = f"'{TIDY_SECTION}' in `{rules_doc(root)}`"
    if mode == "auto" and vault_tidy.count(p) > AUTO_MAX:
        head += f"`tidy` is `auto`, but that is more than {AUTO_MAX} changes, so ask first. "
        mode = "ask"
    if mode == "auto":
        if when == "start":
            return head + ("`tidy` is `auto` in `vault.json`: before answering, run `python3 .vault/vault_tidy.py . "
                           f"--apply`. After answering the request, do what it left for you as {rules} says, "
                           "without asking, and tell the user in a line or two what you tidied.")
        return head + ("`tidy` is `auto` in `vault.json`: run `python3 .vault/vault_tidy.py . --apply` now, do what "
                       f"it leaves for you as {rules} says, without asking, and tell the user in a line or two what "
                       "you tidied.")
    first = "Answer the user's request first. Then tell" if when == "start" else "Tell"
    return head + ("`python3 .vault/vault_tidy.py .` shows the plan and changes nothing. "
                   f"{first} the user in a line or two what changed and ask once whether to tidy. On yes, follow "
                   f"{rules}. Do not move or edit anything before the answer.")


def names(docs, kind="unlisted doc"):
    shown = ", ".join(f"`{d}`" for d in docs[:MAX_NAMES])
    more = len(docs) - MAX_NAMES
    return shown + (f" and {more} more (all of them: '{kind}' in `python3 .vault/check_vault.py .`)"
                    if more > 0 else "")


def rel_in(root, path, cwd=None):
    """The vault-relative path of a file inside the vault, else None. Relative paths start at the working folder."""
    if not path:
        return None
    full = os.path.realpath(path if os.path.isabs(path) else os.path.join(cwd or root, path))
    base = os.path.realpath(root)
    if full != base and not full.startswith(base + os.sep):
        return None
    rel = nfc(os.path.relpath(full, base)).replace(os.sep, "/")
    if rel == CONFIG or any(part.startswith(".") for part in rel.split("/")):
        return None
    return rel


def changed_since(root, since):
    """Docs changed after `since`. Docs written by shell commands are not seen by the tool hook, so look again."""
    out = []
    for d, dirs, files in os.walk(root):
        dirs[:] = [x for x in dirs if not x.startswith(".")]
        for n in files:
            if n.endswith(".md"):
                p = os.path.join(d, n)
                try:
                    if os.path.getmtime(p) > since:
                        out.append(nfc(os.path.relpath(p, root)).replace(os.sep, "/"))
                except OSError:
                    pass
    return out


def run_check(root, all_kinds=False):
    import check_vault
    _, _, items = check_vault.check(root)
    return [(k, line, files) for k, line, files in items if all_kinds or k in check_vault.ERR]


def unlisted_doc(kind, line):
    """The doc path of an 'unlisted' error, else None."""
    return line.split(" (see: ")[0] if kind in UNLISTED else None


def related_errors(root, dirty, kinds=None):
    """Check errors (kind, line) that concern the changed docs. Old errors in other docs are left out."""
    dirty = set(dirty)
    out = []
    for kind, line, files in run_check(root):
        if kinds and kind not in kinds:
            continue
        folder = line.split(" (")[0]
        hit = bool(files & dirty) or (
            folder.endswith("/") and any(x.startswith(folder) for x in dirty))
        if hit:
            out.append((kind, line))
    return out


def stale_edits(root, docs):
    """Docs the AI edited whose body no longer matches the fingerprint taken when the summary was confirmed,
    while the summary and the date are unchanged. The doc table would keep showing the old summary."""
    import check_vault as cv
    cfg = cv.load_config(root, None)
    state = cv.load_state(root)
    out = []
    for d in docs:
        old = state["docs"].get(d)
        if not isinstance(old, dict) or not cv.is_content(cfg, d):
            continue
        try:
            with open(os.path.join(root, d), encoding="utf-8") as fh:
                now = cv.doc_prints(fh.read(), cfg)
        except (OSError, UnicodeDecodeError):
            continue
        if now["body"] != old.get("body") and now["summary"] == old.get("summary") and now["date"] == old.get("date"):
            date = cfg["date_keys"][0] if cfg["date_keys"] else "date"
            out.append(f"stale summary: {d}. You changed its body. Check that its {cfg['summary_key']} and status "
                       f"still hold, fix them if not, and set {date} to today ({time.strftime('%Y-%m-%d')})")
    return out


def listing(lines):
    shown = "\n".join("- " + x for x in lines[:MAX_LINES])
    more = len(lines) - MAX_LINES
    return shown + (f"\n- and {more} more" if more > 0 else "")


def block(reason, tool="claude"):
    # Gemini CLI documents deny and takes block the same way.
    BLOCKED[0] = True
    word = "deny" if tool == "gemini" else "block"
    print(json.dumps({"decision": word, "reason": reason}, ensure_ascii=False))


def add_context(event, text, tool):
    """Text the model sees with this turn. The same JSON works for all three tools."""
    name = {"prompt": "UserPromptSubmit", "session-start": "SessionStart"}[event]
    if tool == "gemini" and event == "prompt":
        name = "BeforeAgent"
    print(json.dumps({"hookSpecificOutput": {"hookEventName": name, "additionalContext": text}},
                     ensure_ascii=False))


def written_paths(inp, tool):
    """Files the tool just wrote."""
    ti = inp.get("tool_input") or {}
    if not isinstance(ti, dict):
        return []
    name = inp.get("tool_name")
    if name and name not in WRITE_TOOLS and "*** Begin Patch" not in str(ti.get("command") or ti.get("patch") or ""):
        return []                               # read and search tools pass through this hook too
    if ti.get("file_path"):
        return [ti["file_path"]]
    if tool == "codex":                         # apply_patch: the patch text is in command
        cmd = ti.get("command") or ti.get("patch") or ""
        if isinstance(cmd, list):
            cmd = "\n".join(str(x) for x in cmd)
        return PATCH_FILE.findall(str(cmd))
    return []


# ---------------------------------------------------------------- read log

def trace_on(cfg):
    return cfg.get("trace") is True


def clean_prompt(s):
    """The start of the question on one line. Long strings of letters and digits (keys, tokens) are hidden."""
    if not isinstance(s, str):
        return ""
    s = " ".join(s.split())

    def hide(m):
        w = m.group(0)
        return "[hidden]" if re.search(r"[A-Za-z]", w) and re.search(r"[0-9]", w) else w
    return SECRET.sub(hide, s)[:Q_CHARS]


def resp_len(inp):
    """Characters of text the tool returned, or None when unknown."""
    r = inp.get("tool_response")
    if isinstance(r, str):
        i = r.find("\nOutput:\n")               # Codex: "Exit code: 0\nWall time: ...\nOutput:\n..."
        return len(r) - i - 9 if r.startswith("Exit code:") and i >= 0 else len(r)
    if isinstance(r, list):
        return sum(len(x.get("text", "")) if isinstance(x, dict) else len(str(x)) for x in r)
    if isinstance(r, dict):
        f = r.get("file")
        if isinstance(f, dict) and isinstance(f.get("content"), str):
            return len(f["content"])
        for k in ("stdout", "content", "llmContent", "output"):
            v = r.get(k)
            if isinstance(v, str):
                return len(v)
            if isinstance(v, list):
                return sum(len(x.get("text", "")) if isinstance(x, dict) else len(str(x)) for x in v)
        return len(json.dumps(r, ensure_ascii=False))
    return None


def file_chars(root, rel):
    try:
        with open(os.path.join(root, rel), encoding="utf-8", errors="replace") as fh:
            return len(fh.read())
    except OSError:
        return 0


def in_vault_dir(root, path, cwd):
    """True when the folder (or file) is inside the vault. Hidden folders count as inside."""
    full = os.path.realpath(path if os.path.isabs(path) else os.path.join(cwd or root, path))
    base = os.path.realpath(root)
    return full == base or full.startswith(base + os.sep)


def shell_events(root, cmd, cwd, size):
    """Reads and searches in a shell command. A .md path in the command that is inside the vault counts as read."""
    m = CD_FIRST.match(cmd)
    if m:
        cwd = os.path.join(cwd or root, m.group(1).strip("\"'"))
    try:
        words = shlex.split(cmd)
    except ValueError:
        words = cmd.split()
    docs = []
    for w in words:
        w = w.rstrip(";|&)")
        if not w.endswith(".md") or "*" in w or "?" in w:
            continue
        rel = rel_in(root, w, cwd)
        if rel and rel not in docs and os.path.isfile(os.path.join(root, rel)):
            docs.append(rel)
    if docs and READ_CMD.search(cmd):
        each = None if size is None else size // len(docs)
        return [["r", d, file_chars(root, d) if each is None else each] for d in docs]
    m = FIND_CMD.search(cmd.split("|")[0].strip())
    if m and in_vault_dir(root, cwd or root, None):
        return [["f", " ".join((m.group(1) or "").split())[:80], size or 0]]
    if SEARCH_CMD.search(cmd) and in_vault_dir(root, cwd or root, None):
        return [["s", " ".join(cmd.split())[:80], size or 0]]
    return []


def tool_events(inp, root, tool):
    """Reads ("r", doc, chars), vault_find runs ("f", words, chars) and searches ("s", words, chars) from one tool call."""
    name = inp.get("tool_name") or ""
    ti = inp.get("tool_input")
    if not isinstance(ti, dict):
        return []
    cwd = inp.get("cwd")
    size = resp_len(inp)
    if name in READ_TOOLS:
        paths = [ti.get(k) for k in ("file_path", "absolute_path", "path") if isinstance(ti.get(k), str)][:1]
        for k in ("paths", "include"):
            if isinstance(ti.get(k), list):
                paths += [x for x in ti[k] if isinstance(x, str)]
        rels = [r for r in dict.fromkeys(rel_in(root, p, cwd) for p in paths)
                if r and os.path.isfile(os.path.join(root, r))]
        each = None if size is None or not rels else size // len(rels)
        return [["r", r, file_chars(root, r) if each is None else each] for r in rels]
    if name in SEARCH_TOOLS:
        where = next((ti[k] for k in ("path", "dir_path", "directory") if isinstance(ti.get(k), str)), None)
        if not in_vault_dir(root, where or cwd or root, cwd):
            return []
        what = next((ti[k] for k in ("pattern", "query") if isinstance(ti.get(k), str)), None)
        if what is None:
            what = "ls " + (rel_in(root, where, cwd) or ".") if where else "ls"
        return [["s", " ".join(str(what).split())[:80], size or 0]]
    cmd = ti.get("command") if "command" in ti else ti.get("cmd")
    if isinstance(cmd, list):
        cmd = " ".join(str(x) for x in cmd)
    if isinstance(cmd, str) and (name in SHELL_TOOLS or tool == "codex") and "*** Begin Patch" not in cmd:
        for k in ("workdir", "directory", "dir_path", "cwd"):
            if isinstance(ti.get(k), str) and ti[k]:
                cwd = os.path.join(cwd or root, ti[k])
                break
        return shell_events(root, cmd, cwd, size)
    return []


def trace_open(st, text=""):
    st.d["qn"] = st.d.get("qn", 0) + 1
    st.d["q"] = {"n": st.d["qn"], "t": time.time(), "q": text, "ev": [], "saved": 0, "closed": False}
    return st.d["q"]


def trace_add(st, events):
    if not events:
        return
    q = st.d.get("q")
    if not q or q.get("closed"):                # no question hook ran: the first tool call after an answer starts a new question
        q = trace_open(st)
    q["ev"] = (q["ev"] + events)[:MAX_EVENTS]


def trace_flush(root, st, tool, close):
    """Write the open question to the read log. When a question is written again the report uses the last line."""
    q = st.d.get("q")
    if not q:
        return
    if q["ev"] and len(q["ev"]) != q.get("saved"):
        import vault_report
        vault_report.append_record(root, {"id": f"{st.name}:{q['n']}", "t": q["t"], "tool": tool,
                                          "q": q["q"], "ev": q["ev"]})
        q["saved"] = len(q["ev"])
    if close:
        q["closed"] = True


# ---------------------------------------------------------------- saved answers and repeated questions

def qnorm(s):
    return re.sub(r"[\W_]+", "", nfc(s or "").lower())


def alike(a, b):
    """How alike two normalized questions are: shared pairs of neighbouring characters (Dice, 0 to 1).
    Works the same for languages with and without spaces between words."""
    A = {a[i:i + 2] for i in range(len(a) - 1)}
    B = {b[i:i + 2] for i in range(len(b) - 1)}
    return 2 * len(A & B) / (len(A) + len(B)) if A and B else 0.0


def saved_answer(root, text):
    """(row, changed sources, answers doc) for the saved answer most like the question, or None."""
    import check_vault as cv
    cfg = cv.load_config(root, None)
    if not cfg["answers"] or not os.path.isfile(os.path.join(root, cfg["answers"])):
        return None
    q = qnorm(text)
    if len(q) < MIN_Q:
        return None
    v = cv.Vault(root)
    rows = cv.answer_rows(v, cfg)
    scored = sorted(((alike(q, qnorm(r["q"])), i) for i, r in enumerate(rows)), reverse=True)
    if not scored or scored[0][0] < SIMILAR:
        return None
    row = rows[scored[0][1]]
    stale = {r["key"]: ch for r, ch in cv.stale_answers(v, cfg, cv.load_state(root))}
    changed = stale.get(row["key"]) or (row["sources"] if row["marked"] else [])
    return row, changed, cfg["answers"]


def answer_note(row, changed, answers):
    head = (f"[vault] A saved answer in `{answers}` matches this question.\n"
            f"Question: {row['q']}\nAnswer: {row['a']}\n"
            f"Sources: {', '.join(row['sources']) or 'none'}\n")
    if changed:
        return head + (f"These sources changed after the row was written: {', '.join(changed)}. Read only those, "
                       "answer, then rewrite the answer cell (or remove the NEEDS REVIEW mark if it still holds) "
                       "and run `python3 .vault/vault_sync.py .`.")
    if not row["sources"]:
        return head + "The row cites no doc, so nothing tells whether it still holds. Use it only if it plainly fits."
    return head + ("Its sources have not changed since the row was written. If the row answers what the user asked, "
                   "answer from it without reading the vault and say it is a saved answer. Read the sources only "
                   "for detail the row does not have.")


def past_questions(root, cfg_hooks, text, current):
    """Earlier questions like this one in the read log: [(record, content docs it read)], newest first."""
    import check_vault as cv
    import vault_report as vr
    cfg = cv.load_config(root, None)
    q = qnorm(clean_prompt(text))
    if len(q) < MIN_Q:
        return []
    out = []
    for r in reversed(vr.load_records(root)):
        if r.get("id") == current or not r.get("q"):
            continue
        if alike(q, qnorm(r["q"])) >= SIMILAR:
            kind, docs, _, _, _ = vr.classify(cfg, r)
            if kind:
                out.append((r, docs))
    return out


def repeat_note(past, answers):
    docs = list(dict.fromkeys(d for _, ds in past for d in ds))[:5]
    n = len(past)
    note = (f"[vault] A question like this was asked {n} time{'s' if n > 1 else ''} before "
            f"(last: \"{past[0][0]['q']}\").")
    if docs:
        note += " Those answers read: " + ", ".join(f"`{d}`" for d in docs) + ". Start there instead of searching."
    if n >= 2 and answers:
        note += (f" This question keeps coming back: after answering, add a row to `{answers}` with the question, "
                 "a short answer and links to the docs it rests on, then run `python3 .vault/vault_sync.py .`.")
    return note


# ---------------------------------------------------------------- hooks

def todo_note(root, cfg):
    """One line on the open to-do items, or None."""
    rel = cfg.get("todo")
    if not rel:
        return None
    import check_vault
    secs = [str(x) for x in (cfg.get("todo_sections") or check_vault.DEFAULT["todo_sections"])]
    try:
        with open(os.path.join(root, rel), encoding="utf-8") as fh:
            lines = fh.read().splitlines()
    except OSError:
        return None
    keys = {nfc(x).strip().lower(): x for x in secs[:-1]}
    count, first, cur = {x: 0 for x in secs[:-1]}, [], None
    for line in lines:
        m = re.match(r"^##\s+(.+?)\s*#*\s*$", line)
        if m:
            cur = keys.get(nfc(m.group(1)).strip().lower())
        elif line.startswith("#"):
            cur = None
        elif cur and line.startswith("- [ ] "):
            count[cur] += 1
            if cur == secs[0] and len(first) < 3:
                first.append(line[6:].strip())
    shown = ", ".join(f"{k} {n}" for k, n in count.items())
    out = (f"[vault] To-do list `{rel}` (open items: {shown}). When the user says they still have to do something, "
           "or you leave them a step to do by hand, add it as one short line starting with a verb, `- [ ] ...`, "
           f"under the right priority, with a link to the doc it concerns. When they say it is done, check it "
           f"(`- [x]`); sync moves it to '{secs[-1]}'. Bring the list up only when it bears on the request.")
    if first:
        out += f" {secs[0]}: " + "; ".join(first)
    return out


def rules_doc(root):
    """The doc with the writing rules and the save table: RULES.md, or AGENTS.md in vaults set up before it."""
    return "RULES.md" if os.path.isfile(os.path.join(root, "RULES.md")) else "AGENTS.md"


def session_start(inp, root, cfg, st, tool):
    auto, every = settings(cfg)
    src = inp.get("source", "startup")
    st.d["started"] = True
    if src in ("startup", "clear"):
        trace_flush(root, st, tool, close=True)
        st.d.update(turns=0, dirty=[], mine=[], scan_from=time.time(), blocks=0)
    idx, fd = cfg["index"], cfg.get("folder_doc", "CONTEXT.md")
    rules = rules_doc(root)
    if os.path.isfile(os.path.join(root, ".vault", "vault_find.py")):
        out = ["[vault] This folder is a vault. Follow the steps in `AGENTS.md`: for a specific detail run "
               "`python3 .vault/vault_find.py . <words>` and read only the lines it shows; for a broad question read "
               f"`{idx}`, then that folder's `{fd}`. Do not scan the whole folder."]
    else:
        out = [f"[vault] This folder is a vault read through its index. Follow the reading order in `AGENTS.md`: find "
               f"the row for the task in `{idx}`, then read that folder's `{fd}` and only the docs you need. "
               "Do not scan the whole folder."]
    if cfg.get("answers"):
        out[0] += f" Questions asked before may have a saved answer in `{cfg['answers']}`."
    if auto:
        out.append(f"[vault] Auto save is on: every {every} turns, check whether anything should be saved, "
                   f"using the save table and the image rules in `{rules}`.")
        if src == "compact" and tool == "claude":
            out.append("[vault] The conversation was just compacted. Save the items in the summary's 'Unsaved' list "
                       "now, following the save table, and name each doc you saved on its own line. "
                       "Skip this if there is no list.")
    else:
        out.append("[vault] Auto save is off: save only when the user asks.")
    items = run_check(root, all_kinds=True)
    asked = Asked(root)
    new = [d for d in (unlisted_doc(k, line) for k, line, _ in items) if d and d not in asked.docs]
    mode = tidy_mode(root, cfg)
    if mode is None:
        if new:
            out.append(f"[vault] {len(new)} docs are not in any doc table: {names(new)}. {ASK} "
                       "Answer the user's request first and ask at the end.")
            asked.add(new)
    elif mode != "off":
        note = tidy_note(root, mode, "start")
        if note:
            out.append("[vault] " + note)
            asked.add(new)
    stale = [line.split(":")[0] for k, line, _ in items if k == "stale summary"]
    if stale:
        out.append(f"[vault] {len(stale)} doc summaries may be out of date (the body changed after the summary was "
                   f"confirmed): {names(stale, 'stale summary')}. Their doc table rows are marked. Before answering "
                   "from one of these summaries, read the doc.")
    todo = todo_note(root, cfg)
    if todo:
        out.append(todo)
    plugins = [p for p in cfg.get("obsidian_plugins") or [] if isinstance(p, str)]
    if plugins and src == "startup":
        told = Asked(root, "plugins")
        if not set(plugins) <= set(told.docs):
            out.append(f"[vault] Obsidian plugins were put in this vault at setup: {', '.join(plugins)}. Obsidian "
                       "keeps them off until the user turns them on. At the end of your answer, ask once whether "
                       "they did: when opening the vault, trust the author and enable plugins, or Settings > "
                       "Community plugins > Turn on community plugins.")
            told.add(plugins)
    if trace_on(cfg) and src == "startup":
        import vault_report
        n = vault_report.pending_misses(root)
        if n >= NUDGE_AT:
            out.append(f"[vault] {n} questions were answered by searching because the index did not lead to the "
                       "doc. Answer the user first, then mention in one line that the vault report shows how to "
                       "fix the index (`python3 .vault/vault_report.py .`).")
            vault_report.write_meta(root, nudged=time.time())
    text = "\n".join(out)
    if tool == "claude":
        print(text)
    else:                                       # Codex fails on plain text that starts with [
        add_context("session-start", text, tool)
    return 0


def prompt(inp, root, cfg, st, tool):
    if st.d.pop("cont", False):                 # Gemini CLI sends the hook's own reason back as a new prompt
        return 0
    text = inp.get("prompt") if isinstance(inp.get("prompt"), str) else ""
    notes, events = [], []
    hit = saved_answer(root, text)
    if hit:
        notes.append(answer_note(*hit))
        events.append(["a", hit[0]["q"][:80], 0])
    if trace_on(cfg):
        trace_flush(root, st, tool, close=True) # write an earlier question that was left open
        rec = trace_open(st, clean_prompt(text))
        rec["ev"] = events
        if not hit:
            past = past_questions(root, cfg, text, f"{st.name}:{rec['n']}")
            if past:
                notes.append(repeat_note(past, cfg.get("answers")))
    if notes:
        add_context("prompt", "\n".join(notes), tool)
    return 0


def post_tool_use(inp, root, cfg, st, tool):
    rels = [r for r in (rel_in(root, p, inp.get("cwd")) for p in written_paths(inp, tool)) if r]
    if trace_on(cfg):
        trace_add(st, [["w", r, 0] for r in rels] if rels else tool_events(inp, root, tool))
    if not rels:
        return 0
    for rel in rels:
        for key in ("dirty", "mine"):
            if rel not in st.d[key]:
                st.d[key].append(rel)
    docs = [r for r in rels if r.endswith(".md")]
    if not docs:
        return 0
    lines = [f"{k}: {line}" for k, line in related_errors(root, docs, kinds=("broken link",))
             if any(line.startswith(f"{r} → ") for r in docs)]
    if not lines:
        return 0
    msg = (f"Vault check: {len(lines)} broken links in the doc you just wrote.\n{listing(lines)}\n"
           "Use relative paths (spaces as %20). If you are about to create the target doc, create it and move on.\n")
    if tool == "gemini":                        # exit code 2 would hide the tool result, so add context instead
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "AfterTool",
                                                 "additionalContext": msg}}, ensure_ascii=False))
        return 0
    sys.stderr.write(msg)
    return 2


def stop(inp, root, cfg, st, tool):
    code = check_stop(inp, root, cfg, st, tool)
    if trace_on(cfg):
        trace_flush(root, st, tool, close=not BLOCKED[0])
    st.d["cont"] = BLOCKED[0] and tool == "gemini"
    return code


def check_stop(inp, root, cfg, st, tool):
    auto, every = settings(cfg)
    active = inp.get("stop_hook_active") is True
    if not active:
        st.d["blocks"] = 0
    can_block = st.d["blocks"] < MAX_BLOCKS

    now = time.time()
    dirty = list(dict.fromkeys(st.d["dirty"] + changed_since(root, st.d["scan_from"])))
    st.d["scan_from"] = now

    asked = Asked(root)
    mode = tidy_mode(root, cfg)
    ask, tidy = [], None
    if not st.d.get("started"):                 # no session start hook ran (Gemini CLI): look for new docs now
        st.d["started"] = True
        if mode is None:
            ask = [d for d in (unlisted_doc(k, line) for k, line, _ in run_check(root))
                   if d and d not in asked.docs]
        elif mode != "off":
            tidy = tidy_note(root, mode, "stop")

    lines = []
    had_dirty = bool(dirty)
    if dirty:
        st.d["turns"] = 0                       # something was saved this turn
        errs = related_errors(root, dirty)
        # a new doc no tool wrote is not fixed: the user is asked where it goes
        mine = set(st.d["mine"])
        theirs = [d for d in (unlisted_doc(k, line) for k, line in errs) if d and d not in mine]
        lines = [f"{k}: {line}" for k, line in errs if unlisted_doc(k, line) not in theirs]
        lines += stale_edits(root, [d for d in dirty if d in mine])
        fresh = [d for d in theirs if d not in asked.docs and d not in ask]
        if mode is None:
            ask += fresh
        elif mode != "off" and fresh and not tidy:
            tidy = tidy_note(root, mode, "stop")
            if tidy:
                tidy = (f"{names(fresh)} changed during this answer and is in no doc table. If you made it in this "
                        "answer, list it in its folder's doc table. If not: ") + tidy
            asked.add(fresh)
        dirty = [d for d in dirty if d not in theirs]

    if (lines or ask or tidy) and can_block:
        st.d["dirty"] = dirty                   # look at the same docs again after the fix
        st.d["blocks"] += 1
        parts = []
        if lines:
            text = "\n".join(lines)
            tips = ["Fix them, then finish."]
            if "table differs from header" in text or "recent changes" in text or "stale summary" in text:
                tips.append("Then run `python3 .vault/vault_sync.py .`: it fixes doc tables and recent changes.")
            if "unlisted doc" in text:
                tips.append("For 'unlisted doc', add a link row to that folder guide's doc table.")
            parts.append(f"Vault check: {len(lines)} problems in docs written this turn.\n{listing(lines)}\n"
                         + " ".join(tips))
        if ask:
            parts.append(f"{len(ask)} docs in the vault are not in any doc table: {names(ask)}. If you made one "
                         f"in this answer, list it in its folder's doc table. If not: {ASK}")
            asked.add(ask)
        if tidy:
            parts.append(tidy)
        block("\n".join(parts), tool)
        return 0
    st.d["dirty"] = []
    shown = []
    if lines:
        shown.append(f"{len(lines)} vault check problems remain.\n{listing(lines)}")
    if had_dirty and cfg.get("versioning") == "git":
        note = auto_commit(root, dirty, st)
        if note:
            shown.append(note)
    if shown:
        print(json.dumps({"systemMessage": "\n".join(shown)}, ensure_ascii=False))
    if had_dirty:
        return 0

    if active:
        return 0
    st.d["turns"] += 1
    if auto and st.d["turns"] >= every:
        n, st.d["turns"] = st.d["turns"], 0
        st.d["blocks"] += 1
        rules = rules_doc(root)
        block(f"[auto save] {n} turns since the last save. Go over this part of the conversation with the save "
              f"table and the image rules in `{rules}`. Save what should be kept in the doc the table names, update "
              "the folder guide's doc table, the index and the history as the rules say, then run the command in "
              f"`{rules}`. Do not write again what is already saved. If the table does not settle something, do "
              "not save it: ask the user once. When done, name each doc you saved on its own line, or write only "
              "'Nothing to save'.", tool)
    return 0


def auto_commit(root, docs, st):
    """Commit what this answer wrote (and the guide files sync updates). Returns a line for the user, or None."""
    import check_vault
    import vault_commit
    cfg = check_vault.load_config(root, None)
    sha, note = vault_commit.commit(root, cfg, list(dict.fromkeys(docs + vault_commit.guide_files(root, cfg))))
    if sha:
        return f"[vault] committed {sha} ({note})"
    if note == "nothing to commit" or st.d.get("commit_warned") == note:
        return None
    st.d["commit_warned"] = note
    return f"[vault] not committed: {note}"


def pre_compact(inp, root, cfg, st, tool):
    auto, _ = settings(cfg)
    if auto and tool == "claude":
        print("End the summary with an 'Unsaved' section listing what came up in this conversation and is not yet "
              "saved in a vault doc: decisions (with reasons and rejected options), errors with cause and fix, "
              "questions and answers worth reading again, reference URLs, images (file path and what they show). "
              "For things already saved, give only the doc path. Never write secrets.")
    return 0


HOOKS = {"session-start": session_start, "prompt": prompt, "post-tool-use": post_tool_use,
         "stop": stop, "pre-compact": pre_compact}


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in HOOKS:
        print(__doc__)
        return 0
    try:
        tool = "claude"
        if "--tool" in sys.argv[2:-1]:
            tool = sys.argv[sys.argv.index("--tool") + 1]
        if tool not in TOOLS:
            tool = "claude"
        raw = sys.stdin.read()
        inp = json.loads(raw) if raw.strip() else {}
        root, cfg = find_vault(inp.get("cwd"), os.environ.get("CLAUDE_PROJECT_DIR"),
                               os.environ.get("GEMINI_PROJECT_DIR"))
        if not root:
            return 0
        st = State(inp.get("session_id") or os.environ.get("GEMINI_SESSION_ID"))
        code = HOOKS[sys.argv[1]](inp, root, cfg, st, tool)
        st.save()
        return code
    except Exception:                           # a hook must never stop the conversation
        try:
            with open(os.path.join(data_dir(), "errors.log"), "a", encoding="utf-8") as fh:
                fh.write(time.strftime("%Y-%m-%d %H:%M:%S ") + sys.argv[1] + "\n"
                         + traceback.format_exc() + "\n")
        except OSError:
            pass
        return 0


if __name__ == "__main__":
    sys.exit(main())
