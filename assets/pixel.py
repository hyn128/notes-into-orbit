"""Shared pieces for the README pictures: a pixel space scene in dark purple, the note mascot, planets,
and small helpers for CSS animation inside an SVG. Stdlib only."""
import html
import math
import random

UI = ("ui-monospace, SFMono-Regular, Menlo, Consolas, 'Apple SD Gothic Neo', 'Malgun Gothic', "
      "'Noto Sans KR', monospace")

INK = "#2b1c52"        # outlines
TEXT = "#f4f0ff"       # main text
SOFT = "#a78bfa"       # second text
DIM = "#6a5db3"        # small print
GOLD = "#fdba74"       # tags, the launch trail
CARD = "#1a1338"       # card fill
EDGE = "#4c2f9a"       # card border


class Svg:
    def __init__(self, w, h, label):
        self.w, self.h = w, h
        self.out = []
        self.css = []
        self.label = label

    # drawing
    def raw(self, s):
        self.out.append(s)

    def rect(self, x, y, w, h, c, extra=""):
        self.out.append(f'<rect x="{round(x)}" y="{round(y)}" width="{w}" height="{h}" fill="{c}"{extra}/>')

    def text(self, x, y, s, c, size, extra="", weight=None):
        w = f' font-weight="{weight}"' if weight else ""
        self.out.append(f'<text x="{round(x)}" y="{round(y)}" fill="{c}" font-family="{UI}" font-size="{size}"'
                        f'{w}{extra}>{html.escape(s)}</text>')

    def sprite(self, rows, pal, x0, y0, s):
        for j, row in enumerate(rows):
            run = None
            for i, ch in enumerate(row + "."):
                c = pal.get(ch)
                if run and (c != run[1]):
                    self.rect(x0 + run[0] * s, y0 + j * s, (i - run[0]) * s, s, run[1])
                    run = None
                if c and not run:
                    run = (i, c)

    def open(self, cls="", extra=""):
        self.out.append(f'<g{f" class={chr(34)}{cls}{chr(34)}" if cls else ""}{extra}>')

    def close(self):
        self.out.append("</g>")

    # pixel boxes
    def box(self, x, y, w, h, fill=CARD, edge=EDGE, s=4):
        """A box with cut pixel corners."""
        self.rect(x + s, y, w - 2 * s, h, edge)
        self.rect(x, y + s, w, h - 2 * s, edge)
        self.rect(x + 2 * s, y + s, w - 4 * s, h - 2 * s, fill)
        self.rect(x + s, y + 2 * s, w - 2 * s, h - 4 * s, fill)

    def save(self, path):
        head = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.w} {self.h}" width="{self.w}" '
                f'height="{self.h}" role="img" aria-label="{html.escape(self.label)}">',
                "<style>" + "\n".join(self.css) +
                "\n@media (prefers-reduced-motion: reduce) { * { animation: none !important; } }</style>"]
        with open(path, "w", encoding="utf-8") as f:
            f.write("\n".join(head + self.out + ["</svg>"]) + "\n")


# animation helpers (CSS keyframes, one cycle for the whole picture)
SPEED = 1.35  # plays every scene this many times faster than the times written in the scripts
def keyframes(svg, name, frames, dur, cls=None, extra=""):
    """frames: list of (seconds, css) in the cycle. Adds @keyframes and a class that runs it."""
    rows = []
    for t, css in frames:
        rows.append(f"{max(0, min(100, 100 * t / dur)):.2f}% {{ {css} }}")
    svg.css.append(f"@keyframes {name} {{ " + " ".join(rows) + " }")
    svg.css.append(f".{cls or name} {{ animation: {name} {dur / SPEED:.2f}s linear infinite; {extra} }}")
    return cls or name


def appear(svg, name, at, dur, until=None, fade=0.35):
    """Hidden, then shown from `at` until `until` (default near the end of the cycle)."""
    until = dur - 0.6 if until is None else until
    return keyframes(svg, name, [(0, "opacity:0"), (at, "opacity:0"), (at + fade, "opacity:1"),
                                 (until, "opacity:1"), (until + 0.4, "opacity:0"), (dur, "opacity:0")], dur)


def fly(svg, name, at, length, start, end, dur, lift=40):
    """Moves a group drawn at (0, 0) from start to end along a small arc, visible only while it flies."""
    (x0, y0), (x1, y1) = start, end
    mx, my = (x0 + x1) / 2, min(y0, y1) - lift
    return keyframes(svg, name, [
        (0, f"opacity:0; transform:translate({x0}px,{y0}px)"),
        (at, f"opacity:0; transform:translate({x0}px,{y0}px)"),
        (at + 0.05, f"opacity:1; transform:translate({x0}px,{y0}px)"),
        (at + length / 2, f"opacity:1; transform:translate({mx}px,{my}px)"),
        (at + length, f"opacity:1; transform:translate({x1}px,{y1}px)"),
        (at + length + 0.05, f"opacity:0; transform:translate({x1}px,{y1}px)"),
        (dur, f"opacity:0; transform:translate({x1}px,{y1}px)")], dur)


def base_css(svg):
    svg.css.append("@keyframes tw { 0%,100% { opacity:.25 } 50% { opacity:1 } }")
    for k in range(4):
        svg.css.append(f".tw{k} {{ animation: tw {2.4 + k * 0.7}s ease-in-out {k * 0.6}s infinite; }}")
    svg.css.append("@keyframes bob { 0%,100% { transform:translateY(0) } 50% { transform:translateY(-6px) } }")
    svg.css.append(".bob { animation: bob 2.6s ease-in-out infinite; }")
    svg.css.append(".bob2 { animation: bob 3.4s ease-in-out .8s infinite; }")
    svg.css.append(".bob3 { animation: bob 3s ease-in-out 1.5s infinite; }")
    svg.css.append("@keyframes glow { 0%,100% { opacity:.7 } 50% { opacity:1 } }")
    svg.css.append(".glow { animation: glow 4s ease-in-out infinite; }")


def background(svg, seed=23, stars=110, sky_h=None):
    sky_h = sky_h or svg.h
    base_css(svg)
    svg.raw('<defs><linearGradient id="bg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#0e0a20"/>'
            '<stop offset="1" stop-color="#1d1440"/></linearGradient>'
            '<radialGradient id="g1" cx="0.5" cy="0.5" r="0.5"><stop offset="0" stop-color="#8b5cf6" stop-opacity="0.32"/>'
            '<stop offset="1" stop-color="#8b5cf6" stop-opacity="0"/></radialGradient>'
            '<radialGradient id="g2" cx="0.5" cy="0.5" r="0.5"><stop offset="0" stop-color="#fdba74" stop-opacity="0.22"/>'
            '<stop offset="1" stop-color="#fdba74" stop-opacity="0"/></radialGradient></defs>')
    svg.rect(0, 0, svg.w, svg.h, "url(#bg)")
    rnd = random.Random(seed)
    groups = {k: [] for k in range(5)}
    for _ in range(stars):
        groups[rnd.randrange(5)].append((rnd.randrange(0, svg.w, 2), rnd.randrange(0, sky_h, 2),
                                         rnd.choice(["#2f2559", "#3d3170", "#55479a", "#7d6fc9"])))
    for k, pts in groups.items():
        svg.open(f"tw{k}" if k < 4 else "", ' shape-rendering="crispEdges"')
        for x, y, c in pts:
            svg.rect(x, y, 2, 2, c)
        svg.close()


def star(svg, x, y, c, s=3):
    for dx, dy in ((0, -1), (-1, 0), (0, 0), (1, 0), (0, 1)):
        svg.rect(x + dx * s - s // 2, y + dy * s - s // 2, s, s, c)


def title(svg, x, y, tag, big, sub, anchor="start", big_size=40):
    a = f' text-anchor="{anchor}"'
    svg.text(x, y, tag, GOLD, 12, a + ' letter-spacing="2"')
    for dy, col in ((3, EDGE), (0, TEXT)):
        svg.text(x, y + 46 + dy, big, col, big_size, a, weight=700)
    svg.text(x, y + 78, sub, SOFT, 16, a)


# the mascot
def note_grid(w, h, fold, eyes, eye_r, blush=None, lines=(), feet=False):
    """A note page with a folded corner, a face and text lines, as rows of palette letters."""
    g = [["."] * w for _ in range(h + (2 if feet else 0))]
    r = 2 if w >= 20 else 1

    def inside(x, y):
        if not (0 <= x < w and 0 <= y < h):
            return False
        fx = x - (w - 1 - fold)
        if fx > 0 and fx > y:
            return False
        for cx, cy in ((r, r), (r, h - 1 - r), (w - 1 - r, h - 1 - r)):
            if (x < r and cx == r or x > w - 1 - r and cx == w - 1 - r) and \
               (y < r and cy == r or y > h - 1 - r and cy == h - 1 - r):
                if (x - cx) ** 2 + (y - cy) ** 2 > r * r + 0.5:
                    return False
        return True

    for y in range(h):
        for x in range(w):
            if not inside(x, y):
                continue
            edge = any(not inside(x + dx, y + dy) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)))
            g[y][x] = "o" if edge else "w"
            fx = x - (w - 1 - fold)
            if fx >= 0 and y <= fold and not edge:
                g[y][x] = "o" if (fx == 0 or y == fold or fx == y) else "f"
    for ex, ey in eyes:
        for y in range(h):
            for x in range(w):
                if ((x - ex) / eye_r[0]) ** 2 + ((y - ey) / eye_r[1]) ** 2 <= 1:
                    g[y][x] = "e"
        hx, hy = int(round(ex - eye_r[0] * 0.35)), int(round(ey - eye_r[1] * 0.45))
        if eye_r[0] >= 1.5:
            g[hy][hx] = "h"
    for bx, by in blush or ():
        for y in range(h):
            for x in range(w):
                if ((x - bx) / 2.2) ** 2 + ((y - by) / 1.3) ** 2 <= 1 and g[y][x] == "w":
                    g[y][x] = "p"
    for y, x0, x1 in lines:
        for x in range(x0, x1 + 1):
            if g[y][x] == "w":
                g[y][x] = "l"
    if feet:
        for fx in (2, w - 4):
            g[h][fx] = g[h][fx + 1] = "o"
    return ["".join(r) for r in g]


NOTE = note_grid(28, 34, 9, eyes=((9.5, 16), (18.5, 16)), eye_r=(1.8, 2.8), blush=((6, 21), (22, 21)),
                 lines=((26, 5, 18), (27, 5, 18), (30, 5, 15), (31, 5, 15)))
NOTE_PAL = {"o": INK, "w": "#ece6ff", "f": "#b9a7f7", "l": "#c9bdf9", "e": "#1a1030", "p": "#ff9bd2",
            "h": "#ffffff"}
MINI = note_grid(14, 12, 4, eyes=((4.5, 6.5), (8.5, 6.5)), eye_r=(0.8, 1.2))
BUDDY = note_grid(14, 15, 4, eyes=((4.5, 7), (8.5, 7)), eye_r=(0.8, 1.3), feet=True)


def mini_pal(body, fold="#c4b5fd"):
    return {"o": INK, "w": body, "f": fold, "e": "#1a1030"}


def planet(svg, px, py, pr, ring=None, g=3, glow=True):
    """A pixel planet lit from the top left. ring = (rx, ry, tilt_deg) draws a ring around it."""
    if glow:
        svg.raw(f'<circle class="glow" cx="{px}" cy="{py}" r="{pr * 2.1:.0f}" fill="url(#g1)"/>')

    def rp(t):
        rx, ry, tilt = ring
        a = math.radians(tilt)
        x, y = rx * math.cos(t), ry * math.sin(t)
        return px + x * math.cos(a) - y * math.sin(a), py + x * math.sin(a) + y * math.cos(a)

    def ring_half(front):
        seen = set()
        for k in range(170):
            if k % 5 == 4:
                continue
            t = 2 * math.pi * k / 170
            if (math.sin(t) > 0) != front:
                continue
            x, y = rp(t)
            q = (int(round(x / 4)) * 4, int(round(y / 4)) * 4)
            if q not in seen:
                seen.add(q)
                svg.rect(q[0], q[1], 4, 4, "#c4b5fd" if front else EDGE)

    svg.open("", ' shape-rendering="crispEdges"')
    if ring:
        ring_half(False)
    for gy in range(-pr, pr + 1, g):
        row = []
        for gx in range(-pr, pr + 1, g):
            if gx * gx + gy * gy <= pr * pr:
                d = (gx + gy) / (2 * pr)
                band = (gy // max(6, pr // 4)) % 2 == 0
                c = "#7c5ce0" if d < -0.35 else "#6545c8" if d < 0.1 else "#4f33a8" if d < 0.45 else "#3a2384"
                if band and d < 0.45:
                    c = {"#7c5ce0": "#8b6cf0", "#6545c8": "#7050d6", "#4f33a8": "#5a3cb4"}[c]
                row.append((gx, c))
        # merge runs in the row
        i = 0
        while i < len(row):
            j = i
            while j + 1 < len(row) and row[j + 1][1] == row[i][1] and row[j + 1][0] == row[j][0] + g:
                j += 1
            svg.rect(px + row[i][0], py + gy, (j - i + 1) * g, g, row[i][1])
            i = j + 1
    if ring:
        ring_half(True)
    svg.close()
    return rp if ring else None


def ground(svg, cy, rx=1100, ry=860, craters=()):
    svg.raw(f'<ellipse cx="{svg.w // 2}" cy="{cy}" rx="{rx}" ry="{ry}" fill="#19132f" stroke="#3a2e6b" stroke-width="3"/>')
    for cx, y, r in craters:
        svg.raw(f'<ellipse cx="{cx}" cy="{y}" rx="{r}" ry="{max(4, r // 3)}" fill="#120d25"/>')
