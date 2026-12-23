"""skia_kit: measured, code-drawn motion graphics on a Skia CPU surface.

Copied from the launch-film skill kit. One change: when the macOS SF Pro
variable fonts are not on disk, SF Pro static OTFs are read from VOID_FONT_DIR
(never shipped in this repo).
"""
import os
from functools import lru_cache
from math import pi, sin, cos, radians
from pathlib import Path

import cv2
import numpy as np
import skia as sk
import uharfbuzz as hb

W, H, FPS = 1920, 1080, 60
WHITE = (245, 239, 230)
INK = (21, 21, 26)
FONT = "/System/Library/Fonts/SFNS.ttf"                 # SF Pro: variable axes wght, opsz
FONT_ROUND = "/System/Library/Fonts/SFNSRounded.ttf"    # SF Pro Rounded: axis wght
FONT_DIR = os.environ.get("VOID_FONT_DIR", "/tmp/fonts")
_STATIC_WEIGHTS = ((100, "Ultralight"), (200, "Thin"), (300, "Light"), (400, "Regular"),
                   (500, "Medium"), (600, "Semibold"), (700, "Bold"), (800, "Heavy"), (900, "Black"))
ASSETS = Path(__file__).resolve().parent / "assets"
SAMP = sk.SamplingOptions(sk.FilterMode.kLinear, sk.MipmapMode.kLinear)

# ------------------------------------------------------------------ surface


_SURF = None


def surface():
    """Shared CPU Skia surface (recreated if W/H change)."""
    global _SURF
    if _SURF is None or _SURF.width() != W or _SURF.height() != H:
        _SURF = sk.Surface(W, H)
    return _SURF


def grab() -> np.ndarray:
    """Snapshot the surface as an RGB uint8 array (H, W, 3)."""
    data = surface().makeImageSnapshot().toarray(colorType=sk.kRGBA_8888_ColorType,
                                                 alphaType=sk.kPremul_AlphaType)
    return cv2.cvtColor(data, cv2.COLOR_RGBA2RGB)


def save_jpg(path, rgb, quality=94):
    """Write an RGB frame (or a BGR-read contact sheet) to a JPG."""
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(path), cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, quality])


# ------------------------------------------------------------------ timing / colour


def c01(x):
    return max(0.0, min(1.0, x))


def ease(x):
    x = c01(x)
    return x * x * (3 - 2 * x)


def ease_out(x):
    x = c01(x)
    return 1 - (1 - x) ** 3


def ease_in(x):
    x = c01(x)
    return x ** 3


def span(t, a, b, fn=ease):
    """0 before a, rises to 1 at b and stays 1. For exits use (1 - span(t, a, b, ease_in))."""
    if t <= a:
        return 0.0
    if t >= b:
        return 1.0
    return fn((t - a) / (b - a))


def mix(a, b, p):
    return a + (b - a) * p


def hex_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def skcol(rgb, a=1.0):
    """(r,g,b) 0..255 + alpha -> skia Colour4f."""
    return sk.Color4f(rgb[0] / 255.0, rgb[1] / 255.0, rgb[2] / 255.0, max(0.0, min(1.0, a)))


def mix_rgb(a, b, p):
    p = c01(p)
    return tuple(a[i] + (b[i] - a[i]) * p for i in range(3))


def mix_acc(a, b, p):
    """Blend two accent dicts. Values may be RGB tuples or tuples of RGB tuples (3-stop labels)."""
    out = {}
    for k in a:
        va, vb = a[k], b[k]
        if isinstance(va[0], (tuple, list)):
            out[k] = tuple(mix_rgb(x, y, p) for x, y in zip(va, vb))
        else:
            out[k] = mix_rgb(va, vb, p)
    return out


@lru_cache(maxsize=None)
def img(name: str) -> sk.Image:
    """Load artwork from ASSETS (cached; call img.cache_clear() after changing ASSETS)."""
    path = ASSETS / name
    if not path.exists():
        raise FileNotFoundError(f"{path} not found - set skia_kit.ASSETS to your artwork folder")
    return sk.Image.open(str(path)).withDefaultMipmaps()


# ------------------------------------------------------------------ text (HarfBuzz shaping + Skia outlines)


@lru_cache(maxsize=32)
def font_instance(file, axes_tuple):
    """HarfBuzz font + matching Skia typeface at the requested variable-font axes.

    Uses the system SF Pro variable fonts on macOS. Elsewhere it reads SF Pro
    static OTFs from VOID_FONT_DIR (not shipped here because of Apple's licence).
    """
    path = Path(file)
    variable = path.exists()
    if not variable:
        rounded = Path(file).name == Path(FONT_ROUND).name
        wght = dict(axes_tuple or ()).get("wght", 400)
        nearest = min(_STATIC_WEIGHTS, key=lambda x: abs(x[0] - wght))[1]
        family = "SF-Pro-Rounded" if rounded else "SF-Pro-Display"
        path = Path(FONT_DIR) / f"{family}-{nearest}.otf"
        if not path.exists():
            raise FileNotFoundError(f"{path} not found - set VOID_FONT_DIR to a folder of SF Pro OTFs")
    data = path.read_bytes()
    face = hb.Face(data)
    tf = sk.Typeface.MakeFromData(sk.Data.MakeWithCopy(data))
    hb_font = hb.Font(face)
    if variable and axes_tuple:
        hb_font.set_variations(dict(axes_tuple))
        position = sk.FontArguments.VariationPosition
        coords = position.Coordinates(
            [position.Coordinate(int.from_bytes(k.encode("ascii"), "big"), v) for k, v in axes_tuple]
        )
        args = sk.FontArguments().setVariationDesignPosition(position(coords))
        tf = tf.makeClone(args)
    return hb_font, sk.Font(tf, face.upem), face.upem


@lru_cache(maxsize=1024)
def text_shape(text, size, weight, rounded, tracking):
    """Outline one line with HarfBuzz advances and Skia glyph paths -> (path, ink_width, ink_height)."""
    file = FONT_ROUND if rounded else FONT
    axes = [("wght", weight)]
    if not rounded:
        axes.append(("opsz", 96 if size >= 56 else 24))
    hb_font, sk_font, upem = font_instance(file, tuple(axes))
    buf = hb.Buffer()
    buf.add_str(text)
    buf.guess_segment_properties()
    hb.shape(hb_font, buf, {})
    run = sk.Path()
    pos = 0.0
    prev = None
    for info, p in zip(buf.glyph_infos, buf.glyph_positions):
        if prev is not None and info.cluster != prev:
            pos += upem * tracking
        path = sk_font.getPath(info.codepoint)
        if path is not None and not path.isEmpty():
            run.addPath(path, pos + p.x_offset, -p.y_offset)
        pos += p.x_advance
        prev = info.cluster
    b = run.computeTightBounds()
    centred = sk.Path()
    centred.addPath(run, -b.left(), -(b.top() + b.bottom()) * 0.5)
    scale = size / upem
    out = sk.Path()
    centred.transform(sk.Matrix.MakeAll(scale, 0, 0, 0, scale, 0, 0, 0, 1), out)
    l, t, r, bt = out.computeTightBounds()
    return out, r - l, bt - t


def text(c, s, x, y, size, weight=500, col=WHITE, alpha=1.0, rounded=False, tracking=0.0, align="c", rgb=None):
    """Draw one line centred vertically on y. align: 'c', 'l' or 'r'. Returns ink width."""
    if alpha <= 0.004 or not s:
        return 0.0
    path, w, h = text_shape(s, size, weight, rounded, tracking)
    if rgb is not None:
        colour = skcol(rgb, alpha)
    elif isinstance(col, str):
        colour = skcol(hex_rgb(col), alpha)
    else:
        colour = skcol(col, alpha)
    dx = -w / 2 if align == "c" else (0.0 if align == "l" else -w)
    c.save()
    c.translate(x + dx, y)
    c.drawPath(path, sk.Paint(Color=colour, AntiAlias=True))
    c.restore()
    return w


def text_width(s, size, weight=500, rounded=False, tracking=0.0):
    if not s:
        return 0.0
    _, w, _ = text_shape(s, size, weight, rounded, tracking)
    return w


# ------------------------------------------------------------------ paints / primitives


def rrect(c, x, y, w, h, r, fill=None, stroke=None, sw=1.0, alpha=1.0, blend=None, shader=None):
    path = sk.Path()
    path.addRRect(sk.RRect.MakeRectXY(sk.Rect.MakeXYWH(x, y, w, h), r, r))
    if fill is not None or shader is not None:
        base = skcol(fill, alpha) if fill is not None else skcol((255, 255, 255), alpha)
        p = sk.Paint(AntiAlias=True, Color=base, Shader=shader)
        if blend is not None:
            p.setBlendMode(blend)
        c.drawPath(path, p)
    if stroke is not None:
        p = sk.Paint(AntiAlias=True, Color=skcol(stroke, alpha), Style=sk.Paint.kStroke_Style, StrokeWidth=sw)
        c.drawPath(path, p)
    return path


def circle(c, x, y, r, fill=None, alpha=1.0, stroke=None, sw=2.0, blend=None, shader=None):
    if fill is not None or shader is not None:
        base = skcol(fill, alpha) if fill is not None else skcol((255, 255, 255), alpha)
        p = sk.Paint(AntiAlias=True, Color=base, Shader=shader)
        if blend is not None:
            p.setBlendMode(blend)
        c.drawCircle(x, y, r, p)
    if stroke is not None:
        p = sk.Paint(AntiAlias=True, Color=skcol(stroke, alpha), Style=sk.Paint.kStroke_Style,
                     StrokeWidth=sw, StrokeCap=sk.Paint.kRound_Cap)
        c.drawCircle(x, y, r, p)


def _stops(stops):
    """Normalise stops: (rgb, alpha) pairs are evenly spaced; (rgb, alpha, pos) triples carry positions."""
    colours = [skcol(s[0], s[1]) for s in stops]
    positions = [s[2] for s in stops] if stops and len(stops[0]) > 2 else None
    return colours, positions


def linear(p0, p1, stops):
    colours, positions = _stops(stops)
    return sk.GradientShader.MakeLinear(points=[sk.Point(*p0), sk.Point(*p1)], colors=colours, positions=positions)


def radial(center, radius, stops):
    colours, positions = _stops(stops)
    return sk.GradientShader.MakeRadial(center=sk.Point(*center), radius=radius, colors=colours, positions=positions)


def sweep(cx, cy, stops, start_deg=0.0, end_deg=360.0):
    """Conic gradient. stops: [(rgb, alpha, position 0..1), ...].
    Skia draws nothing when startAngle is outside 0..360, so the start is normalised here."""
    span = end_deg - start_deg
    start = start_deg % 360.0
    return sk.GradientShader.MakeSweep(cx, cy, [skcol(rgb, a) for rgb, a, _ in stops],
                                       [p for _, _, p in stops], sk.TileMode.kClamp, start, start + span)


def glow(c, x, y, r, rgb_col, alpha, plus=True):
    """Soft additive light blob. Use for room lighting, card halos and flashes."""
    if alpha <= 0.003:
        return
    shader = sk.GradientShader.MakeRadial(center=sk.Point(x, y), radius=r,
                                          colors=[skcol(rgb_col, alpha), skcol(rgb_col, alpha * 0.52),
                                                  skcol(rgb_col, alpha * 0.14), skcol(rgb_col, 0.0)],
                                          positions=[0, 0.36, 0.72, 1])
    p = sk.Paint(AntiAlias=True, Shader=shader)
    if plus:
        p.setBlendMode(sk.BlendMode.kPlus)
    c.drawPaint(p)


def vignette(c, strength=0.55, cx=None, cy=None, inner=380, outer=1180):
    cx = W / 2 if cx is None else cx
    cy = H / 2 if cy is None else cy
    shader = sk.GradientShader.MakeRadial(center=sk.Point(cx, cy), radius=outer,
                                          colors=[skcol((0, 0, 0), 0), skcol((0, 0, 0), strength * 0.45),
                                                  skcol((0, 0, 0), strength)],
                                          positions=[inner / outer, 0.66, 1])
    c.drawPaint(sk.Paint(AntiAlias=True, Shader=shader))


def draw_bg(c, acc, t, base=(11, 10, 16), strength=1.0, bg_image=None, bg_alpha=0.5, drift=1.0):
    """Dark room lit by the accent's two glow colours, slowly drifting, plus vignette.
    acc needs keys: glow1, glow2, primary."""
    c.clear(skcol(base))
    if bg_image is not None and bg_alpha > 0:
        im = img(bg_image)
        p = sk.Paint()
        p.setAlphaf(bg_alpha)
        p.setBlendMode(sk.BlendMode.kPlus)
        c.drawImageRect(im, sk.Rect.MakeWH(im.width(), im.height()), sk.Rect.MakeXYWH(-60, -34, W + 120, H + 68), SAMP, p)
    d = drift
    glow(c, 0.24 * W + 70 * sin(t * 0.42 + 0.8) * d, 0.36 * H + 46 * cos(t * 0.36) * d, 900, acc["glow1"], 0.46 * strength)
    glow(c, 0.80 * W + 80 * cos(t * 0.38 + 1.9) * d, 0.74 * H + 54 * sin(t * 0.31 + 0.4) * d, 980, acc["glow2"], 0.46 * strength)
    glow(c, 0.50 * W, 0.52 * H, 620, acc["primary"], 0.16 * strength)
    vignette(c, 0.62)


def draw_image(c, im, x, y, w, h, alpha=1.0, blend=None):
    if alpha <= 0.004:
        return
    p = sk.Paint()
    p.setAlphaf(c01(alpha))
    if blend is not None:
        p.setBlendMode(blend)
    c.drawImageRect(im, sk.Rect.MakeWH(im.width(), im.height()), sk.Rect.MakeXYWH(x, y, w, h), SAMP, p)


def soft_shadow(c, cx, cy, rx, ry, alpha=0.5):
    """Elliptical drop shadow under cards / tiles."""
    c.save()
    c.translate(cx, cy)
    c.scale(1.0, ry / rx)
    shader = sk.GradientShader.MakeRadial(center=sk.Point(0, 0), radius=rx,
                                          colors=[skcol((0, 0, 0), alpha), skcol((0, 0, 0), alpha * 0.55),
                                                  skcol((0, 0, 0), 0.0)], positions=[0, 0.55, 1])
    c.drawPaint(sk.Paint(Shader=shader))
    c.restore()


# ------------------------------------------------------------------ icons (vector, size s = full width)


def icon(c, name, x, y, s, rgb_col=WHITE, alpha=1.0, sw=0.16):
    """names: play pause prev next shuffle repeat queue gear grid record lock search sparkle xmark lyrics tune"""
    if alpha <= 0.004:
        return
    colour = skcol(rgb_col, alpha)
    stroke = sk.Paint(AntiAlias=True, Color=colour, Style=sk.Paint.kStroke_Style, StrokeWidth=sw * s,
                      StrokeCap=sk.Paint.kRound_Cap, StrokeJoin=sk.Paint.kRound_Join)
    fillp = sk.Paint(AntiAlias=True, Color=colour)
    c.save()
    c.translate(x, y)
    if name == "play":
        p = sk.Path()
        p.moveTo(-0.40 * s, -0.62 * s)
        p.lineTo(0.64 * s, 0)
        p.lineTo(-0.40 * s, 0.62 * s)
        p.close()
        c.drawPath(p, fillp)
    elif name == "pause":
        for dx in (-0.44, 0.10):
            path = sk.Path()
            path.addRRect(sk.RRect.MakeRectXY(sk.Rect.MakeXYWH(dx * s, -0.58 * s, 0.34 * s, 1.16 * s), 0.09 * s, 0.09 * s))
            c.drawPath(path, fillp)
    elif name == "prev":
        path = sk.Path()
        path.addRRect(sk.RRect.MakeRectXY(sk.Rect.MakeXYWH(-0.66 * s, -0.56 * s, 0.22 * s, 1.12 * s), 0.07 * s, 0.07 * s))
        c.drawPath(path, fillp)
        p = sk.Path()
        p.moveTo(0.64 * s, -0.58 * s)
        p.lineTo(-0.36 * s, 0)
        p.lineTo(0.64 * s, 0.58 * s)
        p.close()
        c.drawPath(p, fillp)
    elif name == "next":
        path = sk.Path()
        path.addRRect(sk.RRect.MakeRectXY(sk.Rect.MakeXYWH(0.44 * s, -0.56 * s, 0.22 * s, 1.12 * s), 0.07 * s, 0.07 * s))
        c.drawPath(path, fillp)
        p = sk.Path()
        p.moveTo(-0.64 * s, -0.58 * s)
        p.lineTo(0.36 * s, 0)
        p.lineTo(-0.64 * s, 0.58 * s)
        p.close()
        c.drawPath(p, fillp)
    elif name == "shuffle":
        for sign in (-1, 1):
            p = sk.Path()
            p.moveTo(-s, sign * 0.52 * s)
            p.lineTo(-0.35 * s, sign * 0.52 * s)
            p.cubicTo(0.1 * s, sign * 0.52 * s, 0.25 * s, -sign * 0.52 * s, 0.62 * s, -sign * 0.52 * s)
            p.lineTo(s, -sign * 0.52 * s)
            c.drawPath(p, stroke)
            a = sk.Path()
            a.moveTo(0.98 * s, -sign * 0.52 * s)
            a.lineTo(0.58 * s, -sign * 0.52 * s - 0.34 * s)
            a.lineTo(0.58 * s, -sign * 0.52 * s + 0.34 * s)
            a.close()
            c.drawPath(a, fillp)
    elif name == "repeat":
        for sign in (-1, 1):
            p = sk.Path()
            p.moveTo(-0.7 * s, sign * 0.5 * s)
            p.lineTo(0.5 * s, sign * 0.5 * s)
            p.quadTo(0.86 * s, sign * 0.5 * s, 0.86 * s, 0)
            p.quadTo(0.86 * s, -sign * 0.5 * s, 0.5 * s, -sign * 0.5 * s)
            p.lineTo(-0.3 * s, -sign * 0.5 * s)
            c.drawPath(p, stroke)
            a = sk.Path()
            a.moveTo(-0.86 * s, -sign * 0.5 * s)
            a.lineTo(-0.42 * s, -sign * 0.5 * s - 0.32 * s)
            a.lineTo(-0.42 * s, -sign * 0.5 * s + 0.32 * s)
            a.close()
            c.drawPath(a, fillp)
    elif name == "queue":
        for i, yy in enumerate((-0.5, 0.0, 0.5)):
            p = sk.Path()
            p.moveTo(-0.72 * s, yy * s)
            p.lineTo(0.18 * s if i == 0 else 0.52 * s, yy * s)
            c.drawPath(p, stroke)
        a = sk.Path()
        a.moveTo(0.34 * s, -0.16 * s)
        a.lineTo(0.86 * s, 0.16 * s)
        a.lineTo(0.34 * s, 0.48 * s)
        a.close()
        c.drawPath(a, fillp)
    elif name == "gear":
        c.drawCircle(0, 0, 0.34 * s, stroke)
        for i in range(8):
            a = i * pi / 4
            c.drawLine(cos(a) * 0.42 * s, sin(a) * 0.42 * s, cos(a) * 0.72 * s, sin(a) * 0.72 * s, stroke)
        c.drawCircle(0, 0, 0.1 * s, fillp)
    elif name == "grid":
        for dx in (-1, 1):
            for dy in (-1, 1):
                path = sk.Path()
                path.addRRect(sk.RRect.MakeRectXY(sk.Rect.MakeXYWH(dx * 0.42 * s - 0.34 * s, dy * 0.42 * s - 0.34 * s, 0.68 * s, 0.68 * s), 0.16 * s, 0.16 * s))
                c.drawPath(path, fillp)
    elif name == "record":
        c.drawCircle(0, 0, 0.62 * s, stroke)
        c.drawCircle(0, 0, 0.2 * s, fillp)
    elif name == "lock":
        path = sk.Path()
        path.addRRect(sk.RRect.MakeRectXY(sk.Rect.MakeXYWH(-0.44 * s, -0.06 * s, 0.88 * s, 0.68 * s), 0.16 * s, 0.16 * s))
        c.drawPath(path, fillp)
        arc = sk.Rect.MakeLTRB(-0.28 * s, -0.56 * s, 0.28 * s, 0.22 * s)
        c.drawArc(arc, 180, 180, False, stroke)
        c.drawCircle(0, 0.24 * s, 0.08 * s, sk.Paint(Color=skcol((0, 0, 0), alpha * 0.6), AntiAlias=True))
    elif name == "search":
        c.drawCircle(-0.14 * s, -0.14 * s, 0.44 * s, stroke)
        c.drawLine(0.22 * s, 0.22 * s, 0.68 * s, 0.68 * s, stroke)
    elif name == "sparkle":
        star = sk.Path()
        pts = []
        for i in range(8):
            a = -pi / 2 + i * pi / 4
            r = 0.9 * s if i % 2 == 0 else 0.26 * s
            pts.append((cos(a) * r, sin(a) * r))
        star.moveTo(*pts[0])
        for i in range(8):
            p1, p2 = pts[i], pts[(i + 1) % 8]
            star.quadTo((p1[0] + p2[0]) * 0.34, (p1[1] + p2[1]) * 0.34, p2[0], p2[1])
        star.close()
        c.drawPath(star, fillp)
    elif name == "xmark":
        c.drawLine(-0.5 * s, -0.5 * s, 0.5 * s, 0.5 * s, stroke)
        c.drawLine(0.5 * s, -0.5 * s, -0.5 * s, 0.5 * s, stroke)
    elif name == "lyrics":
        path = sk.Path()
        path.addRRect(sk.RRect.MakeRectXY(sk.Rect.MakeXYWH(-0.78 * s, -0.6 * s, 1.56 * s, 1.06 * s), 0.3 * s, 0.3 * s))
        c.drawPath(path, stroke)
        tail = sk.Path()
        tail.moveTo(-0.34 * s, 0.44 * s)
        tail.lineTo(-0.5 * s, 0.78 * s)
        tail.lineTo(0.0 * s, 0.46 * s)
        c.drawPath(tail, stroke)
        for yy, ww in ((-0.2, 0.36), (0.16, 0.24)):
            p = sk.Path()
            p.moveTo(-ww * s, yy * s)
            p.lineTo(ww * s, yy * s)
            c.drawPath(p, stroke)
    elif name == "tune":
        for yy, kx in ((-0.46, -0.28), (0.0, 0.3), (0.46, -0.02)):
            p = sk.Path()
            p.moveTo(-0.7 * s, yy * s)
            p.lineTo(0.7 * s, yy * s)
            c.drawPath(p, stroke)
            c.drawCircle(kx * s, yy * s, 0.2 * s, fillp)
    c.restore()


def cursor(c, x, y, scale=1.0, alpha=1.0):
    """White macOS pointer; (x, y) is the hot spot at the tip."""
    if alpha <= 0.004:
        return
    c.save()
    c.translate(x, y)
    c.scale(scale, scale)
    p = sk.Path()
    pts = [(0, 0), (0, 25.5), (6.6, 19.8), (10.9, 29.4), (14.7, 27.6), (10.4, 18.2), (18.6, 18.2)]
    p.moveTo(*pts[0])
    for q in pts[1:]:
        p.lineTo(*q)
    p.close()
    for dx, dy, a in ((2.0, 3.0, 0.22), (1.2, 1.8, 0.3)):
        c.save()
        c.translate(dx, dy)
        c.drawPath(p, sk.Paint(AntiAlias=True, Color=skcol((0, 0, 0), a * alpha)))
        c.restore()
    c.drawPath(p, sk.Paint(AntiAlias=True, Color=skcol((255, 255, 255), alpha)))
    c.drawPath(p, sk.Paint(AntiAlias=True, Color=skcol((18, 15, 22), 0.92 * alpha), Style=sk.Paint.kStroke_Style,
                           StrokeWidth=2.1, StrokeJoin=sk.Paint.kRound_Join))
    c.restore()


def ripple(c, x, y, p, rgb_col=WHITE, r0=8, r1=44, alpha=0.6, sw=3.0):
    """Click / tap ring. p = c01((t - t_click) / life)."""
    if p <= 0 or p >= 1:
        return
    r = mix(r0, r1, ease_out(p))
    a = alpha * (1 - p) ** 1.6
    circle(c, x, y, r, stroke=rgb_col, alpha=a, sw=sw)
    circle(c, x, y, r * 0.55, fill=rgb_col, alpha=a * 0.22)


def progress_bar(c, cx, y, half, p, acc_rgb, alpha=1.0, knob=5.5, height=3.0):
    """Player-style progress bar: track, fill in the accent colour, glowing knob."""
    rrect(c, cx - half, y - height / 2, 2 * half, height, height / 2, fill=(255, 255, 255), alpha=0.17 * alpha)
    w = max(0.0, 2 * half * c01(p))
    if w > 1.0:
        rrect(c, cx - half, y - height / 2, w, height, height / 2, fill=acc_rgb, alpha=alpha)
    circle(c, cx - half + w, y, knob * 1.9, fill=acc_rgb, alpha=0.18 * alpha)
    circle(c, cx - half + w, y, knob, fill=(255, 255, 255), alpha=alpha)
