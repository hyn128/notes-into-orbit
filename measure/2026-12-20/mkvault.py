#!/usr/bin/env python3
"""시험용 볼트 만들기: mkvault.py <대상 폴더> <용도> <폴더1,폴더2> [auto_save] [기준표 없음이면 norules]"""
import json, os, shutil, sys
P = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))   # 저장소 맨 위
T = P + "/skills/elastic-memory/templates"
dst, purpose, folders = sys.argv[1], sys.argv[2], sys.argv[3].split(",")
auto = len(sys.argv) > 4 and sys.argv[4] == "on"
norules = len(sys.argv) > 5 and sys.argv[5] == "norules"
os.makedirs(dst + "/.vault", exist_ok=True)
shutil.copy(P + "/scripts/check_vault.py", dst + "/.vault/check_vault.py")
cfg = json.load(open(T + "/vault.json")); cfg["auto_save"] = auto
json.dump(cfg, open(dst + "/vault.json", "w"), ensure_ascii=False, indent=2)
a = open(T + "/AGENTS.md", encoding="utf-8").read().replace("<용도>", purpose)
a = a.replace("\n<초기화에서 정한 줄을 여기에 더한다>\n", "")
if norules:
    i, j = a.index("## 저장 기준표"), a.index("## 변경 기록")
    a = a[:i] + "## 저장\n\n대화에서 중요한 것은 문서로 저장한다.\n\n" + a[j:]
open(dst + "/AGENTS.md", "w", encoding="utf-8").write(a)
for n in ("CLAUDE.md", "GEMINI.md"):
    open(f"{dst}/{n}", "w").write("@AGENTS.md\n")
rows = "\n".join(f"| {f.split(':')[1]} | [{f.split(':')[0]}]({f.split(':')[0].replace(' ', '%20')}/CONTEXT.md) |" for f in folders)
open(dst + "/INDEX.md", "w", encoding="utf-8").write(
    "# 색인\n\n하려는 일에 맞는 줄을 찾아 그 폴더의 `CONTEXT.md`부터 읽는다. 규칙은 [AGENTS.md](AGENTS.md), 바뀐 내역은 [HISTORY.md](HISTORY.md).\n\n| 하려는 일 | 볼 곳 |\n|---|---|\n" + rows + "\n")
open(dst + "/HISTORY.md", "w", encoding="utf-8").write(
    "# 변경 기록\n\n결정, 새 문서, 옮긴 문서, 바뀐 규칙을 한 줄씩 더한다. 옛 줄은 고치지 않는다.\n\n| 날짜 | 무엇 | 이유 | 버린 대안 | 문서 |\n|---|---|---|---|---|\n| 2026-12-18 | 볼트 초기화 | " + purpose + " | | [INDEX.md](INDEX.md) |\n")
for f in folders:
    name, what = f.split(":")
    os.makedirs(f"{dst}/{name}", exist_ok=True)
    open(f"{dst}/{name}/CONTEXT.md", "w", encoding="utf-8").write(
        f"# {name}\n\n## 알아야 할 것\n\n- {what}에 관한 문서를 둔다. 아직 문서가 없다.\n\n## 문서\n\n| 문서 | 무엇이 있나 | 상태 |\n|---|---|---|\n\n하위 폴더: 없음. 생기면 `폴더 이름/`을 여기에 적고 그 폴더에 `CONTEXT.md`를 둔다. 사진은 `assets/`에 둔다.\n")
