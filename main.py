#!/usr/bin/env python3
"""One Egg, One Legendary Breakfast.

Draws a warm, appetising top-down photograph-style plate — a golden
sunny-side-up egg with a glossy amber yolk on buttered toast, herbs,
steam, on a ceramic plate on a wooden table — and writes it to
/output/entry.png (1024x1024 PNG).

Pure Python 3 stdlib only: the PNG encoder is written by hand with
zlib + struct. No network, no randomness, no time: two runs produce
byte-identical output.
"""

import math
import os
import struct
import zlib

W = H = 1024

# ---------------------------------------------------------------- buffer

buf = bytearray(W * H * 3)


def clamp(v, lo=0, hi=255):
    return lo if v < lo else hi if v > hi else v


def set_px(x, y, r, g, b):
    if 0 <= x < W and 0 <= y < H:
        i = (y * W + x) * 3
        buf[i] = r
        buf[i + 1] = g
        buf[i + 2] = b


def get_px(x, y):
    i = (y * W + x) * 3
    return buf[i], buf[i + 1], buf[i + 2]


def blend_px(x, y, r, g, b, a):
    """Blend colour (r,g,b) over pixel (x,y) with alpha a in [0,1]."""
    if not (0 <= x < W and 0 <= y < H) or a <= 0:
        return
    if a >= 1:
        set_px(x, y, r, g, b)
        return
    i = (y * W + x) * 3
    buf[i] = clamp(int(buf[i] * (1 - a) + r * a))
    buf[i + 1] = clamp(int(buf[i + 1] * (1 - a) + g * a))
    buf[i + 2] = clamp(int(buf[i + 2] * (1 - a) + b * a))


def ihash(x, y):
    """Deterministic integer hash -> 0..255."""
    n = (x * 374761393 + y * 668265263) & 0xFFFFFFFF
    n = (n ^ (n >> 13)) * 1274126177 & 0xFFFFFFFF
    return (n ^ (n >> 16)) & 0xFF


# sine lookup table (avoids a math.sin per pixel in the background pass)
_SIN_N = 4096
_SIN = [math.sin(2.0 * math.pi * i / _SIN_N) for i in range(_SIN_N)]


def sin_lut(phase):
    return _SIN[int(phase * _SIN_N / (2.0 * math.pi)) % _SIN_N]


# ---------------------------------------------------------------- background: wooden table

def draw_background():
    # vertical planks, warm browns, slightly different tone per plank
    plank_w = 146
    plank_base = []
    for x in range(W):
        p = x // plank_w
        t = ihash(p, 7) / 255.0  # 0..1 per plank
        r = int(118 + 26 * t)
        g = int(74 + 16 * t)
        b = int(40 + 10 * t)
        plank_base.append((r, g, b))
    # per-column grain phase
    phase_col = []
    for x in range(W):
        p = x // plank_w
        phase_col.append(p * 2.1 + 0.6 * math.sin(x * 0.011 + p))
    # plank seams (dark vertical lines)
    seam = [False] * W
    for x in range(W):
        if x % plank_w < 2:
            seam[x] = True

    for y in range(W):
        dy = y - 150
        dyc = y - 512
        rowbase = y * W * 3
        gy = y * 0.045
        for x in range(W):
            dx = x - 300
            r2 = dx * dx + dy * dy
            # warm morning light from the top-left
            light = 1.16 - 0.34 * min(1.0, r2 * (1.0 / 810000.0))
            # gentle vignette
            dxc = x - 512
            r2c = dxc * dxc + dyc * dyc
            vig = 1.0 - 0.17 * min(1.0, r2c * (1.0 / 524288.0))
            grain = 0.93 + 0.07 * sin_lut(gy + phase_col[x])
            f = light * vig * grain
            pr, pg, pb = plank_base[x]
            i = rowbase + x * 3
            if seam[x]:
                buf[i] = clamp(int(pr * f * 0.55))
                buf[i + 1] = clamp(int(pg * f * 0.55))
                buf[i + 2] = clamp(int(pb * f * 0.55))
            else:
                h = ihash(x, y)
                if h < 5:  # sparse dark grain speckle
                    f *= 0.82
                elif h > 250:  # sparse light speckle
                    f *= 1.10
                buf[i] = clamp(int(pr * f))
                buf[i + 1] = clamp(int(pg * f))
                buf[i + 2] = clamp(int(pb * f))


# ---------------------------------------------------------------- shapes

def fill_ellipse(cx, cy, rx, ry, color, alpha=1.0):
    r, g, b = color
    for y in range(max(0, cy - ry), min(H, cy + ry + 1)):
        dy = (y - cy) / ry
        dx = math.sqrt(max(0.0, 1.0 - dy * dy))
        x0 = max(0, int(cx - dx * rx))
        x1 = min(W - 1, int(cx + dx * rx))
        if alpha >= 1.0:
            i = (y * W + x0) * 3
            n = x1 - x0 + 1
            buf[i:i + n * 3] = bytes((r, g, b)) * n
        else:
            for x in range(x0, x1 + 1):
                blend_px(x, y, r, g, b, alpha)


def fill_circle(cx, cy, rad, color, alpha=1.0):
    fill_ellipse(cx, cy, rad, rad, color, alpha)


def disc_shade(cx, cy, rad, inner, outer):
    """Radial shade over a filled disc: inner colour at centre, outer at rim."""
    for y in range(max(0, cy - rad), min(H, cy + rad + 1)):
        dy = y - cy
        for x in range(max(0, cx - rad), min(W, cx + rad + 1)):
            dx = x - cx
            d = math.sqrt(dx * dx + dy * dy)
            if d <= rad:
                t = d / rad
                r = int(inner[0] + (outer[0] - inner[0]) * t)
                g = int(inner[1] + (outer[1] - inner[1]) * t)
                b = int(inner[2] + (outer[2] - inner[2]) * t)
                set_px(x, y, r, g, b)


def ring(cx, cy, r0, r1, color, alpha=1.0):
    r, g, b = color
    for y in range(max(0, cy - r1), min(H, cy + r1 + 1)):
        dy = y - cy
        for x in range(max(0, cx - r1), min(W, cx + r1 + 1)):
            dx = x - cx
            d = math.sqrt(dx * dx + dy * dy)
            if r0 <= d <= r1:
                blend_px(x, y, r, g, b, alpha)


# ---------------------------------------------------------------- plate

def draw_plate():
    cx, cy, R = 512, 470, 382
    # soft drop shadow
    fill_ellipse(cx + 6, cy + 20, R + 6, R - 6, (30, 16, 8), alpha=0.28)
    # ceramic body: warm cream, slightly darker toward the rim
    disc_shade(cx, cy, R, (253, 247, 235), (232, 222, 200))
    # rim ring
    ring(cx, cy, R - 26, R - 4, (214, 200, 172), alpha=0.9)
    ring(cx, cy, R - 4, R, (176, 158, 126), alpha=0.9)
    # faint inner ring
    ring(cx, cy, R - 46, R - 44, (226, 214, 190), alpha=0.7)
    # morning-light sheen on the upper-left rim
    for a in range(150, 235):
        t = math.radians(a)
        x = int(cx + math.cos(t) * (R - 15))
        y = int(cy + math.sin(t) * (R - 15))
        for k in range(-4, 5):
            blend_px(x + k, y, 255, 252, 244, 0.25)
            blend_px(x, y + k, 255, 252, 244, 0.18)


# ---------------------------------------------------------------- toast

def draw_toast():
    cx, cy = 512, 478
    hw, hh, rad = 284, 226, 46
    ang = math.radians(-7)
    ca, sa = math.cos(ang), math.sin(ang)
    # soft shadow on the plate
    for y in range(cy - hh - 30, cy + hh + 40):
        for x in range(cx - hw - 30, cx + hw + 40):
            u = ca * (x - cx) + sa * (y - cy - 10)
            v = -sa * (x - cx) + ca * (y - cy - 10)
            qx = abs(u) - (hw - rad)
            qy = abs(v) - (hh - rad)
            d = math.hypot(max(qx, 0), max(qy, 0)) + min(max(qx, qy), 0) - rad
            if d <= 0:
                blend_px(x, y, 90, 70, 45, 0.10)
    # toast body
    for y in range(cy - hh - 20, cy + hh + 21):
        for x in range(cx - hw - 20, cx + hw + 21):
            u = ca * (x - cx) + sa * (y - cy)
            v = -sa * (x - cx) + ca * (y - cy)
            qx = abs(u) - (hw - rad)
            qy = abs(v) - (hh - rad)
            d = math.hypot(max(qx, 0), max(qy, 0)) + min(max(qx, qy), 0) - rad
            if d > 0:
                continue
            h = ihash(x, y)
            if d > -20:
                # crust: deep golden brown
                r, g, b = 168, 110, 46
                if h < 40:
                    r, g, b = 150, 96, 38
            else:
                # crumb: warm golden, lightly toasted
                r, g, b = 238, 196, 122
                if h < 14:
                    r, g, b = 218, 172, 96
                elif h > 244:
                    r, g, b = 246, 210, 142
            # toasting blotches near the middle
            if abs(u) < 150 and abs(v) < 110 and ihash(x // 6, y // 6) < 22:
                r, g, b = int(r * 0.88), int(g * 0.82), int(b * 0.75)
            set_px(x, y, r, g, b)
    # melted butter patch (bottom-right corner of the toast, in the open)
    bx, by = cx + 196, cy + 148
    fill_ellipse(bx, by, 54, 32, (250, 214, 92), alpha=0.95)
    fill_ellipse(bx - 8, by - 6, 30, 15, (255, 232, 140), alpha=0.9)
    fill_ellipse(bx - 14, by - 9, 16, 7, (255, 246, 190), alpha=0.85)
    # soft butter sheen swept across the toast
    for y in range(cy - hh, cy + hh):
        for x in range(cx - hw, cx + hw):
            u = ca * (x - cx) + sa * (y - cy)
            v = -sa * (x - cx) + ca * (y - cy)
            if abs(v - (u * 0.35 + 40)) < 26 and abs(u) < hw - 30 and abs(v) < hh - 30:
                blend_px(x, y, 255, 226, 130, 0.10)


# ---------------------------------------------------------------- egg

def draw_egg():
    cx, cy = 512, 462
    # soft shadow of the white on the toast
    fill_ellipse(cx + 8, cy + 14, 208, 178, (120, 85, 40), alpha=0.12)
    # egg white: overlapping ellipses for an organic fried-egg outline
    blobs = [
        (cx, cy, 196, 168),
        (cx - 128, cy + 34, 96, 78),
        (cx + 132, cy - 22, 92, 82),
        (cx + 40, cy - 118, 108, 66),
        (cx - 60, cy + 118, 96, 58),
    ]
    for bx, by, rx, ry in blobs:
        fill_ellipse(bx, by, rx, ry, (252, 250, 243))
    # faint golden crisping at a few white edges
    for bx, by, rx, ry in blobs:
        for a in range(0, 360, 7):
            t = math.radians(a)
            x = int(bx + math.cos(t) * rx)
            y = int(by + math.sin(t) * ry)
            if ihash(x, y) < 60:
                blend_px(x, y, 226, 190, 130, 0.35)
    # yolk: big glossy amber dome
    yx, yy, yr = 512, 448, 114
    for y in range(yy - yr, yy + yr + 1):
        dy = y - yy
        for x in range(yx - yr, yx + yr + 1):
            dx = x - yx
            d = math.sqrt(dx * dx + dy * dy)
            if d <= yr:
                t = d / yr
                # bright amber centre -> deep orange rim, with a hot spot
                # shifted up-left for a domed look
                dome = 1.0 - min(1.0, math.hypot(dx + 20, dy + 24) / yr)
                r = int(228 + 36 * dome - 26 * t)
                g = int(126 + 72 * dome - 36 * t)
                b = int(14 + 46 * dome - 8 * t)
                set_px(x, y, clamp(r), clamp(g), clamp(b))
    # yolk rim: thin darker edge for definition
    ring(yx, yy, yr - 3, yr, (188, 92, 8), alpha=0.6)
    # glossy highlights (the hero shine): big soft gloss + hot spot
    fill_ellipse(yx - 36, yy - 40, 54, 30, (255, 240, 200), alpha=0.8)
    fill_ellipse(yx - 42, yy - 44, 30, 15, (255, 252, 238), alpha=0.95)
    fill_ellipse(yx + 46, yy + 32, 24, 12, (255, 226, 160), alpha=0.5)
    # crescent sheen along the yolk's upper edge (light catching the dome)
    for a in range(195, 345):
        t = math.radians(a)
        x = int(yx + math.cos(t) * (yr - 10))
        y = int(yy + math.sin(t) * (yr - 10))
        for k in range(-3, 4):
            blend_px(x + k, y, 255, 220, 140, 0.35)
            blend_px(x, y + k, 255, 220, 140, 0.25)
    # a small runny drip escaping the yolk onto the white
    fill_ellipse(yx + 84, yy + 80, 28, 13, (242, 160, 40), alpha=0.95)
    fill_ellipse(yx + 80, yy + 76, 14, 6, (255, 214, 110), alpha=0.9)
    # salt + cracked pepper on the white
    for i in range(46):
        px = cx - 170 + ihash(i, 3) * 340 // 255
        py = cy - 140 + ihash(i, 11) * 280 // 255
        dx, dy = px - cx, py - cy
        if (dx * dx) / (196 * 196) + (dy * dy) / (168 * 168) < 0.9:
            if math.hypot(px - yx, py - yy) > yr + 8:
                if i % 2:
                    set_px(px, py, 40, 30, 22)
                else:
                    set_px(px, py, 255, 255, 250)


# ---------------------------------------------------------------- herbs, tomatoes, steam

def draw_herbs():
    # chopped parsley / chive flecks on the egg white and toast
    greens = [(58, 118, 52), (86, 148, 66), (44, 96, 44), (104, 164, 80)]
    spots = [
        (352, 540), (392, 596), (636, 330), (676, 392), (700, 560),
        (318, 420), (712, 470), (430, 330), (596, 620), (348, 356),
        (660, 640), (470, 640), (560, 330), (740, 540),
    ]
    for i, (sx, sy) in enumerate(spots):
        c = greens[i % len(greens)]
        # little leaf: short thick two-pixel stroke
        dx = ihash(i, 21) % 11 - 5
        dy = ihash(i, 33) % 11 - 5
        for k in range(-5, 6):
            blend_px(sx + k, sy + (k * dy) // 11, c[0], c[1], c[2], 0.95)
            blend_px(sx + k, sy + (k * dy) // 11 + 1, c[0], c[1], c[2], 0.9)
            blend_px(sx + (k * dx) // 11, sy + k, c[0], c[1], c[2], 0.85)
        fill_ellipse(sx + 3, sy + 3, 4, 3, c, alpha=0.95)
    # a small parsley sprig on the plate, lower right
    sx, sy = 742, 700
    for k in range(0, 26):
        blend_px(sx - k, sy - k // 2, 62, 122, 54, 0.95)
        blend_px(sx - k, sy - k // 2 + 1, 62, 122, 54, 0.8)
    for lx, ly in [(742, 700), (728, 690), (716, 682), (736, 688)]:
        fill_ellipse(lx, ly, 7, 4, (74, 140, 62), alpha=0.95)


def draw_tomatoes():
    # two cherry-tomato halves on the plate, lower left — colour contrast
    for cx, cy, r in [(330, 726, 34), (398, 762, 28)]:
        fill_circle(cx, cy, r, (196, 52, 38))
        fill_circle(cx, cy, r - 5, (222, 84, 58))
        fill_circle(cx, cy, r - 12, (238, 128, 88))
        # seeds
        for sx, sy in [(cx - 8, cy - 4), (cx + 9, cy + 2), (cx, cy + 9)]:
            fill_ellipse(sx, sy, 5, 3, (250, 190, 140), alpha=0.9)
        # gloss
        fill_ellipse(cx - 10, cy - 12, 10, 5, (255, 200, 170), alpha=0.7)


def draw_steam():
    # soft translucent wisps rising off the hot egg, with a faint cool
    # edge so they read against the pale plate
    strands = [(436, 140, 26), (482, 118, 30), (528, 128, 28),
               (574, 146, 24), (616, 170, 20)]
    for base_x, top_y, amp in strands:
        for y in range(top_y, 310):
            t = (310 - y) / 190.0  # 0 at bottom, 1 at top
            xc = base_x + int(math.sin(y * 0.045 + base_x) * amp * (0.4 + 0.6 * t))
            width = 12 + int(12 * t)
            alpha = 0.30 * (1.0 - t * 0.5)
            for k in range(-width, width + 1):
                edge = 1.0 - abs(k) / (width + 1)
                # cool grey shadow edge, offset a few px to the right
                blend_px(xc + k + 4, y, 170, 168, 178, alpha * 0.35 * edge * edge)
                blend_px(xc + k, y, 255, 252, 246, alpha * edge * edge)


# ---------------------------------------------------------------- caption text (5x7 pixel font)

FONT = {
    'A': ("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    'B': ("11110", "10001", "10001", "11110", "10001", "10001", "11110"),
    'C': ("01110", "10001", "10000", "10000", "10000", "10001", "01110"),
    'D': ("11110", "10001", "10001", "10001", "10001", "10001", "11110"),
    'E': ("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
    'F': ("11111", "10000", "10000", "11110", "10000", "10000", "10000"),
    'G': ("01110", "10001", "10000", "10111", "10001", "10001", "01111"),
    'H': ("10001", "10001", "10001", "11111", "10001", "10001", "10001"),
    'I': ("01110", "00100", "00100", "00100", "00100", "00100", "01110"),
    'J': ("00111", "00010", "00010", "00010", "00010", "10010", "01100"),
    'K': ("10001", "10010", "10100", "11000", "10100", "10010", "10001"),
    'L': ("10000", "10000", "10000", "10000", "10000", "10000", "11111"),
    'M': ("10001", "11011", "10101", "10101", "10001", "10001", "10001"),
    'N': ("10001", "11001", "10101", "10011", "10001", "10001", "10001"),
    'O': ("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
    'P': ("11110", "10001", "10001", "11110", "10000", "10000", "10000"),
    'Q': ("01110", "10001", "10001", "10001", "10101", "10010", "01101"),
    'R': ("11110", "10001", "10001", "11110", "10100", "10010", "10001"),
    'S': ("01111", "10000", "10000", "01110", "00001", "00001", "11110"),
    'T': ("11111", "00100", "00100", "00100", "00100", "00100", "00100"),
    'U': ("10001", "10001", "10001", "10001", "10001", "10001", "01110"),
    'V': ("10001", "10001", "10001", "10001", "10001", "01010", "00100"),
    'W': ("10001", "10001", "10001", "10101", "10101", "10101", "01010"),
    'X': ("10001", "10001", "01010", "00100", "01010", "10001", "10001"),
    'Y': ("10001", "10001", "01010", "00100", "00100", "00100", "00100"),
    'Z': ("11111", "00001", "00010", "00100", "01000", "10000", "11111"),
    'a': ("00000", "00000", "01110", "00001", "01111", "10001", "01111"),
    'b': ("10000", "10000", "11110", "10001", "10001", "10001", "11110"),
    'c': ("00000", "00000", "01110", "10001", "10000", "10001", "01110"),
    'd': ("00001", "00001", "01111", "10001", "10001", "10001", "01111"),
    'e': ("00000", "00000", "01110", "10001", "11111", "10000", "01110"),
    'f': ("00110", "01001", "01000", "11110", "01000", "01000", "01000"),
    'g': ("00000", "01111", "10001", "10001", "01111", "00001", "01110"),
    'h': ("10000", "10000", "11110", "10001", "10001", "10001", "10001"),
    'i': ("00100", "00000", "01100", "00100", "00100", "00100", "01110"),
    'j': ("00010", "00000", "00110", "00010", "00010", "10010", "01100"),
    'k': ("10000", "10000", "10010", "10100", "11000", "10100", "10010"),
    'l': ("01100", "00100", "00100", "00100", "00100", "00100", "01110"),
    'm': ("00000", "00000", "11010", "10101", "10101", "10101", "10101"),
    'n': ("00000", "00000", "11110", "10001", "10001", "10001", "10001"),
    'o': ("00000", "00000", "01110", "10001", "10001", "10001", "01110"),
    'p': ("00000", "00000", "11110", "10001", "10001", "11110", "10000"),
    'q': ("00000", "00000", "01111", "10001", "10001", "01111", "00001"),
    'r': ("00000", "00000", "10110", "11001", "10000", "10000", "10000"),
    's': ("00000", "00000", "01111", "10000", "01110", "00001", "11110"),
    't': ("01000", "01000", "11100", "01000", "01000", "01001", "00110"),
    'u': ("00000", "00000", "10001", "10001", "10001", "10011", "01101"),
    'v': ("00000", "00000", "10001", "10001", "10001", "01010", "00100"),
    'w': ("00000", "00000", "10001", "10101", "10101", "10101", "01010"),
    'x': ("00000", "00000", "10001", "01010", "00100", "01010", "10001"),
    'y': ("00000", "00000", "10001", "10001", "01111", "00001", "01110"),
    'z': ("00000", "00000", "11111", "00010", "00100", "01000", "11111"),
    '0': ("01110", "10001", "10011", "10101", "11001", "10001", "01110"),
    '1': ("00100", "01100", "00100", "00100", "00100", "00100", "01110"),
    '2': ("01110", "10001", "00001", "00110", "01000", "10000", "11111"),
    '3': ("11111", "00010", "00100", "00010", "00001", "10001", "01110"),
    '4': ("00010", "00110", "01010", "10010", "11111", "00010", "00010"),
    '5': ("11111", "10000", "11110", "00001", "00001", "10001", "01110"),
    '6': ("00110", "01000", "10000", "11110", "10001", "10001", "01110"),
    '7': ("11111", "00001", "00010", "00100", "01000", "01000", "01000"),
    '8': ("01110", "10001", "10001", "01110", "10001", "10001", "01110"),
    '9': ("01110", "10001", "10001", "01111", "00001", "00010", "01100"),
    '.': ("00000", "00000", "00000", "00000", "00000", "01100", "01100"),
    ',': ("00000", "00000", "00000", "00000", "01100", "00100", "01000"),
    "'": ("00100", "00100", "01000", "00000", "00000", "00000", "00000"),
    '-': ("00000", "00000", "00000", "01110", "00000", "00000", "00000"),
    '+': ("00000", "00100", "00100", "01110", "00100", "00100", "00000"),
    '!': ("00100", "00100", "00100", "00100", "00100", "00000", "00100"),
    '\u00b7': ("00000", "00000", "01100", "01100", "00000", "00000", "00000"),
    ' ': ("00000", "00000", "00000", "00000", "00000", "00000", "00000"),
}


def text_width(s, scale):
    return len(s) * 6 * scale - scale


def draw_text(s, x, y, scale, color):
    r, g, b = color
    cx = x
    for ch in s:
        glyph = FONT.get(ch, FONT[' '])
        for row in range(7):
            bits = glyph[row]
            for col in range(5):
                if bits[col] == '1':
                    for dy in range(scale):
                        for dx in range(scale):
                            set_px(cx + col * scale + dx, y + row * scale + dy, r, g, b)
        cx += 6 * scale


def draw_caption():
    # cream banner at the bottom
    x0, y0, x1, y1 = 110, 876, 914, 994
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            # rounded corners
            if (x < x0 + 18 and y < y0 + 18 and (x - x0 - 18) ** 2 + (y - y0 - 18) ** 2 > 18 ** 2):
                continue
            if (x > x1 - 18 and y < y0 + 18 and (x - x1 + 18) ** 2 + (y - y0 - 18) ** 2 > 18 ** 2):
                continue
            if (x < x0 + 18 and y > y1 - 18 and (x - x0 - 18) ** 2 + (y - y1 + 18) ** 2 > 18 ** 2):
                continue
            if (x > x1 - 18 and y > y1 - 18 and (x - x1 + 18) ** 2 + (y - y1 + 18) ** 2 > 18 ** 2):
                continue
            blend_px(x, y, 253, 247, 235, 0.94)
    # thin brown frame
    for x in range(x0 + 18, x1 - 17):
        blend_px(x, y0, 150, 110, 60, 0.8)
        blend_px(x, y1, 150, 110, 60, 0.8)
    for y in range(y0 + 18, y1 - 17):
        blend_px(x0, y, 150, 110, 60, 0.8)
        blend_px(x1, y, 150, 110, 60, 0.8)
    title = "One egg. One pan. Legendary."
    sub = "ONE EGG \u00b7 BREAD \u00b7 BUTTER \u00b7 SALT \u00b7 PARSLEY"
    draw_text(title, (W - text_width(title, 4)) // 2, 896, 4, (94, 52, 18))
    draw_text(sub, (W - text_width(sub, 2)) // 2, 946, 2, (122, 82, 40))


# ---------------------------------------------------------------- PNG encoder

def chunk(ctype, data):
    c = struct.pack(">I", len(data)) + ctype + data
    c += struct.pack(">I", zlib.crc32(ctype + data) & 0xFFFFFFFF)
    return c


def encode_png():
    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    raw = bytearray()
    for y in range(H):
        raw.append(0)  # filter: none
        raw += buf[y * W * 3:(y + 1) * W * 3]
    idat = zlib.compress(bytes(raw), 9)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", idat) + chunk(b"IEND", b""))


def main():
    draw_background()
    draw_plate()
    draw_tomatoes()
    draw_toast()
    draw_egg()
    draw_herbs()
    draw_steam()
    draw_caption()
    png = encode_png()
    out = os.environ.get("ENTRY_OUTPUT", "/output/entry.png")
    parent = os.path.dirname(out)
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(out, "wb") as f:
        f.write(png)
    print("wrote %s (%d bytes)" % (out, len(png)))


if __name__ == "__main__":
    main()
