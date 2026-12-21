"""README pictures in the header's pixel space style, each with a short loop of animation.

Usage: python3 make_svgs.py <folder> [en]
  ko (default): hero.svg, who.svg, features.svg, init.svg, effect.svg, how.svg, obsidian.svg, contribute.svg.
  en: the same names with .en before .svg.
Stdlib only."""
import os
import sys

from pixel import (DIM, EDGE, GOLD, INK, MINI, NOTE, NOTE_PAL, SOFT, TEXT, Svg, appear, background, fly,
                   keyframes, mini_pal, planet, title)

OUT = sys.argv[1]
EN = len(sys.argv) > 2 and sys.argv[2] == "en"
SUF = ".en" if EN else ""


def T(ko, en):
    return en if EN else ko


def write(svg, name):
    svg.save(os.path.join(OUT, name + SUF + ".svg"))


TAG_COL = {"decision": "#a78bfa", "error": "#fb923c", "image": "#38bdf8", "todo": "#f0abfc"}
LIT = "#3a2a6e"
BLUE, PINK, GREEN = "#38bdf8", "#f0abfc", "#86efac"


def badge(svg, x, y, label, col):
    w = 14 + 8 * len(label) if EN else 16 + 13 * len(label)
    svg.box(x, y, w, 22, fill=col, edge=col, s=2)
    svg.text(x + w / 2, y + 16, label, "#120d25", 12, ' text-anchor="middle"', weight=700)
    return w


def image_icon(svg, x, y):
    svg.box(x, y, 30, 22, fill="#0f172a", edge=BLUE, s=2)
    svg.rect(x + 20, y + 5, 4, 4, "#fde68a")
    for i, h in enumerate((4, 8, 12, 8, 6)):
        svg.rect(x + 4 + i * 4, y + 18 - h, 4, h, BLUE if i % 2 else "#0ea5e9")


def lit_frames(svg, name, at, dur, until=None):
    until = dur - 0.6 if until is None else until
    return keyframes(svg, name, [(0, "opacity:0"), (at, "opacity:0"), (at + 0.2, "opacity:1"),
                                 (until, "opacity:1"), (until + 0.3, "opacity:0"), (dur, "opacity:0")], dur)


def blink(svg, name, at, length, dur):
    """Lit only from `at` for `length` seconds."""
    return keyframes(svg, name, [(0, "opacity:0"), (at, "opacity:0"), (at + 0.2, "opacity:1"),
                                 (at + length, "opacity:1"), (at + length + 0.3, "opacity:0"),
                                 (dur, "opacity:0")], dur)


def window(svg, x, y, w, h, label):
    svg.box(x, y, w, h)
    svg.rect(x + 8, y + 8, w - 16, 26, "#241a4a")
    for k, c in enumerate(("#fb7185", "#fbbf24", "#34d399")):
        svg.rect(x + 18 + k * 14, y + 17, 8, 8, c)
    svg.text(x + w / 2, y + 27, label, DIM, 12, ' text-anchor="middle"')


def mascot(svg, x, y, s=3, cls="bob"):
    svg.open(cls, ' shape-rendering="crispEdges"')
    svg.sprite(NOTE, NOTE_PAL, x, y, s)
    svg.close()


def mini(svg, x, y, body="#ddd6fe", s=3, cls=""):
    svg.open(cls, ' shape-rendering="crispEdges"')
    svg.sprite(MINI, mini_pal(body), x, y, s)
    svg.close()


def probe(svg, name, at, pts, dur, step=0.5):
    """A small gold note that hops through the points from `at`."""
    frames = [(0, f"opacity:0; transform:translate({pts[0][0]}px,{pts[0][1]}px)"),
              (max(0, at - 0.02), f"opacity:0; transform:translate({pts[0][0]}px,{pts[0][1]}px)")]
    t = at
    for x, y in pts:
        frames.append((t, f"opacity:1; transform:translate({x}px,{y}px)"))
        t += step
    frames += [(t - step + 0.05, f"opacity:0; transform:translate({pts[-1][0]}px,{pts[-1][1]}px)"),
               (dur, f"opacity:0; transform:translate({pts[-1][0]}px,{pts[-1][1]}px)")]
    svg.open(keyframes(svg, name, frames, dur), ' shape-rendering="crispEdges"')
    svg.sprite(MINI, mini_pal("#fed7aa", GOLD), 0, 0, 3)
    svg.close()


# 1. hero: the example conversation, then what was saved
def hero():
    W, H, DUR = 1200, 600, 14.0
    svg = Svg(W, H, T("질문에 필요한 두 줄만 읽고 답한 뒤, 대화에서 나온 결정, 오류, 사진, 할 일을 맞는 문서에 저장하는 대화",
                      "The AI reads two lines to answer, then saves the decision, error, image and to-do from the "
                      "chat into the right docs"))
    background(svg, seed=5, stars=90)
    planet(svg, 1110, 70, 30, ring=(64, 14, -14), g=3)
    title(svg, 40, 44, T("평소에 쓰는 모습", "DAY TO DAY"), T("묻고, 말하면, 문서가 됩니다", "Ask, talk, and it becomes docs"),
          T("필요한 줄만 읽어 답하고, 남길 것은 맞는 문서에 넣습니다.",
            "It reads only the lines it needs, and files what is worth keeping."))

    cx, cy, cw, ch = 40, 140, 600, 430
    window(svg, cx, cy, cw, ch, T("대화", "chat"))
    me, ai = T("나", "You"), "AI"
    rows = [
        (0.4, me, None, T("백업은 어디에 얼마나 보관하지?", "Where do backups go, and for how long?")),
        (1.5, "read", None, T("읽은 것: Backups/Backup plan.md 3행, 18행", "Read: Backups/Backup plan.md, lines 3 and 18")),
        (2.6, ai, None, T("매일 밤 S3에 올리고 30일 보관합니다.", "Nightly to S3, kept for 30 days.")),
        (4.0, me, "decision", T("클라우드에도 하나 더 두자.", "Keep one more copy in the cloud.")),
        (5.0, me, "error", T("저장소 만들다가 이게 떴어.", "Got this making the repo.")),
        (6.0, me, "todo", T("디스크는 다음 주에 사야겠다.", "Buy a second disk next week.")),
        (7.2, ai, None, T("저장했습니다. 문서 네 개를 고쳤습니다.", "Saved. Four docs updated.")),
    ]
    tags = {"decision": T("결정", "decision"), "error": T("오류", "error"), "todo": T("할 일", "to-do")}
    for k, (at, who, kind, line) in enumerate(rows):
        y = cy + 48 + k * 54
        svg.open(appear(svg, f"r{k}", at, DUR))
        if who == "read":
            svg.box(cx + 70, y + 4, cw - 90, 34, fill="#0f1a2e", edge=BLUE, s=2)
            svg.text(cx + 86, y + 26, line, BLUE, 13)
        else:
            mine = who == me
            fill, edge = ("#241a4a", "#3b2d78") if mine else ("#2a1f12", "#7c5a2e")
            svg.box(cx + 18, y, cw - 36, 44, fill=fill, edge=edge, s=2)
            svg.text(cx + 34, y + 28, who, GOLD if not mine else SOFT, 13, weight=700)
            tx = cx + 74
            if kind:
                tx += badge(svg, tx, y + 11, tags[kind], TAG_COL[kind]) + 10
                if kind == "error":
                    image_icon(svg, tx, y + 11)
                    tx += 40
            svg.text(tx, y + 28, line, TEXT, 15)
        svg.close()

    MX, MY = 680, 250
    svg.raw(f'<ellipse cx="{MX + 42}" cy="{MY + 60}" rx="80" ry="70" fill="url(#g2)"/>')
    mascot(svg, MX, MY)
    cards = [("decision", "HISTORY.md", T("+ 클라우드 백업 추가", "+ Cloud backup added")),
             ("decision", "Backups/Backup plan.md", T("+ 클라우드 사본", "+ Cloud copy")),
             ("error", "Backups/Troubleshooting.md", T("+ 증상, 원인, 해결, 사진", "+ symptom, cause, fix, image")),
             ("todo", "TODO.md", T("+ [ ] 디스크 하나 더 사기", "+ [ ] Buy a second disk"))]
    X0, Y0, CW, CH = 820, 150, 350, 64
    for k, (kind, name, line) in enumerate(cards):
        y = Y0 + k * 100
        arrive = 8.4 + k * 0.9
        col = TAG_COL.get(kind, GOLD)
        svg.box(X0, y, CW, CH)
        svg.open(lit_frames(svg, f"lit{k}", arrive, DUR))
        svg.box(X0, y, CW, CH, fill=LIT, edge=col)
        svg.close()
        mini(svg, X0 + 14, y + 14)
        svg.text(X0 + 62, y + 27, name, TEXT, 14, weight=700)
        svg.text(X0 + 62, y + 49, line, col, 13, f' class="{appear(svg, f"ln{k}", arrive + 0.1, DUR)}"')
        svg.open(fly(svg, f"fly{k}", arrive - 0.8, 0.8, (MX + 60, MY + 20), (X0 + 10, y + 14), DUR, lift=50),
                 ' shape-rendering="crispEdges"')
        svg.sprite(MINI, mini_pal("#fed7aa", GOLD), 0, 0, 3)
        svg.close()
    write(svg, "hero")


# 2. who: six kinds of people, one lit at a time with what they would say
def who():
    W, H, DUR = 1200, 520, 12.0
    svg = Svg(W, H, T("이 스킬이 맞는 여섯 경우가 차례로 밝아지며 그때 하는 말을 보여 주는 그림",
                      "Six cases this skill fits light up in turn, each with what you would say"))
    background(svg, seed=41, stars=90)
    planet(svg, 1110, 70, 28, ring=(60, 13, -14), g=3)
    title(svg, 40, 44, T("어떤 사람에게", "WHO IT IS FOR"), T("이럴 때 씁니다", "When it helps"),
          T("하나라도 해당하면 써 볼 만합니다.", "If one of these sounds like you, try it."))
    cases = [
        (T("지난 대화를 다시 찾기 힘들 때", "You lose track of past chats"), T("이 대화 전부 문서로 옮겨 줘", "capture this session"), "#fde68a"),
        (T("폴더가 복잡해서 크게 정리할 때", "Your folder needs a cleanup"), T("폴더 다시 정리해 줘", "reorganize the vault"), "#ddd6fe"),
        (T("여러 AI를 오가며 이어서 할 때", "You switch between AI tools"), T("같은 AGENTS.md를 읽습니다", "all read the same AGENTS.md"), "#bae6fd"),
        (T("아이디어를 다듬으며 계속 고칠 때", "You keep revising ideas"), T("바뀐 요약에 표시가 붙습니다", "stale summaries get marked"), "#f5d0fe"),
        (T("코드 프로젝트의 결정 이유를 남길 때", "You keep notes on code choices"), T("notes/ 폴더에 남깁니다", "kept in a notes/ folder"), "#bbf7d0"),
        (T("공부하며 같은 질문을 또 할 때", "You ask the same things again"), T("저장한 답으로 바로 답합니다", "answered from a saved answer"), "#fed7aa"),
    ]
    cw, chh = 360, 140
    for k, (head, say, body) in enumerate(cases):
        x = 40 + (k % 3) * (cw + 20)
        y = 170 + (k // 3) * (chh + 24)
        svg.box(x, y, cw, chh)
        svg.open(blink(svg, f"c{k}", 0.3 + k * 1.8, 1.7, DUR))
        svg.box(x, y, cw, chh, fill=LIT, edge=GOLD)
        svg.close()
        mini(svg, x + 18, y + 22, body, 4, "bob2" if k % 2 else "bob3")
        svg.text(x + 88, y + 46, head, TEXT, 14, weight=700)
        svg.box(x + 18, y + 84, cw - 36, 36, fill="#241a4a", edge="#3b2d78", s=2)
        svg.text(x + 34, y + 108, say, GOLD, 14)
    write(svg, "who")


# 3. features: the five main features along one orbit line
def features():
    W, H, DUR = 1200, 440, 11.0
    svg = Svg(W, H, T("핵심 기능 다섯 가지가 한 줄로 이어져 차례로 밝아지는 그림: 필요한 줄만 찾기, 대화 저장, 어긋난 기록 표시, "
                      "손으로 고친 문서 정리, 세션 대화를 문서화하기",
                      "Five main features light up along one line: find only what is needed, save the chat, flag stale "
                      "records, tidy hand edits, turn a session into docs"))
    background(svg, seed=17, stars=90)
    planet(svg, 1110, 70, 28, ring=(60, 13, -14), g=3)
    title(svg, 40, 44, T("핵심 기능", "MAIN FEATURES"), T("다섯 가지로 돌아갑니다", "Five things it does"),
          T("나머지 기능은 모두 이 다섯 가지 위에 있습니다.", "Everything else builds on these five."))
    feats = [(T("찾기", "Find"), T("필요한 줄만", "only the lines"), T("읽습니다", "it needs"), "#fde68a"),
             (T("저장", "Save"), T("결정, 오류, 할 일을", "decisions, errors,"), T("맞는 문서에", "to-dos, filed"), "#ddd6fe"),
             (T("표시", "Flag"), T("요약이 낡으면", "stale summaries"), "NEEDS REVIEW", "#fb923c"),
             (T("정리", "Tidy"), T("손으로 고친 문서를", "hand edits are"), T("색인에 맞춤", "put back in the index"), "#bbf7d0"),
             (T("문서화", "Capture"), T("세션 대화를", "a session"), T("문서로", "into docs"), "#bae6fd")]
    xs = [40 + k * 228 for k in range(5)]
    Y, CW, CH = 200, 200, 190
    svg.open("", ' shape-rendering="crispEdges"')
    for x in range(60, 1150, 14):
        svg.rect(x, Y + CH + 30, 8, 4, "#3b2d78")
    svg.close()
    for k, (name, l1, l2, body) in enumerate(feats):
        x = xs[k]
        at = 0.4 + k * 1.8
        svg.box(x, Y, CW, CH)
        svg.open(lit_frames(svg, f"f{k}", at + 0.4, DUR))
        svg.box(x, Y, CW, CH, fill=LIT, edge=body)
        svg.close()
        mini(svg, x + CW / 2 - 28, Y + 20, body, 4, "bob2" if k % 2 else "bob3")
        svg.text(x + CW / 2, Y + 100, name, TEXT, 20, ' text-anchor="middle"', weight=700)
        svg.text(x + CW / 2, Y + 132, l1, SOFT, 13, ' text-anchor="middle"')
        svg.text(x + CW / 2, Y + 154, l2, body, 13, ' text-anchor="middle"')
    probe(svg, "pr", 0.2, [(xs[k] + CW / 2 - 21, Y + CH + 18) for k in range(5)], DUR, step=1.8)
    write(svg, "features")


# 4. effect: how much is read per question, and how much is saved
def effect():
    W, H, DUR = 1200, 420, 8.0
    svg = Svg(W, H, T("처음 보는 질문 10개에서 질문 하나에 읽은 토큰: 검색과 목록만 6,745, 색인부터 4,530, notes-into-orbit 2,406. "
                      "저장해야 할 것 54개 가운데 기준표가 있으면 54개, 없으면 46개 저장",
                      "Tokens read per question on 10 unseen questions: search only 6,745, index first 4,530, "
                      "notes-into-orbit 2,406. Of 54 items to save: 54 with the save table, 46 without"))
    background(svg, seed=13, stars=80)
    planet(svg, 1110, 70, 28, ring=(60, 13, -14), g=3)
    title(svg, 40, 44, T("효과", "RESULTS"), T("덜 읽고, 빠짐없이 남깁니다", "Reads less, misses nothing"),
          T("문서 470개 폴더, 처음 보는 질문 10개로 잰 값입니다.", "Measured on a 470-doc folder with 10 unseen questions."))

    def bars(y0, head, rows, right_head, scale):
        svg.text(40, y0, head, SOFT, 13)
        svg.text(1160, y0, right_head, SOFT, 13, ' text-anchor="end"')
        for k, (lab, v, ok, c, t0) in enumerate(rows):
            y = y0 + 16 + k * 30
            svg.text(40, y + 15, lab, TEXT, 13)
            w = round(scale * v)
            cls = keyframes(svg, f"b{y0}{k}", [(0, "transform:scaleX(0)"), (t0, "transform:scaleX(0)"),
                                               (t0 + 1.0, "transform:scaleX(1)"), (DUR, "transform:scaleX(1)")], DUR,
                            extra="transform-box: fill-box; transform-origin: left;")
            svg.rect(230, y + 2, w, 18, c, f' class="{cls}"')
            svg.text(240 + w, y + 16, f"{v:,}", TEXT, 13,
                     f' class="{appear(svg, f"v{y0}{k}", t0 + 1.0, DUR, DUR - 0.1)}"')
            svg.text(1160, y + 16, ok, SOFT, 13, ' text-anchor="end"')

    bars(170, T("질문 하나에 읽은 토큰 (평균)", "Tokens read per question (average)"),
         [(T("검색과 목록만", "search only"), 6745, "9/10", "#6a5db3", 0.3),
          (T("색인부터", "index first"), 4530, "10/10", "#8b6cf0", 0.6),
          ("notes-into-orbit", 2406, "10/10", GOLD, 0.9)], T("정답", "right"), 760 / 6745)
    bars(300, T("저장해야 할 것 54개 가운데 저장한 수", "Saved, of 54 items that should be saved"),
         [(T("기준표 없음", "no save table"), 46, T("빠짐 8", "8 missed"), "#6a5db3", 2.6),
          (T("기준표 있음", "with save table"), 54, T("빠짐 0", "0 missed"), GOLD, 2.9)], "", 760 / 54)
    write(svg, "effect")


# 5. how: the order the AI looks in
def how():
    W, H, DUR = 1200, 620, 11.0
    svg = Svg(W, H, T("질문의 종류에 따라 저장한 답, 순위 검색, 색인, 최근 바뀐 것 가운데 하나로 가서 필요한 줄만 읽는 그림",
                      "Depending on the question, the AI goes to a saved answer, ranked search, the index or recent "
                      "changes, and reads only the lines it needs"))
    background(svg, seed=11, stars=100)
    planet(svg, 1100, 80, 34, ring=(74, 16, -12), g=3)
    title(svg, 40, 44, T("원리", "HOW IT WORKS"), T("질문에 맞는 길로 찾습니다", "One path per kind of question"),
          T("폴더 전체를 읽지 않고, 필요한 줄 근처만 엽니다.", "It never reads the whole folder, only near the lines it needs."))

    MX, MY = 50, 300
    mascot(svg, MX, MY)
    svg.text(MX + 42, MY + 128, T("질문", "question"), DIM, 12, ' text-anchor="middle"')

    lanes = [170, 280, 400, 510]
    labels = [T("1. 전에 나온 질문", "1. Asked before"), T("2. 구체적인 사실", "2. A specific fact"),
              T("3. 넓은 질문", "3. A broad question"), T("4. 최근 일", "4. Something recent")]
    for y, lab in zip(lanes, labels):
        svg.open("", ' shape-rendering="crispEdges"')
        for x in range(160, 330, 12):
            svg.rect(x, y + 32, 6, 4, "#3b2d78")
        svg.close()
        svg.text(166, y + 12, lab, SOFT, 13)

    def card(x, y, w, h, head, rows, cls_lit, color=GOLD):
        svg.box(x, y, w, h)
        svg.open(cls_lit)
        svg.box(x, y, w, h, fill=LIT, edge=color)
        svg.close()
        svg.text(x + 14, y + 24, head, TEXT, 14, weight=700)
        for k, (s, c) in enumerate(rows):
            svg.text(x + 14, y + 46 + k * 20, s, c, 13)

    card(340, lanes[0], 380, 80, "ANSWERS.md",
         [(T("Q  복구는 얼마나 걸려?", "Q  How long does a restore take?"), TEXT),
          (T("A  약 40분", "A  About 40 minutes"), GREEN)], lit_frames(svg, "l1", 1.1, DUR))
    card(340, lanes[1], 380, 100, "vault_find.py . backup kept",
         [("Backups/Backup plan.md", SOFT), ("L3   Summary: ... kept 30 days.", TEXT),
          ("L18  Keep 30 daily snapshots ...", TEXT)], lit_frames(svg, "l2", 3.2, DUR), BLUE)
    svg.box(780, lanes[1] - 6, 150, 112)
    for k in range(7):
        svg.rect(796, lanes[1] + 12 + k * 13, 110 if k % 3 else 80, 5, "#3b2d78")
    svg.open(lit_frames(svg, "l2b", 3.6, DUR))
    for k in (1, 5):
        svg.rect(792, lanes[1] + 8 + k * 13, 126, 13, BLUE)
    svg.close()
    svg.text(944, lanes[1] + 54, T("그 줄 근처만", "only near"), BLUE, 12)
    if EN:
        svg.text(944, lanes[1] + 70, "those lines", BLUE, 12)
    hops = [("INDEX.md", T("하려는 일 → 폴더", "task → folder")),
            ("CONTEXT.md", T("문서 표, 요약", "doc table, summaries")),
            (T("문서", "the doc"), T("필요할 때만", "only if needed"))]
    for k, (head, sub) in enumerate(hops):
        x = 340 + k * 210
        card(x, lanes[2], 180, 74, head, [(sub, SOFT)], lit_frames(svg, f"l3{k}", 5.6 + k * 0.8, DUR), PINK)
        if k:
            svg.text(x - 16, lanes[2] + 44, "→", DIM, 20, ' text-anchor="middle"')
    card(340, lanes[3], 380, 74, "RECENT.md", [(T("최근 바뀐 것 열 줄", "the last ten changes"), SOFT)],
         lit_frames(svg, "l4", 8.6, DUR), GREEN)

    probe(svg, "p1", 0.3, [(150, lanes[0] + 16), (240, lanes[0] + 16), (300, lanes[0] + 16)], DUR)
    probe(svg, "p2", 2.4, [(150, lanes[1] + 16), (240, lanes[1] + 16), (300, lanes[1] + 16)], DUR)
    probe(svg, "p3", 4.8, [(150, lanes[2] + 16), (300, lanes[2] + 16), (512, lanes[2] + 16), (722, lanes[2] + 16)], DUR)
    probe(svg, "p4", 7.8, [(150, lanes[3] + 16), (240, lanes[3] + 16), (300, lanes[3] + 16)], DUR)
    write(svg, "how")


# 6. init: a card with a choice, then the project's own folders are built
def init():
    W, H, DUR, STEP = 1200, 540, 16.0, 4.0
    svg = Svg(W, H, T("폴더를 어떻게 나눌지 묻는 카드에서 네 가지 방식을 차례로 고르고, 고를 때마다 그 방식의 폴더 구조를 보여 주는 그림",
                      "A card asks how to split folders. Each of the four layouts is picked in turn, "
                      "and the folder tree changes to match"))
    background(svg, seed=31, stars=100)
    planet(svg, 1090, 430, 46, ring=(100, 22, -10), g=3)
    title(svg, 40, 44, T("처음 설정", "SETUP"), T("처음 한 번, 고르기만 합니다", "Pick once, up front"),
          T("폴더를 먼저 살펴보고, 알아낼 수 없는 것만 묻습니다.",
            "It looks at the folder first and asks only what it cannot tell."))

    def window_cls(name, a, b):
        return keyframes(svg, name, [(0, "opacity:0"), (a, "opacity:0"), (a + 0.3, "opacity:1"), (b, "opacity:1"),
                                     (b + 0.3, "opacity:0"), (DUR, "opacity:0")], DUR)

    cx, cy, cw, ch = 40, 170, 500, 300
    svg.box(cx, cy, cw, ch)
    svg.text(cx + 24, cy + 36, T("질문 2 / 8", "Question 2 / 8"), GOLD, 13)
    svg.text(cx + 24, cy + 66, T("폴더를 어떻게 나눌까요?", "How should folders be split?"), TEXT, 20, weight=700)
    opts = [T("이 프로젝트에 맞춰 (추천)", "Fit to this project (recommended)"), T("주제별", "By topic"),
            T("번호 분류", "Numbered topics"), "PARA"]
    for k, o in enumerate(opts):
        y = cy + 92 + k * 48
        svg.box(cx + 20, y, cw - 40, 38, fill="#241a4a", edge="#3b2d78", s=2)
        svg.text(cx + 40, y + 25, f"{k + 1}", DIM, 15, weight=700)
        svg.text(cx + 68, y + 25, o, TEXT, 15)
        svg.open(window_cls(f"pick{k}", k * STEP + 0.7, k * STEP + STEP - 0.4))
        svg.box(cx + 20, y, cw - 40, 38, fill=LIT, edge=GOLD, s=2)
        svg.text(cx + 40, y + 25, f"{k + 1}", GOLD, 15, weight=700)
        svg.text(cx + 68, y + 25, o, TEXT, 15)
        svg.close()
    arrow = ["o.........", "oo........", "owo.......", "owwo......", "owwwo.....", "owwwwo....", "owwwwwo...",
             "owwwwwwo..", "owwwwoooo.", "owoowo....", "oo..owo...", "o....oo..."]
    px = cx + 380
    pys = [cy + 104 + k * 48 for k in range(4)]
    frames = [(0, f"transform:translate(430px,490px); opacity:0"), (0.2, f"transform:translate(430px,490px); opacity:1")]
    for k, py in enumerate(pys):
        t0 = k * STEP
        frames += [(t0 + 0.4 if k else 0.5, f"transform:translate({px}px,{py}px); opacity:1"),
                   (t0 + 0.55 if k else 0.65, f"transform:translate({px}px,{py + 4}px); opacity:1"),
                   (t0 + 0.7 if k else 0.8, f"transform:translate({px}px,{py}px); opacity:1"),
                   (t0 + STEP - 0.2, f"transform:translate({px}px,{py}px); opacity:1")]
    frames += [(DUR - 0.1, f"transform:translate({px}px,{pys[-1]}px); opacity:0"),
               (DUR, f"transform:translate(430px,490px); opacity:0")]
    svg.open(keyframes(svg, "cur", frames, DUR), ' shape-rendering="crispEdges"')
    svg.sprite(arrow, {"o": INK, "w": "#ffffff"}, 0, 0, 3)
    svg.close()

    TX, TY, LH = 600, 196, 30
    svg.text(TX, TY, "notes/", GOLD, 16, weight=700)
    for k, line in enumerate(["├ AGENTS.md  RULES.md  INDEX.md", "├ RECENT.md  HISTORY.md",
                              "├ ANSWERS.md  TODO.md  vault.json"]):
        svg.text(TX, TY + (k + 1) * LH, line, SOFT, 15)
    layouts = [
        ([T("설계/", "Design/"), T("운영/", "Operations/"), T("트러블슈팅/", "Troubleshooting/")],
         T("한 프로젝트: 그 프로젝트의 영역으로 나눕니다", "One project: folders for its own parts")),
        ([T("백업/", "Backups/"), T("배포/", "Deploy/"), T("아이디어/", "Ideas/"), T("공부/", "Study/")],
         T("여러 주제: 주제마다 폴더 하나", "Several subjects: one folder each")),
        ([T("01 설계/", "01 Design/"), T("02 운영/", "02 Operations/"), T("03 트러블슈팅/", "03 Troubleshooting/")],
         T("주제별과 같고, 번호로 순서를 고정합니다", "Like by topic, kept in a set order")),
        (["Projects/", "Areas/", "Resources/", "Archive/"],
         T("진행 중인 일, 맡은 영역, 자료, 보관", "Active work, areas, references, archive")),
    ]
    for k, (folders, note) in enumerate(layouts):
        t0 = k * STEP
        for j, f in enumerate(folders):
            mark = "└" if j == len(folders) - 1 else "├"
            cls = window_cls(f"t{k}_{j}", t0 + 0.9 + j * 0.25, t0 + STEP - 0.4)
            svg.text(TX, TY + (4 + j) * LH, f"{mark} {f}CONTEXT.md", PINK, 16, f' class="{cls}"', weight=700)
        svg.text(TX, TY + (4 + len(folders)) * LH + 10, note, GOLD, 13,
                 f' class="{window_cls(f"tn{k}", t0 + 1.2 + len(folders) * 0.25, t0 + STEP - 0.4)}"')
    mini(svg, 1010, 190, "#fde68a", 4, "bob2")
    write(svg, "init")


# 7. obsidian: the same files in any editor, and as a graph in Obsidian
def obsidian():
    W, H, DUR = 1200, 500, 10.0
    svg = Svg(W, H, T("같은 마크다운 파일이 아무 편집기에서는 글로 열리고, 옵시디언에서는 그래프로 이어져 보이는 그림",
                      "The same markdown files open as text in any editor, and show up as a connected graph in Obsidian"))
    background(svg, seed=29, stars=90)
    planet(svg, 1110, 70, 28, ring=(60, 13, -14), g=3)
    title(svg, 40, 44, T("옵시디언", "OBSIDIAN"), T("없어도 됩니다, 있으면 더 잘 보입니다", "Not needed, but nice to have"),
          T("만드는 것은 마크다운 파일과 링크뿐입니다.", "It only makes markdown files and links."))
    # left: any editor
    window(svg, 40, 160, 480, 300, T("아무 편집기", "any editor"))
    lines = [("# INDEX", TEXT), ("", TEXT), ("| 하려는 일 | 폴더 |" if not EN else "| Task | Folder |", SOFT),
             ("|---|---|", DIM), (T("| 백업 | [Backups](Backups/CONTEXT.md) |", "| Backups | [Backups](Backups/CONTEXT.md) |"), TEXT),
             (T("| 배포 | [Deploy](Deploy/CONTEXT.md) |", "| Deploy | [Deploy](Deploy/CONTEXT.md) |"), TEXT),
             (T("| 결정 | [HISTORY](HISTORY.md) |", "| Decisions | [HISTORY](HISTORY.md) |"), TEXT)]
    for k, (s, c) in enumerate(lines):
        if s:
            svg.text(64, 214 + k * 30, s, c, 14, f' class="{appear(svg, f"e{k}", 0.3 + k * 0.25, DUR)}"')
    # middle: same files
    svg.text(600, 300, T("같은 파일", "same files"), GOLD, 13, ' text-anchor="middle"')
    svg.text(600, 330, "⇄", GOLD, 28, ' text-anchor="middle"')
    # right: graph view
    window(svg, 680, 160, 480, 300, T("옵시디언 그래프 뷰", "Obsidian graph view"))
    nodes = {"INDEX": (920, 230, GOLD), "Backups": (800, 320, "#ddd6fe"), "Deploy": (1040, 320, "#ddd6fe"),
             "HISTORY": (920, 300, "#f5d0fe"), "Backup plan": (760, 410, BLUE), "Restore test": (870, 410, BLUE),
             "Rollout": (1080, 410, BLUE)}
    edges = [("INDEX", "Backups"), ("INDEX", "Deploy"), ("INDEX", "HISTORY"), ("Backups", "Backup plan"),
             ("Backups", "Restore test"), ("Deploy", "Rollout"), ("Restore test", "Backup plan")]
    for k, (a, b) in enumerate(edges):
        (x1, y1, _), (x2, y2, _) = nodes[a], nodes[b]
        svg.raw(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="#6a5db3" stroke-width="2" '
                f'class="{appear(svg, f"g{k}", 3.0 + k * 0.35, DUR)}"/>')
    for k, (name, (x, y, c)) in enumerate(nodes.items()):
        cls = appear(svg, f"n{k}", 2.6 + k * 0.3, DUR)
        svg.raw(f'<circle cx="{x}" cy="{y}" r="{9 if name == "INDEX" else 7}" fill="{c}" class="{cls}"/>')
        ly = y - 16 if name == "INDEX" else y + 24
        lw = len(name) * 7 + 10
        svg.raw(f'<rect x="{x - lw / 2}" y="{ly - 12}" width="{lw}" height="16" fill="#1a1338" class="{cls}"/>')
        svg.text(x, ly, name, SOFT, 11, f' text-anchor="middle" class="{cls}"')
    write(svg, "obsidian")


# 8. contribute: MIT, and the path of a fix
def contribute():
    W, H, DUR = 1200, 400, 10.0
    svg = Svg(W, H, T("MIT 라이선스. 이슈를 열고, 고치고, 풀 리퀘스트를 보내면 반영되는 흐름",
                      "MIT license. Open an issue, make the fix, send a pull request, and it gets merged"))
    background(svg, seed=37, stars=80)
    planet(svg, 1110, 70, 28, ring=(60, 13, -14), g=3)
    title(svg, 40, 44, "MIT", T("함께 고쳐 주세요", "Fixes are welcome"),
          T("방법은 CONTRIBUTING.md에 있습니다.", "How to help is in CONTRIBUTING.md."))
    steps = [(T("이슈 열기", "Open an issue"), T("무엇이 어떻게", "what happened"), "#fde68a"),
             (T("고치기", "Make the fix"), T("python3만 있으면 됨", "python3 only"), "#ddd6fe"),
             (T("검사 돌리기", "Run checks"), "check_vault.py", "#bbf7d0"),
             (T("풀 리퀘스트", "Pull request"), T("바꾼 이유 한 줄", "one line on why"), "#bae6fd"),
             (T("반영", "Merged"), T("다음 버전에", "in the next release"), GOLD)]
    Y, CW, CH = 200, 196, 130
    for k, (head, sub, body) in enumerate(steps):
        x = 40 + k * 226
        svg.box(x, Y, CW, CH)
        svg.open(lit_frames(svg, f"s{k}", 0.6 + k * 1.4, DUR))
        svg.box(x, Y, CW, CH, fill=LIT, edge=body)
        svg.close()
        mini(svg, x + 18, Y + 20, body, 3)
        svg.text(x + 70, Y + 44, head, TEXT, 14, weight=700)
        svg.text(x + 18, Y + 100, sub, SOFT, 13)
        if k:
            svg.text(x - 16, Y + 70, "→", DIM, 20, ' text-anchor="middle"')
    probe(svg, "pc", 0.3, [(40 + k * 226 + CW / 2 - 21, Y + CH + 14) for k in range(5)], DUR, step=1.4)
    write(svg, "contribute")


hero()
who()
features()
effect()
how()
init()
obsidian()
contribute()
