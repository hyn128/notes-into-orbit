"""Plugin icon: the note mascot with a ring around it and small notes riding the ring. A square PNG, written
with zlib only (stdlib). The picture is drawn on a 128 x 128 pixel grid and each grid pixel becomes 8 x 8.

Usage: python3 make_icon.py ../.claude-plugin/icon.png"""
import math
import struct
import sys
import zlib

from pixel import EDGE, NOTE, NOTE_PAL, MINI, mini_pal

N, SCALE = 128, 8


def hexc(c):
    return tuple(int(c[i:i + 2], 16) for i in (1, 3, 5))


img = [[(0, 0, 0)] * N for _ in range(N)]


def put(x, y, c):
    if 0 <= x < N and 0 <= y < N:
        img[y][x] = hexc(c) if isinstance(c, str) else c


def mix(a, b, t):
    return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))


# sky: the header's gradient in bands of 4 pixels
top, bottom = hexc("#0e0a20"), hexc("#1d1440")
for y in range(N):
    c = mix(top, bottom, (y // 4) / (N / 4 - 1))
    for x in range(N):
        img[y][x] = c

CX, CY = 64, 66
# glow behind the note, in steps
glow = hexc("#8b5cf6")
for y in range(N):
    for x in range(N):
        d = math.hypot(x - CX, y - CY) / 58
        if d < 1:
            img[y][x] = mix(img[y][x], glow, 0.30 * (1 - round(d * 5) / 5))

for x, y, c in ((14, 18, "#7d6fc9"), (108, 14, "#55479a"), (20, 104, "#55479a"), (112, 100, "#7d6fc9"),
                (98, 36, "#3d3170"), (30, 40, "#3d3170")):
    for dx, dy in ((0, -1), (-1, 0), (0, 0), (1, 0), (0, 1)):
        put(x + dx, y + dy, c)

RX, RY, TILT = 60, 21, -18


def rp(t):
    a = math.radians(TILT)
    x, y = RX * math.cos(t), RY * math.sin(t)
    return CX + x * math.cos(a) - y * math.sin(a), CY + x * math.sin(a) + y * math.cos(a)


def ring(front):
    pts = [rp(2 * math.pi * k / 720) for k in range(720) if (math.sin(2 * math.pi * k / 720) > 0) == front]
    # the front half gets a dark edge so it reads against the white page
    for r, c in (((2, "#2b1c52"), (1, "#c4b5fd")) if front else ((1, EDGE),)):
        for x, y in pts:
            for dx in range(-r, r + 1):
                for dy in range(-r, r + 1):
                    if abs(dx) + abs(dy) <= r + 1:
                        put(int(round(x)) + dx, int(round(y)) + dy, c)


def sprite(rows, pal, x0, y0, s):
    for j, row in enumerate(rows):
        for i, ch in enumerate(row):
            c = pal.get(ch)
            if c:
                for dx in range(s):
                    for dy in range(s):
                        put(x0 + i * s + dx, y0 + j * s + dy, c)


ring(False)
w, h = len(NOTE[0]) * 2, len(NOTE) * 2
sprite(NOTE, NOTE_PAL, CX - w // 2, CY - h // 2, 2)
ring(True)
for t, body in ((0.28 * math.pi, "#fdba74"), (0.82 * math.pi, "#a7f3d0")):
    x, y = rp(t)
    sprite(MINI, mini_pal(body), int(x) - 7, int(y) - 6, 1)
x, y = rp(1.22 * math.pi)
sprite(MINI, mini_pal("#93c5fd"), int(x) - 7, int(y) - 6, 1)


def save(path):
    raw = bytearray()
    for row in img:
        line = bytearray()
        for c in row:
            line += bytes(c) * SCALE
        for _ in range(SCALE):
            raw += b"\x00" + line

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xffffffff)

    side = N * SCALE
    png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", side, side, 8, 2, 0, 0, 0)) +
           chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)


save(sys.argv[1] if len(sys.argv) > 1 else "icon.png")
