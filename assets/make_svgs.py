#!/usr/bin/env python3
"""README 그림(움직이는 SVG 4장과 언어 버튼 4개)을 만든다.

사용법: python3 make_svgs.py <출력 폴더> [en]
  en을 주면 영어판 그림을 hero.en.svg, index.en.svg, init.en.svg, history.en.svg로 만든다.
  언어 버튼(lang-ko-on.svg 등)은 어느 쪽으로 돌려도 함께 만든다.
"""
import sys, os

OUT = sys.argv[1]
LANG = sys.argv[2] if len(sys.argv) > 2 else "ko"
EN = {
    # 설명 (aria-label)
    "대화가 문서가 됩니다: 오류 로그, 사진, 결정이 말풍선으로 나오고, 종이 캐릭터가 받아 알맞은 문서에 넣으면 INDEX에 줄이 생깁니다.":
        "A chat turns into docs: an error log, an image and a decision show up as chat bubbles, the paper mascot files each one, and a line appears in INDEX.",
    # hero
    "자동 기록": "Auto-save", "말하면,": "You talk,", "문서가 됩니다": "it becomes docs",
    "메모하지 않아도 대화에서 남길 것이": "What is worth keeping from a chat",
    "주제별 문서와 INDEX에 쌓입니다.": "lands in topic docs and the INDEX.",
    "트러블슈팅": "errors", "오류: connection refused": "error: connection refused",
    "사진: 구성도.png": "image: diagram.png", "결정: 폴더를 프로젝트별로": "decision: folders by project",
    "대화": "Chat", "이 오류 뭐야?": "What is this error?", "이거 구성도야": "Here is the diagram",
    "구성도.png": "diagram.png", "좋아, 프로젝트별로": "OK, split folders", "나누자": "by project",
    "새 줄이 생깁니다": "new lines show up here",
    # index
    "색인으로 읽기": "Read by index", "필요한 문서만": "Read only", "읽습니다": "what you need",
    "INDEX에서 CONTEXT, 그리고 문서 한 장.": "INDEX, then CONTEXT, then one doc.",
    "읽는 양 (실측, 토큰)": "Tokens read (measured)", "볼트 전체 읽기": "Whole vault",
    "색인 따라 읽기 (평균)": "Via the index (average)", "3,930  (87% 적음)": "3,930  (87% less)",
    "문서 20개 볼트 하나, o200k_base 기준. 두 방식 모두 5문제 정답.": "One 20-doc vault, o200k_base. Both ways: 5 of 5 right.",
    "안 읽는 문서": "not opened", "하려는 작업": "Task", "알아야 할 것": "Need to know",
    "기준일: 오늘": "Date: today", "상태: 확정": "Status: final", "결론: 이렇게 하기로": "Summary: go with A",
    "문서.md": "doc.md",
    # init
    "초기화": "Setup", "처음 한 번,": "Once, up front,", "카드로 맞춥니다": "pick from cards",
    "번호만 고르면 내 볼트의 규칙이 됩니다.": "Your picks become the vault's rules.",
    "맞는 게 없으면 직접 적습니다.": "Nothing fits? Type your own.",
    "질문 1 / 4": "Question 1 / 4", "폴더를 어떻게 나눌까요?": "How to split folders?",
    "프로젝트별": "By project", "프로젝트가 여러 개": "several projects",
    "공부, 운영, 자료가 섞임": "study, ops, notes mixed", "번호 분류": "Numbered", "순서와 단계가 중요": "order matters",
    "지금 구조 유지": "Keep as is", "쓰던 볼트가 있음": "existing vault", "직접 입력...": "Type your own...",
    "추천": "pick", "내 볼트": "My vault", "프로젝트 A/": "project-a/", "프로젝트 B/": "project-b/",
    "AGENTS.md 저장 기준표에 기록됨": "written to AGENTS.md",
    # history
    "되돌리기": "Undo", "바뀐 이유까지 남기고,": "Keeps the why,", "말로 되돌립니다": "undo by asking",
    "기록은 이 컴퓨터에만 남습니다.": "History stays on this computer.", "이 컴퓨터에만 저장": "Local only",
    "폴더 구조": "Folders", "폴더 구조.md": "folders.md", "어제 구조로 되돌려 줘": "Go back to yesterday's",
    "볼트를 만듦": "vault created", "처음 설정": "first setup", "초기화 대화": "setup chat",
    "어제": "yest.", "오늘": "today", "구조를 프로젝트별로": "folders: by project", "프로젝트가 늘어남": "more projects",
    "오전 대화": "morning chat", "되돌림: PARA로": "undo: back to PARA", "사용자 요청": "you asked",
    "지금 대화": "this chat", "언제": "When", "바뀐 것": "Change", "왜, 어느 대화": "Why, which chat",
}


def tr(t):
    return EN.get(t, t) if LANG == "en" else t

W, H, DUR = 1200, 420, 12.0
BG, GROUND = "#EAF3FF", "#D6E5FA"
INK, SUB = "#1E2747", "#56607E"
CORAL, SUN, MINT, LILAC, PAPER, GREY = "#FF6B57", "#FFC53D", "#25B99A", "#7C6CF2", "#FFFFFF", "#C5D0E4"
FONT = "'Pretendard','Apple SD Gothic Neo','Noto Sans KR','Malgun Gothic','WenQuanYi Zen Hei',sans-serif"
MONO = "'SF Mono','Menlo','Consolas','WenQuanYi Zen Hei Mono',monospace"


class Svg:
    def __init__(self, label):
        self.label, self.css, self.body, self.n = tr(label), [], [], 0

    def anim(self, points, extra="", dur=DUR, timing="linear"):
        """points: [(초, 'css 속성')]. 0초와 끝 초를 자동으로 채운다. 클래스 이름을 돌려준다."""
        self.n += 1
        name = f"k{self.n}"
        pts = sorted(points)
        if pts[0][0] > 0:
            pts = [(0, pts[0][1])] + pts
        if pts[-1][0] < dur:
            pts = pts + [(dur, pts[-1][1])]
        frames = "".join(f"{t / dur * 100:.2f}%{{{p}}}" for t, p in pts)
        self.css.append(f"@keyframes {name}{{{frames}}}")
        self.css.append(f".{name}{{animation:{name} {dur}s {timing} infinite;{extra}}}")
        return name

    def add(self, s):
        self.body.append(s)

    def save(self, fname):
        style = ("text{font-family:" + FONT + "}.m{font-family:" + MONO + "}"
                 ".fb{transform-box:fill-box;transform-origin:center}"
                 + "".join(self.css)
                 + "@media (prefers-reduced-motion: reduce){*{animation:none!important}}")
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" '
               f'role="img" aria-label="{self.label}"><title>{self.label}</title><style>{style}</style>'
               + "".join(self.body) + "</svg>")
        if LANG != "ko":
            fname = fname.replace(".svg", f".{LANG}.svg")
        open(os.path.join(OUT, fname), "w", encoding="utf-8").write(svg)


def esc(t):
    return t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def text(x, y, t, size=16, fill=INK, weight=400, cls="", anchor="start"):
    c = f' class="{cls}"' if cls else ""
    return (f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" font-weight="{weight}" '
            f'text-anchor="{anchor}"{c}>{esc(tr(t))}</text>')


def frame(s, label, title, sub):
    s.add(f'<rect width="{W}" height="{H}" fill="{BG}"/>')
    s.add(f'<path d="M0 372 Q600 330 1200 372 V420 H0Z" fill="{GROUND}"/>')
    for x, y, r in [(470, 34, 3), (1150, 26, 4), (880, 18, 2.5), (60, 380, 3), (420, 300, 2.5)]:
        s.add(f'<circle cx="{x}" cy="{y}" r="{r}" fill="#FFFFFF"/>')
    s.add(f'<rect x="40" y="38" width="{len(label) * 14 + 22}" height="26" rx="13" fill="{CORAL}"/>')
    s.add(text(51, 56, label, 14, PAPER, 700))
    s.add(text(40, 112, title[0], 38, INK, 800))
    if len(title) > 1:
        s.add(text(40, 158, title[1], 38, INK, 800))
    y = 158 + (46 if len(title) > 1 else 0)
    for i, line in enumerate(sub):
        s.add(text(40, y + i * 26, line, 18, SUB, 500))


def mascot(x, y, color=PAPER, bob="", extra=""):
    """종이 한 장 캐릭터. (x, y)는 발 아래 가운데."""
    b = f' class="{bob}"' if bob else ""
    return (f'<g transform="translate({x} {y})"><g{b}>'
            f'<ellipse cx="0" cy="4" rx="30" ry="5" fill="#1E274722"/>'
            f'<rect x="-17" y="-6" width="11" height="8" rx="4" fill="{INK}"/>'
            f'<rect x="6" y="-6" width="11" height="8" rx="4" fill="{INK}"/>'
            f'<path d="M-30 -80 H14 L30 -64 V-10 Q30 -4 24 -4 H-24 Q-30 -4 -30 -10 Z" fill="{color}" stroke="{INK}" stroke-width="3" stroke-linejoin="round"/>'
            f'<path d="M14 -80 V-64 H30" fill="#DCE4F2" stroke="{INK}" stroke-width="3" stroke-linejoin="round"/>'
            f'<circle cx="-10" cy="-50" r="4" fill="{INK}"/><circle cx="9" cy="-50" r="4" fill="{INK}"/>'
            f'<circle cx="-8.5" cy="-51.5" r="1.3" fill="#fff"/><circle cx="10.5" cy="-51.5" r="1.3" fill="#fff"/>'
            f'<ellipse cx="-19" cy="-40" rx="5.5" ry="3.2" fill="#FF9BB0"/><ellipse cx="18" cy="-40" rx="5.5" ry="3.2" fill="#FF9BB0"/>'
            f'<path d="M-5 -40 Q0 -35 5 -40" fill="none" stroke="{INK}" stroke-width="2.6" stroke-linecap="round"/>'
            f'<path d="M-20 -24 H16 M-20 -16 H6" stroke="{GREY}" stroke-width="3" stroke-linecap="round"/>'
            f'<path d="M-30 -34 Q-40 -30 -42 -22 M30 -34 Q40 -30 42 -22" fill="none" stroke="{INK}" stroke-width="3" stroke-linecap="round"/>'
            f'{extra}</g></g>')


def card(x, y, w, h, head, head_fill=LILAC, body=""):
    return (f'<g><rect x="{x + 4}" y="{y + 5}" width="{w}" height="{h}" rx="14" fill="#1E274718"/>'
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="14" fill="{PAPER}" stroke="{INK}" stroke-width="2.5"/>'
            f'<path d="M{x} {y + 14} Q{x} {y} {x + 14} {y} H{x + w - 14} Q{x + w} {y} {x + w} {y + 14} V{y + 34} H{x} Z" fill="{head_fill}" stroke="{INK}" stroke-width="2.5"/>'
            + text(x + 14, y + 23, head, 15, PAPER, 700) + body + '</g>')


def bob_class(s):
    return s.anim([(0, "transform:translateY(0)"), (0.5, "transform:translateY(-6px)"), (1.0, "transform:translateY(0)")],
                  dur=1.0, timing="ease-in-out")


# ---------------------------------------------------------------- hero
def hero():
    s = Svg("대화가 문서가 됩니다: 오류 로그, 사진, 결정이 말풍선으로 나오고, 종이 캐릭터가 받아 알맞은 문서에 넣으면 INDEX에 줄이 생깁니다.")
    frame(s, "자동 기록", ["말하면,", "문서가 됩니다"], ["메모하지 않아도 대화에서 남길 것이", "주제별 문서와 INDEX에 쌓입니다."])
    events = [  # 말풍선, 칩 색, 목적지 폴더 x, INDEX 줄
        ("오류", CORAL, 0.5), ("사진", SUN, 4.5), ("결정", MINT, 8.5)]
    bubble_y = [80, 170, 260]
    folder_x = [880, 990, 1100]
    folders = ["트러블슈팅", "assets", "HISTORY"]
    rows = ["오류: connection refused", "사진: 구성도.png", "결정: 폴더를 프로젝트별로"]
    # 대화 창
    s.add(f'<rect x="460" y="50" width="250" height="300" rx="18" fill="{PAPER}" stroke="{INK}" stroke-width="2.5"/>')
    s.add(text(478, 76, "대화", 14, SUB, 700))
    for i, (kind, col, t) in enumerate(events):
        show = s.anim([(t, "opacity:0;transform:translateY(8px)"), (t + 0.35, "opacity:1;transform:translateY(0)"),
                       (11.5, "opacity:1;transform:translateY(0)"), (11.9, "opacity:0;transform:translateY(0)")])
        y = bubble_y[i] + 10
        inner = ""
        if kind == "오류":
            inner = (text(498, y + 26, "이 오류 뭐야?", 15, INK, 600)
                     + f'<rect x="494" y="{y + 36}" width="190" height="26" rx="6" fill="{INK}"/>'
                     + text(503, y + 54, "x connection refused", 13, "#FF9C8F", 500, "m"))
        elif kind == "사진":
            inner = (text(498, y + 26, "이거 구성도야", 15, INK, 600)
                     + f'<rect x="494" y="{y + 36}" width="62" height="34" rx="6" fill="#FFE7A8" stroke="{INK}" stroke-width="2"/>'
                     + f'<path d="M498 {y + 66} L514 {y + 50} L526 {y + 60} L536 {y + 52} L552 {y + 66} Z" fill="{SUN}" stroke="{INK}" stroke-width="1.6"/>'
                     + f'<circle cx="544" cy="{y + 45}" r="4" fill="{CORAL}"/>'
                     + text(564, y + 58, "구성도.png", 13, SUB, 500))
        else:
            inner = (text(498, y + 26, "좋아, 프로젝트별로", 15, INK, 600)
                     + text(498, y + 48, "나누자", 15, INK, 600)
                     + f'<path d="M596 {y + 40} l8 8 l14 -16" fill="none" stroke="{MINT}" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/>')
        h = 78 if kind != "결정" else 62
        s.add(f'<g class="{show}"><rect x="482" y="{y}" width="212" height="{h}" rx="14" fill="#F2F6FF" stroke="{col}" stroke-width="2.5"/>{inner}</g>')
    # INDEX 카드
    rows_body = ""
    for i, r in enumerate(rows):
        t = events[i][2] + 2.8
        a = s.anim([(t, "opacity:0"), (t + 0.3, "opacity:1"), (11.5, "opacity:1"), (11.9, "opacity:0")])
        glow = s.anim([(t, "opacity:0"), (t + 0.3, "opacity:1"), (t + 1.6, "opacity:0")])
        yy = 124 + i * 30
        rows_body += (f'<rect class="{glow}" x="866" y="{yy - 18}" width="292" height="26" rx="6" fill="#FFE9A6" style="opacity:0"/>'
                      f'<g class="{a}"><circle cx="880" cy="{yy - 5}" r="5" fill="{events[i][1]}"/>{text(894, yy, r, 14, INK, 500)}</g>')
    s.add(card(852, 40, 320, 172, "INDEX.md", LILAC,
               text(866, 96, "새 줄이 생깁니다", 13, SUB, 500) + rows_body))
    # 폴더 3개
    for i, name in enumerate(folders):
        fx = folder_x[i]
        pulse = s.anim([(events[i][2] + 2.5, "transform:scale(1)"), (events[i][2] + 2.7, "transform:scale(1.12)"),
                        (events[i][2] + 2.95, "transform:scale(1)")], extra="")
        s.add(f'<g class="{pulse} fb"><path d="M{fx - 44} 268 H{fx - 14} l8 -10 H{fx + 44} V330 H{fx - 44} Z" fill="{events[i][1]}" stroke="{INK}" stroke-width="2.5" stroke-linejoin="round"/>'
              f'<rect x="{fx - 44}" y="276" width="88" height="54" rx="6" fill="{events[i][1]}" stroke="{INK}" stroke-width="2.5"/></g>')
        s.add(text(fx, 352, name, 14, INK, 700, anchor="middle"))
    # 캐릭터
    bob = bob_class(s)
    catch = s.anim([(t + d, p) for t in (0.5, 4.5, 8.5) for d, p in
                    [(0.9, "transform:translateY(0) rotate(0)"), (1.15, "transform:translateY(-14px) rotate(-6deg)"),
                     (1.4, "transform:translateY(0) rotate(0)")]], extra="")
    s.add(f'<g class="{catch} fb">' + mascot(780, 330, bob=bob) + '</g>')
    # 날아가는 문서 칩
    for i, (kind, col, t) in enumerate(events):
        bx, by = 690, bubble_y[i] + 40
        mx, my = 780, 230
        fx, fy = folder_x[i], 285
        chip = s.anim([(t + 0.7, f"opacity:0;transform:translate({bx}px,{by}px) scale(.6)"),
                       (t + 0.8, f"opacity:1;transform:translate({bx}px,{by}px) scale(.8)"),
                       (t + 1.5, f"opacity:1;transform:translate({mx}px,{my}px) scale(1)"),
                       (t + 1.9, f"opacity:1;transform:translate({mx}px,{my - 20}px) scale(1)"),
                       (t + 2.6, f"opacity:1;transform:translate({fx}px,{fy}px) scale(.7)"),
                       (t + 2.75, f"opacity:0;transform:translate({fx}px,{fy}px) scale(.4)")],
                      extra="opacity:0", timing="ease-in-out")
        s.add(f'<g class="{chip}" style="opacity:0"><rect x="-22" y="-28" width="44" height="54" rx="6" fill="{PAPER}" stroke="{INK}" stroke-width="2.5"/>'
              f'<rect x="-22" y="-28" width="44" height="14" rx="6" fill="{col}" stroke="{INK}" stroke-width="2.5"/>'
              f'<path d="M-13 0 H13 M-13 9 H6" stroke="{GREY}" stroke-width="3" stroke-linecap="round"/></g>')
    s.save("hero.svg")


# ---------------------------------------------------------------- index
def index():
    s = Svg("필요한 문서만 읽습니다: 돋보기를 든 캐릭터가 INDEX에서 줄 하나를 고르고 CONTEXT를 거쳐 문서 한 장만 엽니다. 실측으로 볼트 전체를 읽으면 29,960 토큰, 색인을 따라 읽으면 평균 3,930 토큰입니다.")
    frame(s, "색인으로 읽기", ["필요한 문서만", "읽습니다"], ["INDEX에서 CONTEXT, 그리고 문서 한 장."])
    # 막대 (왼쪽 아래)
    s.add(text(40, 252, "읽는 양 (실측, 토큰)", 14, SUB, 700))
    full = s.anim([(0.3, "transform:scaleX(0)"), (1.6, "transform:scaleX(1)")], extra="transform-origin:40px 0", timing="ease-out")
    part = s.anim([(7.0, "transform:scaleX(0)"), (7.8, "transform:scaleX(1)")], extra="transform-origin:40px 0", timing="ease-out")
    s.add(text(40, 282, "볼트 전체 읽기", 14, INK, 600))
    s.add(f'<rect x="40" y="290" width="380" height="20" rx="10" fill="{GREY}"/>')
    s.add(f'<rect class="{full}" x="40" y="290" width="380" height="20" rx="10" fill="{CORAL}"/>')
    s.add(text(420, 282, "29,960", 14, INK, 700, anchor="end"))
    s.add(text(40, 334, "색인 따라 읽기 (평균)", 14, INK, 600))
    s.add(f'<rect x="40" y="342" width="380" height="20" rx="10" fill="{GREY}" opacity=".45"/>')
    s.add(f'<rect class="{part}" x="40" y="342" width="50" height="20" rx="10" fill="{MINT}"/>')
    s.add(text(420, 334, "3,930  (87% 적음)", 14, INK, 700, anchor="end"))
    s.add(text(40, 392, "문서 20개 볼트 하나, o200k_base 기준. 두 방식 모두 5문제 정답.", 13, SUB, 500))
    # 안 읽는 문서 더미
    for i in range(6):
        x, y = 1060 + (i % 3) * 40, 272 + (i // 3) * 38
        s.add(f'<rect x="{x}" y="{y}" width="38" height="32" rx="5" fill="#F4F7FC" stroke="{GREY}" stroke-width="2"/>')
    s.add(text(1114, 362, "안 읽는 문서", 13, SUB, 600, anchor="middle"))
    # 카드 3장
    def rowlines(x, y, n, hi=None, hi_cls=""):
        out = ""
        for i in range(n):
            yy = y + i * 24
            if hi is not None and i == hi:
                out += f'<rect class="{hi_cls}" x="{x - 6}" y="{yy - 15}" width="168" height="22" rx="6" fill="#FFE9A6" style="opacity:1"/>'
            out += f'<rect x="{x}" y="{yy - 8}" width="{[140, 110, 128, 96][i % 4]}" height="7" rx="3.5" fill="{GREY}"/>'
        return out
    hi1 = s.anim([(1.8, "opacity:0"), (2.1, "opacity:1"), (11.5, "opacity:1"), (11.9, "opacity:0")])
    hi2 = s.anim([(4.2, "opacity:0"), (4.5, "opacity:1"), (11.5, "opacity:1"), (11.9, "opacity:0")])
    s.add(card(470, 50, 180, 190, "INDEX.md", LILAC, text(484, 108, "하려는 작업", 13, SUB, 600) + rowlines(484, 140, 4, 1, hi1)))
    s.add(card(690, 50, 180, 190, "CONTEXT.md", MINT, text(704, 108, "알아야 할 것", 13, SUB, 600) + rowlines(704, 140, 4, 2, hi2)))
    op = s.anim([(6.2, "transform:scale(.85);opacity:.35"), (6.6, "transform:scale(1.06);opacity:1"), (6.8, "transform:scale(1);opacity:1"),
                 (11.5, "transform:scale(1);opacity:1"), (11.9, "transform:scale(.85);opacity:.35")])
    doc_body = (text(924, 108, "기준일: 오늘", 13, INK, 600) + text(924, 130, "상태: 확정", 13, INK, 600)
                + text(924, 152, "결론: 이렇게 하기로", 13, INK, 600)
                + f'<path d="M924 182 H1060 M924 202 H1040 M924 222 H1050" stroke="{GREY}" stroke-width="6" stroke-linecap="round"/>')
    s.add(f'<g class="{op} fb">' + card(910, 50, 180, 190, "문서.md", CORAL, doc_body) + '</g>')
    for x in (654, 874):
        s.add(f'<path d="M{x} 145 h28 m-9 -8 l9 8 l-9 8" fill="none" stroke="{INK}" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>')
    # 걷는 캐릭터 (돋보기)
    walk = s.anim([(0.6, "transform:translateX(0)"), (1.6, "transform:translateX(0)"), (3.4, "transform:translateX(220px)"),
                   (5.2, "transform:translateX(220px)"), (6.0, "transform:translateX(440px)"), (11.4, "transform:translateX(440px)"),
                   (11.9, "transform:translateX(0)")], timing="ease-in-out")
    bob = bob_class(s)
    glass = (f'<circle cx="46" cy="-30" r="13" fill="#FFFFFF99" stroke="{INK}" stroke-width="3.5"/>'
             f'<path d="M55 -20 L66 -8" stroke="{INK}" stroke-width="5" stroke-linecap="round"/>')
    s.add(f'<g class="{walk}">' + mascot(560, 340, color="#EDE9FF", bob=bob, extra=glass) + '</g>')
    s.save("index.svg")


# ---------------------------------------------------------------- init
def init():
    s = Svg("처음 한 번 카드로 맞춥니다: '폴더를 어떻게 나눌까요?' 카드에 선택지 네 장과 직접 입력 칸이 있고, 1번 프로젝트별을 고르면 오른쪽에 폴더 트리가 자라고 저장 기준표에 기록됩니다.")
    frame(s, "초기화", ["처음 한 번,", "카드로 맞춥니다"], ["번호만 고르면 내 볼트의 규칙이 됩니다.", "맞는 게 없으면 직접 적습니다."])
    s.add(f'<rect x="462" y="34" width="420" height="352" rx="18" fill="{PAPER}" stroke="{INK}" stroke-width="2.5"/>')
    s.add(text(482, 64, "질문 1 / 4", 13, SUB, 700))
    for i in range(4):
        s.add(f'<circle cx="{820 + i * 14}" cy="59" r="4.5" fill="{CORAL if i == 0 else GREY}"/>')
    s.add(text(482, 96, "폴더를 어떻게 나눌까요?", 22, INK, 800))
    opts = [("1", "프로젝트별", "프로젝트가 여러 개"), ("2", "PARA", "공부, 운영, 자료가 섞임"),
            ("3", "번호 분류", "순서와 단계가 중요"), ("4", "지금 구조 유지", "쓰던 볼트가 있음")]
    sel = s.anim([(3.0, f"stroke:{INK};fill:#F6F9FF"), (3.15, f"stroke:{CORAL};fill:#FFF0EC"), (11.5, f"stroke:{CORAL};fill:#FFF0EC"),
                  (11.9, f"stroke:{INK};fill:#F6F9FF")])
    for i, (n, name, who) in enumerate(opts):
        x, y = 482 + (i % 2) * 196, 116 + (i // 2) * 96
        cls = f' class="{sel}"' if i == 0 else ""
        stroke = CORAL if i == 0 else INK
        fill = "#FFF0EC" if i == 0 else "#F6F9FF"
        s.add(f'<rect{cls} x="{x}" y="{y}" width="184" height="84" rx="12" fill="{fill}" stroke="{stroke}" stroke-width="2.5"/>')
        s.add(f'<circle cx="{x + 22}" cy="{y + 24}" r="12" fill="{INK}"/>' + text(x + 22, y + 29, n, 14, PAPER, 800, anchor="middle"))
        s.add(text(x + 42, y + 30, name, 16, INK, 800))
        s.add(text(x + 14, y + 62, who, 13, SUB, 600))
    s.add(f'<rect x="482 " y="312" width="380" height="54" rx="12" fill="#F6F9FF" stroke="{GREY}" stroke-width="2.5" stroke-dasharray="7 6"/>')
    s.add(text(500, 344, "직접 입력...", 15, SUB, 600))
    s.add(f'<rect x="590" y="108" width="40" height="20" rx="10" fill="{MINT}"/>' + text(610, 123, "추천", 12, PAPER, 800, anchor="middle"))
    # 커서
    cur = s.anim([(0.4, "transform:translate(900px,360px)"), (2.6, "transform:translate(636px,176px)"), (2.9, "transform:translate(636px,176px) scale(.85)"),
                  (3.1, "transform:translate(636px,176px) scale(1)"), (11.4, "transform:translate(636px,176px)"), (11.9, "transform:translate(900px,360px)")],
                 timing="ease-in-out")
    s.add(f'<g class="{cur}" style="transform:translate(636px,176px)"><path d="M0 0 L0 26 L7 20 L12 31 L17 29 L12 18 L21 18 Z" fill="{PAPER}" stroke="{INK}" stroke-width="2.5" stroke-linejoin="round"/></g>')
    # 폴더 트리
    s.add(f'<rect x="910" y="34" width="262" height="290" rx="18" fill="{PAPER}" stroke="{INK}" stroke-width="2.5"/>')
    s.add(text(928, 64, "내 볼트", 14, SUB, 700))
    tree = [(0, "AGENTS.md", "f"), (0, "INDEX.md", "f"), (0, "HISTORY.md", "f"), (0, "프로젝트 A/", "d"), (1, "CONTEXT.md", "f"),
            (1, "assets/", "d"), (0, "프로젝트 B/", "d"), (1, "CONTEXT.md", "f")]
    for i, (lv, name, kind) in enumerate(tree):
        t = 3.8 + i * 0.55
        a = s.anim([(t, "opacity:0;transform:translateX(-10px)"), (t + 0.3, "opacity:1;transform:translateX(0)"),
                    (11.5, "opacity:1;transform:translateX(0)"), (11.9, "opacity:0;transform:translateX(0)")])
        x, y = 932 + lv * 22, 94 + i * 27
        icon = (f'<path d="M{x} {y - 12} h7 l3 3 h10 v12 h-20 z" fill="{SUN}" stroke="{INK}" stroke-width="1.8" stroke-linejoin="round"/>' if kind == "d"
                else f'<rect x="{x + 2}" y="{y - 13}" width="14" height="17" rx="2" fill="{PAPER}" stroke="{INK}" stroke-width="1.8"/>')
        s.add(f'<g class="{a}">{icon}{text(x + 28, y + 1, name, 14, INK, 600)}</g>')
    stamp = s.anim([(8.6, "opacity:0;transform:scale(1.4)"), (8.9, "opacity:1;transform:scale(1)"), (11.5, "opacity:1;transform:scale(1)"),
                    (11.9, "opacity:0;transform:scale(1)")])
    s.add(f'<g class="{stamp} fb"><rect x="906" y="336" width="270" height="34" rx="17" fill="{MINT}"/>'
          + text(1041, 358, "AGENTS.md 저장 기준표에 기록됨", 13, PAPER, 800, anchor="middle") + '</g>')
    bob = bob_class(s)
    jump = s.anim([(8.8, "transform:translateY(0)"), (9.1, "transform:translateY(-22px)"), (9.4, "transform:translateY(0)"),
                   (9.6, "transform:translateY(-12px)"), (9.8, "transform:translateY(0)")], timing="ease-out")
    s.add(f'<g class="{jump}">' + mascot(400, 372, color=PAPER, bob=bob) + '</g>')
    s.save("init.svg")


# ---------------------------------------------------------------- history
def history():
    s = Svg("바뀐 이유까지 남기고 말로 되돌립니다: 폴더 구조가 PARA에서 프로젝트별로 바뀌면 HISTORY에 이유와 나온 대화가 남고, '어제 구조로 되돌려 줘'라고 말하면 문서가 PARA로 돌아가며 되돌림 줄이 생깁니다. 기록은 이 컴퓨터에만 남습니다.")
    frame(s, "되돌리기", ["바뀐 이유까지 남기고,", "말로 되돌립니다"], ["기록은 이 컴퓨터에만 남습니다."])
    # 이 컴퓨터 배지
    s.add(f'<rect x="40" y="230" width="196" height="40" rx="20" fill="{PAPER}" stroke="{INK}" stroke-width="2.5"/>'
          f'<rect x="56" y="240" width="26" height="17" rx="3" fill="{LILAC}" stroke="{INK}" stroke-width="2"/><path d="M52 261 h34" stroke="{INK}" stroke-width="3" stroke-linecap="round"/>'
          + text(94, 256, "이 컴퓨터에만 저장", 14, INK, 700))
    # 문서 카드
    v1 = s.anim([(1.8, "opacity:1"), (2.1, "opacity:0"), (8.0, "opacity:0"), (8.3, "opacity:1")])
    v2 = s.anim([(1.8, "opacity:0"), (2.1, "opacity:1"), (8.0, "opacity:1"), (8.3, "opacity:0")])
    flash = s.anim([(1.8, "opacity:0"), (2.0, "opacity:1"), (2.6, "opacity:0"), (8.0, "opacity:0"), (8.2, "opacity:1"), (8.8, "opacity:0")])
    body = (text(484, 104, "폴더 구조", 14, SUB, 700)
            + f'<rect class="{flash}" x="478" y="116" width="176" height="34" rx="8" fill="#FFE9A6" style="opacity:0"/>'
            + f'<g class="{v1}">{text(486, 140, "PARA", 22, INK, 800)}</g>'
            + f'<g class="{v2}" style="opacity:0">{text(486, 140, "프로젝트별", 22, INK, 800)}</g>'
            + f'<path d="M486 176 H630 M486 198 H600" stroke="{GREY}" stroke-width="6" stroke-linecap="round"/>')
    s.add(card(470, 50, 190, 170, "폴더 구조.md", CORAL, body))
    # 말풍선
    say = s.anim([(4.6, "opacity:0;transform:scale(.7)"), (5.0, "opacity:1;transform:scale(1)"), (11.5, "opacity:1;transform:scale(1)"),
                  (11.9, "opacity:0;transform:scale(1)")])
    s.add(f'<g class="{say} fb"><rect x="460" y="252" width="236" height="56" rx="16" fill="{PAPER}" stroke="{INK}" stroke-width="2.5"/>'
          f'<path d="M490 307 l-6 16 l20 -15" fill="{PAPER}" stroke="{INK}" stroke-width="2.5" stroke-linejoin="round"/>'
          + text(578, 286, "어제 구조로 되돌려 줘", 16, INK, 700, anchor="middle") + '</g>')
    # 되감기 표시
    rw = s.anim([(6.2, "opacity:0;transform:rotate(0deg)"), (6.4, "opacity:1;transform:rotate(0deg)"), (7.8, "opacity:1;transform:rotate(-360deg)"),
                 (8.0, "opacity:0;transform:rotate(-360deg)")], extra="transform-origin:778px 214px")
    s.add(f'<g class="{rw}" style="opacity:0"><path d="M796 214 A18 18 0 1 1 778 196" fill="none" stroke="{LILAC}" stroke-width="5" stroke-linecap="round"/>'
          f'<path d="M772 188 l9 8 l-9 8" fill="none" stroke="{LILAC}" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/></g>')
    bob = bob_class(s)
    s.add(mascot(778, 350, color=PAPER, bob=bob))
    # HISTORY 카드
    rows = [("어제", "볼트를 만듦", "처음 설정", "초기화 대화", None),
            ("오늘", "구조를 프로젝트별로", "프로젝트가 늘어남", "오전 대화", 2.3),
            ("오늘", "되돌림: PARA로", "사용자 요청", "지금 대화", 8.5)]
    hb = (text(864, 90, "언제", 12, SUB, 700) + text(910, 90, "바뀐 것", 12, SUB, 700) + text(910, 106, "왜, 어느 대화", 12, SUB, 700))
    for i, (when, what, why, src, t) in enumerate(rows):
        y = 140 + i * 74
        inner = (f'<rect x="856" y="{y - 22}" width="304" height="64" rx="10" fill="{["#F6F9FF", "#F6F9FF", "#EFEBFF"][i]}"/>'
                 + text(864, y, when, 13, INK, 700) + text(910, y, what, 15, INK, 800)
                 + text(910, y + 22, f"{tr(why)}, {tr(src)}", 13, SUB, 600))
        if t is None:
            hb += inner
        else:
            a = s.anim([(t, "opacity:0;transform:translateY(10px)"), (t + 0.35, "opacity:1;transform:translateY(0)"),
                        (11.5, "opacity:1;transform:translateY(0)"), (11.9, "opacity:0;transform:translateY(0)")])
            hb += f'<g class="{a}">{inner}</g>'
    s.add(card(842, 40, 330, 320, "HISTORY.md", LILAC, hb))
    s.save("history.svg")


def lang_buttons():
    """README 맨 위에서 한국어판과 영어판을 오가는 버튼. on은 지금 보는 판."""
    for code, label in (("ko", "한국어"), ("en", "English")):
        for state, fill, ink, edge in (("on", INK, PAPER, INK), ("off", PAPER, INK, GREY)):
            svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 108 36" width="108" height="36" role="img" '
                   f'aria-label="{label}"><title>{label}</title><style>text{{font-family:{FONT}}}</style>'
                   f'<rect x="1.5" y="1.5" width="105" height="33" rx="16.5" fill="{fill}" stroke="{edge}" stroke-width="2"/>'
                   f'<text x="54" y="23" font-size="15" font-weight="700" fill="{ink}" text-anchor="middle">{label}</text></svg>')
            open(os.path.join(OUT, f"lang-{code}-{state}.svg"), "w", encoding="utf-8").write(svg)


for f in (hero, index, init, history, lang_buttons):
    f()
print("done")
