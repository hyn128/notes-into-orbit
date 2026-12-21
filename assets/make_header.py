"""Header: a pixel scene. The note mascot stands on a planet's horizon and sends a small note up into the orbit
of a ringed planet. The ring turns and the vault files ride it as satellites. The stars twinkle, the notes bob and
a note flies along the trail. Stdlib only.

Usage: python3 make_header.py header.svg"""
import math
import random
import sys

from pixel import (BUDDY, EDGE, GOLD, SPEED, MINI, NOTE, NOTE_PAL, Svg, TEXT, UI, background, ground, keyframes,
                   mini_pal, planet, star)

W, H = 1200, 460
svg = Svg(W, H, "A pixel note stands on a planet and sends a small note up to a ringed planet, where INDEX, "
                "HISTORY, TODO and ANSWERS circle on the turning ring")
background(svg, seed=23, stars=120, sky_h=380)

for pts in (((60, 60), (120, 40), (170, 90), (140, 150)), ((1040, 40), (1110, 70), (1160, 30))):
    svg.raw('<polyline points="' + " ".join(f"{x},{y}" for x, y in pts) +
            '" fill="none" stroke="#3b3172" stroke-width="2"/>')
    svg.open("tw2", ' shape-rendering="crispEdges"')
    for x, y in pts:
        star(svg, x, y, "#8c80d6", 3)
    svg.close()

svg.raw(f'<text x="600" y="46" text-anchor="middle" fill="{GOLD}" font-family="{UI}" font-size="11" '
        'letter-spacing="2.4">A SKILL FOR CLAUDE CODE, CODEX AND GEMINI CLI</text>')
for dy, col in ((3, EDGE), (0, TEXT)):
    svg.raw(f'<text x="600" y="{110 + dy}" text-anchor="middle" fill="{col}" font-family="{UI}" font-size="60" '
            'font-weight="700" letter-spacing="-1">notes-into-orbit</text>')
svg.raw(f'<text x="600" y="146" text-anchor="middle" font-family="{UI}" font-size="18" font-weight="700">'
        f'<tspan fill="{TEXT}">Your AI keeps the notes. </tspan><tspan fill="#a78bfa">You both find them by index.</tspan></text>')

ground(svg, 1240, craters=((140, 440, 28), (420, 412, 20), (700, 430, 34), (980, 445, 24), (1120, 420, 16)))

PX, PY = 885, 262
RX, RY, TILT = 196, 46, -12


def rp(t):
    a = math.radians(TILT)
    x, y = RX * math.cos(t), RY * math.sin(t)
    return PX + x * math.cos(a) - y * math.sin(a), PY + x * math.sin(a) + y * math.cos(a)


# the ring turns: its dashes march around it. 170 points in 10 groups, one group dark at a time.
STEP, N = 0.12 / SPEED, 170
SPIN = STEP * N  # one full turn of the ring, in seconds
svg.css.append("@keyframes dash { 0% { opacity:1 } 10% { opacity:0 } 30% { opacity:1 } 100% { opacity:1 } }")
for g in range(10):
    svg.css.append(f".d{g} {{ animation: dash {STEP * 10:.2f}s step-end {-((10 - g) % 10) * STEP:.2f}s infinite; }}")
seen = set()
ring = {True: {g: [] for g in range(10)}, False: {g: [] for g in range(10)}}
for k in range(N):
    t = 2 * math.pi * k / N
    x, y = rp(t)
    q = (int(round(x / 4)) * 4, int(round(y / 4)) * 4)
    if q not in seen:
        seen.add(q)
        ring[math.sin(t) > 0][k % 10].append(q)


def ring_half(front):
    for g, pts in ring[front].items():
        svg.open(f"d{g}", ' shape-rendering="crispEdges"')
        for x, y in pts:
            svg.rect(x, y, 4, 4, "#c4b5fd" if front else EDGE)
        svg.close()


ring_half(False)
planet(svg, PX, PY, 72)
ring_half(True)

# the vault files ride the ring at the same speed, hidden while they pass behind the planet
sats = [(186, "INDEX.md", "#f5c76b", "#fde68a"), (276, "HISTORY.md", "#a99cf0", "#ddd6fe"),
        (6, "TODO.md", "#f0abfc", "#f5d0fe"), (96, "ANSWERS.md", "#a99cf0", "#ddd6fe")]
for k, (deg, label, c, body) in enumerate(sats):
    t0 = math.radians(deg)
    x0, y0 = rp(t0)
    rows = []
    for j in range(73):
        u = j / 72
        t = t0 + 2 * math.pi * u
        x, y = rp(t)
        front = max(0.0, min(1.0, (math.sin(t) + 0.3) / 0.6))
        hidden = max(0.0, min(1.0, (math.hypot(x - PX, y - PY) - 60) / 50))  # 0 while behind the planet's face
        op = front + (1 - front) * 0.5 * hidden
        rows.append(f"{100 * u:.2f}% {{ transform:translate({x - x0:.1f}px,{y - y0:.1f}px); opacity:{op:.2f} }}")
    svg.css.append(f"@keyframes sat{k} {{ " + " ".join(rows) + " }")
    svg.css.append(f".sat{k} {{ animation: sat{k} {SPIN:.2f}s linear infinite; }}")
    svg.raw(f'<g transform="translate({x0:.1f},{y0:.1f})">')
    svg.open(f"sat{k}")
    svg.open("bob2" if k % 2 else "bob3", ' shape-rendering="crispEdges"')
    svg.sprite(MINI, mini_pal(body), -21, -18, 3)
    svg.close()
    svg.text(0, -26, label, c, 13, ' text-anchor="middle"')
    svg.close()
    svg.raw("</g>")

# launch trail from the mascot to INDEX.md, and a note flying along it
MX, MY = 250, 356
ex, ey = rp(math.radians(186))
pts = []
for k in range(41):
    u = k / 40
    sx, sy, cx, cy = MX + 70, MY - 70, 500, 150
    pts.append(((1 - u) ** 2 * sx + 2 * (1 - u) * u * cx + u * u * ex,
                (1 - u) ** 2 * sy + 2 * (1 - u) * u * cy + u * u * ey))
svg.open("", ' shape-rendering="crispEdges"')
for k, (x, y) in enumerate(pts[2:-3]):
    if k % 3 != 2:
        svg.rect(int(x // 4) * 4, int(y // 4) * 4, 4, 4, GOLD if k < 18 else "#f5c76b")
svg.close()
DUR = 5.0
frames = [(0, f"opacity:0; transform:translate({pts[2][0] - 21:.0f}px,{pts[2][1] - 18:.0f}px)")]
for k in range(2, 38, 3):
    t = 0.3 + 3.0 * (k - 2) / 35
    op = 1 if k < 35 else 0.4
    frames.append((t, f"opacity:{op}; transform:translate({pts[k][0] - 21:.0f}px,{pts[k][1] - 18:.0f}px)"))
frames += [(3.5, f"opacity:0; transform:translate({pts[38][0] - 21:.0f}px,{pts[38][1] - 18:.0f}px)"),
           (DUR, f"opacity:0; transform:translate({pts[38][0] - 21:.0f}px,{pts[38][1] - 18:.0f}px)")]
keyframes(svg, "launch", frames, DUR)
svg.open("launch", ' shape-rendering="crispEdges"')
svg.sprite(MINI, mini_pal("#fed7aa", GOLD), 0, 0, 3)
svg.close()
keyframes(svg, "ping", [(0, "opacity:0"), (3.2, "opacity:0"), (3.4, "opacity:1"), (4.4, "opacity:0"), (DUR, "opacity:0")], DUR)
svg.raw(f'<circle class="ping" cx="{ex:.0f}" cy="{ey:.0f}" r="26" fill="none" stroke="#f5c76b" stroke-width="3" stroke-dasharray="4 4"/>')

svg.raw(f'<ellipse cx="{MX}" cy="{MY - 20}" rx="120" ry="90" fill="url(#g2)"/>')
svg.open("", ' shape-rendering="crispEdges"')
svg.rect(MX - 52, MY + 66, 104, 8, "#110c23")
for bx in (MX - 110, MX + 80):
    svg.rect(bx - 2, MY + 64, 46, 4, "#110c23")
svg.close()
svg.open("bob", ' shape-rendering="crispEdges"')
svg.sprite(NOTE, NOTE_PAL, MX - 56, MY - 70, 4)
svg.close()
for k, (bx, body) in enumerate(((MX - 110, "#f5d0fe"), (MX + 80, "#ddd6fe"))):
    svg.open("bob3" if k else "bob2", ' shape-rendering="crispEdges"')
    svg.sprite(BUDDY, mini_pal(body), bx, MY + 17, 3)
    svg.close()

svg.text(600, 446, "PLAIN MARKDOWN / ANY EDITOR / OBSIDIAN GRAPH READY", "#6a5db3", 10,
         ' text-anchor="middle" letter-spacing="2"')
svg.save(sys.argv[1])
