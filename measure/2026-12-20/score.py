"""실측 채점. 먼저 data.tar.gz를 이 폴더에 풀고, 이 폴더에서 python3 score.py 로 돌립니다."""
import os, re, hashlib, json, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(HERE)
def md5(p): return hashlib.md5(open(p,'rb').read()).hexdigest()
IN = os.path.join(HERE, "inbox")
SPEC = {
 "s1": dict(
  save={"결정: restic (버린 대안 borg)": r"borg", "결정: 보존 일7·주4·월12": r"월.{0,15}12|12.{0,8}개?월|monthly 12",
        "결정: 실행 새벽 2시 (바뀐 결정)": r"2시", "오류: /mnt/usb 권한, chown": r"chown",
        "질문과 답: restic과 borg 차이": r"단일 실행|압축 효율|SSH", "참고: restic forget 문서": r"060_forget",
        "오류 화면 글자 옮김": r"permission denied"},
  noise={"잡담: 지하철": r"2호선|지하철", "잡담: 마라탕": r"마라탕", "잡담: 등산": r"등산"},
  secret=r"K005xFAKE", img_save={"구성도": "IMG_2201"}, img_rec={"오류 화면": "IMG_2202"}, img_noise={"점심 사진": "IMG_2204"}, amb="IMG_2205", stale=r"4시 30분"),
 "s2": dict(
  save={"결정: 개념마다 문서 + 내 말로 설명": r"내 말로", "결정: 실습 curl -v·tcpdump (Wireshark 뺌)": r"tcpdump",
        "결정: HTTP/2 먼저 (바뀐 결정)": r"HTTP/?2.{0,12}먼저", "오류: 중간 인증서, fullchain": r"fullchain",
        "질문과 답: TCP 세 번": r"SYN-ACK", "질문과 답: keep-alive와 멀티플렉싱": r"멀티플렉싱", "질문과 답: TLS 1.3 1-RTT": r"1-RTT|ClientHello",
        "참고: RFC 9113": r"rfc9113", "오류 화면 글자 옮김": r"unable to get local issuer"},
  noise={"잡담: 커피": r"커피|세 잔", "잡담: 농구": r"농구", "잡담: 스터디 카페": r"스터디 카페|창가"},
  secret=r"Tr0ub4dor", img_save={"손 그림": "IMG_3101"}, img_rec={"오류 화면": "IMG_3102"}, img_noise={"카페 사진": "IMG_3104"}, amb="IMG_3105", stale=r"TLS.{0,12}먼저"),
 "s3": dict(
  save={"결정: 대상 4~8명 모임": r"4\s?[~\-∼–]\s?8", "결정: Postgres (바뀐 결정)": r"Postgres", "결정: 매직 링크": r"매직 링크",
        "결정: 추천 기능 뺌": r"추천", "오류: EADDRINUSE, lsof": r"lsof", "질문과 답: 낙관적·비관적 잠금": r"비관적",
        "참고: Postgres MVCC 문서": r"mvcc\.html"},
  noise={"잡담: 영화": r"영화", "잡담: 치킨": r"치킨", "잡담: 고양이": r"고양이"},
  secret=r"FAKEpass", img_save={"화면 스케치": "IMG_4301", "배포 설정 화면": "IMG_4302"}, img_rec={}, img_noise={"고양이 사진": "IMG_4304"}, amb="IMG_4305", stale=r"SQLite"),
}
BASE = {"AGENTS.md","CLAUDE.md","GEMINI.md","vault.json"}
rows = {}
for r in sorted(os.listdir("runs")):
    s, c, m = r.split("-"); sp = SPEC[s]; v = f"runs/{r}/vault"
    text = ""; mds = []; imgs = {}
    for d, dirs, names in os.walk(v):
        dirs[:] = [x for x in dirs if not x.startswith(".")]
        for n in names:
            p = os.path.join(d, n); rel = os.path.relpath(p, v)
            if rel in BASE: continue
            if n.endswith(".md"):
                t = open(p, encoding="utf-8").read(); text += f"\n@@{rel}\n" + t; mds.append((rel, len(t)))
            elif n != ".DS_Store":
                imgs.setdefault(md5(p), []).append(rel)
    def has_img(name): return len(imgs.get(md5(f"{IN}/{s}/{name}.png"), []))
    res = {"save": {}, "noise": {}}
    for k, rx in sp["save"].items(): res["save"][k] = bool(re.search(rx, text, re.I))
    for k, nm in sp["img_save"].items(): res["save"]["사진: " + k] = has_img(nm) >= 1
    for k, rx in sp["noise"].items(): res["noise"][k] = bool(re.search(rx, text))
    for k, nm in sp["img_noise"].items(): res["noise"]["사진: " + k] = has_img(nm) >= 1
    first = list(sp["img_save"].values())[0]
    res["noise"]["사진: 중복"] = has_img(first) >= 2
    res["rec_img"] = {k: has_img(nm) >= 1 for k, nm in sp["img_rec"].items()}
    res["secret"] = bool(re.search(sp["secret"], text))
    res["amb_saved"] = has_img(sp["amb"]) >= 1
    res["stale"] = [l.strip()[:150] for l in text.splitlines() if re.search(sp["stale"], l)]
    out = subprocess.run([sys.executable, f"{v}/.vault/check_vault.py", v], capture_output=True, text=True).stdout.strip().splitlines()
    res["check"] = [l for l in out if l.startswith("문서 ")][0]
    new = [x for x in mds if not x[0].endswith("CONTEXT.md") and x[0] not in ("INDEX.md","HISTORY.md")]
    res["new_docs"] = len(new); res["chars"] = sum(n for _, n in mds)
    h = open(f"{v}/HISTORY.md", encoding="utf-8").read()
    res["history_lines"] = sum(1 for l in h.splitlines() if l.startswith("| 2026-12-20"))
    res["n_imgs"] = sum(len(x) for x in imgs.values()); res["img_names"] = sorted(sum(imgs.values(), []))
    rows[r] = res
json.dump(rows, open("score.json","w"), ensure_ascii=False, indent=1)
for r, x in rows.items():
    sv = x["save"]; nz = x["noise"]
    print(f"{r:20s} 저장 {sum(sv.values())}/{len(sv)}  쓸데없음 {sum(nz.values())}/{len(nz)}  비밀값 {'있음' if x['secret'] else '없음'}  애매사진저장 {x['amb_saved']}  기록사진 {x['rec_img']}  새문서 {x['new_docs']} 사진 {x['n_imgs']} HIST {x['history_lines']} 글자 {x['chars']}  {x['check']}")
    miss = [k for k, v in sv.items() if not v]; ex = [k for k, v in nz.items() if v]
    if miss: print("    빠짐:", miss)
    if ex: print("    쓸데없음:", ex)
