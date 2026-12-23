"""Void launch film: "Into the Void" (19.2 s, 1920x1080, 60 fps, 100 BPM).

A drawn reconstruction of Void.app, not a screen recording. All UI is rebuilt
from the SwiftUI views in Sources/Void/ (VoidStageView, ScanView, SidebarView,
RunSheets, StatusView, Design.swift). File names, sizes and stats are demo
content. The real app icon (Icons/icon_1024.png) is the one bitmap not drawn
in code.

Commands:
    python film.py still 1.2 4.4 9.3       # JPG stills in out/
    python film.py sheet 1.2 3.4 6.4 ...   # labelled contact sheet in out/
    python film.py photos                  # README stills in photos/
    python film.py render                  # out/picture.mp4 (H.264, CRF 15)
    python film.py final                   # Void-Launch.mp4 (-14.5 LUFS)
"""
import random
import sys
from math import cos, sin, pi, degrees, sqrt
from pathlib import Path

import cv2
import numpy as np
import skia as sk

import skia_kit as K
from skia_kit import (W, H, WHITE, draw_bg, glow, text, text_width, rrect, circle, soft_shadow, cursor, ripple,
                      span, c01, ease, ease_out, mix, mix_rgb, mix_acc, grab, save_jpg, img, draw_image,
                      linear, radial, sweep, skcol)

HERE = Path(__file__).resolve().parent
K.ASSETS = HERE / "assets"
OUT = HERE / "out"
PHOTOS = HERE / "photos"
STAGE_DIR = HERE / "tools" / "cinetic-studio"
if not (STAGE_DIR / "stage.py").exists():
    STAGE_DIR = Path("/tmp/cinetic-main/skills/cinetic-studio/scripts")
if str(STAGE_DIR) not in sys.path:
    sys.path.insert(0, str(STAGE_DIR))

# ------------------------------------------------------------------ timing

SECONDS, FPS = 19.2, 60
F_TOTAL = int(round(SECONDS * FPS))
CUT_TIMES = [0.0, 2.4, 6.0, 9.6, 12.0, 14.4, 16.8]   # 100 BPM: beat 0.6 s, bar 2.4 s, 8 bars
CUTS = [int(round(c * FPS)) for c in CUT_TIMES]      # [0, 144, 360, 576, 720, 864, 1008]
T_PRESS = 5.4          # "Send to Void" click; accent sweep starts here
T_SWEEP = 5.4
T_SWEEP_DUR = 0.9
T_DONE = 9.0           # the run finishes; ring pulse, header changes
T_UNINSTALL_CLICK = 10.5
T_STATUS = 12.0        # cut inside the feature shot: Uninstall -> Status
T_RUN_CLICK = 15.6     # "Run" click in the dry-run card
T_END = 16.8

# ------------------------------------------------------------------ colour

BASE = (7, 6, 19)
INK = (242, 240, 255)
MUTED = (181, 176, 219)
FAINT = (128, 122, 173)
WARM = (255, 143, 61)
GOLD = (255, 209, 133)
CREAM = (255, 228, 190)
GOOD = (107, 230, 173)
DANGER = (255, 107, 128)
INDIGO_D = (77, 87, 245)

# Accent palettes: one rule, two looks. The accent is the light of the room,
# the ring and every active control. The click at 5.4 s sweeps violet -> cyan.
AC = {
    "violet": {"primary": (158, 102, 255), "light": (212, 182, 255), "glow1": (148, 84, 255), "glow2": (70, 72, 250)},
    "cyan": {"primary": (107, 214, 255), "light": (184, 236, 255), "glow1": (78, 86, 244), "glow2": (84, 198, 255)},
}

SILENT_COPY = False    # True hides editorial headlines (clean feature photos)
HIDE_CURSOR = False    # True hides the staged cursor


def accent(t):
    if t < T_SWEEP:
        return AC["violet"]
    if t < T_SWEEP + T_SWEEP_DUR:
        return mix_acc(AC["violet"], AC["cyan"], ease((t - T_SWEEP) / T_SWEEP_DUR))
    return AC["cyan"]


# ------------------------------------------------------------------ deterministic star dust

def _stars(seed, count):
    rnd = random.Random(seed)
    return [(rnd.random(), rnd.random(), 0.7 + rnd.random() * 1.3, rnd.random() * 2 * pi,
             0.4 + rnd.random() * 0.9, i % 5 == 0) for i in range(count)]


STARS = _stars(0x5EED, 56)
STAGE_STARS = _stars(0x5A17, 26)

# ------------------------------------------------------------------ demo data (disclosed in README)

CHIP_DATA = [
    # name, MB, items
    ("DerivedData", 1480, 412),
    ("Xcode archives", 940, 36),
    ("iOS device support", 610, 58),
    ("npm cache", 386, 832),
    ("Homebrew cache", 302, 148),
    ("Gradle cache", 274, 196),
    ("CocoaPods cache", 168, 84),
    ("Safari cache", 214, 268),
    ("Chrome cache", 356, 304),
    ("Spotify cache", 148, 62),
    ("Slack cache", 224, 118),
    ("Mail downloads", 132, 44),
    ("App logs", 96, 386),
    ("Crash reports", 48, 24),
    ("Software updates", 1882, 12),
    ("Temp files", 172, 528),
    ("Old installers", 456, 18),
    ("App leftovers", 284, 164),
    ("Preview caches", 114, 92),
    ("Photos caches", 86, 76),
    ("Terminal logs", 42, 96),
    ("Font caches", 64, 64),
    ("Apple Music cache", 210, 88),
    ("Maps cache", 118, 108),
]
TOTAL_MB = sum(c[1] for c in CHIP_DATA)
TOTAL_ITEMS = sum(c[2] for c in CHIP_DATA)
assert TOTAL_MB == 8806 and TOTAL_ITEMS == 4218, (TOTAL_MB, TOTAL_ITEMS)   # 8.6 GB, 4,218 items


def _make_chips():
    rnd = random.Random(11)
    n = len(CHIP_DATA)
    vanish = [6.80, 7.04, 7.26]                      # already in flight when the shot opens
    rest = n - 3
    for k in range(rest):
        vanish.append(7.66 + (8.84 - 7.66) * (k + rnd.uniform(0.15, 0.85)) / rest)
    vanish.sort()
    chips = []
    for i, ((name, mb, items), vt) in enumerate(zip(CHIP_DATA, vanish)):
        if i < 3:                                     # visible at the cut, mid-flight
            born = (5.30, 5.48, 5.66)[i]
            life = vt - born
            angle = (0.10, pi * 1.10, pi * 1.90)[i]
            spin = (0.50, -0.45, 0.48)[i]
            r0 = (560, 640, 600)[i]
        else:
            life = rnd.uniform(1.12, 1.55)
            born = vt - life
            if i % 4 == 0:                            # side entry
                angle = rnd.choice((rnd.uniform(-0.10, 0.10), rnd.uniform(pi - 0.10, pi + 0.10)))
            else:                                     # upper half: keeps the counter area clear
                angle = rnd.uniform(pi * 1.05, pi * 1.95)
            spin = rnd.uniform(0.42, 0.80) * rnd.choice((-1, 1))
            r0 = rnd.uniform(520, 740)
        chips.append({
            "name": name, "mb": mb, "items": items,
            "vanish": vt, "born": born, "life": life,
            "angle": angle, "spin": spin, "r0": r0,
            "icon": "folder" if i % 5 == 0 else "doc",
        })
    return chips


CHIPS = _make_chips()


def counter_at(t):
    mb = 0.0
    items = 0.0
    for ch in CHIPS:
        v = ch["vanish"]
        w = ease(c01((t - (v - 0.10)) / 0.16))
        mb += ch["mb"] * w
        items += ch["items"] * w
    return mb, int(round(items))


def fmt_size(mb):
    if mb < 1:
        return "0 B"
    if mb >= 1024:
        return f"{mb / 1024:.1f} GB"
    return f"{mb:.0f} MB"


def done_pulse(t):
    x = t - T_DONE
    if x < 0 or x >= 1.0:
        return 0.0
    if x < 0.18:
        return x / 0.18
    return max(0.0, 1 - (x - 0.18) / 0.82)


# ------------------------------------------------------------------ primitives on top of skia_kit

def headline(c, s, alpha=1.0, y=94, size=45, weight=600, rise=0.0):
    if SILENT_COPY or alpha <= 0.004:
        return
    text(c, s, W / 2, y + rise, size, weight=weight, col=INK, alpha=alpha)


def caps(c, s, x, y, size=12.0, col=MUTED, alpha=1.0, align="l", tracking=0.18, weight=650):
    return text(c, s, x, y, size, weight=weight, col=col, alpha=alpha, align=align, tracking=tracking)


def star4(c, x, y, r, col, alpha=1.0):
    p = sk.Path()
    pts = []
    for i in range(8):
        a = -pi / 2 + i * pi / 4
        rr = r if i % 2 == 0 else r * 0.26
        pts.append((x + cos(a) * rr, y + sin(a) * rr))
    p.moveTo(*pts[0])
    for i in range(8):
        a, b = pts[i], pts[(i + 1) % 8]
        p.quadTo(x + (a[0] + b[0] - 2 * x) * 0.34, y + (a[1] + b[1] - 2 * y) * 0.34, b[0], b[1])
    p.close()
    c.drawPath(p, sk.Paint(AntiAlias=True, Color=skcol(col, alpha)))


def glyph_draw(c, name, x, y, s, col=INK, alpha=1.0, sw=0.13):
    """Small vector glyphs that echo SF Symbols used by the app (drawn in code)."""
    if alpha <= 0.004:
        return
    colour = skcol(col, alpha)
    stroke = sk.Paint(AntiAlias=True, Color=colour, Style=sk.Paint.kStroke_Style, StrokeWidth=sw * s,
                      StrokeCap=sk.Paint.kRound_Cap, StrokeJoin=sk.Paint.kRound_Join)
    fillp = sk.Paint(AntiAlias=True, Color=colour)
    c.save()
    c.translate(x, y)
    if name == "scan":
        for sx in (-1, 1):
            for sy in (-1, 1):
                p = sk.Path()
                p.moveTo(sx * 0.46 * s, sy * 0.16 * s)
                p.lineTo(sx * 0.46 * s, sy * 0.46 * s)
                p.lineTo(sx * 0.16 * s, sy * 0.46 * s)
                c.drawPath(p, stroke)
        c.drawCircle(0, 0, 0.13 * s, stroke)
    elif name == "sparkles":
        star4(c, -0.08 * s, 0.06 * s, 0.52 * s, col, alpha)
        star4(c, 0.40 * s, -0.38 * s, 0.26 * s, col, alpha)
    elif name == "wand":
        p = sk.Path()
        p.moveTo(-0.48 * s, 0.48 * s)
        p.lineTo(0.22 * s, -0.22 * s)
        c.drawPath(p, sk.Paint(AntiAlias=True, Color=colour, Style=sk.Paint.kStroke_Style, StrokeWidth=sw * 1.5 * s,
                               StrokeCap=sk.Paint.kRound_Cap))
        star4(c, 0.34 * s, -0.36 * s, 0.30 * s, col, alpha)
        star4(c, -0.36 * s, -0.38 * s, 0.15 * s, col, alpha)
    elif name == "trash":
        p = sk.Path()
        p.moveTo(-0.54 * s, -0.34 * s)
        p.lineTo(0.54 * s, -0.34 * s)
        c.drawPath(p, stroke)
        p2 = sk.Path()
        p2.moveTo(-0.18 * s, -0.34 * s)
        p2.lineTo(-0.18 * s, -0.48 * s)
        p2.lineTo(0.18 * s, -0.48 * s)
        p2.lineTo(0.18 * s, -0.34 * s)
        c.drawPath(p2, stroke)
        p3 = sk.Path()
        p3.moveTo(-0.38 * s, -0.22 * s)
        p3.lineTo(-0.30 * s, 0.48 * s)
        p3.lineTo(0.30 * s, 0.48 * s)
        p3.lineTo(0.38 * s, -0.22 * s)
        c.drawPath(p3, stroke)
        for dx in (-0.13, 0.13):
            c.drawLine(dx * s, -0.06 * s, dx * s, 0.30 * s, stroke)
    elif name == "pie":
        w = sk.Path()
        w.moveTo(0, 0)
        w.arcTo(sk.Rect.MakeLTRB(-0.5 * s, -0.5 * s, 0.5 * s, 0.5 * s), -90, 115, False)
        w.close()
        c.drawPath(w, fillp)
        c.drawCircle(0, 0, 0.5 * s, stroke)
    elif name == "pulse":
        p = sk.Path()
        pts = [(-0.6, 0.04), (-0.28, 0.04), (-0.12, -0.4), (0.08, 0.42), (0.25, 0.04), (0.6, 0.04)]
        p.moveTo(pts[0][0] * s, pts[0][1] * s)
        for px, py in pts[1:]:
            p.lineTo(px * s, py * s)
        c.drawPath(p, sk.Paint(AntiAlias=True, Color=colour, Style=sk.Paint.kStroke_Style, StrokeWidth=sw * 1.15 * s,
                               StrokeCap=sk.Paint.kRound_Cap, StrokeJoin=sk.Paint.kRound_Join))
    elif name == "box":
        pts = [(0, -0.56), (0.5, -0.28), (0.5, 0.28), (0, 0.56), (-0.5, 0.28), (-0.5, -0.28), (0, -0.56)]
        p = sk.Path()
        p.moveTo(pts[0][0] * s, pts[0][1] * s)
        for px, py in pts[1:]:
            p.lineTo(px * s, py * s)
        c.drawPath(p, stroke)
        p2 = sk.Path()
        p2.moveTo(-0.5 * s, -0.28 * s)
        p2.lineTo(0, 0)
        p2.lineTo(0.5 * s, -0.28 * s)
        p2.moveTo(0, 0)
        p2.lineTo(0, 0.56 * s)
        c.drawPath(p2, stroke)
    elif name == "clock":
        c.drawCircle(0, 0, 0.5 * s, stroke)
        p = sk.Path()
        p.moveTo(0, -0.30 * s)
        p.lineTo(0, 0)
        p.lineTo(0.24 * s, 0.14 * s)
        c.drawPath(p, stroke)
    elif name == "doc":
        p = sk.Path()
        p.moveTo(-0.32 * s, -0.44 * s)
        p.lineTo(-0.32 * s, 0.44 * s)
        p.lineTo(0.32 * s, 0.44 * s)
        p.lineTo(0.32 * s, -0.18 * s)
        p.lineTo(0.10 * s, -0.44 * s)
        p.close()
        c.drawPath(p, fillp)
    elif name == "folder":
        p = sk.Path()
        p.moveTo(-0.48 * s, -0.34 * s)
        p.lineTo(-0.14 * s, -0.34 * s)
        p.lineTo(-0.02 * s, -0.20 * s)
        p.lineTo(0.48 * s, -0.20 * s)
        p.lineTo(0.48 * s, 0.36 * s)
        p.lineTo(-0.48 * s, 0.36 * s)
        p.close()
        c.drawPath(p, fillp)
    elif name == "check":
        p = sk.Path()
        p.moveTo(-0.40 * s, 0.02 * s)
        p.lineTo(-0.12 * s, 0.30 * s)
        p.lineTo(0.42 * s, -0.30 * s)
        c.drawPath(p, sk.Paint(AntiAlias=True, Color=colour, Style=sk.Paint.kStroke_Style, StrokeWidth=sw * 1.4 * s,
                               StrokeCap=sk.Paint.kRound_Cap, StrokeJoin=sk.Paint.kRound_Join))
    elif name == "stop":
        rrect(c, -0.26 * s, -0.26 * s, 0.52 * s, 0.52 * s, 0.10 * s, fill=col, alpha=alpha)
    elif name == "play":
        p = sk.Path()
        p.moveTo(-0.28 * s, -0.38 * s)
        p.lineTo(0.40 * s, 0)
        p.lineTo(-0.28 * s, 0.38 * s)
        p.close()
        c.drawPath(p, fillp)
    elif name == "search":
        c.drawCircle(-0.12 * s, -0.12 * s, 0.36 * s, stroke)
        c.drawLine(0.16 * s, 0.16 * s, 0.48 * s, 0.48 * s, stroke)
    elif name == "hammer":
        c.save()
        c.rotate(-45)
        rrect(c, -0.30 * s, -0.22 * s, 0.60 * s, 0.24 * s, 0.05 * s, fill=col, alpha=alpha)
        rrect(c, -0.07 * s, -0.02 * s, 0.14 * s, 0.52 * s, 0.05 * s, fill=col, alpha=alpha)
        c.restore()
    elif name == "bars":
        for bx, bh in ((-0.34, 0.34), (-0.06, 0.60), (0.22, 0.46)):
            rrect(c, bx * s, (0.40 - bh) * s, 0.22 * s, bh * s, 0.06 * s, fill=col, alpha=alpha)
    elif name == "grid4":
        for dx in (-1, 1):
            for dy in (-1, 1):
                rrect(c, (dx * 0.26 - 0.17) * s, (dy * 0.26 - 0.17) * s, 0.34 * s, 0.34 * s, 0.07 * s, fill=col, alpha=alpha)
    elif name == "pen":
        p = sk.Path()
        p.moveTo(-0.40 * s, 0.42 * s)
        p.lineTo(-0.30 * s, 0.02 * s)
        p.lineTo(0.30 * s, -0.50 * s)
        p.lineTo(0.46 * s, -0.34 * s)
        p.lineTo(-0.06 * s, 0.16 * s)
        p.close()
        c.drawPath(p, fillp)
    c.restore()


def glyph(c, name, x, y, s, col=INK, alpha=1.0, sw=0.13):
    glyph_draw(c, name, x, y, s, col, alpha, sw)


def glass(c, x, y, w, h, r, acc, fill=(14, 12, 36), alpha=0.90, shadow=0.52, glow_a=0.0, rim=1.0):
    if shadow > 0:
        soft_shadow(c, x + w / 2, y + h / 2 + 16, w * 0.58, h * 0.56, shadow)
    if glow_a > 0:
        glow(c, x + w / 2, y + h / 2, max(w, h) * 0.62, acc["primary"], glow_a)
    path = rrect(c, x, y, w, h, r, fill=fill, alpha=alpha)
    c.save()
    c.clipPath(path, True)
    rrect(c, x, y, w, h * 0.42, r, shader=linear((x, y), (x, y + h * 0.42), [((255, 255, 255), 0.055), ((255, 255, 255), 0.0)]))
    c.restore()
    p = sk.Paint(AntiAlias=True, Style=sk.Paint.kStroke_Style, StrokeWidth=1.5,
                 Shader=linear((x, y), (x + w, y + h),
                               [((255, 255, 255), 0.26 * rim), (acc["primary"], 0.30 * rim), ((255, 255, 255), 0.05 * rim)]))
    c.drawPath(path, p)
    return path


def pill(c, x, y, w, h, label, fill=None, rim=None, col=INK, size=15, weight=650, r=None, shader=None,
         icon_name=None, alpha=1.0, glow_col=None, glow_a=0.0, fill_alpha=None, rim_alpha=None):
    """Rounded button / capsule. Text and optional glyph are centred together."""
    r = h / 2 if r is None else r
    fa = alpha if fill_alpha is None else fill_alpha * alpha
    ra = alpha if rim_alpha is None else rim_alpha * alpha
    if glow_a > 0 and glow_col is not None:
        glow(c, x + w / 2, y + h / 2, max(w, h) * 1.25, glow_col, glow_a * alpha)
    if shader is not None:
        rrect(c, x, y, w, h, r, shader=shader, alpha=fa)
    elif fill is not None:
        rrect(c, x, y, w, h, r, fill=fill, alpha=fa)
    if rim is not None:
        rrect(c, x, y, w, h, r, stroke=rim, alpha=ra, sw=1.3)
    if icon_name:
        tw = text_width(label, size, weight) + 24
        sx = x + (w - tw) / 2
        glyph(c, icon_name, sx + 8, y + h / 2, 15, col, alpha)
        text(c, label, sx + 22, y + h / 2, size, weight=weight, col=col, alpha=alpha, align="l")
    else:
        text(c, label, x + w / 2, y + h / 2, size, weight=weight, col=col, alpha=alpha)


def acc_shader(acc, x, y, w, h):
    return linear((x, y), (x + w, y + h), [(acc["primary"], 1.0), (acc["light"], 0.96)])


def warm_shader(x, y, w, h):
    return linear((x, y), (x + w, y + h), [(GOLD, 1.0), (WARM, 1.0)])


def checkbox(c, x, y, s, checked, acc, alpha=1.0):
    r = s * 0.3
    if checked:
        rrect(c, x, y, s, s, r, shader=linear((x, y), (x + s, y + s), [(acc["primary"], 1.0), (acc["light"], 1.0)]), alpha=alpha)
        glyph(c, "check", x + s / 2, y + s / 2, s * 0.78, (12, 10, 28), alpha, sw=0.19)
    else:
        rrect(c, x, y, s, s, r, fill=(255, 255, 255), alpha=0.08 * alpha)
        rrect(c, x, y, s, s, r, stroke=(255, 255, 255), alpha=0.28 * alpha, sw=1.6)


def switch(c, x, y, on, acc, alpha=1.0, w=58, h=32):
    glow(c, x + w / 2, y + h / 2, w * 1.15, acc["primary"], 0.34 * alpha)
    rrect(c, x, y, w, h, h / 2, shader=linear((x, y), (x + w, y), [(acc["primary"], 1.0), (acc["light"], 1.0)]), alpha=alpha)
    kx = x + w - h / 2 if on else x + h / 2
    circle(c, kx, y + h / 2, h / 2 - 4, fill=(255, 255, 255), alpha=alpha)


def tag(c, x_right, y, label, rgb_col, alpha=1.0, size=13.5, h=28):
    w = text_width(label, size, 600) + 28
    rrect(c, x_right - w, y - h / 2, w, h, h / 2, fill=(255, 255, 255), alpha=0.06 * alpha)
    rrect(c, x_right - w, y - h / 2, w, h, h / 2, stroke=(255, 255, 255), alpha=0.16 * alpha, sw=1.0)
    text(c, label, x_right - w / 2, y, size, weight=600, col=rgb_col, alpha=alpha)


def traffic_lights(c, x, y, alpha=1.0):
    for i, col in enumerate(((255, 95, 87), (254, 188, 46), (40, 200, 64))):
        circle(c, x + i * 20, y, 5.5, fill=col, alpha=0.92 * alpha)


def draw_room(c, t, acc, strength=0.95):
    draw_bg(c, acc, t, base=BASE, strength=strength, bg_image="backdrop_icon.png", bg_alpha=0.30)
    for sx, sy, sr, ph, sp, warm in STARS:
        tw = 0.16 + 0.30 * (0.5 + 0.5 * sin(t * sp + ph))
        circle(c, sx * W, sy * H, sr, fill=(GOLD if warm else (255, 255, 255)), alpha=tw, blend=sk.BlendMode.kPlus)


def draw_cursor(c, x, y, scale=1.38, alpha=1.0, press=0.0):
    if HIDE_CURSOR:
        return
    cursor(c, x, y, scale * (1 - 0.08 * press), alpha)


# ------------------------------------------------------------------ the Void: black hole stage

def _sweep(a0, alpha_scale=1.0):
    # no transparent ends: the disk stays a complete ring while the bright side rotates
    cols = []
    for col, base, pos in ((WARM, 0.50, 0.0), (WARM, 0.95, 0.10), (GOLD, 1.0, 0.28), (CREAM, 0.95, 0.46),
                           (GOLD, 0.92, 0.62), (WARM, 0.85, 0.76), (INDIGO_D, 0.62, 0.90), (WARM, 0.50, 1.0)):
        cols.append((col, base * alpha_scale, pos))
    return sweep(0, 0, cols, a0, a0 + 360)


def _disk(c, cx, cy, R, t, pulse, front=None, alpha_scale=1.0, spots=True):
    """Tilted accretion disk. front=None draws the full continuous ring; front='front'
    redraws the near half over the shadow; 'back' clips to the far half."""
    outer = R * 2.75
    c.save()
    c.translate(cx, cy)
    c.rotate(-12.6)
    c.scale(1, 0.34)
    if front == "front":
        c.clipRect(sk.Rect.MakeLTRB(-outer * 1.1, 0, outer * 1.1, outer * 1.1))
    elif front == "back":
        c.clipRect(sk.Rect.MakeLTRB(-outer * 1.1, -outer * 1.1, outer * 1.1, 0))
    bands = 12
    for i in range(bands):
        u = i / (bands - 1)
        rad = R * (1.26 + 1.20 * u)
        width = R * (0.19 - 0.105 * u) * (1.0 + 0.10 * pulse)
        a0 = degrees(t * (1.05 - 0.40 * u) + i * 0.31)
        p = sk.Paint(AntiAlias=True, Style=sk.Paint.kStroke_Style, StrokeWidth=width, Shader=_sweep(a0, alpha_scale))
        c.drawCircle(0, 0, rad, p)
    if spots:
        for spot in range(5):
            rad = R * (1.38 + 0.22 * spot)
            start = degrees(t * (1.15 + 0.16 * spot) + spot * 1.7)
            length = degrees(0.42 + 0.10 * spot)
            oval = sk.Rect.MakeLTRB(-rad, -rad, rad, rad)
            for wm, col, al in ((0.10, WARM, 0.30 + 0.18 * pulse), (0.038, CREAM, 0.86)):
                p = sk.Paint(AntiAlias=True, Style=sk.Paint.kStroke_Style, StrokeWidth=R * wm * (1 + 0.3 * pulse),
                             StrokeCap=sk.Paint.kRound_Cap, Color=skcol(col, al))
                c.drawArc(oval, start, length, False, p)
    c.restore()


def _lensed(c, cx, cy, R, pulse):
    hr = R * 1.10
    for rad, a0, a1, col, width, alpha in (
        (hr, 196, 344, GOLD, R * 0.030, 0.58 + 0.25 * pulse),
        (hr * 1.04, 20, 160, WARM, R * 0.032, 0.52 + 0.20 * pulse),
    ):
        oval = sk.Rect.MakeLTRB(cx - rad, cy - rad, cx + rad, cy + rad)
        for mult, am in ((3.0, 0.14), (1.8, 0.25), (1.0, 1.0)):
            p = sk.Paint(AntiAlias=True, Style=sk.Paint.kStroke_Style, StrokeWidth=width * mult * (1 + 0.25 * pulse),
                         StrokeCap=sk.Paint.kRound_Cap, Color=skcol(col, alpha * am))
            c.drawArc(oval, a0, a1 - a0, False, p)


def _photon_ring(c, cx, cy, R, t, acc, pulse, boost):
    rad = R * (1.018 + 0.055 * pulse + 0.006 * boost)
    a0 = degrees(t * 0.55) + 200
    k = 1.0 + 0.35 * boost + 0.65 * pulse
    stops = [(acc["primary"], 1.0, 0.0), (acc["light"], 1.0, 0.16), ((255, 250, 246), 1.0, 0.5),
             (acc["light"], 1.0, 0.84), (acc["primary"], 1.0, 1.0)]
    for wm, al, mult in ((0.30, 0.16, k), (0.12, 0.34, k), (0.038, 1.0, 1.0)):
        cols = [(col, a * al, pos) for col, a, pos in stops]
        p = sk.Paint(AntiAlias=True, Style=sk.Paint.kStroke_Style, StrokeWidth=R * wm * mult,
                     Shader=sweep(0, 0, cols, a0, a0 + 360))
        c.save()
        c.translate(cx, cy)
        c.drawCircle(0, 0, rad, p)
        c.restore()
    # thin white-hot core line
    p = sk.Paint(AntiAlias=True, Style=sk.Paint.kStroke_Style, StrokeWidth=max(2.0, R * 0.012),
                 Color=skcol((255, 255, 255), 0.72 + 0.2 * pulse))
    c.drawCircle(cx, cy, rad, p)


def _draw_chips(c, t, cx, cy, R, acc):
    target = R * 1.04
    for ch in CHIPS:
        age = t - ch["born"]
        if age < 0 or age >= ch["life"]:
            continue
        p = age / ch["life"]
        r = ch["r0"] + (target - ch["r0"]) * (p ** 2)
        ang = ch["angle"] + ch["spin"] * age * (0.4 + 0.85 * p)
        px = cx + cos(ang) * r
        py = cy + sin(ang) * r
        alpha = max(0.0, min(min(1.0, p / 0.10), min(1.0, (1 - p) / 0.16)))
        if alpha <= 0.004:
            continue
        stretch = 1 + 1.9 * (p ** 4)
        squeeze = 1 / sqrt(stretch)
        tw = text_width(ch["name"], 18.5, 600)
        w = tw + 54
        h = 38
        c.save()
        c.translate(px, py)
        c.rotate(degrees(ang + pi / 2))
        c.scale(stretch, squeeze)
        rrect(c, -w / 2, -h / 2, w, h, 12, fill=(27, 20, 64), alpha=0.94 * alpha)
        rrect(c, -w / 2, -h / 2, w, h, 12, stroke=acc["primary"], alpha=0.55 * alpha, sw=1.6)
        glyph_draw(c, ch["icon"], -w / 2 + 22, 0, 19, WARM, alpha)
        text(c, ch["name"], -w / 2 + 38, 0, 18.5, weight=600, col=INK, alpha=alpha, align="l")
        c.restore()


def draw_blackhole(c, cx, cy, R, t, acc, pulse=0.0, boost=0.0, chips=True, inner_stars=False):
    """The Void stage, following VoidStageView: halo, tilted disk, chips, shadow,
    lensed arcs, front disk and the photon ring (tinted by the accent)."""
    if inner_stars:
        for sx, sy, sr, ph, sp, warm in STAGE_STARS:
            tw = 0.14 + 0.30 * (0.5 + 0.5 * sin(t * sp + ph))
            circle(c, 170 + sx * 1580, 146 + sy * 812, sr, fill=(GOLD if warm else (255, 255, 255)), alpha=tw, blend=sk.BlendMode.kPlus)
    halo_r = R * (2.75 + 0.7 * pulse)
    sh = radial((cx, cy), halo_r, [(WARM, 0.30 + 0.20 * pulse, 0.0), (GOLD, 0.14, 0.30),
                                   (acc["glow2"], 0.17 + 0.06 * pulse, 0.60), ((0, 0, 0), 0.0, 1.0)])
    p = sk.Paint(AntiAlias=True, Shader=sh)
    p.setBlendMode(sk.BlendMode.kPlus)
    c.drawPaint(p)
    _disk(c, cx, cy, R, t, pulse, front=None, alpha_scale=0.58, spots=False)
    if chips:
        _draw_chips(c, t, cx, cy, R, acc)
    hole_r = R * 1.02 * (1 + pulse * 0.04)
    circle(c, cx, cy, hole_r, shader=radial((cx, cy), hole_r, [((0, 0, 0), 1.0, 0.0), ((0, 0, 0), 1.0, 0.78), ((13, 8, 30), 1.0, 1.0)]))
    _lensed(c, cx, cy, R, pulse)
    _disk(c, cx, cy, R, t, pulse, front="front", alpha_scale=0.52, spots=True)
    if chips:
        for ch in CHIPS:
            dt = t - ch["vanish"]
            if 0 <= dt < 0.30:
                ang = ch["angle"] + ch["spin"] * ch["life"] * (0.4 + 0.85)
                gx = cx + cos(ang) * R * 1.06
                gy = cy + sin(ang) * R * 1.06
                ripple(c, gx, gy, dt / 0.30, acc["light"], 8, 34, 0.62, 2.6)
    _photon_ring(c, cx, cy, R, t, acc, pulse, boost)


def orb(c, x, y, r, acc, t, glow_a=0.6):
    """VoidOrb: a small animated black hole used in headers, the sidebar and sheets."""
    glow(c, x, y, r * 3.4, WARM, 0.20 * glow_a)
    glow(c, x, y, r * 4.4, acc["glow2"], 0.16 * glow_a)
    c.save()
    c.translate(x, y)
    c.rotate(-12.6)
    c.scale(1, 0.34)
    a0 = degrees(t * 1.0)
    for rad_m, wm, al in ((1.75, 0.36, 0.9), (1.32, 0.22, 0.85)):
        cols = [(WARM, 0.0, 0.0), (WARM, al, 0.15), (GOLD, al, 0.34), (CREAM, al * 0.95, 0.5),
                (WARM, al * 0.8, 0.68), (INDIGO_D, al * 0.5, 0.86), (WARM, 0.0, 1.0)]
        p = sk.Paint(AntiAlias=True, Style=sk.Paint.kStroke_Style, StrokeWidth=r * wm,
                     Shader=sweep(0, 0, cols, a0, a0 + 360))
        c.drawCircle(0, 0, r * rad_m, p)
    c.restore()
    circle(c, x, y, r, shader=radial((x, y), r, [((0, 0, 0), 1.0, 0.0), ((0, 0, 0), 1.0, 0.80), ((13, 8, 30), 1.0, 1.0)]))
    for rad, a0, a1, col, wm, al in ((r * 1.10, 196, 344, GOLD, 0.035, 0.75), (r * 1.14, 20, 160, WARM, 0.038, 0.65)):
        oval = sk.Rect.MakeLTRB(x - rad, y - rad, x + rad, y + rad)
        for mult, am in ((2.6, 0.18), (1.0, 1.0)):
            p = sk.Paint(AntiAlias=True, Style=sk.Paint.kStroke_Style, StrokeWidth=max(1.2, r * wm * mult),
                         StrokeCap=sk.Paint.kRound_Cap, Color=skcol(col, al * am))
            c.drawArc(oval, a0, a1 - a0, False, p)
    a_ring = degrees(t * 0.8) + 200
    stops = [(acc["primary"], 1.0, 0.0), (acc["light"], 1.0, 0.2), ((255, 250, 246), 1.0, 0.5),
             (acc["light"], 1.0, 0.8), (acc["primary"], 1.0, 1.0)]
    for wm, al in ((0.26, 0.30), (0.10, 1.0)):
        cols = [(col, a * al, pos) for col, a, pos in stops]
        p = sk.Paint(AntiAlias=True, Style=sk.Paint.kStroke_Style, StrokeWidth=max(1.6, r * wm),
                     Shader=sweep(0, 0, cols, a_ring, a_ring + 360))
        c.save()
        c.translate(x, y)
        c.drawCircle(0, 0, r * 1.02, p)
        c.restore()


def pulse_ring(c, x, y, p, acc, r0=150, r1=326):
    """Soft photon-ring pulse spreading from the icon. p in 0..1."""
    if p <= 0 or p >= 1:
        return
    r = mix(r0, r1, ease_out(p))
    a = (1 - p) ** 2.0
    for wm, am in ((128, 0.018), (100, 0.026), (74, 0.036), (52, 0.048), (32, 0.062), (14, 0.085)):
        pt = sk.Paint(AntiAlias=True, Style=sk.Paint.kStroke_Style, StrokeWidth=wm,
                      Color=skcol(acc["light"], am * a))
        pt.setBlendMode(sk.BlendMode.kPlus)
        c.drawCircle(x, y, r, pt)


def glint(c, x, y, w, h, r, p, acc):
    """Glass sheen crossing a rounded card. p in 0..1."""
    if p <= 0 or p >= 1:
        return
    path = sk.Path()
    path.addRRect(sk.RRect.MakeRectXY(sk.Rect.MakeXYWH(x, y, w, h), r, r))
    c.save()
    c.clipPath(path, True)
    c.translate(x + w / 2, y + h / 2)
    c.rotate(-18)
    half = w * 0.62 + h * 0.34
    hh = w * 0.34 + h * 0.62
    bx = mix(-half, half, p)
    pt = sk.Paint(AntiAlias=True, Shader=linear((bx - 140, 0), (bx + 140, 0),
        [(acc["light"], 0.0), (acc["light"], 0.05), ((255, 250, 246), 0.11), (acc["light"], 0.05), (acc["light"], 0.0)]))
    pt.setBlendMode(sk.BlendMode.kPlus)
    c.drawRect(sk.Rect.MakeLTRB(bx - 150, -hh, bx + 150, hh), pt)
    c.restore()


# ------------------------------------------------------------------ shot 1: title (0.0 - 2.4)

def shot_title(c, t, acc):
    draw_room(c, t, acc, strength=0.95)
    push = 1.0 + 0.016 * ease(c01(t / 2.4))
    c.save()
    c.translate(960, 560)
    c.scale(push, push)
    c.translate(-960, -560)
    glow(c, 960, 360, 540, acc["primary"], 0.30)
    glow(c, 960, 360, 340, WARM, 0.17)
    bt = c01(t / 0.46)
    spring = 1 - (1 - bt) ** 3 * cos(bt * 5.6) * 0.82 if bt < 1 else 1.0
    sc = mix(0.92, 1.0, spring)
    size = 236
    soft_shadow(c, 960, 388 + 92, 140 * sc, 46 * sc, 0.55)
    c.save()
    c.translate(960, 388)
    c.scale(sc, sc)
    c.rotate(-3.2 * (1 - bt))
    draw_image(c, img("app_icon.png"), -size / 2, -size / 2, size, size)
    c.restore()
    for t0 in (0.92, 1.50):                                # two slow ring pulses around the icon
        pulse_ring(c, 960, 388, (t - t0) / 0.85, acc)
    a1 = 0.80 + 0.20 * span(t, 0.0, 0.25)
    text(c, "Void", 960, 586 + (1 - a1) * 8, 104, weight=820, col=INK, alpha=a1, rounded=True)
    a2 = 0.55 + 0.45 * span(t, 0.12, 0.46)
    text(c, "Deep clean your Mac.", 960, 664 + (1 - a2) * 8, 31, weight=500, col=INK, alpha=0.86 * a2)
    a3 = 0.22 + 0.78 * span(t, 0.34, 0.76)
    caps(c, "MACOS 15.4+   ·   APPLE SILICON", 960, 724, size=13.5, col=MUTED, alpha=0.90 * a3, align="c", tracking=0.26)
    c.restore()


# ------------------------------------------------------------------ shot 2: scan start screen (2.4 - 6.0)

SIDEBAR_TOOLS = [("Scan", "scan"), ("Clean", "sparkles"), ("Uninstall", "trash"),
                 ("Optimize", "wand"), ("Analyze", "pie"), ("Status", "pulse")]
FACTS = ["macOS 26.1", "Apple M3 Pro", "248 GB free"]
SECTIONS = [("User caches", "2,431 items", "4.8 GB"),
            ("Logs", "1,204 items", "1.4 GB"),
            ("Leftover app data", "583 items", "2.4 GB")]


def draw_scan(c, t, acc):
    X, Y, CW, CH = 340, 150, 1240, 720
    SW = 258
    path = glass(c, X, Y, CW, CH, 26, acc, fill=(13, 11, 34), alpha=0.94, shadow=0.62, rim=1.0)
    traffic_lights(c, X + 26, Y + 24)
    # sidebar tint + divider
    c.save()
    c.clipPath(path, True)
    rrect(c, X, Y, SW, CH, 0, fill=(21, 17, 52), alpha=0.55)
    c.drawLine(X + SW, Y, X + SW, Y + CH, sk.Paint(Color=skcol((255, 255, 255), 0.085), StrokeWidth=1.0))
    c.restore()
    orb(c, X + 43, Y + 64, 15, acc, t, glow_a=0.55)
    text(c, "Void", X + 79, Y + 54, 22, weight=750, col=INK, align="l")
    text(c, "Deep clean for your Mac", X + 79, Y + 75, 12, weight=500, col=MUTED, align="l")
    caps(c, "TOOLS", X + 24, Y + 112, size=11, col=MUTED, alpha=0.85)
    for i, (name, gname) in enumerate(SIDEBAR_TOOLS):
        ry = Y + 128 + i * 36
        sel = i == 0
        if sel:
            rrect(c, X + 14, ry, SW - 28, 34, 10, fill=acc["primary"], alpha=0.17)
            rrect(c, X + 14, ry, SW - 28, 34, 10, stroke=acc["primary"], alpha=0.42, sw=1.2)
            glow(c, X + 40, ry + 17, 42, acc["primary"], 0.20)
            rrect(c, X + 22, ry + 5, 24, 24, 7, shader=acc_shader(acc, X + 22, ry + 5, 24, 24))
            glyph(c, gname, X + 34, ry + 17, 18, (12, 10, 28))
            text(c, name, X + 58, ry + 17, 15.5, weight=650, col=INK, align="l")
        else:
            rrect(c, X + 22, ry + 5, 24, 24, 7, fill=(255, 255, 255), alpha=0.06)
            glyph(c, gname, X + 34, ry + 17, 17, MUTED, alpha=0.9)
            text(c, name, X + 58, ry + 17, 15.5, weight=550, col=MUTED, align="l")
    # This Mac
    ty = Y + 372
    caps(c, "THIS MAC", X + 24, ty, size=11, col=MUTED, alpha=0.85)
    rrect(c, X + 16, ty + 14, SW - 32, 104, 16, fill=(255, 255, 255), alpha=0.04)
    rrect(c, X + 16, ty + 14, SW - 32, 104, 16, stroke=(255, 255, 255), alpha=0.09, sw=1.0)
    for i, fact in enumerate(FACTS):
        fy = ty + 32 + i * 28
        circle(c, X + 32, fy, 3.0, fill=acc["light"], alpha=0.9)
        text(c, fact, X + 44, fy, 13, weight=500, col=MUTED, align="l")
    # footer
    c.drawLine(X + 16, Y + CH - 40, X + SW - 16, Y + CH - 40, sk.Paint(Color=skcol((255, 255, 255), 0.08), StrokeWidth=1.0))
    text(c, "Void 1.0.0", X + 24, Y + CH - 22, 11.5, weight=500, col=FAINT, align="l")
    text(c, "Fork of Mole · GPL-3.0", X + SW - 24, Y + CH - 22, 11.5, weight=500, col=FAINT, align="r")

    # main pane
    xm, xr = X + 284, X + CW - 26
    text(c, "8.6 GB", xm, Y + 76, 66, weight=750, col=INK, align="l", rounded=True)
    text(c, "possible saving", xm + 2, Y + 120, 17, weight=500, col=MUTED, align="l")
    tag(c, xr, Y + 68, "4,218 items", acc["light"])
    tag(c, xr, Y + 102, "6 optimizations", GOOD)
    caps(c, "SEND TO VOID", xm, Y + 158, size=11.5, col=MUTED, alpha=0.9)
    px, py, pw, ph = xm, Y + 172, xr - xm, 140
    rrect(c, px, py, pw, ph, 18, fill=(255, 255, 255), alpha=0.045)
    rrect(c, px, py, pw, ph, 18, stroke=(255, 255, 255), alpha=0.10, sw=1.0)
    for row, (gname, title, right) in enumerate((("sparkles", "Clean + leftovers", "8.6 GB  ·  4,218 items"),
                                                 ("wand", "Optimize", "6 tasks"))):
        cy = py + 35 + row * 70
        checkbox(c, px + 20, cy - 9, 18, True, acc)
        circle(c, px + 58, cy, 14, fill=acc["primary"], alpha=0.14)
        glyph(c, gname, px + 58, cy, 17, acc["light"])
        text(c, title, px + 82, cy, 17.5, weight=650, col=INK, align="l")
        text(c, right, px + pw - 22, cy, 14.5, weight=500, col=MUTED, align="r")
        if row == 0:
            c.drawLine(px + 18, py + 70, px + pw - 18, py + 70, sk.Paint(Color=skcol((255, 255, 255), 0.08), StrokeWidth=1.0))
    text(c, "Safe items are selected by default. The engine checks every item again at run time.",
         xm, py + ph + 22, 13.5, weight=500, col=MUTED, align="l")
    # what the scan found
    dy = py + ph + 46
    rrect(c, xm, dy, xr - xm, 156, 18, fill=(255, 255, 255), alpha=0.03)
    rrect(c, xm, dy, xr - xm, 156, 18, stroke=(255, 255, 255), alpha=0.08, sw=1.0)
    caps(c, "WHAT THE SCAN FOUND", xm + 22, dy + 26, size=11, col=MUTED, alpha=0.9)
    for i, (name, items, size) in enumerate(SECTIONS):
        ry = dy + 62 + i * 32
        text(c, name, xm + 22, ry, 15.5, weight=550, col=INK, align="l")
        text(c, items, xr - 170, ry, 13, weight=500, col=MUTED, align="r")
        text(c, size, xr - 22, ry, 15, weight=600, col=INK, align="r")
    # actions
    bx, by, bw, bh = xm, Y + CH - 86, 214, 50
    hover = span(t, 5.05, 5.22) * (1 - span(t, 5.4, 5.6))
    press = sin(pi * c01((t - 5.38) / 0.20)) if 5.38 <= t <= 5.58 else 0.0
    if hover > 0:
        glow(c, bx + bw / 2, by + bh / 2, 190, WARM, 0.26 * hover)
    rrect(c, bx, by, bw, bh, 16, shader=warm_shader(bx, by, bw, bh))
    rrect(c, bx, by, bw, bh, 16, stroke=(255, 255, 255), alpha=0.35 + 0.3 * hover, sw=1.4)
    glyph(c, "sparkles", bx + 34, by + bh / 2, 19, (32, 17, 8))
    text(c, "Send to Void", bx + 50, by + bh / 2, 16.5, weight=700, col=(32, 17, 8), align="l")
    pill(c, bx + bw + 14, by, 108, bh, "Slim", fill=(255, 255, 255), rim=(255, 255, 255), col=INK, size=16, weight=600, r=16,
         fill_alpha=0.07, rim_alpha=0.16)
    text(c, "Nothing is removed before you confirm.", xr, by + bh / 2, 13.5, weight=500, col=MUTED, align="r")
    # cursor: enters late in the shot and clicks Send to Void at 5.4 s
    if t >= 4.25:
        a_in = span(t, 4.25, 4.42)
        q = ease(c01((t - 4.32) / 0.80))
        cx = mix(1575, bx + 112, q)
        cy = mix(902, by + 28, q)
        if t > 5.5:
            drift = ease(c01((t - 5.5) / 0.4))
            cx += 10 * drift
            cy += 8 * drift
        draw_cursor(c, cx, cy, alpha=a_in, press=press)
        if T_PRESS <= t < T_PRESS + 0.5:
            ripple(c, bx + 112, by + 28, (t - T_PRESS) / 0.5, (255, 236, 210), 10, 64, 0.75, 3.0)
    glint(c, X, Y, CW, CH, 26, c01((t - 2.84) / 0.72), acc)
    glint(c, X, Y, CW, CH, 26, c01((t - 4.46) / 0.66), acc)


def shot_scan(c, t, acc):
    draw_room(c, t, acc, strength=0.82)
    headline(c, "Scan first. A scan removes nothing.", alpha=1.0, y=94, size=45)
    draw_scan(c, t, acc)


# ------------------------------------------------------------------ shot 3: the Void stage (6.0 - 9.6)

def shot_stage(c, t, acc):
    draw_room(c, t, acc, strength=0.80)
    headline(c, "Watch it go.", alpha=1.0, y=94, size=46)
    X, Y, CW, CH = 170, 146, 1580, 812
    path = glass(c, X, Y, CW, CH, 30, acc, fill=(11, 9, 31), alpha=0.91, shadow=0.55)
    cx, cy, R = 960, 542, 180
    done = t >= T_DONE
    # stage content, clipped to the glass card
    c.save()
    c.clipPath(path, True)
    boost = 0.0
    for ch in CHIPS:
        dt = t - ch["vanish"]
        if 0 <= dt < 0.45:
            boost += 0.55 * (1 - dt / 0.45) ** 1.5
    boost = min(1.0, boost)
    draw_blackhole(c, cx, cy, R, t, acc, pulse=done_pulse(t), boost=boost, chips=True, inner_stars=True)
    # soft scrims: top keeps the header clear, bottom keeps the counter clear
    rrect(c, X, Y, CW, 170, 0, shader=linear((0, 206), (0, 302), [(BASE, 0.90), (BASE, 0.0)]))
    rrect(c, X, 760, CW, CH - (760 - Y), 0, shader=linear((0, 760), (0, 862), [(BASE, 0.0), (BASE, 0.88)]))
    c.restore()
    # header (drawn after the stage so it stays crisp)
    orb(c, X + 58, Y + 52, 17, acc, t, glow_a=0.6)
    title = "Sent to Void" if done else "Sending to Void"
    sub = "The run finished." if done else "Each chip is a real item the engine reported."
    text(c, title, X + 98, Y + 42, 25, weight=700, col=INK, align="l")
    text(c, sub, X + 98, Y + 69, 14.5, weight=500, col=MUTED, align="l")
    if done:
        pill(c, X + CW - 196, Y + 32, 160, 40, "View History", shader=acc_shader(acc, X + CW - 196, Y + 32, 160, 40),
             col=(10, 10, 28), size=14.5, weight=700, r=14, glow_col=acc["primary"], glow_a=0.3)
    else:
        pill(c, X + CW - 142, Y + 32, 104, 40, "Stop", fill=(255, 255, 255), rim=(255, 255, 255), col=INK, size=14.5,
             weight=600, r=14, fill_alpha=0.07, rim_alpha=0.16, icon_name="stop")
    # status chip
    chip_txt = "Done" if done else "Sending to Void…"
    cw = text_width(chip_txt, 13.5, 650) + 40
    ch_x, ch_y = X + 34, Y + 104
    rrect(c, ch_x, ch_y, cw, 32, 16, fill=(255, 255, 255), alpha=0.06)
    rrect(c, ch_x, ch_y, cw, 32, 16, stroke=(255, 255, 255), alpha=0.14, sw=1.0)
    dot_a = 0.55 + 0.45 * sin(t * 7.0) if not done else 1.0
    circle(c, ch_x + 18, ch_y + 16, 4.2, fill=GOOD if done else acc["light"], alpha=dot_a)
    text(c, chip_txt, ch_x + 30, ch_y + 16, 13.5, weight=650, col=INK if done else MUTED, alpha=0.92, align="l")
    # counter under the hole
    mb, items = counter_at(t)
    text(c, fmt_size(mb), 960, 826, 82, weight=800, col=INK, rounded=True)
    text(c, f"{items:,} items sent to Void", 960, 888, 21, weight=500, col=MUTED)


# ------------------------------------------------------------------ shot 4: Uninstall (9.6 - 12.0) + Status (12.0 - 14.4)

APPS = [
    # name, version, size text, tile colours, glyph, glyph colour
    ("Xcode", "Version 15.4", "14.2 GB", ((64, 130, 255), (32, 78, 210)), "hammer", (255, 255, 255)),
    ("Adobe Photoshop 2024", "Version 25.9", "6.1 GB", ((16, 44, 92), (8, 24, 58)), "Ps", (92, 210, 255)),
    ("Final Cut Pro", "Version 11.0", "4.9 GB", ((52, 52, 62), (22, 22, 30)), "play", (255, 255, 255)),
    ("Keynote", "Version 14.1", "1.2 GB", ((64, 156, 255), (22, 98, 224)), "bars", (255, 255, 255)),
    ("Numbers", "Version 14.1", "892 MB", ((86, 200, 112), (32, 140, 72)), "grid4", (255, 255, 255)),
    ("Pages", "Version 14.1", "764 MB", ((255, 168, 72), (230, 108, 34)), "pen", (255, 255, 255)),
]


def app_tile(c, x, y, s, gname, cols, gcol):
    rrect(c, x, y, s, s, s * 0.26, shader=linear((x, y), (x + s, y + s), [(cols[0], 1.0), (cols[1], 1.0)]))
    rrect(c, x, y, s, s, s * 0.26, stroke=(255, 255, 255), alpha=0.20, sw=1.2)
    if gname == "Ps":
        text(c, "Ps", x + s / 2, y + s / 2 - 1, s * 0.46, weight=700, col=gcol, rounded=True)
    else:
        glyph(c, gname, x + s / 2, y + s / 2, s * 0.62, gcol)


def draw_uninstall(c, t, acc):
    X, Y, CW, CH = 470, 160, 980, 760
    glass(c, X, Y, CW, CH, 30, acc, fill=(13, 11, 34), alpha=0.93, shadow=0.55)
    orb(c, X + 50, Y + 56, 19, acc, t, glow_a=0.6)
    text(c, "Choose apps to uninstall", X + 96, Y + 42, 26, weight=700, col=INK, align="l")
    text(c, "Sorted by size, largest first.", X + 96, Y + 70, 14, weight=500, col=MUTED, align="l")
    # search field
    sx, sy, sw_, sh_ = X + 32, Y + 106, CW - 64, 44
    rrect(c, sx, sy, sw_, sh_, 14, fill=(255, 255, 255), alpha=0.055)
    rrect(c, sx, sy, sw_, sh_, 14, stroke=(255, 255, 255), alpha=0.11, sw=1.1)
    glyph(c, "search", sx + 26, sy + sh_ / 2, 17, MUTED, alpha=0.9)
    text(c, "Search apps", sx + 46, sy + sh_ / 2, 15, weight=500, col=FAINT, align="l")
    # rows
    clicked = span(t, T_UNINSTALL_CLICK, T_UNINSTALL_CLICK + 0.14)
    n_sel = 1 + (1 if t >= T_UNINSTALL_CLICK else 0)
    cursor_pos = None
    for i, (name, ver, size, cols, gname, gcol) in enumerate(APPS):
        ry = Y + 168 + i * 68
        rx, rw, rh = X + 32, CW - 64, 64
        selected = (i == 1) or (i == 0 and t >= T_UNINSTALL_CLICK)
        sel_a = 1.0 if i == 1 else (clicked if i == 0 else 0.0)
        hover = 0.0
        if i == 0 and t >= T_UNINSTALL_CLICK - 0.28:
            hover = span(t, T_UNINSTALL_CLICK - 0.28, T_UNINSTALL_CLICK - 0.12) * (1 - span(t, T_UNINSTALL_CLICK + 0.25, T_UNINSTALL_CLICK + 0.5))
        if sel_a > 0.01:
            rrect(c, rx, ry, rw, rh, 16, fill=acc["primary"], alpha=0.13 * sel_a)
            rrect(c, rx, ry, rw, rh, 16, stroke=acc["primary"], alpha=0.40 * sel_a, sw=1.3)
        elif hover > 0.01:
            rrect(c, rx, ry, rw, rh, 16, fill=(255, 255, 255), alpha=0.075 * hover)
            rrect(c, rx, ry, rw, rh, 16, stroke=(255, 255, 255), alpha=0.20 * hover, sw=1.1)
        else:
            rrect(c, rx, ry, rw, rh, 16, fill=(255, 255, 255), alpha=0.03)
            rrect(c, rx, ry, rw, rh, 16, stroke=(255, 255, 255), alpha=0.075, sw=1.0)
        app_tile(c, rx + 14, ry + 11, 42, gname, cols, gcol)
        text(c, name, rx + 70, ry + 23, 17.5, weight=650, col=INK, align="l")
        text(c, ver, rx + 70, ry + 44, 12.5, weight=500, col=MUTED, align="l")
        text(c, size, rx + rw - 66, ry + rh / 2, 15, weight=600, col=INK if selected else MUTED, alpha=0.92, align="r")
        checkbox(c, rx + rw - 42, ry + rh / 2 - 12, 24, selected, acc)
    # footer
    fy, fh = Y + CH - 92, 46
    pill(c, X + 32, fy + 4, 96, 38, "Select All", fill=(255, 255, 255), rim=(255, 255, 255), col=MUTED, size=13.5, weight=600, r=12, fill_alpha=0.055, rim_alpha=0.13)
    pill(c, X + 138, fy + 4, 74, 38, "Clear", fill=(255, 255, 255), rim=(255, 255, 255), col=MUTED, size=13.5, weight=600, r=12, fill_alpha=0.055, rim_alpha=0.13)
    pill(c, X + CW - 330, fy, 96, fh, "Cancel", fill=(255, 255, 255), rim=(255, 255, 255), col=INK, size=14.5, weight=600, r=15, fill_alpha=0.07, rim_alpha=0.16)
    bx, bw = X + CW - 222, 190
    glow(c, bx + bw / 2, fy + fh / 2, 170, WARM, 0.20)
    rrect(c, bx, fy, bw, fh, 15, shader=warm_shader(bx, fy, bw, fh))
    rrect(c, bx, fy, bw, fh, 15, stroke=(255, 255, 255), alpha=0.35, sw=1.3)
    label = "Uninstall 1 app" if n_sel == 1 else "Uninstall 2 apps"
    text(c, label, bx + bw / 2, fy + fh / 2, 15.5, weight=700, col=(32, 17, 8))
    # cursor: glides to the Xcode checkbox and clicks at 10.5 s
    if t >= 9.68:
        a_in = span(t, 9.68, 9.82)
        q = ease(c01((t - 9.72) / 0.56))
        tx, ty = X + 32 + (CW - 64) - 30, Y + 168 + 32
        cx = mix(1150, tx, q)
        cy = mix(690, ty, q)
        press = sin(pi * c01((t - T_UNINSTALL_CLICK) / 0.18)) if T_UNINSTALL_CLICK <= t <= T_UNINSTALL_CLICK + 0.18 else 0.0
        draw_cursor(c, cx, cy, alpha=a_in, press=press)
        if T_UNINSTALL_CLICK <= t < T_UNINSTALL_CLICK + 0.45:
            ripple(c, tx, ty, (t - T_UNINSTALL_CLICK) / 0.45, acc["light"], 10, 58, 0.70, 2.8)
    glint(c, X, Y, CW, CH, 30, c01((t - 10.98) / 0.70), acc)


def _sparkline(c, x, y, w, h, t, col, phase, width=2.6, fill=True):
    pts = []
    n = 44
    for k in range(n + 1):
        u = k / n
        v = (0.50 + 0.22 * sin(u * 6.4 + phase + t * 1.5) + 0.13 * sin(u * 15.5 - t * 2.1 + phase * 2)
             + 0.07 * sin(u * 31.0 + t * 3.0 + phase))
        v = max(0.06, min(0.94, v))
        pts.append((x + u * w, y + h - v * h))
    p = sk.Path()
    p.moveTo(*pts[0])
    for px, py in pts[1:]:
        p.lineTo(px, py)
    if fill:
        fp = sk.Path(p)
        fp.lineTo(x + w, y + h)
        fp.lineTo(x, y + h)
        fp.close()
        c.drawPath(fp, sk.Paint(AntiAlias=True, Shader=linear((x, y), (x, y + h), [(col, 0.20), (col, 0.0)])))
    c.drawPath(p, sk.Paint(AntiAlias=True, Color=skcol(col, 0.95), Style=sk.Paint.kStroke_Style, StrokeWidth=width,
                           StrokeCap=sk.Paint.kRound_Cap, StrokeJoin=sk.Paint.kRound_Join))


def draw_status(c, t, acc):
    X, Y, CW, CH = 410, 160, 1100, 760
    glass(c, X, Y, CW, CH, 30, acc, fill=(13, 11, 34), alpha=0.93, shadow=0.55)
    rrect(c, X + 32, Y + 30, 44, 44, 14, shader=acc_shader(acc, X + 32, Y + 30, 44, 44))
    glyph(c, "pulse", X + 54, Y + 52, 26, (12, 10, 28))
    text(c, "Status", X + 90, Y + 42, 26, weight=700, col=INK, align="l")
    text(c, "A live view of CPU, memory, disk, network and the busiest processes.", X + 90, Y + 70, 13.5, weight=500, col=MUTED, align="l")
    # live chip + stop button
    lw = 74
    rrect(c, X + CW - 32 - 100 - 12 - lw, Y + 34, lw, 30, 15, fill=GOOD, alpha=0.12)
    rrect(c, X + CW - 32 - 100 - 12 - lw, Y + 34, lw, 30, 15, stroke=GOOD, alpha=0.30, sw=1.0)
    circle(c, X + CW - 32 - 100 - 12 - lw + 18, Y + 49, 3.6, fill=GOOD, alpha=0.55 + 0.45 * sin(t * 6.0))
    text(c, "Live", X + CW - 32 - 100 - 12 - lw + 29, Y + 49, 13, weight=650, col=GOOD, align="l")
    pill(c, X + CW - 132, Y + 30, 100, 38, "Stop", shader=acc_shader(acc, X + CW - 132, Y + 30, 100, 38), col=(10, 10, 28),
         size=14, weight=700, r=13, icon_name="stop")
    # meta line
    mx, mr = X + 32, X + CW - 32
    text(c, "MacBook Pro  ·  macOS 26.1  ·  Up 3d 4h  ·  412 processes", mx, Y + 108, 13, weight=500, col=MUTED, align="l")
    circle(c, mr - 82, Y + 108, 3.6, fill=GOOD)
    text(c, "Health 98", mr, Y + 108, 13, weight=600, col=GOOD, align="r")
    # KPI tiles
    kp = [("CPU", "24%", "10 logical cores", 0.24, "bar"),
          ("MEMORY", "11.2 GB", "of 18 GB", 0.62, "bar"),
          ("STORAGE", "318 GB", "of 512 GB", 0.62, "bar"),
          ("NETWORK", "1.4 MB/s", "down · 220 KB/s up", None, "spark")]
    kw, kg = 252, 14
    for i, (label, value, sub, frac, kind) in enumerate(kp):
        kx, ky, kh = mx + i * (kw + kg), Y + 130, 94
        rrect(c, kx, ky, kw, kh, 16, fill=(255, 255, 255), alpha=0.04)
        rrect(c, kx, ky, kw, kh, 16, stroke=(255, 255, 255), alpha=0.09, sw=1.0)
        caps(c, label, kx + 16, ky + 22, size=10.5, col=MUTED, alpha=0.9)
        text(c, value, kx + 16, ky + 52, 26, weight=750, col=INK, align="l", rounded=True)
        if kind == "bar":
            text(c, sub, kx + kw - 16, ky + 22, 11.5, weight=500, col=MUTED, align="r")
            rrect(c, kx + 16, ky + 76, kw - 32, 5, 2.5, fill=(255, 255, 255), alpha=0.09)
            rrect(c, kx + 16, ky + 76, max(6, (kw - 32) * frac), 5, 2.5, shader=linear((kx + 16, ky + 76), (kx + kw - 16, ky + 76), [(acc["primary"], 1.0), (acc["light"], 1.0)]))
        else:
            _sparkline(c, kx + 16, ky + 66, kw - 32, 22, t, acc["light"], 0.3, 2.0, False)
    # detail cards
    dy, dh = Y + 238, 242
    dw = 517
    for i, title in enumerate(("CPU cores", "Network")):
        dx = mx + i * (dw + 16)
        rrect(c, dx, dy, dw, dh, 18, fill=(255, 255, 255), alpha=0.035)
        rrect(c, dx, dy, dw, dh, 18, stroke=(255, 255, 255), alpha=0.09, sw=1.0)
        caps(c, title.upper(), dx + 20, dy + 28, size=11, col=MUTED, alpha=0.9)
    # CPU cores card
    dx = mx
    text(c, "10 logical", dx + dw - 20, dy + 28, 12, weight=500, col=MUTED, align="r")
    loads = [0.34, 0.22, 0.46, 0.18, 0.52, 0.30, 0.64, 0.26, 0.38, 0.21]
    bw_, gap = 27, 21
    base_y = dy + dh - 34
    for i, load in enumerate(loads):
        v = max(0.08, min(0.94, load + 0.06 * sin(t * 2.3 + i * 1.7)))
        bx_ = dx + 24 + i * (bw_ + gap)
        rrect(c, bx_, dy + 58, bw_, base_y - (dy + 58), 8, fill=(255, 255, 255), alpha=0.055)
        hgt = (base_y - (dy + 58)) * v
        rrect(c, bx_, base_y - hgt, bw_, hgt, 8, shader=linear((bx_, base_y - hgt), (bx_, base_y), [(acc["light"], 0.95), (acc["primary"], 0.95)]))
        circle(c, bx_ + bw_ / 2, base_y + 12, 0, fill=None)
    # Network card
    dx = mx + dw + 16
    text(c, "en0 · Wi-Fi", dx + dw - 20, dy + 28, 12, weight=500, col=MUTED, align="r")
    text(c, "1.4 MB/s", dx + 20, dy + 68, 24, weight=750, col=INK, align="l", rounded=True)
    text(c, "down", dx + 20, dy + 94, 12, weight=500, col=MUTED, align="l")
    text(c, "220 KB/s", dx + 250, dy + 68, 24, weight=750, col=INK, align="l", rounded=True)
    text(c, "up", dx + 250, dy + 94, 12, weight=500, col=MUTED, align="l")
    _sparkline(c, dx + 20, dy + 118, dw - 40, 100, t, acc["light"], 0.3, 2.6, True)
    _sparkline(c, dx + 20, dy + 118, dw - 40, 100, t, GOOD, 1.9, 2.2, False)
    # processes card
    py_ = Y + 494
    ph_ = 240
    rrect(c, mx, py_, CW - 64, ph_, 18, fill=(255, 255, 255), alpha=0.035)
    rrect(c, mx, py_, CW - 64, ph_, 18, stroke=(255, 255, 255), alpha=0.09, sw=1.0)
    caps(c, "PROCESSES", mx + 20, py_ + 26, size=11, col=MUTED, alpha=0.9)
    text(c, "412 total", mx + CW - 84, py_ + 26, 12, weight=500, col=MUTED, align="r")
    cols = [(mx + 20, "PROCESS", "l"), (mx + CW - 64 - 190, "CPU", "r"), (mx + CW - 64 - 20, "MEMORY", "r")]
    for cx_, label, al in cols:
        caps(c, label, cx_, py_ + 58, size=9.8, col=FAINT, alpha=0.95, align=al)
    procs = [("WindowServer", "12.4%", "1.8 GB"), ("Xcode", "8.1%", "2.4 GB"),
             ("Void", "2.6%", "186 MB"), ("Safari", "1.9%", "1.2 GB")]
    for i, (name, cpu, mem) in enumerate(procs):
        ry = py_ + 86 + i * 34
        if i:
            c.drawLine(mx + 20, ry - 17, mx + CW - 84, ry - 17, sk.Paint(Color=skcol((255, 255, 255), 0.055), StrokeWidth=1.0))
        text(c, name, mx + 20, ry, 15, weight=600 if name == "Void" else 550, col=acc["light"] if name == "Void" else INK, align="l")
        text(c, cpu, mx + CW - 64 - 190, ry, 14, weight=500, col=MUTED, align="r")
        text(c, mem, mx + CW - 64 - 20, ry, 14, weight=500, col=MUTED, align="r")
    glint(c, X, Y, CW, CH, 30, c01((t - 12.86) / 0.66), acc)


def shot_features(c, t, acc):
    draw_room(c, t, acc, strength=0.80)
    headline(c, "Whole apps, gone. Live stats, one click away.", alpha=1.0, y=92, size=42)
    if t < T_STATUS:
        draw_uninstall(c, t, acc)
    else:
        draw_status(c, t, acc)


# ------------------------------------------------------------------ shot 5: safety (14.4 - 16.8)

def shot_safety(c, t, acc):
    draw_room(c, t, acc, strength=0.80)
    headline(c, "Dry run everywhere. Nothing runs blind.", alpha=1.0, y=94, size=44)
    # left card: Clean console with Dry run on
    X, Y, CW, CH = 220, 160, 840, 760
    glass(c, X, Y, CW, CH, 30, acc, fill=(13, 11, 34), alpha=0.93, shadow=0.55)
    rrect(c, X + 32, Y + 34, 46, 46, 14, shader=acc_shader(acc, X + 32, Y + 34, 46, 46))
    glyph(c, "sparkles", X + 55, Y + 57, 26, (12, 10, 28))
    text(c, "Clean", X + 94, Y + 44, 26, weight=700, col=INK, align="l")
    text(c, "Caches, logs and leftovers from removed apps.", X + 94, Y + 72, 13.5, weight=500, col=MUTED, align="l")
    # Run button
    rb_x, rb_y, rb_w, rb_h = X + CW - 134, Y + 34, 104, 44
    hover = span(t, 15.38, 15.52) * (1 - span(t, 15.6, 15.82))
    press = sin(pi * c01((t - 15.58) / 0.20)) if 15.58 <= t <= 15.78 else 0.0
    rrect(c, rb_x, rb_y, rb_w, rb_h, 14, shader=acc_shader(acc, rb_x, rb_y, rb_w, rb_h))
    rrect(c, rb_x, rb_y, rb_w, rb_h, 14, stroke=(255, 255, 255), alpha=0.30 + 0.35 * hover, sw=1.3)
    if hover > 0:
        glow(c, rb_x + rb_w / 2, rb_y + rb_h / 2, 150, acc["primary"], 0.30 * hover)
    glyph(c, "play", rb_x + 28, rb_y + rb_h / 2, 15, (10, 10, 28))
    text(c, "Run", rb_x + 42, rb_y + rb_h / 2, 16, weight=700, col=(10, 10, 28), align="l")
    # Dry run row
    dr_x, dr_y, dr_w, dr_h = X + 32, Y + 112, CW - 64, 64
    rrect(c, dr_x, dr_y, dr_w, dr_h, 18, fill=(255, 255, 255), alpha=0.045)
    rrect(c, dr_x, dr_y, dr_w, dr_h, 18, stroke=(255, 255, 255), alpha=0.10, sw=1.0)
    text(c, "Dry run", dr_x + 24, dr_y + 24, 17, weight=650, col=INK, align="l")
    text(c, "Preview only — nothing is deleted.", dr_x + 24, dr_y + 45, 12.5, weight=500, col=MUTED, align="l")
    text(c, "On", dr_x + dr_w - 84, dr_y + dr_h / 2, 14, weight=650, col=acc["light"], align="r")
    switch(c, dr_x + dr_w - 74, dr_y + 16, True, acc)
    # console preview
    cx0, cy0, cw0, ch0 = X + 32, Y + 196, CW - 64, 536
    rrect(c, cx0, cy0, cw0, ch0, 18, fill=(5, 5, 14), alpha=0.85)
    rrect(c, cx0, cy0, cw0, ch0, 18, stroke=(255, 255, 255), alpha=0.10, sw=1.0)
    for i in range(3):
        circle(c, cx0 + 22 + i * 16, cy0 + 24, 4.2, fill=(255, 255, 255), alpha=0.18)
    caps(c, "CONSOLE", cx0 + 74, cy0 + 24, size=10.5, col=MUTED, alpha=0.85)
    text(c, "void clean --dry-run", cx0 + cw0 - 20, cy0 + 24, 12.5, weight=500, col=FAINT, align="r")
    c.drawLine(cx0, cy0 + 46, cx0 + cw0, cy0 + 46, sk.Paint(Color=skcol((255, 255, 255), 0.08), StrokeWidth=1.0))
    idle_a = 1 - span(t, 15.58, 15.70)
    if idle_a > 0.004:
        text(c, "Ready. Press Run to preview this tool.", cx0 + 26, cy0 + 84, 16.5, weight=500, col=FAINT, alpha=0.85 * idle_a, align="l")
    lines = [(T_RUN_CLICK + 0.10, "$ void clean --dry-run", INK, 600, None),
             (15.86, "Scanning ~/Library/Caches…", MUTED, 500, None),
             (16.02, "Scanning ~/Library/Logs…", MUTED, 500, None),
             (16.18, "would remove 4,218 items · 8.6 GB", INK, 600, None),
             (16.34, "Dry run finished — nothing was deleted.", GOOD, 650, "check")]
    ys = [84, 124, 160, 196, 256]
    for (tl, line, col, wt, mark), ly in zip(lines, ys):
        a = span(t, tl, tl + 0.12)
        if a <= 0.004:
            continue
        y_off = (1 - a) * 6
        if mark == "check":
            rrect(c, cx0 + 18, cy0 + ly - 22, cw0 - 36, 44, 12, fill=GOOD, alpha=0.10 * a)
            rrect(c, cx0 + 18, cy0 + ly - 22, cw0 - 36, 44, 12, stroke=GOOD, alpha=0.28 * a, sw=1.1)
            circle(c, cx0 + 44, cy0 + ly, 11, fill=GOOD, alpha=0.18 * a)
            glyph(c, "check", cx0 + 44, cy0 + ly, 14, GOOD, a, sw=0.18)
            text(c, line, cx0 + 66, cy0 + ly + y_off, 17, weight=wt, col=col, alpha=a, align="l")
        else:
            if line.startswith("$"):
                text(c, "$", cx0 + 26, cy0 + ly + y_off, 17, weight=700, col=acc["light"], alpha=a, align="l")
                text(c, line[2:], cx0 + 44, cy0 + ly + y_off, 17, weight=wt, col=col, alpha=a, align="l")
            else:
                text(c, line, cx0 + 26, cy0 + ly + y_off, 17, weight=wt, col=col, alpha=a, align="l")
    glint(c, X, Y, CW, CH, 30, c01((t - 14.66) / 0.66), acc)
    # cursor: glides to Run and clicks at 15.6 s
    if t >= 14.62:
        a_in = span(t, 14.62, 14.78)
        q = ease(c01((t - 14.70) / 0.72))
        tx, ty = rb_x + 52, rb_y + 22
        cx = mix(1128, tx, q)
        cy = mix(520, ty, q)
        if t > 15.82:
            dr = ease(c01((t - 15.82) / 0.6))
            cx += 46 * dr
            cy += 26 * dr
        draw_cursor(c, cx, cy, alpha=a_in, press=press)
        if T_RUN_CLICK <= t < T_RUN_CLICK + 0.45:
            ripple(c, tx, ty, (t - T_RUN_CLICK) / 0.45, (255, 255, 255), 10, 58, 0.70, 2.8)

    # right column: two cards
    RX, RW = 1090, 610
    # Trash by default
    ty0, th0 = Y, 360
    glass(c, RX, ty0, RW, th0, 30, acc, fill=(13, 11, 34), alpha=0.93, shadow=0.50)
    rrect(c, RX + 36, ty0 + 34, 58, 58, 18, fill=WARM, alpha=0.20)
    rrect(c, RX + 36, ty0 + 34, 58, 58, 18, stroke=(255, 255, 255), alpha=0.16, sw=1.2)
    glyph(c, "trash", RX + 65, ty0 + 63, 30, CREAM)
    text(c, "Trash by default", RX + 36, ty0 + 138, 28, weight=700, col=INK, align="l", rounded=True)
    text(c, "Uninstall moves app files to the Trash,", RX + 36, ty0 + 190, 19.5, weight=500, col=MUTED, alpha=0.95, align="l")
    text(c, "so you can put them back.", RX + 36, ty0 + 221, 19.5, weight=500, col=MUTED, alpha=0.95, align="l")
    tw_ = text_width("Files stay recoverable", 13.5, 650) + 40
    rrect(c, RX + 36, ty0 + 268, tw_, 34, 17, fill=GOOD, alpha=0.11)
    rrect(c, RX + 36, ty0 + 268, tw_, 34, 17, stroke=GOOD, alpha=0.28, sw=1.1)
    circle(c, RX + 54, ty0 + 285, 3.6, fill=GOOD)
    text(c, "Files stay recoverable", RX + 64, ty0 + 285, 13.5, weight=650, col=GOOD, align="l")
    # History
    hy0, hh0 = Y + 382, 378
    glass(c, RX, hy0, RW, hh0, 30, acc, fill=(13, 11, 34), alpha=0.93, shadow=0.50)
    rrect(c, RX + 36, hy0 + 32, 52, 52, 16, fill=acc["primary"], alpha=0.18)
    rrect(c, RX + 36, hy0 + 32, 52, 52, 16, stroke=(255, 255, 255), alpha=0.16, sw=1.2)
    glyph(c, "clock", RX + 62, hy0 + 58, 28, acc["light"])
    text(c, "History", RX + 36, hy0 + 120, 28, weight=700, col=INK, align="l", rounded=True)
    text(c, "Every cleanup and uninstall is written to an", RX + 36, hy0 + 164, 17.5, weight=500, col=MUTED, alpha=0.95, align="l")
    text(c, "undo log. Open History to put files back.", RX + 36, hy0 + 191, 17.5, weight=500, col=MUTED, alpha=0.95, align="l")
    for i, (name, detail, when) in enumerate((("Clean", "8.6 GB", "just now"), ("Uninstall", "Xcode", "2 days ago"))):
        ry = hy0 + 228 + i * 46
        rrect(c, RX + 36, ry, RW - 72, 38, 12, fill=(255, 255, 255), alpha=0.045)
        rrect(c, RX + 36, ry, RW - 72, 38, 12, stroke=(255, 255, 255), alpha=0.085, sw=1.0)
        circle(c, RX + 56, ry + 19, 3.4, fill=acc["light"], alpha=0.9)
        text(c, name, RX + 68, ry + 19, 14.5, weight=650, col=INK, align="l")
        text(c, detail, RX + 68 + text_width(name, 14.5, 650) + 12, ry + 19, 13.5, weight=500, col=MUTED, align="l")
        text(c, "Undo", RX + RW - 58, ry + 19, 14, weight=650, col=acc["light"], align="r")
        text(c, when, RX + RW - 110, ry + 19, 12.5, weight=500, col=FAINT, align="r")


# ------------------------------------------------------------------ shot 6: end card (16.8 - 19.2)

def _orbit(c, cx, cy, r, t, acc, alpha):
    if alpha <= 0.004:
        return
    c.save()
    c.translate(cx, cy)
    c.rotate(-12.6)
    c.scale(1, 0.50)
    a0 = degrees(t * 0.7) + 180
    cols = [(acc["primary"], 0.0, 0.0), (acc["primary"], 0.55, 0.12), (acc["light"], 1.0, 0.28),
            ((255, 250, 246), 0.95, 0.36), (acc["primary"], 0.5, 0.52), (acc["primary"], 0.0, 0.72),
            (acc["primary"], 0.0, 1.0)]
    for wm, al in ((0.11, 0.24), (0.028, 1.0)):
        c2 = [(col, a * al * alpha, pos) for col, a, pos in cols]
        p = sk.Paint(AntiAlias=True, Style=sk.Paint.kStroke_Style, StrokeWidth=r * wm,
                     Shader=sweep(0, 0, c2, a0, a0 + 360))
        c.drawCircle(0, 0, r, p)
    c.restore()


def shot_end(c, t, acc):
    lt = t - T_END
    draw_room(c, t, acc, strength=0.95)
    push = 1.0 + 0.014 * ease(c01(lt / 2.4))
    c.save()
    c.translate(960, 560)
    c.scale(push, push)
    c.translate(-960, -560)
    glow(c, 960, 360, 560, acc["primary"], 0.30)
    glow(c, 960, 360, 360, WARM, 0.16)
    _orbit(c, 960, 372, 238, t, acc, 0.45 + 0.55 * span(lt, 0.0, 0.5))
    bt = c01(lt / 0.46)
    spring = 1 - (1 - bt) ** 3 * cos(bt * 5.6) * 0.82 if bt < 1 else 1.0
    sc = mix(0.93, 1.0, spring)
    size = 212
    soft_shadow(c, 960, 372 + 86, 126 * sc, 42 * sc, 0.55)
    c.save()
    c.translate(960, 372)
    c.scale(sc, sc)
    c.rotate(-2.8 * (1 - bt))
    draw_image(c, img("app_icon.png"), -size / 2, -size / 2, size, size)
    c.restore()
    a1 = 0.78 + 0.22 * span(lt, 0.0, 0.24)
    text(c, "Void", 960, 566 + (1 - a1) * 8, 104, weight=820, col=INK, alpha=a1, rounded=True)
    a2 = 0.45 + 0.55 * span(lt, 0.05, 0.36)
    text(c, "Deep clean, uninstall, optimize.", 960, 644 + (1 - a2) * 8, 30, weight=500, col=INK, alpha=0.88 * a2)
    a3 = 0.25 + 0.75 * span(lt, 0.24, 0.60)
    caps(c, "FOR MACOS   ·   FREE AND OPEN SOURCE", 960, 702, size=13.5, col=MUTED, alpha=0.90 * a3, align="c", tracking=0.26)
    c.restore()
    a4 = 0.15 + 0.85 * span(lt, 0.36, 0.76)
    text(c, "A fork of Mole  ·  GPL-3.0", 960, 1026, 13.5, weight=500, col=FAINT, alpha=0.95 * a4)


# ------------------------------------------------------------------ scene router

def scene(t, frame):
    c = K.surface().getCanvas()
    c.save()
    c.resetMatrix()
    acc = accent(t)
    if frame < CUTS[1]:
        shot_title(c, t, acc)
    elif frame < CUTS[2]:
        shot_scan(c, t, acc)
    elif frame < CUTS[3]:
        shot_stage(c, t, acc)
    elif frame < CUTS[5]:
        shot_features(c, t, acc)        # Uninstall 9.6-12.0, Status 12.0-14.4
    elif frame < CUTS[6]:
        shot_safety(c, t, acc)
    else:
        shot_end(c, t, acc)
    c.restore()
    return grab()


def render_frame(frame):
    return scene(frame / FPS, frame)


# ------------------------------------------------------------------ CLI

def cmd_still(times):
    OUT.mkdir(exist_ok=True)
    for t in times:
        rgb = render_frame(int(round(t * FPS)))
        path = OUT / f"still_{t:05.2f}.jpg"
        save_jpg(path, rgb)
        print(path, rgb.shape)


def cmd_sheet(times, name="sheet.jpg"):
    OUT.mkdir(exist_ok=True)
    tiles = []
    for t in times:
        small = cv2.resize(render_frame(int(round(t * FPS))), (640, 360), interpolation=cv2.INTER_AREA)
        cv2.putText(small, f"{t:.2f}", (8, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        tiles.append(small)
    while len(tiles) % 3:
        tiles.append(np.zeros_like(tiles[0]))
    sheet = np.vstack([np.hstack(tiles[i:i + 3]) for i in range(0, len(tiles), 3)])
    path = OUT / name
    save_jpg(path, sheet)
    print(path, sheet.shape)


def cmd_photos():
    """README stills: one hero with copy, then clean feature photos with no copy or cursor."""
    global SILENT_COPY, HIDE_CURSOR
    PHOTOS.mkdir(exist_ok=True)
    keep = (SILENT_COPY, HIDE_CURSOR)
    shots = [
        ("hero.jpg", 2.05, False, True),
        ("feature-scan.jpg", 3.70, True, True),
        ("feature-void.jpg", 9.42, True, True),
        ("feature-uninstall.jpg", 11.30, True, True),
        ("feature-status.jpg", 13.20, True, True),
        ("feature-dry-run.jpg", 16.58, True, True),
    ]
    for name, t, silent, hide in shots:
        SILENT_COPY, HIDE_CURSOR = silent, hide
        rgb = render_frame(int(round(t * FPS)))
        save_jpg(PHOTOS / name, rgb, quality=95)
        print(PHOTOS / name, rgb.shape)
    SILENT_COPY, HIDE_CURSOR = keep


def _inputs():
    return [str(HERE / "film.py"), str(HERE / "covers.py"), str(HERE / "skia_kit.py"),
            str(HERE / "assets" / "app_icon.png"), str(HERE / "assets" / "backdrop_icon.png")]


def cmd_render():
    import stage as st
    OUT.mkdir(exist_ok=True)
    out = OUT / "picture.mp4"
    st.render(scene, str(out), SECONDS, fps=FPS, samples=1, threads=2, cuts=CUTS, crf=15,
              cache=str(OUT / "parts"), inputs=_inputs(), revision="take-1")
    print(out)


def cmd_final():
    import stage as st
    out = HERE / "Void-Launch.mp4"
    st.finish(str(OUT / "picture.mp4"), str(out), SECONDS, FPS, bed=(str(HERE / "audio" / "score.wav"), 0.0), lufs=-14.5)
    print(out)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "sheet"
    if cmd == "still":
        cmd_still([float(x) for x in sys.argv[2:]])
    elif cmd == "sheet":
        cmd_sheet([float(x) for x in sys.argv[2:]])
    elif cmd == "photos":
        cmd_photos()
    elif cmd == "render":
        cmd_render()
    elif cmd == "final":
        cmd_final()
    else:
        raise SystemExit(f"unknown command {cmd}")
