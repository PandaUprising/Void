"""Two-shot skeleton for a code-drawn launch film (6.0 s, 1920 x 1080, 60 fps).

Copied unchanged from the launch-film skill kit as a reference for the scene
contract. The Void film lives in film.py.
"""
import sys
from math import cos
from pathlib import Path

import cv2
import numpy as np

import skia_kit as K
from skia_kit import (W, H, WHITE, draw_bg, glow, text, rrect, circle, soft_shadow, icon, cursor, ripple,
                      progress_bar, span, c01, ease, ease_out, mix, mix_acc, grab, save_jpg)

HERE = Path(__file__).resolve().parent
K.ASSETS = HERE / "assets"
OUT = HERE / "out"
STAGE_DIR = str(HERE / "tools" / "cinetic-studio")
if STAGE_DIR not in sys.path:
    sys.path.insert(0, STAGE_DIR)

SECONDS, FPS = 6.0, 60
F_TOTAL = int(round(SECONDS * FPS))
CUTS = [0, 180]
T_SWEEP = 3.0

AC = {
    "coral": {"primary": (255, 107, 74), "light": (255, 170, 140), "glow1": (255, 86, 86), "glow2": (70, 96, 255)},
    "ocean": {"primary": (53, 194, 208), "light": (150, 236, 240), "glow1": (26, 132, 190), "glow2": (120, 60, 230)},
}


def accent(t):
    if t < T_SWEEP:
        return AC["coral"]
    if t < T_SWEEP + 0.5:
        return mix_acc(AC["coral"], AC["ocean"], ease((t - T_SWEEP) / 0.5))
    return AC["ocean"]


def shot_one(c, t, acc):
    draw_bg(c, acc, t, base=(10, 9, 14), strength=1.0)
    text(c, "Product Name", 960, 560, 96, weight=820, col=WHITE, rounded=True)


def shot_two(c, t, acc):
    draw_bg(c, acc, t, base=(10, 9, 15), strength=0.9)
    text(c, "One change per shot.", 960, 96, 46, weight=600, col=WHITE)


def scene(t, frame):
    c = K.surface().getCanvas()
    c.save()
    c.resetMatrix()
    acc = accent(t)
    if frame < CUTS[1]:
        shot_one(c, t, acc)
    else:
        shot_two(c, t, acc)
    c.restore()
    return grab()


if __name__ == "__main__":
    print("Reference skeleton only. Use film.py for the Void launch film.")
