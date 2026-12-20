#!/usr/bin/env python3
"""볼트 검사 (볼트 규격 초안 확인용). 아무것도 고치지 않습니다.

사용법: python3 check_vault.py <볼트 경로> [설정 파일]
  설정 파일을 주지 않으면 <볼트 경로>/vault.json을 읽고, 그것도 없으면 기본값을 씁니다.
  다른 스크립트에서는 check(볼트 경로, 설정 파일)을 불러 결과를 받습니다.

오류 (하나라도 있으면 종료 코드 1)
  - 끊긴 링크: [[위키 링크]], ![[그림]], [글](경로), ![그림](경로). 빈칸은 %20과 꺾쇠(<>) 둘 다 읽습니다.
  - 목록에 없는 문서: 가장 가까운 위쪽 폴더 안내 문서의 링크가 그 파일을 정확히 가리키지 않음
  - 목록에 없는 하위 폴더: 자기 안내 문서도 없고 위 안내 문서에 `이름` 또는 `이름/`도 없음
  - 안내 문서가 없는 맨 위 폴더, 맨 위에 규칙 문서·색인 말고 다른 문서, 변경 기록 문서 없음
경고
  - 모호한 링크: 같은 이름(또는 같은 끝 경로)의 파일이 둘 이상이고 같은 폴더에 없음
  - 문서 첫 15줄에 머리 항목이 없거나 값이 비어 있음, 날짜 항목이 YYYY-MM-DD로 시작하지 않음
  - 읽지 못한 문서

코드 블록과 인라인 코드 안은 링크로 보지 않습니다. 파일명과 링크는 NFC로 맞춰 비교합니다.
skip_dirs와 archive_dir 안의 문서는 읽지 않고 검사하지 않지만, 다른 문서가 그 안을 가리키는 링크는 확인합니다.
"""
import json
import os
import re
import sys
import unicodedata
from urllib.parse import unquote

DEFAULT = {
    "index": "index.md",                       # 색인 (맨 위)
    "folder_doc": "CONTEXT.md",                # 폴더 안내 문서
    "rule_docs": ["AGENTS.md", "CLAUDE.md", "GEMINI.md"],
    "changelog": "99 기록/변경 기록.md",        # 없으면 null
    "archive_dir": "99 기록/이전판",            # 없으면 null
    "skip_dirs": [],                           # 폴더 이름(어느 깊이든) 또는 볼트 기준 경로
    "header_keys": ["기준일", "상태", "결론"],   # 비우면 머리 검사를 하지 않음
    "date_keys": ["기준일"],                    # 값이 YYYY-MM-DD로 시작해야 하는 머리 항목
    "no_header": [],                           # 머리 없이 두는 문서 (볼트 기준 경로)
}
ERR = ("끊긴 링크", "목록에 없는 문서", "목록에 없는 하위 폴더", "안내 문서 없는 맨 위 폴더",
       "맨 위에 둘 수 없는 문서", "변경 기록 문서 없음")
WARN = ("모호한 링크", "머리 항목", "읽지 못한 문서")

WIKI = re.compile(r"!?\[\[([^\]\n]+?)\]\]")
MDLINK = re.compile(r"!?\[[^\]\n]*\]\((<[^>\n]+>|[^)\s]+)(?:\s+\"[^\"\n]*\")?\)")
SCHEME = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*:")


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
    for k in ("index", "folder_doc", "changelog", "archive_dir"):
        cfg[k] = nfc(cfg[k]) if cfg[k] else None
    for k in ("rule_docs", "skip_dirs", "header_keys", "date_keys", "no_header"):
        cfg[k] = [nfc(x) for x in cfg[k]]
    return cfg


class Vault:
    def __init__(self, root):
        self.root = root
        self.real = {}          # NFC 상대 경로 -> 실제 경로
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
            except (OSError, UnicodeDecodeError):
                self.unread.append(rel)
                self.cache[rel] = ""
        return self.cache[rel]

    def resolve(self, target, src, markdown=False):
        """('ok'|'ambiguous'|'missing', [경로]). Obsidian처럼 경로, 끝 경로, 이름 순으로 찾습니다."""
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
        """문서 안 링크: (대상, 마크다운 링크인지)"""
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


def check(root, cfg_path=None):
    """볼트를 검사해 (문서 수, {범주: [줄]}, [(범주, 줄, {관련 파일})])을 돌려줍니다."""
    root = os.path.abspath(root)
    cfg = load_config(root, cfg_path)
    v = Vault(root)
    FD, INDEX = cfg["folder_doc"], cfg["index"]
    skip = set(cfg["skip_dirs"]) | ({cfg["archive_dir"]} if cfg["archive_dir"] else set())
    out = {k: [] for k in ERR + WARN}
    items = []

    def add(kind, line, *files):
        out[kind].append(line)
        items.append((kind, line, {f for f in files if f}))
    def skipped(d):             # d: 볼트 기준 폴더 경로
        while d:
            if d in skip or os.path.basename(d) in skip:
                return True
            d = os.path.dirname(d)
        return False

    docs = sorted(f for f in v.files if f.endswith(".md") and not skipped(os.path.dirname(f)))

    # 1. 링크
    for f in docs:
        for target, md in v.links(f):
            state, hits = v.resolve(target, f, md)
            if state == "missing":
                add("끊긴 링크", f"{f} → {target}", f)
            elif state == "ambiguous":
                add("모호한 링크", f"{f} → {target} ({', '.join(hits)})", f)

    # 2. 폴더 안내 문서의 목록 (가장 가까운 위쪽 안내 문서, 링크가 정확히 가리키는 파일만 인정)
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

    def nearest(d):
        while True:
            cand = f"{d}/{FD}" if d else FD
            if cand in v.files:
                return cand
            if not d:
                return None
            d = os.path.dirname(d)

    for top in sorted(d for d in v.dirs if "/" not in d and not skipped(d)):
        if f"{top}/{FD}" not in v.files:
            add("안내 문서 없는 맨 위 폴더", f"{top}/")
    top_ok = set(cfg["rule_docs"]) | {INDEX, FD, cfg["changelog"]}
    for f in docs:
        d = os.path.dirname(f)
        if os.path.basename(f) == FD or f == INDEX:
            continue
        if not d:
            if f not in top_ok:
                add("맨 위에 둘 수 없는 문서", f, f)
            continue
        fd = nearest(d)
        if fd and f not in listed(fd)[0]:
            add("목록에 없는 문서", f"{f} (볼 곳: {fd})", f, fd)
    for d in sorted(v.dirs):
        if "/" not in d or skipped(d) or f"{d}/{FD}" in v.files:
            continue
        fd = nearest(os.path.dirname(d))
        if fd is None:
            continue
        rel = os.path.relpath(d, os.path.dirname(fd) or ".").replace(os.sep, "/")
        text = listed(fd)[1]
        if f"`{rel}`" not in text and f"`{rel}/`" not in text:
            add("목록에 없는 하위 폴더", f"{d}/ (볼 곳: {fd})", fd)
    if cfg["changelog"] and cfg["changelog"] not in v.files:
        add("변경 기록 문서 없음", cfg["changelog"])

    # 3. 문서 머리
    keys = cfg["header_keys"]
    exempt = set(cfg["no_header"]) | set(cfg["rule_docs"]) | {INDEX, cfg["changelog"]}
    for f in docs if keys else []:
        if f in exempt or os.path.basename(f) == FD or f.endswith(".excalidraw.md"):
            continue
        top = v.read(f).splitlines()[:15]
        found = {k: next((l for l in top if re.match(rf"^\s*[-*]?\s*\**{re.escape(k)}\**\s*:", l)), None)
                 for k in keys}
        miss = [k for k, l in found.items() if l is None]
        if miss:
            add("머리 항목", f"{f}: {', '.join(miss)} 없음", f)
        for k, line in found.items():
            if line is None:
                continue
            val = line.split(":", 1)[1].strip()
            if not val:
                add("머리 항목", f"{f}: {k} 값이 비어 있음", f)
            elif k in cfg["date_keys"] and not re.match(r"\d{4}-\d{2}-\d{2}", val):
                add("머리 항목", f"{f}: {k}이 YYYY-MM-DD가 아님 ({val})", f)
    for f in sorted(set(v.unread)):
        add("읽지 못한 문서", f, f)

    return len(docs), out, items


def main():
    args = sys.argv[1:]
    if not args:
        print(__doc__)
        return 2
    ndocs, out, _ = check(args[0], args[1] if len(args) > 1 else None)
    for k in ERR:
        for line in out[k]:
            print(f"오류 {k}: {line}")
    for k in WARN:
        for line in out[k]:
            print(f"경고 {k}: {line}")
    ne = sum(len(out[k]) for k in ERR)
    nw = sum(len(out[k]) for k in WARN)
    print(f"문서 {ndocs}개 검사, 오류 {ne}개, 경고 {nw}개")
    for k in ERR + WARN:
        if out[k]:
            print(f"  {k} {len(out[k])}개")
    return 1 if ne else 0




if __name__ == "__main__":
    sys.exit(main())
