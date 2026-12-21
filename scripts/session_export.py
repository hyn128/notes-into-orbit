#!/usr/bin/env python3
"""Session export. Turns the session file a coding tool keeps on this computer into text to read in parts.

Claude Code, Codex and Gemini CLI each write the whole conversation to a file as it goes: every message of
the user, every reply, every tool call and its result. Compaction shortens what the model still sees, not
that file. This script reads the file, so a conversation can be turned into docs in full, including what
was said before a compaction and what the model no longer remembers. It runs without a vault.

Usage
  python3 session_export.py --list [--all]        sessions for this folder, newest first (--all: any folder)
  python3 session_export.py --export [DIR]        write the session as outline.md, facts.md, part-001.md ...
                                                  and an empty notes.md into DIR
                                                  (default ~/.cache/notes-into-orbit/capture/<tool>-<id>/)
  python3 session_export.py --status DIR          parts that have notes in notes.md, and the next part to read
  python3 session_export.py --message U12 [DIR]   one message of the user in full (parts cut long messages)
  python3 session_export.py --done DIR --vault V  record in V/.vault/captured.json how far this session was
                                                  captured, so the next export starts after it
  python3 session_export.py --clean DIR           remove an export folder this script made

Which session
  --tool claude|codex|gemini   the tool you are running in (default: whichever has the newest session here)
  --cwd DIR                    the folder the session was opened in (default: the current folder)
  --session N|ID|PATH          a row number from --list, the start of a session id, or a session file
  --match "TEXT"               the newest session in which the user said TEXT (to tell apart two sessions
                               open in the same folder: pass a few words of the user's latest message)
  Without these the newest session opened in this folder (or, failing that, in a folder above it) is taken.
  The first lines printed name the session and its last user message; check that it is the conversation
  you mean.

What is exported
  --since "YYYY-MM-DD[ HH:MM]" only what came at or after this local time
  --vault V                    start after the point recorded by the last --done for this session
  --whole                      with --vault: export everything again
  --chars N                    size of a part in characters (default 12000)
  --cap N                      longest message kept in a part (default 6000; --message shows the rest)
  --results N                  characters of each tool result to keep (default 0; failures always keep 400)
  --no-tools                   leave out tool lines: only what the user and the assistant said

What the parts hold
  - every message of the user, numbered U1, U2 ... with local date and time
  - every reply of the assistant
  - one line per tool call: the command run, the file written or edited, the page fetched, the search.
    Results are left out unless the call failed. Questions the tool asked the user, plans and subagent
    results are kept
  - a mark where the context was compacted. The tool's own summary is printed only when the messages it
    stands for are not in the file
  Left out: the model's private reasoning, system text the tool adds around messages, hook output.
  Strings that look like keys, tokens or passwords are replaced with [hidden].

It reads session files and writes only into the export folder and, with --done, V/.vault/captured.json.
Nothing leaves this computer.
"""
import glob
import hashlib
import json
import os
import re
import sys
from datetime import datetime, timezone

sys.dont_write_bytecode = True

NAME = "notes-into-orbit"
CHARS = 12000
CAP = 6000
LINE = 220
FAIL = 400
KEEP = 1500             # characters kept of a plan, a question to the user, a subagent result
PEEK = 80               # lines read from a session file to find its folder
MAX_LIST = 12
NEWEST = 300            # session files looked at per tool
MARK = "## Part"
FILES = ("outline.md", "facts.md", "notes.md", "meta.json")
TOOLS = {"claude": "Claude Code", "codex": "Codex", "gemini": "Gemini CLI"}

SECRETS = [
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?-----END [A-Z ]*PRIVATE KEY-----", re.S),
    re.compile(r"\b(?:sk|pk|rk)-[A-Za-z0-9_\-]{20,}"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}"),
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}"),
    re.compile(r"\bglpat-[A-Za-z0-9_\-]{16,}"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\bxox[baprs]-[A-Za-z0-9\-]{10,}"),
    re.compile(r"\bhv[sb]\.[A-Za-z0-9_\-]{20,}"),
    re.compile(r"\bAIza[0-9A-Za-z_\-]{30,}"),
    re.compile(r"\beyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}"),
    re.compile(r"(?i)\b(Bearer|Basic)\s+[A-Za-z0-9+/_\-.=]{20,}"),
]
ASSIGN = re.compile(r"(?i)\b([A-Za-z_\-]*(?:password|passwd|secret|token|api[_\-]?key|access[_\-]?key)[A-Za-z_\-]*)"
                    r"(\s*[=:]\s*)([\"']?)([A-Za-z0-9+/_\-.=!@#$%^&*]{12,})\3")
HIDDEN = [0]


def hide(text):
    """Replace strings that look like credentials."""
    if not text:
        return text
    for rx in SECRETS:
        text, n = rx.subn("[hidden]", text)
        HIDDEN[0] += n

    def assign(m):
        val = m.group(4)
        if not (re.search(r"\d", val) and re.search(r"[A-Za-z]", val)):
            return m.group(0)
        HIDDEN[0] += 1
        return m.group(1) + m.group(2) + "[hidden]"
    return ASSIGN.sub(assign, text)


# ---------------------------------------------------------------- small helpers

def when(ts):
    """A timestamp from a session file as local time, or None."""
    try:
        if isinstance(ts, (int, float)):
            return datetime.fromtimestamp(ts / 1000 if ts > 1e11 else ts, timezone.utc).astimezone()
        if isinstance(ts, str) and ts:
            s = ts.strip().replace("Z", "+00:00")
            m = re.match(r"(.*\.\d{1,6})\d*(.*)$", s)
            if m:
                head, tail = m.group(1), m.group(2)
                frac = head.split(".")[-1]
                s = head + "0" * (6 - len(frac)) + tail
            dt = datetime.fromisoformat(s)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt.astimezone()
    except (ValueError, OverflowError, OSError):
        pass
    return None


def stamp(dt, full=True):
    if not dt:
        return "?"
    return dt.strftime("%Y-%m-%d %H:%M" if full else "%H:%M")


def read_jsonl(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    o = json.loads(line)
                except ValueError:
                    continue
                if isinstance(o, dict):
                    yield o
    except OSError:
        return


def one_line(text, n=LINE):
    text = " ".join(str(text).split())
    return text if len(text) <= n else text[:n - 1].rstrip() + "…"


def head(text, n):
    text = str(text or "").strip()
    if len(text) <= n:
        return text
    return text[:n].rstrip() + " […%s more characters]" % format(len(text) - n, ",")


def flat(content):
    """Text of a content value: a string, or a list of blocks with text in them."""
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    if isinstance(content, dict):
        for k in ("text", "output", "content", "error", "message"):
            if isinstance(content.get(k), (str, list, dict)):
                return flat(content[k])
        return json.dumps(content, ensure_ascii=False)
    if isinstance(content, list):
        out = []
        for b in content:
            if isinstance(b, str):
                out.append(b)
            elif isinstance(b, dict):
                if b.get("type") in ("image", "input_image", "image_url"):
                    out.append("[image]")
                elif "functionResponse" in b:
                    out.append(flat((b["functionResponse"] or {}).get("response")))
                elif isinstance(b.get("text"), str):
                    out.append(b["text"])
                elif "content" in b:
                    out.append(flat(b["content"]))
        return "\n".join(x for x in out if x)
    return str(content)


def as_args(v):
    if isinstance(v, dict):
        return v
    if isinstance(v, str):
        try:
            o = json.loads(v)
            if isinstance(o, dict):
                return o
        except ValueError:
            pass
        return {"_text": v}
    return {}


def relation(cwd, other):
    """0 same folder, 1 the session was opened in a folder above, 2 in a folder below, None unrelated."""
    if not cwd or not other:
        return None
    a = os.path.normcase(os.path.realpath(cwd)).rstrip(os.sep)
    b = os.path.normcase(os.path.realpath(other)).rstrip(os.sep)
    if a == b:
        return 0
    home = os.path.normcase(os.path.realpath(os.path.expanduser("~"))).rstrip(os.sep)
    if a.startswith(b + os.sep) and len(b) > 1 and b != home:
        return 1
    if b.startswith(a + os.sep):
        return 2
    return None


# ---------------------------------------------------------------- Claude Code

TAGS_DROP = re.compile(
    r"<(system-reminder|local-command-stdout|local-command-stderr|local-command-caveat|command-message|"
    r"bash-stdout|bash-stderr|task-notification|user-prompt-submit-hook|ide_opened_file|ide_selection)>"
    r".*?</\1>", re.S)
CMD_NAME = re.compile(r"<command-name>(.*?)</command-name>", re.S)
CMD_ARGS = re.compile(r"<command-args>(.*?)</command-args>", re.S)
BASH_IN = re.compile(r"<bash-input>(.*?)</bash-input>", re.S)


def clean_claude(text):
    text = TAGS_DROP.sub("", text or "")
    m = CMD_NAME.search(text)
    if m:
        a = CMD_ARGS.search(text)
        text = (m.group(1).strip() + " " + (a.group(1).strip() if a else "")).strip()
    m = BASH_IN.search(text)
    if m:
        text = "! " + m.group(1).strip()
    return text.strip()


def claude_home():
    return os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(os.path.expanduser("~"), ".claude")


def peek_claude(path):
    n = 0
    for o in read_jsonl(path):
        if o.get("cwd"):
            return o["cwd"]
        n += 1
        if n > PEEK:
            break
    return None


def find_claude(cwd, everything):
    root = os.path.join(claude_home(), "projects")
    out = []
    try:
        dirs = sorted(os.listdir(root))
    except OSError:
        return out
    for d in dirs:
        files = glob.glob(os.path.join(root, d, "*.jsonl"))
        if not files:
            continue
        files.sort(key=lambda p: -os.path.getmtime(p))
        where = None
        for f in files[:3]:
            where = peek_claude(f)
            if where:
                break
        rel = relation(cwd, where)
        if rel is None and not everything:
            continue
        for f in files:
            out.append({"tool": "claude", "path": f, "id": os.path.basename(f)[:-6], "cwd": where, "rel": rel})
    return out


def load_claude(path):
    meta = {"tool": "claude", "path": path, "id": os.path.basename(path).rsplit(".", 1)[0]}
    ev, calls, seen = [], {}, set()
    for o in read_jsonl(path):
        if o.get("isSidechain"):
            continue
        u = o.get("uuid")
        if u:
            if u in seen:
                continue
            seen.add(u)
        ts = o.get("timestamp")
        for k in ("cwd", "gitBranch", "version"):
            if o.get(k) and not meta.get(k):
                meta[k] = o[k]
        t = o.get("type")
        if t == "system" and o.get("subtype") == "compact_boundary":
            cm = o.get("compactMetadata") or {}
            ev.append({"k": "compact", "t": ts, "how": cm.get("trigger"), "tokens": cm.get("preTokens"),
                       "summary": ""})
            continue
        if t not in ("user", "assistant"):
            continue
        msg = o.get("message") or {}
        c = msg.get("content")
        blocks = [{"type": "text", "text": c}] if isinstance(c, str) else [b for b in (c or []) if isinstance(b, dict)]
        if t == "user":
            if o.get("isCompactSummary"):
                text = TAGS_DROP.sub("", flat(blocks)).strip()
                last = next((e for e in reversed(ev[-4:]) if e["k"] == "compact" and not e["summary"]), None)
                if last:
                    last["summary"] = text
                else:
                    ev.append({"k": "compact", "t": ts, "how": None, "tokens": None, "summary": text})
                continue
            if o.get("isMeta"):
                continue
            texts, images = [], 0
            for b in blocks:
                bt = b.get("type")
                if bt == "text":
                    texts.append(b.get("text") or "")
                elif bt == "image":
                    images += 1
                elif bt == "tool_result":
                    call = calls.get(b.get("tool_use_id"))
                    if call is not None:
                        call["result"] = flat(b.get("content"))
                        call["error"] = bool(b.get("is_error"))
            text = clean_claude("\n".join(texts))
            if text.startswith("[Request interrupted by user"):
                ev.append({"k": "note", "t": ts, "text": "the user interrupted the reply"})
                continue
            if text or images:
                ev.append({"k": "user", "t": ts, "text": text, "images": images})
        else:
            model = msg.get("model")
            if model and model != "<synthetic>":
                meta["model"] = model
            if o.get("isApiErrorMessage"):
                ev.append({"k": "note", "t": ts, "text": "the tool reported an error: " + one_line(flat(blocks), 160)})
                continue
            for b in blocks:
                bt = b.get("type")
                if bt == "text" and (b.get("text") or "").strip():
                    ev.append({"k": "assistant", "t": ts, "text": b["text"].strip()})
                elif bt == "tool_use":
                    e = {"k": "tool", "t": ts, "name": b.get("name") or "?", "args": as_args(b.get("input")),
                         "result": None, "error": False}
                    ev.append(e)
                    if b.get("id"):
                        calls[b["id"]] = e
    return meta, ev


# ---------------------------------------------------------------- Codex

CODEX_SKIP = ("<environment_context>", "# AGENTS.md instructions", "<user_instructions>", "<turn_aborted>",
              "<skills_instructions>", "<hook_prompt", "<permissions instructions>", "<collaboration_mode>", "<subagent_notification>")
EXITED = re.compile(r"(?:Process exited with code|Exit code:?|exit_code[\"']?\s*[:=])\s*(-?\d+)")


def codex_home():
    return os.environ.get("CODEX_HOME") or os.path.join(os.path.expanduser("~"), ".codex")


def peek_codex(path):
    for o in read_jsonl(path):
        p = o.get("payload") if isinstance(o.get("payload"), dict) else o
        src = p.get("source")
        sub = isinstance(src, dict) or p.get("thread_source") not in (None, "user")
        return p.get("cwd"), p.get("id") or p.get("session_id"), sub
    return None, None, False


def find_codex(cwd, everything):
    root = codex_home()
    files = glob.glob(os.path.join(root, "sessions", "*", "*", "*", "rollout-*.jsonl"))
    files += glob.glob(os.path.join(root, "sessions", "rollout-*.jsonl"))
    files += glob.glob(os.path.join(root, "archived_sessions", "rollout-*.jsonl"))
    files.sort(key=lambda p: -os.path.getmtime(p))
    out = []
    for f in files[:NEWEST]:
        where, sid, sub = peek_codex(f)
        rel = relation(cwd, where)
        if not everything and (rel is None or sub):
            continue
        m = re.search(r"([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})\.jsonl$", f)
        out.append({"tool": "codex", "path": f, "id": sid or (m.group(1) if m else os.path.basename(f)[:-6]),
                    "cwd": where, "rel": rel})
    return out


def codex_result(out):
    """Text and failure flag of a Codex tool output, which is plain text or JSON with output and metadata."""
    failed = False
    if isinstance(out, str) and out.lstrip().startswith("{"):
        try:
            out = json.loads(out)
        except ValueError:
            pass
    if isinstance(out, dict):
        md = out.get("metadata") or {}
        if md.get("exit_code") not in (None, 0) or out.get("success") is False:
            failed = True
        out = flat(out.get("output") if "output" in out else out.get("content"))
    text = flat(out)
    m = EXITED.search(text[:300])
    if m and m.group(1) != "0":
        failed = True
    text = re.sub(r"^Chunk ID:.*?\nOutput:\n", "", text, flags=re.S)
    return text, failed


def load_codex(path):
    meta = {"tool": "codex", "path": path, "id": os.path.basename(path)[:-6]}
    ev, calls = [], {}
    first = True
    for o in read_jsonl(path):
        ts = o.get("timestamp")
        t = o.get("type")
        p = o.get("payload") if isinstance(o.get("payload"), dict) else None
        if first:
            first = False
            if t == "session_meta" or (p is None and "id" in o and "type" not in o):
                m = p or o
                meta["id"] = m.get("id") or m.get("session_id") or meta["id"]
                for k, mk in (("cwd", "cwd"), ("cli_version", "version")):
                    if m.get(k):
                        meta[mk] = m[k]
                git = m.get("git") or {}
                if isinstance(git, dict) and git.get("branch"):
                    meta["gitBranch"] = git["branch"]
                continue
        if t == "turn_context" and p:
            if p.get("model"):
                meta["model"] = p["model"]
            continue
        if t == "compacted":
            ev.append({"k": "compact", "t": ts, "how": None, "tokens": None, "summary": flat((p or {}).get("message"))})
            continue
        if t == "event_msg" and p:
            pt = p.get("type")
            if pt == "turn_aborted":
                ev.append({"k": "note", "t": ts, "text": "the user interrupted the reply"})
            elif pt in ("context_compacted", "compaction_completed") and not (ev and ev[-1]["k"] == "compact"):
                ev.append({"k": "compact", "t": ts, "how": None, "tokens": None, "summary": ""})
            continue
        if t == "response_item" and p:
            item = p
        elif p is None and t in ("message", "function_call", "function_call_output", "local_shell_call",
                                 "custom_tool_call", "custom_tool_call_output", "web_search_call"):
            item = o                                  # files from before records were wrapped
        else:
            continue
        it = item.get("type")
        if it == "message":
            role = item.get("role")
            if role == "user":
                texts, images = [], 0
                for b in item.get("content") or []:
                    if not isinstance(b, dict):
                        continue
                    if b.get("type") in ("input_image", "image"):
                        images += 1
                    elif isinstance(b.get("text"), str) and not b["text"].lstrip().startswith(CODEX_SKIP):
                        texts.append(b["text"])
                text = "\n".join(texts).strip()
                if text or images:
                    ev.append({"k": "user", "t": ts, "text": text, "images": images})
            elif role == "assistant":
                text = flat(item.get("content")).strip()
                if text and not (o.get("metadata") or {}).get("compaction_output"):
                    ev.append({"k": "assistant", "t": ts, "text": text})
        elif it in ("function_call", "custom_tool_call", "local_shell_call", "web_search_call"):
            if it == "local_shell_call":
                name, args = "shell", {"command": (item.get("action") or {}).get("command")}
            elif it == "web_search_call":
                name, args = "web_search", {"query": (item.get("action") or {}).get("query")}
            elif it == "custom_tool_call":
                name, args = item.get("name") or "?", {"_text": item.get("input") or ""}
            else:
                name, args = item.get("name") or "?", as_args(item.get("arguments"))
            e = {"k": "tool", "t": ts, "name": name, "args": args, "result": None, "error": False}
            ev.append(e)
            cid = item.get("call_id") or item.get("id")
            if cid:
                calls[cid] = e
        elif it in ("function_call_output", "custom_tool_call_output", "local_shell_call_output"):
            call = calls.get(item.get("call_id"))
            if call is not None:
                call["result"], call["error"] = codex_result(item.get("output"))
        elif it in ("compaction", "compaction_summary") and not (ev and ev[-1]["k"] == "compact"):
            ev.append({"k": "compact", "t": ts, "how": None, "tokens": None, "summary": ""})
    return meta, ev


# ---------------------------------------------------------------- Gemini CLI

HOOK_CTX = re.compile(r"<hook_context>.*?</hook_context>", re.S)


def gemini_home():
    base = os.environ.get("GEMINI_CLI_HOME") or os.path.expanduser("~")
    return os.path.join(base, ".gemini")


def find_gemini(cwd, everything):
    root = gemini_home()
    named = {}
    try:
        with open(os.path.join(root, "projects.json"), encoding="utf-8") as fh:
            for path, name in (json.load(fh).get("projects") or {}).items():
                named[name] = path
    except (OSError, ValueError, AttributeError):
        pass
    out = []
    for d in glob.glob(os.path.join(root, "tmp", "*")):
        files = glob.glob(os.path.join(d, "chats", "session-*.json*"))
        if not files:
            continue
        base = os.path.basename(d)
        where = None
        try:
            with open(os.path.join(d, ".project_root"), encoding="utf-8") as fh:
                where = fh.read().strip() or None
        except OSError:
            where = named.get(base)
        if not where and cwd and hashlib.sha256(os.path.abspath(cwd).encode()).hexdigest() == base:
            where = os.path.abspath(cwd)
        rel = relation(cwd, where)
        if rel is None and not everything:
            continue
        for f in files:
            out.append({"tool": "gemini", "path": f, "id": re.sub(r"^session-|\.jsonl?$", "", os.path.basename(f)),
                        "cwd": where, "rel": rel})
    return out


def load_gemini(path):
    meta = {"tool": "gemini", "path": path, "id": re.sub(r"^session-|\.jsonl?$", "", os.path.basename(path))}
    order, msgs, marks = [], {}, []
    if path.endswith(".json"):
        try:
            with open(path, encoding="utf-8", errors="replace") as fh:
                doc = json.load(fh)
        except (OSError, ValueError):
            doc = {}
        records = [dict((k, v) for k, v in doc.items() if k != "messages")] + list(doc.get("messages") or [])
    else:
        records = read_jsonl(path)
    for o in records:
        if not isinstance(o, dict):
            continue
        if "$set" in o:
            continue
        if "$rewindTo" in o or "$patch" in o:
            patch = o.get("$patch") or {}
            for up in patch.get("updates") or ([patch] if patch.get("id") else []):
                m = msgs.get(up.get("id"))
                if not m:
                    continue
                if up.get("content") is not None:
                    m["content"] = up["content"]
                for tc in up.get("toolCalls") or []:
                    for have in m.get("toolCalls") or []:
                        if have.get("id") == tc.get("id") and "result" in tc:
                            have["result"] = tc["result"]
            gone = [o["$rewindTo"]] if "$rewindTo" in o else list(patch.get("removeIds") or [])
            if gone:
                marks.append((len(order), "$rewindTo" in o))
            continue
        if "sessionId" in o and "type" not in o:
            meta["id"] = o.get("sessionId") or meta["id"]
            if o.get("kind"):
                meta["kind"] = o["kind"]
            continue
        mid = o.get("id")
        if not mid or "type" not in o:
            continue
        if mid not in msgs:
            order.append(mid)
        msgs[mid] = o
    ev = []
    marks = dict(marks)
    for i, mid in enumerate(order + [None]):
        if i in marks:
            ev.append({"k": "note", "t": None, "text": "the conversation was rewound or shortened here; the tool "
                       "dropped what follows this mark, up to the next message, from what the model sees"}
                      if marks[i] else {"k": "compact", "t": None, "how": None, "tokens": None, "summary": ""})
        if mid is None:
            break
        o = msgs[mid]
        ts, t = o.get("timestamp"), o.get("type")
        if t == "user":
            c = o.get("displayContent") if o.get("displayContent") else o.get("content")
            parts = c if isinstance(c, list) else [{"text": c}] if isinstance(c, str) else []
            images = sum(1 for b in parts if isinstance(b, dict) and ("inlineData" in b or "fileData" in b))
            text = "\n".join(b["text"] for b in parts if isinstance(b, dict) and isinstance(b.get("text"), str))
            text = HOOK_CTX.sub("", text).strip()
            if text.startswith("<session_context>") or not (text or images):
                continue                                  # set-up text, or a turn that only carries tool results
            ev.append({"k": "user", "t": ts, "text": text, "images": images})
        elif t == "gemini":
            if o.get("model"):
                meta["model"] = o["model"]
            text = flat(o.get("content")).strip()
            if text:
                ev.append({"k": "assistant", "t": ts, "text": text})
            for tc in o.get("toolCalls") or []:
                if not isinstance(tc, dict):
                    continue
                got = tc.get("result")
                if isinstance(got, list):               # a rewrite of the file can put every result of the turn on each call
                    mine = [r for r in got if isinstance(r, dict) and (r.get("functionResponse") or {}).get("id") == tc.get("id")]
                    got = mine or got
                res = flat(got) if got is not None else None
                res = re.sub(r"</?untrusted_context>\n?", "", res) if res else res
                code = re.search(r"^Exit Code: (-?\d+)", res or "", re.M)
                bad = (tc.get("status") in ("error", "cancelled") or (res or "").lstrip().startswith("Error")
                       or bool(code and code.group(1) != "0"))
                ev.append({"k": "tool", "t": tc.get("timestamp") or ts, "name": tc.get("name") or "?",
                           "args": as_args(tc.get("args")), "result": res, "error": bool(bad)})
        elif t in ("error", "warning"):
            ev.append({"k": "note", "t": ts, "text": "the tool reported an error: " + one_line(flat(o.get("content")), 160)})
    return meta, ev


LOAD = {"claude": load_claude, "codex": load_codex, "gemini": load_gemini}
FIND = {"claude": find_claude, "codex": find_codex, "gemini": find_gemini}


# ---------------------------------------------------------------- picking a session

def candidates(args):
    tools = [args["tool"]] if args.get("tool") else list(TOOLS)
    out = []
    for t in tools:
        out += FIND[t](args["cwd"], args.get("all"))
    for c in out:
        try:
            st = os.stat(c["path"])
            c["mtime"], c["size"] = st.st_mtime, st.st_size
        except OSError:
            c["mtime"], c["size"] = 0, 0
    out.sort(key=lambda c: -c["mtime"])
    return out


def guess_tool(path):
    base = os.path.basename(path)
    if base.startswith("rollout-"):
        return "codex"
    if base.startswith("session-"):
        return "gemini"
    return "claude"


def users(ev):
    return [e for e in ev if e["k"] == "user"]


def pick(args):
    """The session to work on: (candidate, meta, events), or exits with a message."""
    want = args.get("session")
    if want and os.path.isfile(want):
        c = {"tool": args.get("tool") or guess_tool(want), "path": os.path.abspath(want)}
        meta, ev = LOAD[c["tool"]](c["path"])
        return c, meta, ev
    cands = candidates(args)
    if not cands:
        sys.exit("No session file found for %s%s.\nLooked in: %s\nTry --all to list sessions from any folder, "
                 "--cwd <the folder the session was opened in>, or --session <path of the session file>."
                 % (args["cwd"], " (%s)" % TOOLS[args["tool"]] if args.get("tool") else "",
                    ", ".join([os.path.join(claude_home(), "projects"), os.path.join(codex_home(), "sessions"),
                               os.path.join(gemini_home(), "tmp")])))
    if want:
        if want.isdigit() and 1 <= int(want) <= len(cands):
            c = cands[int(want) - 1]
        else:
            hit = [c for c in cands if c["id"].startswith(want) or want in os.path.basename(c["path"])]
            if not hit:
                sys.exit("No session matches %r. Run --list to see the sessions." % want)
            c = hit[0]
    elif args.get("match"):
        needle = " ".join(args["match"].split()).casefold()
        c = None
        for cand in cands[:40]:
            _, ev = LOAD[cand["tool"]](cand["path"])
            if any(needle in " ".join(e["text"].split()).casefold() for e in users(ev)):
                c = cand
                break
        if c is None:
            sys.exit("No session here has a user message with %r. Run --list to see the sessions." % args["match"])
    else:
        near = [c for c in cands if c.get("rel") == 0] or [c for c in cands if c.get("rel") == 1]
        if not near:
            sys.exit("No session was opened in %s. %d session%s opened in a folder below it or elsewhere: run --list "
                     "and pick one with --session <number>." % (args["cwd"], len(cands), " was" if len(cands) == 1 else "s were"))
        c = near[0]
    meta, ev = LOAD[c["tool"]](c["path"])
    if not meta.get("cwd") and c.get("cwd"):
        meta["cwd"] = c["cwd"]
    return c, meta, ev


# ---------------------------------------------------------------- one line per tool call

def short_path(p, cwd):
    p = str(p or "")
    if cwd and p.startswith(cwd.rstrip("/\\") + os.sep):
        return p[len(cwd.rstrip("/\\")) + 1:]
    home = os.path.expanduser("~")
    if home and p.startswith(home + os.sep):
        return "~" + p[len(home):]
    return p


def command_of(v):
    if isinstance(v, list):
        if len(v) >= 3 and v[1] in ("-lc", "-c"):
            return str(v[2])
        return " ".join(str(x) for x in v)
    return str(v or "")


def patch_files(text):
    out = []
    for m in re.finditer(r"^\*\*\* (Add|Update|Delete) File: (.+)$", text or "", re.M):
        out.append((m.group(1), m.group(2).strip()))
    for m in re.finditer(r"^\*\*\* Move to: (.+)$", text or "", re.M):
        out.append(("Move to", m.group(1).strip()))
    return out


def describe(e, cwd):
    """(kind, text, files) for a tool call. kind: run, write, edit, read, search, web, ask, plan, agent, skip, other."""
    name, a = e["name"], e["args"]
    low = name.lower()
    sp = lambda p: short_path(p, cwd)                                   # noqa: E731
    path = a.get("file_path") or a.get("path") or a.get("absolute_path") or a.get("notebook_path")
    if low in ("bash", "exec_command", "shell", "shell_command", "run_shell_command", "local_shell", "container.exec"):
        cmd = command_of(a.get("command") or a.get("cmd") or a.get("_text"))
        files = patch_files(cmd) if "*** Begin Patch" in cmd else []
        if files:
            return "edit", "patched " + ", ".join("%s (%s)" % (sp(f), k.lower()) for k, f in files), [f for _, f in files]
        lines = cmd.strip().splitlines() or [""]
        more = " (+%d lines)" % (len(lines) - 1) if len(lines) > 1 else ""
        return "run", "$ " + one_line(lines[0], LINE - 20) + more, []
    if low in ("apply_patch",):
        files = patch_files(a.get("_text") or a.get("input") or a.get("patch") or "")
        return "write" if files and all(k == "Add" for k, _ in files) else "edit", "patched " + (", ".join("%s (%s)" % (sp(f), k.lower()) for k, f in files) or "files"), [f for _, f in files]
    if low in ("write", "write_file", "create_file"):
        body = a.get("content") or a.get("file_text") or ""
        return "write", "wrote %s (%d lines)" % (sp(path), len(str(body).splitlines())), [path]
    if low in ("edit", "multiedit", "replace", "str_replace", "notebookedit", "edit_file"):
        return "edit", "edited %s" % sp(path), [path]
    if low in ("read", "read_file", "view_image", "view"):
        return "read", sp(path), []
    if low in ("read_many_files",):
        return "read", ", ".join(sp(p) for p in (a.get("paths") or a.get("include") or [])[:6]), []
    if low in ("grep", "glob", "search_file_content", "list_directory", "ls", "toolsearch"):
        what = a.get("pattern") or a.get("query") or a.get("path") or a.get("dir_path") or ""
        return "search", "looked for %s%s" % (one_line(what, 80), " in " + sp(a["path"]) if a.get("pattern") and a.get("path") else ""), []
    if low in ("webfetch", "web_fetch", "fetch"):
        return "web", "fetched " + one_line(a.get("url") or a.get("prompt") or "", 180), []
    if low in ("websearch", "web_search", "google_web_search"):
        return "web", "searched the web: " + one_line(a.get("query") or "", 160), []
    if low in ("askuserquestion", "ask_user", "request_user_input"):
        qs = a.get("questions") or [a]
        text = "; ".join(one_line(q.get("question") or q.get("prompt") or "", 200) + (
            " [" + " / ".join(one_line(o.get("label") if isinstance(o, dict) else o, 60) for o in q.get("options") or []) + "]"
            if q.get("options") else "") for q in qs if isinstance(q, dict))
        return "ask", "asked the user: " + text, []
    if low in ("exitplanmode", "exit_plan_mode"):
        return "plan", "proposed a plan:\n" + head(a.get("plan") or "", KEEP), []
    if low in ("task", "agent"):
        return "agent", "started a subagent: " + one_line(a.get("description") or a.get("prompt") or "", 160), []
    if low in ("todowrite", "update_plan", "write_todos", "taskcreate", "taskupdate", "tasklist"):
        return "skip", "", []
    if low in ("skill",):
        return "other", "used the skill " + str(a.get("skill") or a.get("name") or ""), []
    if low in ("save_memory",):
        return "other", "saved to its memory: " + one_line(a.get("fact") or "", 180), []
    args = a.get("_text") if "_text" in a else json.dumps(a, ensure_ascii=False)
    return "other", "%s %s" % (name, one_line(args, 160)), []


# ---------------------------------------------------------------- building the text

def number(ev):
    n = 0
    for e in ev:
        if e["k"] == "user":
            n += 1
            e["n"] = n
        e["dt"] = when(e.get("t"))
    last = None
    for e in ev:                                    # marks without a time take the time before them
        if e["dt"] is None:
            e["dt"] = last
        else:
            last = e["dt"]


def blocks_of(ev, meta, opt):
    """The conversation as text blocks: (text, user number or None)."""
    cwd = meta.get("cwd")
    out = []
    buf, reads = [], []
    seen_user = False

    def flush_reads():
        if reads:
            buf.append("  > read " + one_line(", ".join(reads), LINE * 2))
            del reads[:]

    def flush():
        flush_reads()
        if buf:
            out.append(("\n".join(buf), None))
            del buf[:]

    for e in ev:
        k = e["k"]
        if k == "user":
            flush()
            seen_user = True
            text = hide(e["text"])
            cut = head(text, opt["cap"])
            if len(text) > opt["cap"]:
                cut += "\n(cut here: --message U%d shows all of it)" % e["n"]
            if e.get("images"):
                cut += "\n(%d image%s attached)" % (e["images"], "" if e["images"] == 1 else "s")
            out.append(("[U%d %s] USER\n%s" % (e["n"], stamp(e["dt"]), cut), e["n"]))
        elif k == "assistant":
            flush_reads()
            if not buf:
                buf.append("[A %s]" % stamp(e["dt"], False))
            buf.append(head(hide(e["text"]), opt["cap"]))
        elif k == "tool":
            if opt["no_tools"]:
                continue
            kind, text, _ = describe(e, cwd)
            if kind == "skip":
                continue
            if not buf:
                buf.append("[A %s]" % stamp(e["dt"], False))
            res = hide(e.get("result") or "")
            if kind == "read" and not e["error"]:
                reads.append(text)
                continue
            flush_reads()
            line = "  > " + ("read " + text if kind == "read" else hide(text))
            if e["error"]:
                line += "\n    FAILED: " + one_line(re.sub(r"</?tool_use_error>", "", res), FAIL)
            elif kind in ("ask", "agent", "plan") and res:
                line += "\n    " + ("answer: " if kind == "ask" else "result: ") + head(res, KEEP).replace("\n", "\n    ")
            elif opt["results"] and res.strip():
                line += "\n    " + head(res, opt["results"]).replace("\n", "\n    ")
            buf.append(line)
        elif k == "compact":
            flush()
            line = "---- the context was compacted here (%s)%s ----" % (
                stamp(e["dt"]), ", %s" % e["how"] if e.get("how") else "")
            if e.get("summary") and not seen_user:
                line += "\nThe messages before this point are not in the session file. The tool's summary of them:\n" + head(hide(e["summary"]), opt["cap"] * 3)
            elif e.get("summary"):
                line += "\n(The tool's summary is left out: the messages it stands for are above.)"
            out.append((line, None))
        elif k == "note":
            flush()
            out.append(("(%s: %s)" % (stamp(e["dt"]), e["text"]), None))
    flush()
    return out


def split_parts(blocks, chars):
    """Group blocks into parts of about `chars` characters. A block longer than a part is cut over several."""
    parts, cur, size = [], [], 0
    for text, n in blocks:
        pieces = [text]
        if len(text) > chars:
            pieces, rest = [], text
            while len(rest) > chars:
                at = rest.rfind("\n", int(chars * 0.6), chars)
                at = at if at > 0 else chars
                pieces.append(rest[:at] + "\n(continues in the next part)")
                rest = "(continued) " + rest[at:].lstrip("\n")
            pieces.append(rest)
        for i, piece in enumerate(pieces):
            if cur and size + len(piece) > chars:
                parts.append(cur)
                cur, size = [], 0
            cur.append((piece, n if i == 0 else None))
            size += len(piece) + 2
    if cur:
        parts.append(cur)
    return parts


def tokens(text):
    plain = sum(1 for ch in text if ord(ch) < 128)
    return int(plain / 4 + (len(text) - plain) / 1.4)


def facts(ev, meta, hidden):
    cwd = meta.get("cwd")
    files, failed, web, asked, agents, compacts, images = {}, [], [], [], 0, [], 0
    for e in ev:
        if e["k"] == "user":
            images += e.get("images") or 0
        elif e["k"] == "compact":
            compacts.append(e)
        elif e["k"] == "tool":
            kind, text, fs = describe(e, cwd)
            for f in fs:
                if not f:
                    continue
                rec = files.setdefault(short_path(f, cwd), {"wrote": 0, "edited": 0, "first": e["dt"], "last": e["dt"], "bad": 0})
                if e["error"]:
                    rec["bad"] += 1
                else:
                    rec["wrote" if kind == "write" else "edited"] += 1
                    rec["last"] = e["dt"]
            if e["error"] and kind in ("run", "write", "edit", "web", "other"):
                failed.append((e["dt"], hide(text), one_line(hide(e.get("result") or ""), 200)))
            if kind == "web" and not e["error"]:
                web.append((e["dt"], text))
            elif kind == "ask":
                asked.append((e["dt"], text, one_line(hide(e.get("result") or ""), 300)))
            elif kind == "agent":
                agents += 1
    out = ["# Facts read from the session file", "",
           "Counted by the script, not judged. What they mean is in the parts.", ""]
    out += ["## Files written or edited (%d)" % len(files), ""]
    if files:
        out += ["| File | Wrote | Edited | Failed calls | First | Last |", "|---|---|---|---|---|---|"]
        for f, r in sorted(files.items(), key=lambda kv: (kv[1]["first"] is None, kv[1]["first"] or 0)):
            out.append("| %s | %d | %d | %d | %s | %s |" % (f.replace("|", "\\|"), r["wrote"], r["edited"], r["bad"], stamp(r["first"]), stamp(r["last"])))
    else:
        out.append("None.")
    out += ["", "## Calls that failed (%d)" % len(failed), ""]
    for dt, text, res in failed[:80]:
        out.append("- %s `%s`: %s" % (stamp(dt), one_line(text, 140).replace("`", "'"), res))
    if len(failed) > 80:
        out.append("- and %d more" % (len(failed) - 80))
    if not failed:
        out.append("None.")
    out += ["", "## Pages fetched and web searches (%d)" % len(web), ""]
    seen = set()
    for dt, text in web:
        if text not in seen:
            seen.add(text)
            out.append("- %s %s" % (stamp(dt), text))
    if not web:
        out.append("None.")
    out += ["", "## Questions the tool asked the user (%d)" % len(asked), ""]
    for dt, text, res in asked:
        out.append("- %s %s\n  answer: %s" % (stamp(dt), text, res or "(none recorded)"))
    if not asked:
        out.append("None.")
    out += ["", "## Other", "",
            "- Compactions: %d%s" % (len(compacts), " (" + ", ".join(stamp(c["dt"]) for c in compacts) + ")" if compacts else ""),
            "- Subagents started: %d" % agents,
            "- Images the user attached: %d" % images,
            "- Strings hidden in the parts because they look like secrets: %d" % hidden]
    return "\n".join(out) + "\n"


def summary_lines(meta, ev, shown, parts, text_len, tok, since):
    us = users(ev)
    dts = [e["dt"] for e in ev if e.get("dt")]
    out = ["Tool: %s%s" % (TOOLS[meta["tool"]], " " + str(meta["version"]) if meta.get("version") else ""),
           "Session: %s" % meta["id"],
           "File: %s" % meta["path"],
           "Opened in: %s%s" % (meta.get("cwd") or "?", " (branch %s)" % meta["gitBranch"] if meta.get("gitBranch") else ""),
           "From %s to %s (local time)" % (stamp(dts[0]) if dts else "?", stamp(dts[-1]) if dts else "?"),
           "In the file: %d user messages, %d assistant replies, %d tool calls, %d compactions" % (
               len(us), sum(1 for e in ev if e["k"] == "assistant"), sum(1 for e in ev if e["k"] == "tool"),
               sum(1 for e in ev if e["k"] == "compact"))]
    if since:
        su = users(shown)
        out.append("Exported: only from %s on (%s)" % (stamp(since), "U%d to U%d" % (su[0]["n"], su[-1]["n"]) if su else "no user messages"))
    if parts is not None:
        out.append("Parts: %d, %s characters, about %s tokens to read" % (len(parts), format(text_len, ","), format(tok, ",")))
    if us:
        out.append("First user message: %s" % one_line(hide(us[0]["text"]), 160))
        out.append("Last user message: %s" % one_line(hide(us[-1]["text"]), 160))
    return out


# ---------------------------------------------------------------- commands

def cache_home():
    return os.environ.get("VAULT_CAPTURE_HOME") or os.path.join(os.path.expanduser("~"), ".cache", NAME, "capture")


def parse_since(text):
    for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M", "%Y-%m-%d"):
        try:
            return datetime.strptime(text.strip(), fmt).astimezone()
        except ValueError:
            continue
    dt = when(text)
    if dt:
        return dt
    sys.exit("Cannot read --since %r. Use YYYY-MM-DD or \"YYYY-MM-DD HH:MM\"." % text)


def captured_path(vault):
    return os.path.join(vault, ".vault", "captured.json")


def load_captured(vault):
    try:
        with open(captured_path(vault), encoding="utf-8") as fh:
            d = json.load(fh)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def cmd_list(args):
    cands = candidates(args)
    if not cands:
        print("No session file found for %s. Try --all, or --cwd <folder>." % args["cwd"])
        return 1
    print("Sessions%s, newest first (%d found, %d shown)" % (
        "" if args.get("all") else " opened in or around %s" % args["cwd"], len(cands), min(len(cands), MAX_LIST)))
    for i, c in enumerate(cands[:MAX_LIST], 1):
        meta, ev = LOAD[c["tool"]](c["path"])
        number(ev)
        us = users(ev)
        dts = [e["dt"] for e in ev if e.get("dt")]
        c["id"] = meta.get("id") or c["id"]
        print("\n%d. %s  %s  %s to %s  %d user messages, %d compactions, %s KB" % (
            i, TOOLS[c["tool"]], c["id"][:8], stamp(dts[0]) if dts else "?", stamp(dts[-1]) if dts else "?",
            len(us), sum(1 for e in ev if e["k"] == "compact"), format(c["size"] // 1024, ",")))
        if c.get("cwd") and c.get("rel") != 0:
            print("   opened in: %s" % c["cwd"])
        if us:
            print("   first: %s" % one_line(hide(us[0]["text"]), 110))
            print("   last:  %s" % one_line(hide(us[-1]["text"]), 110))
    print("\nExport one with --session <number>.")
    return 0


def cmd_export(args):
    c, meta, ev = pick(args)
    number(ev)
    since, note = None, None
    if args.get("since"):
        since = parse_since(args["since"])
    elif args.get("vault") and not args.get("whole"):
        rec = load_captured(args["vault"]).get(meta["id"])
        if rec and rec.get("upto"):
            since = when(rec["upto"])
            note = "This session was captured before, up to %s. Only what came after is exported. --whole exports everything." % stamp(since)
    shown = ev
    if since:
        strict = bool(note)
        shown = [e for e in ev if e.get("dt") and (e["dt"] > since if strict else e["dt"] >= since)]
    opt = {"cap": args["cap"], "results": args["results"], "no_tools": args.get("no_tools")}
    HIDDEN[0] = 0
    blocks = blocks_of(shown, meta, opt)
    hidden = HIDDEN[0]
    parts = split_parts(blocks, args["chars"])
    texts = ["\n\n".join(t for t, _ in p) for p in parts]
    total = sum(len(t) for t in texts)
    tok = sum(tokens(t) for t in texts)
    head_lines = summary_lines(meta, ev, shown, parts, total, tok, since)
    if not users(shown):
        print("\n".join(head_lines))
        print("\nNothing to export: no user message%s." % (" after that point" if since else " in this session"))
        return 1
    out = args.get("out") or os.path.join(cache_home(), "%s-%s" % (meta["tool"], re.sub(r"[^A-Za-z0-9\-]", "", meta["id"])[:13]))
    out = os.path.abspath(os.path.expanduser(out))
    os.makedirs(out, exist_ok=True)
    for old in glob.glob(os.path.join(out, "part-*.md")):
        os.remove(old)
    width = max(3, len(str(len(parts))))
    where = {}
    for i, (p, text) in enumerate(zip(parts, texts), 1):
        for _, n in p:
            if n:
                where[n] = i
        name = "part-%s.md" % str(i).zfill(width)
        with open(os.path.join(out, name), "w", encoding="utf-8") as fh:
            fh.write("Part %d of %d. %s session %s.\n\n%s\n" % (i, len(parts), TOOLS[meta["tool"]], meta["id"][:8], text))
    lines = ["# Session outline", ""] + head_lines + ["", "## User messages", "",
             "| Message | When | Part | Starts with |", "|---|---|---|---|"]
    for e in shown:
        if e["k"] == "user":
            lines.append("| U%d | %s | %s | %s |" % (e["n"], stamp(e["dt"]), where.get(e["n"], "?"),
                                                   one_line(hide(e["text"]), 100).replace("|", "\\|")))
        elif e["k"] == "compact":
            lines.append("| | %s | | (context compacted) |" % stamp(e["dt"]))
    with open(os.path.join(out, "outline.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    with open(os.path.join(out, "facts.md"), "w", encoding="utf-8") as fh:
        fh.write(facts(shown, meta, hidden))
    notes = os.path.join(out, "notes.md")
    if not os.path.exists(notes) or args.get("fresh"):
        with open(notes, "w", encoding="utf-8") as fh:
            fh.write("# Capture notes\n\nSession %s (%s). After reading a part, add a heading `%s <number>` and under it "
                     "what that part holds that is worth keeping. Write here before reading the next part: this file "
                     "is what survives if the context is compacted on the way.\n" % (meta["id"][:8], TOOLS[meta["tool"]], MARK))
    dts = [e["dt"] for e in shown if e.get("dt")]
    with open(os.path.join(out, "meta.json"), "w", encoding="utf-8") as fh:
        json.dump({"made_by": NAME, "tool": meta["tool"], "id": meta["id"], "path": meta["path"], "cwd": meta.get("cwd"),
                   "exported": datetime.now().astimezone().isoformat(timespec="seconds"),
                   "upto": dts[-1].isoformat() if dts else None, "since": since.isoformat() if since else None,
                   "parts": len(parts), "width": width, "user_messages": len(users(shown)),
                   "first_user": users(shown)[0]["n"], "last_user": users(shown)[-1]["n"], "chars": total, "tokens": tok,
                   "opt": dict(opt, chars=args["chars"])}, fh, ensure_ascii=False, indent=2)
    print("\n".join(head_lines))
    if note:
        print(note)
    print("\nWritten to %s" % out)
    print("  outline.md   every user message with its time and part")
    print("  facts.md     files written, calls that failed, pages fetched, questions asked")
    print("  part-%s.md to part-%s.md" % ("1".zfill(width), str(len(parts)).zfill(width)))
    print("  notes.md     for your notes, one `%s <number>` heading per part read" % MARK)
    print("\nNext: read outline.md and facts.md, then the parts in order, writing notes.md as you go.")
    print("Where you are: python3 \"%s\" --status \"%s\"" % (sys.argv[0] or os.path.basename(__file__), out))
    return 0


def read_meta(out):
    try:
        with open(os.path.join(out, "meta.json"), encoding="utf-8") as fh:
            m = json.load(fh)
    except (OSError, ValueError):
        m = None
    if not isinstance(m, dict) or m.get("made_by") != NAME:
        sys.exit("%s is not an export folder of this script (no meta.json from it)." % out)
    return m


def cmd_status(out):
    m = read_meta(out)
    try:
        with open(os.path.join(out, "notes.md"), encoding="utf-8") as fh:
            notes = fh.read()
    except OSError:
        notes = ""
    done = set()
    for a, b in re.findall(r"^#{1,4}\s*Part\s+0*(\d+)(?:\s*(?:-|to|~|–)\s*0*(\d+))?", notes, re.M | re.I):
        for n in range(int(a), int(b or a) + 1):
            done.add(n)
    total = m.get("parts") or 0
    left = [n for n in range(1, total + 1) if n not in done]
    print("%s session %s, U%s to U%s, %d parts (about %s tokens)." % (
        TOOLS.get(m.get("tool"), m.get("tool")), str(m.get("id"))[:8], m.get("first_user"), m.get("last_user"),
        total, format(m.get("tokens") or 0, ",")))
    print("Parts with notes: %d of %d." % (total - len(left), total))
    if left:
        print("Next part to read: %s" % os.path.join(out, "part-%s.md" % str(left[0]).zfill(m.get("width") or 3)))
        if len(left) > 1:
            print("Then: %s" % ", ".join(str(n) for n in left[1:30]) + (" ..." if len(left) > 31 else ""))
        return 1
    print("All parts have notes. Write the docs from notes.md, then --done and --clean.")
    return 0


def cmd_message(args, which):
    out = args.get("out")
    if out and os.path.isdir(out):
        m = read_meta(out)
        args = dict(args, session=m["path"], tool=m["tool"])
    c, meta, ev = pick(args)
    number(ev)
    m = re.match(r"[Uu]?(\d+)$", which)
    if not m:
        sys.exit("Name the message as U12.")
    for e in ev:
        if e["k"] == "user" and e["n"] == int(m.group(1)):
            print("[U%d %s] USER\n%s" % (e["n"], stamp(e["dt"]), hide(e["text"])))
            return 0
    sys.exit("This session has no message U%s." % m.group(1))


def cmd_done(out, vault):
    m = read_meta(out)
    if not vault or not os.path.isfile(os.path.join(vault, "vault.json")):
        sys.exit("--done needs --vault <folder with vault.json>.")
    d = load_captured(vault)
    d[m["id"]] = {"tool": m["tool"], "upto": m.get("upto"), "last_user": m.get("last_user"),
                  "captured": datetime.now().astimezone().strftime("%Y-%m-%d")}
    os.makedirs(os.path.dirname(captured_path(vault)), exist_ok=True)
    with open(captured_path(vault), "w", encoding="utf-8") as fh:
        json.dump(d, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    print("Recorded: session %s captured up to U%s (%s). The next export with --vault starts after it." % (
        str(m["id"])[:8], m.get("last_user"), stamp(when(m.get("upto")))))
    return 0


def cmd_clean(out):
    read_meta(out)
    n = 0
    for f in glob.glob(os.path.join(out, "part-*.md")) + [os.path.join(out, x) for x in FILES]:
        if os.path.isfile(f):
            os.remove(f)
            n += 1
    try:
        os.rmdir(out)
        print("Removed %s (%d files)." % (out, n))
    except OSError:
        print("Removed %d files. %s holds other files and was left." % (n, out))
    return 0


def main(argv):
    args = {"cwd": os.getcwd(), "chars": CHARS, "cap": CAP, "results": 0}
    action, target, which = None, None, None
    i = 0
    takes = {"--tool": "tool", "--cwd": "cwd", "--session": "session", "--match": "match", "--since": "since",
             "--vault": "vault", "--chars": "chars", "--cap": "cap", "--results": "results"}
    flags = {"--all": "all", "--whole": "whole", "--no-tools": "no_tools", "--fresh": "fresh"}
    while i < len(argv):
        a = argv[i]
        nxt = argv[i + 1] if i + 1 < len(argv) and not argv[i + 1].startswith("--") else None
        if a in ("-h", "--help"):
            print(__doc__)
            return 0
        if a in takes:
            if nxt is None:
                sys.exit("%s needs a value." % a)
            args[takes[a]] = int(nxt) if takes[a] in ("chars", "cap", "results") and nxt.isdigit() else nxt
            i += 2
            continue
        if a in flags:
            args[flags[a]] = True
        elif a == "--list":
            action = "list"
        elif a == "--export":
            action = "export"
            if nxt:
                args["out"] = nxt
                i += 1
        elif a in ("--status", "--done", "--clean"):
            action = a[2:]
            if nxt is None:
                sys.exit("%s needs the export folder." % a)
            target = nxt
            i += 1
        elif a == "--message":
            action = "message"
            if nxt is None:
                sys.exit("--message needs a message such as U12.")
            which = nxt
            i += 1
            if i + 1 < len(argv) and not argv[i + 1].startswith("--"):
                args["out"] = argv[i + 1]
                i += 1
        else:
            sys.exit("Unknown argument %s. --help shows the usage." % a)
        i += 1
    if args.get("tool") and args["tool"] not in TOOLS:
        sys.exit("--tool is claude, codex or gemini.")
    for k in ("chars", "cap", "results"):
        if not isinstance(args[k], int):
            sys.exit("--%s needs a number." % k)
    args["chars"] = max(args["chars"], 2000)
    args["cwd"] = os.path.abspath(os.path.expanduser(args["cwd"]))
    if args.get("vault"):
        args["vault"] = os.path.abspath(os.path.expanduser(args["vault"]))
    if action == "list":
        return cmd_list(args)
    if action == "export":
        return cmd_export(args)
    if action == "status":
        return cmd_status(os.path.abspath(os.path.expanduser(target)))
    if action == "message":
        return cmd_message(args, which)
    if action == "done":
        return cmd_done(os.path.abspath(os.path.expanduser(target)), args.get("vault"))
    if action == "clean":
        return cmd_clean(os.path.abspath(os.path.expanduser(target)))
    print(__doc__)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
