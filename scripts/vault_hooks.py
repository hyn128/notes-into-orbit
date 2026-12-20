#!/usr/bin/env python3
"""볼트 훅. Claude Code, Codex, Gemini CLI가 정해진 때에 부르고, 훅 입력(JSON)을 stdin으로 받습니다.

사용법: python3 vault_hooks.py <session-start|post-tool-use|stop|pre-compact> [--tool claude|codex|gemini]
  --tool을 주지 않으면 claude입니다. 도구마다 입력과 출력 형식이 조금 달라서 받습니다.

작업 폴더(또는 그 위 폴더)에 vault.json이 없으면 아무것도 하지 않고 끝납니다.
플러그인이 켜진 모든 폴더에서 불리기 때문에, 초기화한 볼트에서만 움직이게 하려는 것입니다.

  session-start  읽는 순서와 자동 저장 상태를 한두 줄로 알립니다. 압축 직후에는
                 요약의 '미저장' 목록을 저장하라고 알립니다.
  post-tool-use  볼트 안 파일을 쓰면 기록해 두고, 방금 쓴 문서의 끊긴 링크만 바로 돌려줍니다.
  stop           이번 턴에 바뀐 문서가 있으면 볼트를 검사해, 그 문서와 관련된 오류가 있으면
                 고치게 합니다. 자동 저장이 켜져 있고 마지막 저장 뒤 save_every턴이 지났으면
                 저장 기준표로 대화를 살펴 저장하게 합니다.
  pre-compact    요약에 '미저장' 목록을 넣으라는 지침을 냅니다 (자동 저장이 켜져 있을 때).
                 Claude Code에서만 씁니다. Codex와 Gemini CLI는 훅이 요약에 지침을 넣지 못합니다.

도구별 차이
  claude  hooks/claude.json. 쓴 파일은 tool_input.file_path. 검사 오류는 stderr와 종료 코드 2.
  codex   hooks/codex.json. 쓴 파일은 apply_patch의 패치 글에서 읽습니다. 나머지는 claude와 같습니다.
  gemini  hooks/hooks.json. AfterTool이 post-tool-use, AfterAgent가 stop입니다. stdout에는 JSON만 냅니다.

vault.json에서 읽는 값: auto_save (true/false, 없으면 false), save_every (턴 수, 없으면 5).
상태(턴 수, 바뀐 문서 목록)는 볼트 밖에 둡니다: $PLUGIN_DATA 또는 $CLAUDE_PLUGIN_DATA, 없으면 ~/.cache/elastic-memory.
스크립트가 실패해도 대화를 막지 않습니다 (종료 코드 0, 같은 폴더 errors.log에 기록).
"""
import json
import os
import re
import sys
import time
import traceback
import unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

CONFIG = "vault.json"
MAX_LINES = 15          # 한 번에 돌려주는 오류 줄 수
MAX_BLOCKS = 2          # 사용자 말 없이 이어서 막는 횟수 (자동 저장 1번 + 검사 1번)
TOOLS = ("claude", "codex", "gemini")
PATCH_FILE = re.compile(r"^\*\*\* (?:Add File|Update File|Move to): (.+?)\s*$", re.M)


def nfc(s):
    return unicodedata.normalize("NFC", s)


def data_dir():
    d = (os.environ.get("PLUGIN_DATA") or os.environ.get("CLAUDE_PLUGIN_DATA")
         or os.path.join(os.path.expanduser("~"), ".cache", "elastic-memory"))
    os.makedirs(os.path.join(d, "sessions"), exist_ok=True)
    return d


def find_vault(*starts):
    """작업 폴더에서 위로 올라가며 vault.json(색인 이름이 적힌 것)을 찾습니다."""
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
        self.path = os.path.join(data_dir(), "sessions", safe + ".json")
        self.d = {"turns": 0, "dirty": [], "scan_from": time.time(), "blocks": 0}
        try:
            with open(self.path, encoding="utf-8") as fh:
                self.d.update(json.load(fh))
        except (OSError, ValueError):
            pass

    def save(self):
        with open(self.path, "w", encoding="utf-8") as fh:
            json.dump(self.d, fh, ensure_ascii=False)


def rel_in(root, path, cwd=None):
    """볼트 안 파일이면 볼트 기준 경로, 아니면 None. 상대 경로는 작업 폴더 기준입니다."""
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
    """since 뒤에 바뀐 문서. 셸 명령으로 쓴 문서는 도구 훅이 못 보기 때문에 한 번 더 봅니다."""
    out = []
    for d, dirs, names in os.walk(root):
        dirs[:] = [x for x in dirs if not x.startswith(".")]
        for n in names:
            if n.endswith(".md"):
                p = os.path.join(d, n)
                try:
                    if os.path.getmtime(p) > since:
                        out.append(nfc(os.path.relpath(p, root)).replace(os.sep, "/"))
                except OSError:
                    pass
    return out


def related_errors(root, dirty, kinds=None):
    """바뀐 문서와 관련된 검사 오류 줄. 예전부터 있던 다른 문서의 오류는 내지 않습니다."""
    import check_vault
    _, _, items = check_vault.check(root)
    dirty = set(dirty)
    lines = []
    for kind, line, files in items:
        if kind not in check_vault.ERR or (kinds and kind not in kinds):
            continue
        folder = line.split(" (")[0]
        hit = bool(files & dirty) or (
            folder.endswith("/") and any(x.startswith(folder) for x in dirty))
        if hit:
            lines.append(f"{kind}: {line}")
    return lines


def listing(lines):
    shown = "\n".join("- " + x for x in lines[:MAX_LINES])
    more = len(lines) - MAX_LINES
    return shown + (f"\n- 그 밖에 {more}개" if more > 0 else "")


def block(reason, tool="claude"):
    # Gemini CLI 문서는 deny라고 적고 block도 같은 뜻으로 받습니다.
    word = "deny" if tool == "gemini" else "block"
    print(json.dumps({"decision": word, "reason": reason}, ensure_ascii=False))


def written_paths(inp, tool):
    """도구가 방금 쓴 파일 경로들."""
    ti = inp.get("tool_input") or {}
    if not isinstance(ti, dict):
        return []
    if ti.get("file_path"):
        return [ti["file_path"]]
    if tool == "codex":                         # apply_patch: 패치 글이 command에 들어 있다
        cmd = ti.get("command") or ti.get("patch") or ""
        if isinstance(cmd, list):
            cmd = "\n".join(str(x) for x in cmd)
        return PATCH_FILE.findall(str(cmd))
    return []


# ---------------------------------------------------------------- 훅

def session_start(inp, root, cfg, st, tool):
    auto, every = settings(cfg)
    src = inp.get("source", "startup")
    if src in ("startup", "clear"):
        st.d.update(turns=0, dirty=[], scan_from=time.time(), blocks=0)
    idx, fd = cfg["index"], cfg.get("folder_doc", "CONTEXT.md")
    out = [f"[볼트] 이 폴더는 색인으로 읽는 볼트다. `AGENTS.md`의 읽는 순서대로 `{idx}`에서 "
           f"하려는 일의 줄을 찾고, 그 폴더의 `{fd}`와 필요한 문서만 읽는다. 폴더 전체를 훑지 않는다."]
    if auto:
        out.append(f"[볼트] 자동 저장 켜짐: {every}턴마다 저장할 것이 있는지 확인한다. "
                   "기준은 `AGENTS.md`의 저장 기준표와 사진 기준.")
        if src == "compact" and tool == "claude":
            out.append("[볼트] 방금 대화가 압축됐다. 요약의 '미저장' 목록에 있는 것을 지금 저장 기준표대로 "
                       "문서에 저장하고, 저장한 문서 경로를 한 줄씩 알린다. 목록이 없으면 넘어간다.")
    else:
        out.append("[볼트] 자동 저장 꺼짐: 사용자가 저장하라고 할 때만 저장한다.")
    text = "\n".join(out)
    if tool == "claude":
        print(text)
    else:                                       # Codex는 [로 시작하는 글을 JSON으로 읽으려다 실패한다
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart",
                                                 "additionalContext": text}}, ensure_ascii=False))
    return 0


def post_tool_use(inp, root, cfg, st, tool):
    rels = [r for r in (rel_in(root, p, inp.get("cwd")) for p in written_paths(inp, tool)) if r]
    if not rels:
        return 0
    for rel in rels:
        if rel not in st.d["dirty"]:
            st.d["dirty"].append(rel)
    docs = [r for r in rels if r.endswith(".md")]
    if not docs:
        return 0
    lines = related_errors(root, docs, kinds=("끊긴 링크",))
    lines = [x for x in lines if any(x.startswith(f"끊긴 링크: {r} → ") for r in docs)]
    if not lines:
        return 0
    msg = (f"볼트 검사: 방금 쓴 문서에 끊긴 링크 {len(lines)}개.\n{listing(lines)}\n"
           "링크를 상대 경로로 고친다 (빈칸은 %20). 가리키는 문서를 곧 만들 것이면 만든 뒤 넘어간다.\n")
    if tool == "gemini":                        # 종료 코드 2는 도구 결과를 가리므로 덧붙이는 쪽을 쓴다
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "AfterTool",
                                                 "additionalContext": msg}}, ensure_ascii=False))
        return 0
    sys.stderr.write(msg)
    return 2


def stop(inp, root, cfg, st, tool):
    auto, every = settings(cfg)
    active = inp.get("stop_hook_active") is True
    if not active:
        st.d["blocks"] = 0
    can_block = st.d["blocks"] < MAX_BLOCKS

    now = time.time()
    dirty = list(dict.fromkeys(st.d["dirty"] + changed_since(root, st.d["scan_from"])))
    st.d["scan_from"] = now

    if dirty:
        st.d["turns"] = 0                       # 이번 턴에 저장이 있었다
        lines = related_errors(root, dirty)
        if lines and can_block:
            st.d["dirty"] = dirty               # 고친 뒤 같은 문서를 다시 본다
            st.d["blocks"] += 1
            block(f"볼트 검사: 이번에 쓴 문서에 오류 {len(lines)}개.\n{listing(lines)}\n"
                  "고친 뒤 끝낸다. '목록에 없는 문서'는 그 폴더 안내 문서의 문서 표에 링크 한 줄을 더하면 된다.", tool)
            return 0
        st.d["dirty"] = []
        if lines:
            print(json.dumps({"systemMessage":
                              f"볼트 검사 오류 {len(lines)}개가 남아 있습니다.\n{listing(lines)}"},
                             ensure_ascii=False))
        return 0

    if active:
        return 0
    st.d["turns"] += 1
    if auto and st.d["turns"] >= every:
        n, st.d["turns"] = st.d["turns"], 0
        st.d["blocks"] += 1
        block(f"[자동 저장 확인] 마지막 저장 뒤 {n}턴이 지났다. 이 구간의 대화를 `AGENTS.md`의 저장 기준표와 "
              "사진 기준에 비춰 본다. 남길 것이 있으면 기준표가 정한 문서에 저장하고, 폴더 안내 문서의 문서 표와 "
              "색인, 변경 기록을 규칙대로 고친다. 이미 저장한 것은 다시 쓰지 않는다. 기준표로 판단이 안 되는 것은 "
              "저장하지 말고 사용자에게 한 번 묻는다. 끝나면 저장한 문서 경로를 한 줄씩 알리고, "
              "남길 것이 없으면 '저장할 것 없음' 한 줄만 쓴다.", tool)
    return 0


def pre_compact(inp, root, cfg, st, tool):
    auto, _ = settings(cfg)
    if auto and tool == "claude":
        print("요약 끝에 '미저장' 절을 둔다. 이 대화에서 나왔지만 아직 볼트 문서에 저장하지 않은 것을 항목으로 적는다: "
              "결정(이유, 버린 대안), 오류와 원인·해결, 다시 볼 질문과 답, 참고 자료 주소, "
              "사진(파일 경로와 무엇을 보여 주는지). 이미 저장한 것은 문서 경로만 적는다. 비밀값은 적지 않는다.")
    return 0


HOOKS = {"session-start": session_start, "post-tool-use": post_tool_use,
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
    except Exception:                           # 훅이 대화를 막으면 안 된다
        try:
            with open(os.path.join(data_dir(), "errors.log"), "a", encoding="utf-8") as fh:
                fh.write(time.strftime("%Y-%m-%d %H:%M:%S ") + sys.argv[1] + "\n"
                         + traceback.format_exc() + "\n")
        except OSError:
            pass
        return 0


if __name__ == "__main__":
    sys.exit(main())
