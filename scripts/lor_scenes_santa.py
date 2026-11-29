#!/usr/bin/env python3
"""Rock-and-roll Santa scenes for a mega tree, recovered from the "Santa Claus Is Back In Town"
show (November 2026). They plug into lor_pixelart.py, so they render the same way as its
other scenes:

    python lor_pixelart.py render rock_santa --start 9 --end 41.9 --analysis song.analysis.json --out art/santa.gif
    python lor_pixelart.py render toy_sack --start 110 --end 135.4 --analysis song.analysis.json --hits 110.06,112.6 --burst 110.06 --out art/sack.gif

Drawn directly on the 16 x 75 tree buffer (column = strand, row 0 = top), like the other
lor_pixelart scenes, and resampled by --size. The write-up of the show these came from, with
what the director liked and what didn't read, is references/shows/santa_claus_is_back_in_town.md.
Reuse them as a starting point: recolour, re-time and combine them for the song in hand.
"""
import math

import numpy as np

import lor_pixelart as P
from lor_pixelart import add, disk, line, blank, W, H

RED = (255, 18, 10); WHITE = (255, 236, 205)   # warm white
SKIN = (255, 120, 70); CHEEK = (255, 70, 60); NOSE = (255, 40, 40)
FRAME = (255, 185, 30)                        # gold glasses frame
GLINT = (255, 255, 255)

def put(img, x, y, rgb, a=1.0):
    xi, yi = int(round(x)), int(round(y))
    if 0 <= xi < W and 0 <= yi < H:
        img[yi, xi] = np.array(rgb) * a

HAIR = (205, 205, 220)                        # silvery, so it stands apart from the warm beard

def rect(img, x0, y0, x1, y1, rgb, a=1.0):
    for y in range(int(y0), int(y1) + 1):
        for x in range(int(x0), int(x1) + 1):
            add(img, x, y, rgb, a)

def santa_face(img, dy=0, glint=None, glasses_drop=0.0, eyes="ahead", wink=False,
               hair_swing=0.0, pom=0.0, lens=(0, 0, 0), a=1.0, hat_lift=0.0, hat_only=False, glasses_only=False):
    """Santa with long hair, gold-rimmed sunglasses and a big beard. dy: head-bob rows.
    glint: 0..1 shine sweeping across the lenses. glasses_drop: rows the glasses slide down.
    hair_swing: -1..1 hair flying sideways (head-banging). pom: pom-pom swing. lens: lens tint."""
    o = int(round(dy))
    h = o - int(round(hat_lift))
    if glasses_only:
        gy = 35 + o
        for x0, x1 in ((2, 7), (8, 13)):
            for y in range(gy, gy + 6):
                for x in range(x0, x1 + 1):
                    if (y in (gy, gy + 5) or x in (x0, x1)):
                        add(img, x, y, FRAME, a)
                    else:
                        add(img, x, y, lens, a)
        return
    for y in range(13, 29):                      # hat, leaning right
        f = (y - 13) / 15
        half = 0.8 + f * 6.8
        cx = 10.5 - f * 3
        for x in range(16):
            if abs(x - cx) <= half:
                add(img, x, y + h, RED, a)
    disk(img, 12.5 + pom * 1.6, 12 + h, 1.5, WHITE, a, aspect=1.8)
    rect(img, 1, 29 + h, 14, 32 + h, WHITE, a)  # brim
    if hat_only:
        return
    for y in range(33, 64):                      # long hair down both sides
        f = (y - 33) / 30
        sw = hair_swing * (0.5 + f) * 1.6
        for x in (0, 1):
            add(img, x + sw, y + o, HAIR, a * (0.9 - 0.3 * f))
        for x in (14, 15):
            add(img, x + sw, y + o, HAIR, a * (0.9 - 0.3 * f))
    rect(img, 2, 33 + o, 13, 46 + o, SKIN, a)    # face
    gy = 35 + o + int(round(glasses_drop))       # sunglasses: gold rims, dark lenses
    for x0, x1 in ((2, 7), (8, 13)):
        for y in range(gy, gy + 6):
            for x in range(x0, x1 + 1):
                if 0 <= y < H:
                    rim = y in (gy, gy + 5) or x in (x0, x1)
                    img[y, x] = np.array(FRAME) * a if rim else np.array(lens) * a
        if glint is not None:
            gx = x0 + 1 + glint * (x1 - x0 + 2) - 1
            for k in range(4):
                add(img, gx - k * 0.5, gy + 1 + k, GLINT, a)
    if glasses_drop >= 3:                        # eyes peek over the glasses
        for cx in (5, 10):
            if wink and cx == 10:
                [put(img, cx + k, 36 + o, (90, 30, 5), a) for k in (-1, 0, 1)]
            else:
                sh = {"left": -1, "right": 1}.get(eyes, 0)
                put(img, cx + sh - 1, 35 + o, WHITE, a); put(img, cx + sh, 35 + o, WHITE, a)
                put(img, cx + sh, 36 + o, (30, 90, 255), a); put(img, cx + sh, 37 + o, (30, 90, 255), a)
    rect(img, 7, 41 + o + max(0, int(glasses_drop) - 2), 8, 44 + o, NOSE, a)
    add(img, 3, 43 + o, CHEEK, a); add(img, 12, 43 + o, CHEEK, a)
    for y in range(45, 49):                      # moustache
        for x in range(1, 15):
            if not (y == 45 and x in (7, 8)):
                add(img, x, y + o, WHITE, a)
    for y in range(49, 75):                      # beard
        f = (y - 49) / 25
        half = 5.0 - f * 2.8
        for x in range(16):
            if abs(x - 7.5) <= half:
                add(img, x, y + o, WHITE, a * (1.0 - 0.2 * f))
    for x in range(6, 10):                       # grin
        put(img, x, 50 + o, (230, 15, 10), a)
    put(img, 5, 49 + o, (230, 15, 10), a); put(img, 10, 49 + o, (230, 15, 10), a)


GTR = (255, 20, 10); NECK = (200, 90, 20); STR = (255, 200, 60)

def guitar_diag(img, shake=0.0, notes=(), spark=0.0, ang=-38, a=1.0, cx=6.5, cy=56):
    """Electric guitar slung diagonally: body lower-left, neck up to the right.
    Drawn in 'physical' units (1 column = 2.2 rows) then rotated, so the shape survives the cone."""
    RIM = (255, 200, 140)
    th = math.radians(ang)
    ct, st = math.cos(th), math.sin(th)
    def local(x, y):          # tree pixel -> guitar space (u along the neck, v across), in rows
        px, py = (x - cx) * 2.2, (y - cy)
        return px * ct - py * st, px * st + py * ct
    for y in range(H):
        for x in range(W):
            u, v = local(x, y)   # u: + toward the headstock (up-right)
            # body: lower bout at u=-7, upper bout at u=+3, waist between; double cutaway horns
            lb = (u + 6) ** 2 / 8.5 ** 2 + v ** 2 / 9.5 ** 2
            ub = (u - 3.5) ** 2 / 6 ** 2 + v ** 2 / 7.5 ** 2
            body = min(lb, ub)
            if body <= 1:
                add(img, x, y, RIM if body > 0.6 else GTR, a)
                if abs(u + 2) < 1.2 and abs(v) < 4: put(img, x, y, WHITE, a * 0.8)    # pickup
                if abs(u + 8) < 1.0 and abs(v) < 3: put(img, x, y, STR, a)             # bridge
            elif 7 < u < 38 and abs(v) < 2.0:
                add(img, x, y, NECK, a)
                if int(u) % 5 == 0: put(img, x, y, (230, 230, 230), a * 0.7)
            elif 38 <= u < 45 and abs(v) < 2.8:
                add(img, x, y, GTR, a)
    # strings from the bridge to the headstock
    for s in (-0.8, 0.8):
        for k in range(160):
            u = -8 + 46 * k / 159
            w = shake * 1.6 * math.sin(k / 159 * math.pi * 5 + shake * 9) * math.sin(k / 159 * math.pi)
            v = s + w
            px, py = u * ct + v * st, -u * st + v * ct
            x, y = cx + px / 2.2, cy + py
            add(img, x, y, STR, a * 0.8)
            if spark > 0: add(img, x, y, (255, 255, 255), a * spark)
    for nx, ny, rgb, al in notes:
        disk(img, nx, ny, 0.9, rgb, al, aspect=1.5)
        for k in range(5):
            add(img, nx + 1, ny - k, rgb, al)
        add(img, nx + 2, ny - 4, rgb, al); add(img, nx + 2, ny - 3, rgb, al * 0.7)


NOTE_COLS = [(0, 220, 40), (255, 236, 205), (255, 20, 10)]

def candy_cane(img, x, y, a):
    for k in range(12):
        c = (255, 20, 10) if (k // 2) % 2 == 0 else WHITE
        add(img, x, y + k, c, a); add(img, x + 1, y + k, c, a)
    for dx, dy, c in ((2, -1, WHITE), (3, -1, (255, 20, 10)), (3, 0, (255, 20, 10)), (4, 1, WHITE), (4, 2, (255, 20, 10)), (4, 3, WHITE)):
        add(img, x + dx, y + dy, c, a)

def present_box(img, x, y, a):
    rect(img, x - 2, y, x + 2, y + 8, (0, 210, 40), a)
    for k in range(9): add(img, x, y + k, (255, 20, 10), a)
    for dx in range(-2, 3): add(img, x + dx, y + 4, (255, 20, 10), a)
    for dx, dy in ((-1, -1), (-2, -2), (1, -1), (2, -2)): add(img, x + dx, y + dy, (255, 185, 30), a)

def star(img, x, y, a):
    for k in range(-4, 5): add(img, x, y + k, (255, 185, 30), a)
    for k in (-1, 1): add(img, x + k, y, (255, 185, 30), a); add(img, x + k, y - 1, (255, 185, 30), a); add(img, x + k, y + 1, (255, 185, 30), a)
    add(img, x + 2, y, (255, 185, 30), a); add(img, x - 2, y, (255, 185, 30), a)
    add(img, x, y, (255, 255, 220), a)

def ornament(img, x, y, a):
    disk(img, x, y, 2.0, (255, 20, 10), a, aspect=2.0); add(img, x, y - 5, (255, 185, 30), a); add(img, x - 1, y - 2, WHITE, a)

TOYS = [candy_cane, present_box, star, ornament]

def sack(img, ph, a=1.0, burst=0.0):
    sq = max(0, 1 - ph * 2.5)
    cy = 62 + sq * 1.5
    for y in range(45, 75):
        for x in range(16):
            v = ((x - 7.5) / (5.6 + sq * 0.5)) ** 2 + ((y - cy) / (11 - sq * 1.5)) ** 2
            if v <= 1:
                add(img, x, y, (255, 110, 70) if v > 0.7 else (220, 12, 6), a)
    top = int(cy - 11 + sq * 1.5)
    for x in range(5, 11):                       # gold rope tie and gathered neck
        put(img, x, top + 1, (255, 185, 30), a)
    for dx in (-2, -1, 0, 1, 2):
        add(img, 7.5 + dx, top - 1 - (2 - abs(dx)) * 0.7, (220, 12, 6), a)
    if burst > 0:
        for k in range(16):
            ang = k / 16 * math.pi * 2
            r = (1 - burst) * 12 + 3
            add(img, 7.5 + math.cos(ang) * r / 2.0, top - 5 + math.sin(ang) * r, (255, 236, 205), burst)

def bells_strap(img, t, bi, ph, hit):
    sw = (1 if bi % 2 else -1) * math.cos(min(1.0, ph) * math.pi / 2)
    def strap_y(f): return 26 + 12 * math.sin(f * math.pi) + sw * 4 * (f - 0.5)
    for k in range(90):
        f = k / 89
        add(img, f * 15, strap_y(f), (200, 20, 10)); add(img, f * 15, strap_y(f) + 1, (200, 20, 10))
    for f in (0.2, 0.5, 0.8):
        x = f * 15 + sw * 1.0
        y = strap_y(f) + 8
        disk(img, x, y, 2.6, (255, 185, 30), 1.0, aspect=2.1)
        for dx in (-1, 0, 1): put(img, x + dx, y + 2, (70, 30, 0))     # slot
        put(img, x, y + 3, (70, 30, 0))
        add(img, x - 1, y - 3, (255, 255, 220)); add(img, x - 1, y - 2, (255, 255, 220))
        if hit > 0:
            disk(img, x, y, 3.2, (255, 255, 255), hit, aspect=2.1)
        if ph < 0.6:
            for ang in range(0, 360, 30):
                r = 3 + ph * 6
                add(img, x + math.cos(math.radians(ang)) * r / 2.1, y + math.sin(math.radians(ang)) * r * 1.2,
                    (255, 220, 150), 0.7 * (1 - ph / 0.6))

def rudolph(img, nose, a=1.0):
    BROWN = (150, 55, 8); TAN = (230, 120, 40); ANT = (255, 200, 140)
    for y in range(34, 70):
        f = (y - 34) / 35
        half = 5.2 - f * 2.2
        for x in range(16):
            if abs(x - 7.5) <= half:
                add(img, x, y, TAN if f > 0.62 else BROWN, a)
    for s in (-1, 1):
        for k in range(3): add(img, 7.5 + s * (5.6 + k * 0.6), 37 - k, BROWN, a)
        line(img, 7.5 + s * 2.5, 34, 7.5 + s * 5, 16, ANT, a)
        line(img, 7.5 + s * 4.1, 24, 7.5 + s * 7, 19, ANT, a)
        line(img, 7.5 + s * 4.7, 19, 7.5 + s * 3.0, 12, ANT, a)
        line(img, 7.5 + s * 3.4, 29, 7.5 + s * 1.3, 24, ANT, a)
    for x in (5, 10):
        put(img, x, 44, WHITE, a); put(img, x, 45, (10, 10, 10), a); put(img, x, 46, (10, 10, 10), a); put(img, x, 43, WHITE, a * 0.6)
    glow = 0.78 + 0.22 * nose
    if nose > 0.3:
        disk(img, 7.5, 62, 3.5 + nose * 3, (255, 25, 10), a * (nose - 0.3) * 0.5, aspect=1.9)
    disk(img, 7.5, 62, 2.6, (255, 0, 0), a * glow, aspect=1.9)
    for yy in range(57, 68):
        for xx in range(4, 12):
            if ((xx - 7.5) / 2.6) ** 2 + ((yy - 62) / (2.6 * 1.9)) ** 2 <= 1:
                img[yy, xx] = np.array((255, 0, 0)) * a * glow
    put(img, 6, 59, (255, 200, 180), a * glow)


KEYW = (255, 236, 205); PRESS = (255, 185, 30)
BLACK_AFTER = {0, 1, 3, 4, 5}          # within a 7-key octave: a black key after C, D, F, G, A

def piano(img, pressed=(), lid=1.0, a=1.0, flash=0.0):
    """A red upright-ish grand seen from the front: raised lid, body, a 16-key keyboard
    (one key per strand, black keys as short dark tops between them), gold legs."""
    RED_ = (220, 12, 6); RIM = (255, 110, 70)
    # raised lid: a slanted panel from the body's back edge up to the right
    for k in range(120):
        f = k / 119
        x = 1 + f * 13; y = 44 - f * 20 * lid
        for d in range(3):
            add(img, x, y + d, RIM if d == 0 else RED_, a)
    line(img, 9, 44, 9.5, 44 - 13 * lid, (255, 185, 30), a)       # lid prop stick
    rect(img, 0, 44, 15, 49, RED_, a)                                # body / cabinet
    for x in range(16): add(img, x, 44, RIM, a)
    # keyboard
    for x in range(16):
        on = x in pressed
        col = PRESS if on else KEYW
        for y in range(50, 63):
            add(img, x, y + (1 if on else 0), col, a)
        if flash > 0:
            for y in range(50, 63): add(img, x, y, (255, 255, 255), a * flash)
    for x in range(16):                                              # black keys: dark tops on alternate gaps
        if x % 7 in BLACK_AFTER and x < 15:
            for y in range(50, 56):
                put(img, x + (0 if x % 2 else 0), y, (25, 10, 5), a)
    rect(img, 0, 63, 15, 65, RED_, a)                                # key bed front
    for lx in (1, 14):                                               # legs
        for y in range(66, 75): add(img, lx, y, (255, 185, 30), a)
    for y in range(66, 72): add(img, 7.5, y, (255, 185, 30), a * 0.8)   # pedal lyre

BRICK = (200, 30, 10); MORTAR = (255, 200, 150)
CHIM_TOP = 44

def chimney(img, a=1.0):
    """Brick chimney standing at the bottom of the tree, with a snowy cap."""
    for y in range(CHIM_TOP + 3, 75):
        row = y - CHIM_TOP - 3
        for x in range(3, 13):
            mortar = row % 4 == 3 or ((x + (2 if (row // 4) % 2 else 0)) % 4 == 0 and row % 4 != 3)
            add(img, x, y, MORTAR if mortar else BRICK, a * (0.55 if mortar else 1.0))
    rect(img, 2, CHIM_TOP, 13, CHIM_TOP + 2, WHITE, a)               # snow cap / rim
    add(img, 1, CHIM_TOP + 1, WHITE, a * 0.7); add(img, 14, CHIM_TOP + 1, WHITE, a * 0.7)

def mini_santa(img, top, sway=0.0, a=1.0, clip=CHIM_TOP):
    """A small Santa (hat, shades, beard, red coat, arms up) whose head top is at row `top`.
    Everything at or below row `clip` is hidden: he is inside the chimney."""
    tmp = blank()
    cx = 7.5 + sway
    for y in range(0, 9):                                           # hat
        half = 0.6 + y * 0.55
        for x in range(16):
            if abs(x - (cx + 1.2 - y * 0.15)) <= half: add(tmp, x, top + y, RED, a)
    disk(tmp, cx + 3, top - 1, 1.0, WHITE, a, aspect=1.6)           # pom-pom
    rect(tmp, cx - 4, top + 9, cx + 4, top + 10, WHITE, a)          # brim
    rect(tmp, cx - 3, top + 11, cx + 3, top + 14, SKIN, a)          # face
    for x0 in (cx - 3, cx + 0.5):                                   # shades
        for x in range(int(round(x0)), int(round(x0)) + 3):
            put(tmp, x, top + 12, FRAME, a); put(tmp, x, top + 13, (0, 0, 0), a)
    for y in range(top + 15, top + 21):                             # beard
        half = 3.6 - (y - top - 15) * 0.45
        for x in range(16):
            if abs(x - cx) <= half: add(tmp, x, y, WHITE, a)
    for y in range(top + 19, top + 34):                             # red coat with a belt
        for x in range(16):
            if abs(x - cx) <= 4.6: add(tmp, x, y, RED, a)
    rect(tmp, cx - 4.6, top + 26, cx + 4.6, top + 27, (20, 10, 5), a)
    put(tmp, cx, top + 26, (255, 185, 30), a); put(tmp, cx, top + 27, (255, 185, 30), a)
    for s in (-1, 1):                                               # arms up, white mittens
        line(tmp, cx + s * 4.6, top + 22, cx + s * 6.5, top + 14, RED, a)
        add(tmp, cx + s * 6.6, top + 13, WHITE, a); add(tmp, cx + s * 6.6, top + 12, WHITE, a)
    if clip is not None:
        tmp[max(0, int(clip)):, :] = 0
    np.maximum(img, tmp, out=img)

# ----------------------------------------------------------------------------- timing (from lor_pixelart's song grid)
FPS = 20


def frames(start, end):
    return [start + i / FPS for i in range(int(round((end - start) * FPS)))]


def last_before(ts, t):
    """(time, index) of the latest mark at or before t, or (None, -1)."""
    best, bi = None, -1
    for i, x in enumerate(ts):
        if x <= t + 1e-6:
            best, bi = x, i
        else:
            break
    return best, bi


def env(t, marks, decay=0.35):
    """1 at a mark, decaying to 0 after `decay` seconds."""
    m, _ = last_before(marks, t)
    if m is None:
        return 0.0
    return max(0.0, 1 - (t - m) / decay)


def beat_at(t):
    """(beat index, phase 0..1 to the next beat), from the song's real beat spacing."""
    b, bi = last_before(P.BEATS, t)
    if b is None:
        return -1, 1.0
    nxt = P.BEATS[bi + 1] if bi + 1 < len(P.BEATS) else b + (b - P.BEATS[bi - 1] if bi else 0.6)
    return bi, min(1.0, (t - b) / max(1e-3, nxt - b))


def bar_index(t):
    return last_before(P.BARS, t)[1]


def eighths():
    B = P.BEATS
    return [B[i] + (B[i + 1] - B[i]) * j / 2 for i in range(len(B) - 1) for j in range(2)]


def sixteenths():
    B = P.BEATS
    return [B[i] + (B[i + 1] - B[i]) * j / 4 for i in range(len(B) - 1) for j in range(4)]


def save(fr, path):
    P.save(fr, path, int(1000 / FPS))


def fade_in(t, t0, d):
    return max(0.0, min(1.0, (t - t0) / d))


def fade_out(t, t1, d):
    return max(0.0, min(1.0, (t1 - t) / d))


def draw_note(img, nx, ny, rgb, al):
    disk(img, nx, ny, 0.9, rgb, al, aspect=1.5)
    for k in range(5):
        add(img, nx + 1, ny - k, rgb, al)
    add(img, nx + 2, ny - 4, rgb, al)
    add(img, nx + 2, ny - 3, rgb, al * 0.7)


# ----------------------------------------------------------------------------- scenes
def sc_spotlight(start, end, path):
    """Dark tree; a warm-white beam sweeps across, settles in the middle, Santa's hat appears in it."""
    out = []
    settle = end - 1.9
    for t in frames(start, end):
        img = blank()
        img[:, :] = np.array((2, 3, 12))               # faint night
        if t < settle:
            f = (t - start) / max(1e-3, settle - start)
            pos = 7.5 + 9.5 * math.sin(f * math.pi * 2.5) * (1 - f * 0.6)
        else:
            pos = 7.5
        for x in range(W):
            d = min(abs(x - pos), abs(x - pos - W), abs(x - pos + W))
            b = max(0.0, 1 - d / 2.3)
            if b > 0:
                for y in range(8, H):
                    add(img, x, y, (255, 200, 130), 0.18 + 0.32 * b * b * (0.6 + 0.4 * y / H))
        if t >= settle - 0.3:
            santa_face(img, hat_only=True, a=fade_in(t, settle - 0.3, 1.2))
        out.append(img)
    save(out, path)


def sc_santa_bob(start, end, path, hits=(), bang=False, a_scale=1.0):
    """Santa grooving: head bobs on each beat (or head-bangs with flying hair), the lens tint swaps
    red/green on each bar, and a shine sweeps across the shades on each hit."""
    out = []
    for t in frames(start, end):
        img = blank()
        bi, ph = beat_at(t)
        lens = (60, 0, 0) if bar_index(t) % 2 == 0 else (0, 55, 0)
        g = env(t, list(hits), 0.45)
        glint = (1 - g) if g > 0 else None
        if bang:
            hs = (1 if bi % 2 else -1) * (1 - ph)
            santa_face(img, dy=3 * max(0, 1 - ph * 2.2), hair_swing=hs, pom=-hs, glint=glint, lens=lens, a=a_scale)
        else:
            santa_face(img, dy=1.4 * max(0, 1 - ph * 2.5), pom=(1 if bi % 2 else -1) * (1 - ph), glint=glint,
                       lens=lens, a=a_scale)
        out.append(img)
    save(out, path)


def sc_breakdown(start, end, path, a=0.6):
    """Santa at 60%: slides his shades down, looks left, right, winks, pushes them back up."""
    out = []
    T = end - start
    for t in frames(start, end):
        img = blank()
        f = (t - start) / T
        drop, eyes, wink = 0.0, "ahead", False
        if f < 0.18:
            drop = 0
        elif f < 0.3:
            drop = 4 * (f - 0.18) / 0.12
        elif f < 0.92:
            drop = 4
        else:
            drop = 4 * (1 - (f - 0.92) / 0.08)
        if 0.36 <= f < 0.52:
            eyes = "left"
        elif 0.52 <= f < 0.68:
            eyes = "right"
        elif 0.76 <= f < 0.88:
            wink = True
        bi, ph = beat_at(t)
        santa_face(img, dy=0.6 * max(0, 1 - ph * 2), glasses_drop=drop, eyes=eyes, wink=wink,
                   pom=(1 if bi % 2 else -1) * (1 - ph) * 0.6, lens=(20, 0, 0), a=a)
        out.append(img)
    save(out, path)


def sc_hat_tip(start, end, path, tips, final):
    """Santa grooving slower; the hat lifts on each tip hit; on the final hit the shades flash,
    the rest fades and the shades glow out last."""
    out = []
    for t in frames(start, end):
        img = blank()
        bi, ph = beat_at(t)
        lift = 0.0
        for tp in tips:
            if tp - 0.15 <= t < tp + 1.2:
                lift = max(lift, 6 * min(1, (t - tp + 0.15) / 0.2) * min(1, (tp + 1.2 - t) / 0.4))
        if t >= final - 0.6:
            lift = max(lift, 6 * min(1, (t - final + 0.6) / 0.25))
        lens = (60, 0, 0) if bar_index(t) % 2 == 0 else (0, 55, 0)
        if t < final:
            santa_face(img, dy=1.2 * max(0, 1 - ph * 2.5), hat_lift=lift, pom=(1 if bi % 2 else -1) * (1 - ph),
                       lens=lens, glint=(t - final + 0.6) / 0.6 if t > final - 0.6 else None)
        else:
            body = fade_out(t, final + 0.35, 0.35)
            if body > 0:
                santa_face(img, hat_lift=lift, lens=(255, 255, 255), a=body)
            g = max(0.0, 1 - (t - final) / max(0.1, end - final))
            santa_face(img, glasses_only=True, lens=(255, 255, 255), a=g)
        out.append(img)
    save(out, path)


def sc_bells(start, end, path, hits=()):
    """A red strap of gold sleigh bells swinging and ringing on every beat, flashing on the hits."""
    out = []
    for t in frames(start, end):
        img = blank()
        bi, ph = beat_at(t)
        bells_strap(img, t, bi, ph, env(t, list(hits), 0.3))
        out.append(img)
    save(out, path)


def sc_guitar(start, end, path, hits=()):
    """The guitar slung diagonally: strings shake on each beat, notes float off on the bars, sparks on hits."""
    out = []
    notes = []
    bars = [x for x in P.BARS if start - 0.01 <= x < end]
    for i, x in enumerate(bars):
        half_bar = (bars[i + 1] - x) / 2 if i + 1 < len(bars) else 0.63
        notes.append((x, 3 + (i * 5) % 9, NOTE_COLS[i % 3]))
        notes.append((x + half_bar / 2, 9 + (i * 3) % 5, NOTE_COLS[(i + 1) % 3]))
    for t in frames(start, end):
        img = blank()
        live = []
        for born, x0, col in notes:
            age = t - born
            if 0 <= age < 2.4:
                live.append((x0 + math.sin(age * 3) * 1.2, 44 - age * 14, col, min(1, 2.4 - age) * min(1, age * 6)))
        guitar_diag(img, ang=60, cx=6.2, cy=57, shake=env(t, P.BEATS, 0.45), spark=env(t, list(hits), 0.35), notes=live)
        out.append(img)
    save(out, path)


def sc_sack(start, end, path, pops, big=None):
    """Santa's sack bouncing on the beat; on each pop two toys (candy canes, presents, stars,
    ornaments) shoot up the tree and fall back; `big` flashes the whole tree."""
    out = []
    toys = []
    xs = (3.5, 11.5, 6.5, 9.5, 2.5, 12.5, 7.5)
    for i, t0 in enumerate(pops):
        toys.append((t0, xs[i % len(xs)], TOYS[i % 4], 1 if xs[i % len(xs)] < 7.5 else -1))
        toys.append((t0 + 0.08, xs[(i + 3) % len(xs)], TOYS[(i + 2) % 4], 1 if xs[(i + 3) % len(xs)] < 7.5 else -1))
    for t in frames(start, end):
        img = blank()
        bi, ph = beat_at(t)
        sack(img, ph, 1.0, env(t, list(pops), 0.4))
        for t0, x0, fn, side in toys:
            age = t - t0
            if 0 <= age < 1.9:
                fn(img, x0 + side * age * 1.2, 46 - 70 * age + 38 * age * age, min(1.0, (1.9 - age) * 2.5))
        if big is not None:
            g = env(t, [big], 0.6)
            if g > 0:
                img[:, :] = np.maximum(img, np.array((255, 236, 205)) * g * 0.8)
        out.append(img)
    save(out, path)


def sc_rudolph(start, end, path, flare):
    """Rudolph's nose pulses on the beats, then eighths, then sixteenths, and flares at `flare`."""
    out = []
    b8, b16 = eighths(), sixteenths()
    for t in frames(start, end):
        img = blank()
        f = (t - start) / (end - start)
        marks = P.BEATS if f < 0.5 else (b8 if t < end - 2.5 else b16)
        rudolph(img, env(t, marks, 0.25 if f < 0.5 else 0.15))
        if t > flare - 0.4:
            disk(img, 7.5, 64, 2 + 12 * fade_in(t, flare - 0.4, 0.4), (255, 20, 0), 0.9, aspect=2.0)
        out.append(img)
    save(out, path)


def sc_chimney(start, end, path, gone):
    """Santa squeezes down the chimney a little on every beat, wiggling faster (eighths, then
    sixteenths) as the music builds, and drops out of sight with a puff of soot and sparkles on `gone`."""
    out = []
    b8, b16 = eighths(), sixteenths()
    beats = [b for b in P.BEATS if start <= b < gone]
    n = len(beats)
    top0, top1 = 14, CHIM_TOP + 1
    for t in frames(start, end):
        img = blank()
        img[:, :] = np.array((2, 3, 12))
        for sx, sy in ((2, 8), (13, 14), (5, 22), (11, 4), (1, 30), (14, 34)):
            add(img, sx, sy, (255, 236, 205), 0.35 + 0.3 * math.sin(t * 3 + sx))
        _, bi = last_before(beats, t)
        if t < gone:
            f = (bi + 1 + min(1.0, 1 - env(t, beats, 0.25))) / max(1, n)
            drop = top0 + (top1 - top0 - 6) * min(1.0, max(0.0, f)) ** 1.3
            fast = b16 if t > gone - 2.6 else (b8 if t > start + (gone - start) * 0.5 else P.BEATS)
            sway = (1 if last_before(fast, t)[1] % 2 else -1) * env(t, fast, 0.12) * 0.8
            mini_santa(img, int(round(drop)), sway=sway)
        else:
            g = max(0.0, 1 - (t - gone) / 0.9)
            for k2 in range(18):
                ang = k2 / 18 * math.pi * 2
                r = (1 - g) * 14 + 2
                add(img, 7.5 + math.cos(ang) * r / 2.0, CHIM_TOP - 3 + math.sin(ang) * r * 0.9,
                    (255, 236, 205) if k2 % 2 else (255, 185, 30), g)
            disk(img, 7.5, CHIM_TOP - 4, 2 + (1 - g) * 3, (120, 120, 130), g * 0.7, aspect=1.8)
        chimney(img)
        out.append(img)
    save(out, path)


def sc_piano(start, end, path, glisses, flash_at=(), big=None):
    """Santa's piano solo: keys pressed in rocking runs on the eighths (left hand on the beat,
    right hand running up and down), a glissando across all keys on each stop-hit (direction
    given, to match a sweep across the house), notes popping out of the lid on the bars."""
    out = []
    b8 = [x for x in eighths() if start - 1 <= x < end + 1]
    bars = [x for x in P.BARS if start - 0.01 <= x < end]
    notes = []
    for i, x in enumerate(bars):
        half_bar = (bars[i + 1] - x) / 2 if i + 1 < len(bars) else 1.27
        notes.append((x, 4 + (i * 5) % 8, NOTE_COLS[i % 3]))
        notes.append((x + half_bar, 9 + (i * 3) % 5, NOTE_COLS[(i + 1) % 3]))
    RUN = [8, 10, 12, 14, 12, 10, 9, 11, 13, 15, 13, 11]
    for t in frames(start, end):
        img = blank()
        pressed = set()
        m, i8 = last_before(b8, t)
        if m is not None and t - m < 0.2:
            pressed.add(RUN[i8 % len(RUN)])
            if i8 % 2 == 0:
                pressed.update({1 + (i8 // 2) % 2 * 2, 4 + (i8 // 2) % 2 * 2})
        for g0, way in glisses:
            age = t - g0
            if 0 <= age < 0.55:
                head = age / 0.5 * 18
                for x in range(16):
                    pos = x if way == "lr" else 15 - x
                    if head - 4 <= pos <= head:
                        pressed.add(x)
        fl = env(t, list(flash_at), 0.4) if flash_at else 0
        if big is not None:
            fl = max(fl, env(t, [big], 0.6))
        piano(img, pressed=pressed, flash=fl)
        for born, x0, col in notes:
            age = t - born
            if 0 <= age < 2.2:
                draw_note(img, x0 + math.sin(age * 3) * 1.2, 30 - age * 12, col, min(1, 2.2 - age) * min(1, age * 6))
        out.append(img)
    save(out, path)


# ----------------------------------------------------------------------------- registered with lor_pixelart
def _bars_in(a):
    return [b for b in P.BARS if a.start + 0.3 <= b < a.end]


SCENES = {
    "spotlight": ("A warm-white spotlight searches the dark tree and lands on Santa's hat 1.9 s before --end "
                  "(make --end the band's entrance).",
                  lambda a: sc_spotlight(a.start, a.end, a.out)),
    "rock_santa": ("Rock-and-roll Santa (long silver hair, gold shades): head bobs on the beat, lens tint swaps "
                   "red/green each bar, a shine crosses the shades on --hits.",
                   lambda a: sc_santa_bob(a.start, a.end, a.out, hits=P.HITS)),
    "rock_santa_bang": ("Rock Santa head-banging, hair flying on every beat (the biggest sections).",
                        lambda a: sc_santa_bob(a.start, a.end, a.out, hits=P.HITS, bang=True)),
    "santa_wink": ("Breakdown Santa at 60 %: slides his shades down, looks left, looks right, winks, pushes "
                   "them back up.", lambda a: sc_breakdown(a.start, a.end, a.out)),
    "santa_hat_tip": ("Ending: Santa tips his hat on each --hits time; on --burst (else 0.5 s before the end) the "
                      "shades flash white and glow out last.",
                      lambda a: sc_hat_tip(a.start, a.end, a.out, tips=P.HITS, final=a.burst or a.end - 0.5)),
    "sleigh_bells": ("A strap of gold sleigh bells swinging and ringing on every beat, flashing on --hits.",
                     lambda a: sc_bells(a.start, a.end, a.out, hits=P.HITS)),
    "rock_guitar": ("A red electric guitar slung diagonally (the shape that reads on a cone): strings shake on the "
                    "beat, notes float off on the bars, sparks on --hits.",
                    lambda a: sc_guitar(a.start, a.end, a.out, hits=P.HITS)),
    "piano": ("Santa's red piano: rocking key runs on the eighths, a glissando across the keyboard on each --hits "
              "time (alternating direction), notes from the lid on the bars, a flash on --burst.",
              lambda a: sc_piano(a.start, a.end, a.out, [(t, "lr" if i % 2 == 0 else "rl") for i, t in enumerate(P.HITS)],
                                 big=a.burst)),
    "toy_sack": ("Santa's sack bouncing on the beat, launching toys up the tree on each --hits time (else each bar); "
                 "--burst flashes the whole tree as it bursts open.",
                 lambda a: sc_sack(a.start, a.end, a.out, P.HITS or _bars_in(a), big=a.burst)),
    "chimney": ("A little Santa in shades squeezes down a brick chimney a bit on every beat, wiggling faster, and "
                "drops out of sight with a puff of soot on --burst (else 0.6 s before the end).",
                lambda a: sc_chimney(a.start, a.end, a.out, gone=a.burst or a.end - 0.6)),
    "rudolph": ("Rudolph's face: the nose pulses on the beats, then eighths, then sixteenths, and flares on --burst "
                "(else at the end). Builds into a big hit.",
                lambda a: sc_rudolph(a.start, a.end, a.out, flare=a.burst or a.end)),
}
NEEDS_BEATS = set(SCENES) - {"spotlight"}
