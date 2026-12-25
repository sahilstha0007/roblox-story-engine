#!/usr/bin/env python3
"""pretty_faces.py - semi-realistic Roblox-style face painter for Town Story Engine.

Generates transparent 1024x1024 (and 256x256 classic) face PNGs with soft airbrushed shading,
detailed irises + catchlights, lashes/liner (female) or defined lids (male), brows with hair strokes,
full lips with gloss, subtle nose shading, optional freckles/moles/facial hair, and expression sets.

    from pretty_faces import render_face, save_face_set
    render_face("sahil", "neutral", 1024) -> PIL RGBA image

Research notes / conventions:
- 1024 canvas, transparent PNG, features inside the middle ~70-80% (MacMyths face guide; laSenu
  roblox-in-this-town references/characters_and_faces.md: eyes ~40-45 % height, mouth ~62-68 %).
- Features are drawn LARGE and wide-set (SAHIL.md lesson: the head UV compresses them).
- All geometry is written in 256-space (same coordinates as SAHIL.md / PRASHNA.md / MONA.md) and
  rendered on a 2048 canvas, then downsampled with Lanczos.
- Shading uses the character's own skin tone (darker/lighter/redder), never black.
"""
import math
import os
import random
import sys

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter

S = int(os.environ.get("PF_S", "2048"))
U = S / 256.0
# coordinate grids in 256-space
_g = (np.arange(S, dtype=np.float32) + 0.5) / U
X, Y = np.meshgrid(_g, _g)


# ------------------------------------------------------------------ small helpers
def hx(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def mixc(a, b, t):
    return tuple(a[i] * (1.0 - t) + b[i] * t for i in range(3))


def lighten(c, t):
    return mixc(c, (255, 255, 255), t)


def darken(c, t):
    return tuple(c[i] * (1.0 - t) for i in range(3))


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def blur(m, r256):
    return gaussian_filter(m.astype(np.float32), r256 * U, mode="constant")


def ellipse(cx, cy, rx, ry):
    return (((X - cx) / rx) ** 2 + ((Y - cy) / ry) ** 2 <= 1.0).astype(np.float32)


def stamp(mask, cx, cy, r, val=1.0):
    """Add an anti-aliased filled disc (256-space centre/radius) to a float mask."""
    pad = 1.5
    x0 = int((cx - r - pad) * U); x1 = int((cx + r + pad) * U) + 1
    y0 = int((cy - r - pad) * U); y1 = int((cy + r + pad) * U) + 1
    x0 = max(0, x0); y0 = max(0, y0); x1 = min(S, x1); y1 = min(S, y1)
    if x1 <= x0 or y1 <= y0:
        return
    xs = X[y0:y1, x0:x1]; ys = Y[y0:y1, x0:x1]
    d = np.sqrt((xs - cx) ** 2 + (ys - cy) ** 2)
    a = np.clip((r - d) * U + 0.5, 0.0, 1.0) * val
    np.maximum(mask[y0:y1, x0:x1], a, out=mask[y0:y1, x0:x1])


def stroke(mask, pts, radii, val=1.0):
    """Stamp discs along a polyline with interpolated radii (tapered stroke)."""
    for i in range(len(pts) - 1):
        (x0, y0), (x1, y1) = pts[i], pts[i + 1]
        r0, r1 = radii[i], radii[i + 1]
        d = math.hypot(x1 - x0, y1 - y0)
        n = max(2, int(d / max(0.16, 0.35 * min(r0, r1 + 1e-6))))
        for k in range(n + 1):
            t = k / n
            stamp(mask, x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, r0 + (r1 - r0) * t, val)


def poly_mask(points):
    from PIL import ImageDraw
    img = Image.new("L", (S, S), 0)
    d = ImageDraw.Draw(img)
    d.polygon([(x * U, y * U) for x, y in points], fill=255)
    return np.asarray(img, dtype=np.float32) / 255.0


class Canvas:
    def __init__(self):
        self.rgb = np.zeros((S, S, 3), np.float32)
        self.a = np.zeros((S, S), np.float32)

    def over(self, mask, col, alpha=1.0):
        m = np.clip(mask.astype(np.float32) * alpha, 0.0, 1.0)
        c = col if (isinstance(col, np.ndarray) and col.ndim == 3) else np.array(col, np.float32).reshape(1, 1, 3)
        out_a = m + self.a * (1.0 - m)
        safe = np.maximum(out_a, 1e-6)
        self.rgb = (c * m[..., None] + self.rgb * (self.a * (1.0 - m))[..., None]) / safe[..., None]
        self.a = out_a

    def over_canvas(self, other):
        self.over(other.a, other.rgb, 1.0)

    def image(self, size=1024):
        rgba = np.zeros((S, S, 4), np.uint8)
        rgba[..., :3] = np.clip(self.rgb + 0.5, 0, 255).astype(np.uint8)
        rgba[..., 3] = np.clip(self.a * 255.0 + 0.5, 0, 255).astype(np.uint8)
        im = Image.fromarray(rgba, "RGBA")
        if size != S:
            im = im.resize((size, size), Image.LANCZOS)
        return im


# ------------------------------------------------------------------ character styles
STYLES = {
    "sahil": dict(
        kind="m", skin=hx("#F0BE97"),
        brow=dict(color=(26, 18, 13), x_in=121.5, x_out=76.0, y_in=65.0, y_out=66.2, arch=2.6,
                  h0=4.5, straight=True, strokes=150),
        eye=dict(cx=98.0, cy=100.5, a=20.4, bu=9.6, bl=8.8, tilt_u=1.3, tilt_l=0.7, lid=0.25,
                 iris=dict(R=11.2, base=(98, 60, 32), light=(152, 98, 52), dark=(30, 18, 10), glow=(196, 140, 80)),
                 pupil=0.45, sclera=(245, 241, 235), line=(22, 14, 10), line_w=3.5, wing=2.6, inner_flick=1.7,
                 lash=False, lower_lash=False, lower_line=(70, 44, 32), lower_line_a=0.45, crease=3.6,
                 crease_a=0.50, gaze=(0.0, 0.3), under_eye=(150, 90, 70, 0.08), eyeshadow=None, catch=1.0),
        nose=dict(line=1.0, tint=1.0),
        lips=dict(my=181.0, w=28.5, uh=5.1, lh=8.1, smile=2.0, upper=(146, 86, 74), lower=(176, 108, 92),
                  line=(78, 40, 34), gloss=0.26, line_w=1.25),
        blush=dict(col=(228, 142, 122), a=0.09, cx=82.0, cy=143.0, rx=19.0, ry=11.0),
        contour=0.12,
        facial_hair="sahil",
        moles=[(200.0, 126.0, 1.65), (174.0, 143.0, 1.35), (194.0, 161.0, 1.45)],
        freckles=0.0,
    ),
    "prashna": dict(
        kind="f", skin=hx("#EFC9A8"),
        brow=dict(color=(52, 36, 26), x_in=120.5, x_out=78.0, y_in=69.0, y_out=67.5, arch=4.6,
                  h0=2.55, straight=False, strokes=90),
        eye=dict(cx=102.0, cy=101.0, a=20.2, bu=12.4, bl=11.0, tilt_u=2.2, tilt_l=1.2, lid=0.0,
                 iris=dict(R=11.6, base=(96, 58, 32), light=(140, 92, 48), dark=(34, 20, 12), glow=(184, 132, 76)),
                 pupil=0.44, sclera=(246, 243, 238), line=(22, 15, 12), line_w=3.8, wing=3.6,
                 lash=True, lower_lash=True, lower_line=(120, 78, 62), lower_line_a=0.5, crease=3.4,
                 crease_a=0.48, gaze=(0.0, 0.3), under_eye=(190, 110, 100, 0.10),
                 eyeshadow=(150, 100, 88, 0.28), catch=1.0, lash_len=9.8, lash_n=11),
        nose=dict(line=0.35, tint=0.8),
        lips=dict(my=181.0, w=24.5, uh=8.0, lh=11.6, smile=2.4, upper=(170, 92, 86), lower=(202, 120, 112),
                  line=(100, 48, 44), gloss=0.62, line_w=1.35),
        blush=dict(col=(233, 148, 132), a=0.22, cx=82.0, cy=144.0, rx=20.0, ry=12.0),
        contour=0.10,
        facial_hair=None,
        moles=[],
        freckles=0.40,
    ),
    "mona": dict(
        kind="f", skin=hx("#F5CDB0"),
        brow=dict(color=(70, 48, 32), x_in=121.0, x_out=79.5, y_in=68.5, y_out=67.0, arch=5.6,
                  h0=2.9, straight=False, strokes=90),
        eye=dict(cx=102.0, cy=101.0, a=20.3, bu=12.6, bl=11.2, tilt_u=2.3, tilt_l=1.3, lid=0.0,
                 iris=dict(R=11.8, base=(140, 96, 50), light=(190, 140, 80), dark=(58, 36, 18), glow=(228, 180, 110)),
                 pupil=0.43, sclera=(247, 244, 240), line=(22, 15, 13), line_w=3.8, wing=5.0,
                 lash=True, lower_lash=True, lower_line=(120, 78, 64), lower_line_a=0.55, crease=3.2,
                 crease_a=0.5, gaze=(0.0, 0.3), under_eye=(190, 110, 110, 0.10),
                 eyeshadow=(162, 102, 126, 0.34), catch=1.05, lash_len=10.5, lash_n=12),
        nose=dict(line=0.3, tint=0.8),
        lips=dict(my=181.0, w=23.5, uh=8.3, lh=11.8, smile=2.2, upper=(194, 54, 62), lower=(220, 72, 82),
                  line=(115, 24, 34), gloss=0.88, line_w=1.3),
        blush=dict(col=(238, 150, 150), a=0.24, cx=82.0, cy=144.0, rx=21.0, ry=12.5),
        contour=0.10,
        facial_hair=None,
        moles=[(88.0, 150.0, 1.9)],
        freckles=0.0,
    ),
    "coach": dict(
        kind="m", skin=hx("#A0704B"),
        brow=dict(color=(22, 15, 12), x_in=121.0, x_out=77.5, y_in=65.0, y_out=66.0, arch=2.4,
                  h0=4.4, straight=False, strokes=130),
        eye=dict(cx=98.0, cy=101.0, a=20.2, bu=9.0, bl=8.8, tilt_u=1.6, tilt_l=0.8, lid=0.28,
                 iris=dict(R=11.0, base=(70, 44, 26), light=(120, 78, 44), dark=(24, 14, 9), glow=(160, 110, 66)),
                 pupil=0.46, sclera=(240, 236, 230), line=(18, 12, 9), line_w=3.6, wing=3.2, inner_flick=1.8,
                 lash=False, lower_lash=False, lower_line=(58, 36, 26), lower_line_a=0.45, crease=3.2,
                 crease_a=0.48, gaze=(0.0, 0.4), under_eye=(120, 60, 50, 0.16), eyeshadow=None, catch=0.9),
        nose=dict(line=0.7, tint=1.0),
        lips=dict(my=181.0, w=27.0, uh=5.0, lh=7.6, smile=0.8, upper=(120, 72, 58), lower=(142, 88, 70),
                  line=(54, 28, 22), gloss=0.10, line_w=1.3),
        blush=dict(col=(170, 90, 70), a=0.08, cx=82.0, cy=143.0, rx=19.0, ry=11.0),
        contour=0.12, facial_hair=None, moles=[], freckles=0.0,
    ),
}

# ------------------------------------------------------------------ expression modifiers
EXPR = {
    "neutral": {},
    "happy": dict(eye_open=0.84, brow_dy=-1.0, smile_add=2.2, mouth_open=0.62, mouth_w=1.06),
    "laugh": dict(close="happy", brow_dy=-2.4, smile_add=3.0, mouth_open=1.25, mouth_w=1.12),
    "angry": dict(eye_open=0.74, brow_in=3.4, brow_out=-1.4, smile_add=-5.0, mouth_w=0.94, mouth_h=0.86, glare=1.0),
    "shock": dict(eye_open=1.24, brow_dy=-5.6, smile_add=0.2, mouth_open=0.9, mouth_w=0.58, round_mouth=True,
                  pupil=0.82, brow_arch_add=1.0),
    "sleepy": dict(close="calm", brow_dy=0.8, smile_add=-0.4, mouth_w=0.94),
    "wink": dict(close="right", brow_dy=-0.8, smile_add=1.4, asym=1.8, mouth_open=0.0, mouth_w=1.0),
    "worried": dict(eye_open=1.02, brow_in=-3.0, brow_out=1.2, smile_add=-3.4, mouth_w=0.9),
    # 2026-12-16 additions: expressions the engine's generic face set already uses (talk / sad / cry / smug),
    # matched to each character's own features so generic plan faces can resolve to them automatically.
    "talk": dict(eye_open=0.97, brow_dy=-0.25, mouth_open=0.44, mouth_w=0.84, mouth_h=0.86),
    "sad": dict(eye_open=0.90, brow_in=-3.4, brow_out=1.4, smile_add=-4.6, mouth_w=0.86, mouth_h=0.92, gaze_dy=1.4),
    "cry": dict(close="calm", brow_in=-4.2, brow_out=1.6, smile_add=-4.8, mouth_open=0.32, mouth_w=0.76,
                mouth_h=0.84, tears=True),
    "smug": dict(eye_open=0.78, brow_dy=-0.2, brow_l=-2.6, brow_r=0.5, smile_add=2.4, asym=2.6, mouth_w=1.04),
}

DEFAULTS = dict(eye_open=1.0, brow_dy=0.0, brow_in=0.0, brow_out=0.0, brow_l=0.0, brow_r=0.0, brow_arch_add=0.0,
                smile_add=0.0, mouth_open=0.0, mouth_w=1.0, mouth_h=1.0, asym=0.0, pupil=1.0, close="none",
                glare=0.0, round_mouth=False, gaze_dy=0.0, tears=False)


# ------------------------------------------------------------------ skin shading
def draw_skin_shading(cv, st, ex):
    skin = st["skin"]
    blush = st["blush"]
    bmul = 1.35 if ex["smile_add"] > 2 else 1.0
    if st["kind"] == "f":
        bmul *= 1.1
    # cheek blush (soft radial falloff)
    for cx in (blush["cx"], 256.0 - blush["cx"]):
        r = np.sqrt(((X - cx) / blush["rx"]) ** 2 + ((Y - blush["cy"]) / blush["ry"]) ** 2)
        m = np.clip(1.0 - r, 0.0, 1.0) ** 1.3
        cv.over(blur(m, 1.2), mixc(skin, blush["col"], 0.78), blush["a"] * bmul)
    # forehead + nose bridge + cheekbone highlights (subtle, relative to skin)
    hl = lighten(skin, 0.22)
    cv.over(blur(ellipse(128, 58, 70, 20), 6.0), hl, 0.10)
    cv.over(blur(ellipse(128, 134, 3.4, 22), 2.4), hl, 0.17)
    for cx in (86.0, 170.0):
        cv.over(blur(ellipse(cx, 132, 16, 7), 4.0), hl, 0.08)
    # soft side contour (jaw/temple shade)
    if st["contour"] > 0:
        dark = darken(skin, 0.30)
        side = smoothstep(46, 18, X) + smoothstep(210, 238, X)
        chin = smoothstep(212, 240, Y + 0.25 * np.abs(X - 128))
        cv.over(blur(np.clip(side + chin, 0, 1), 7.0), dark, st["contour"] * 1.2)
        # temple/under cheekbone soft shade
        for cx, cy, rx, ry in ((72, 128, 14, 22), (184, 128, 14, 22)):
            cv.over(blur(ellipse(cx, cy, rx, ry), 5.0), dark, st["contour"] * 0.75)
    # eyelid socket soft shade
    e = st["eye"]
    for cx in (e["cx"], 256.0 - e["cx"]):
        cv.over(blur(ellipse(cx, e["cy"] - 8.5, 21, 7.5), 3.2), darken(skin, 0.22), 0.16)
        # under-eye light / shade
        cv.over(blur(ellipse(cx, e["cy"] + 16.5, 18, 6.5), 3.0), darken(skin, 0.18), 0.16)
    # chin shadow under lower lip
    cv.over(blur(ellipse(128, 201, 14, 4.2), 2.0), darken(skin, 0.28), 0.22)


# ------------------------------------------------------------------ eyes
def draw_eye(cv, st, ex, cx, side, closed=None):
    """side=-1 for viewer-left eye (x=cx), +1 for viewer-right eye mirrored. Coordinates in 256-space."""
    e = st["eye"]; skin = st["skin"]
    kind = st["kind"]
    cy = e["cy"]
    a = e["a"]; bu = e["bu"] * ex["eye_open"]; bl = e["bl"] * ex["eye_open"]
    bu *= (1.0 - 0.62 * e["lid"])        # heavy lid
    bl *= (1.0 - 0.10 * e["lid"])
    line_col = e["line"]
    lw = e["line_w"]

    # mirror grid: tx positive = outer side
    TX = (X - cx) * side
    u = TX / a
    au = np.abs(u)
    arch = np.maximum(0.0, 1.0 - u * u)
    tilt_u = e["tilt_u"] * 0.5
    yU = cy - bu * arch ** 0.72 - tilt_u * (u * arch ** 0.4)
    yL = cy + bl * arch ** 0.95 - e["tilt_l"] * (u * arch ** 0.5)
    inside = (au < 1.0)

    # --- eyeshadow (soft, above eye, female)
    es = e.get("eyeshadow")
    if es:
        col, al = es[:3], es[3]
        es_m = ellipse(cx, cy - bu * 0.55, a * 1.12, bu * 0.95 + 3.0)
        cv.over(blur(es_m, 2.6), col, al)

    if closed:
        # closed eye: happy = upward arc; calm = gentle downward arc
        pts, rad = [], []
        n = 24
        for i in range(n + 1):
            t = -1.0 + 2.0 * i / n
            uu = t
            archh = max(0.0, 1 - uu * uu)
            if closed == "happy":
                yy = cy + 1.0 - 0.85 * bu * (archh ** 0.75)  # centre higher (∩ shape)
            else:
                yy = cy - 0.5 + 0.42 * bu * (archh ** 0.9)   # gentle droop
            pts.append((cx + side * uu * a, yy)); rad.append(lw * 0.42 * (0.35 + 0.65 * archh ** 0.3))
        m = np.zeros((S, S), np.float32)
        stroke(m, pts, rad)
        cv.over(m, line_col, 0.92)
        # crease above
        cr = []
        for i in range(n + 1):
            t = -1.0 + 2.0 * i / n
            archh = max(0.0, 1 - t * t)
            yy = (cy - 1.0 if closed == "happy" else cy - 2.0) - 0.55 * bu * archh ** 0.8 - 1.6
            cr.append((cx + side * t * a, yy))
        mc = np.zeros((S, S), np.float32); stroke(mc, cr, [0.5] * len(cr))
        cv.over(blur(mc, 0.8), darken(skin, 0.35), 0.30)
        if e["lash"]:
            _lashes(cv, e, cx, side, cy, a, bu, line_col, closed=closed)
        return

    # --- sclera
    eye_m = (inside & (Y >= yU) & (Y <= yL)).astype(np.float32)
    # shade: top shadow from lid, pinkish corners
    h = np.maximum(yL - yU, 1e-3)
    ty = np.clip((Y - yU) / h, 0.0, 1.0)
    scol = np.array(e["sclera"], np.float32)
    top_sh = (1.0 - ty) ** 2.2
    c_scl = scol.reshape(1, 1, 3) * (1.0 - 0.30 * top_sh[..., None]) + np.array([150, 140, 132], np.float32).reshape(1, 1, 3) * (0.30 * top_sh[..., None])
    corner = np.clip((au - 0.68) / 0.32, 0.0, 1.0) ** 1.4
    pink = np.array([226, 176, 164], np.float32).reshape(1, 1, 3)
    c_scl = c_scl * (1 - 0.5 * corner[..., None]) + pink * (0.5 * corner[..., None])
    cv.over(eye_m, c_scl, 1.0)

    # --- iris
    ir = e["iris"]; R = ir["R"]
    gx, gy = e.get("gaze", (0.0, 0.0))
    gy = gy + ex.get("gaze_dy", 0.0)
    ix = cx + gx + 0.6 * side          # slight outward-in convergence feel
    iy = cy + gy + 0.8                 # iris sits slightly low under the lid
    dx = X - ix; dy = Y - iy
    r = np.sqrt(dx * dx + dy * dy) / R
    iris_m = ((r <= 1.0) & (eye_m > 0.5)).astype(np.float32)
    theta = np.arctan2(dy, dx)
    # radial colour: light around pupil -> base -> dark limbal ring
    base = np.array(ir["base"], np.float32); light_c = np.array(ir["light"], np.float32)
    dark_c = np.array(ir["dark"], np.float32); glow = np.array(ir["glow"], np.float32)
    t = smoothstep(0.28, 0.82, r)
    col = light_c.reshape(1, 1, 3) * (1 - t[..., None]) + base.reshape(1, 1, 3) * t[..., None]
    # fibrous radial streaks
    fib = 0.5 + 0.5 * np.sin(theta * 23.0 + r * 14.0 + 1.3 * np.sin(theta * 5.0))
    fib2 = 0.5 + 0.5 * np.sin(theta * 41.0 - r * 9.0)
    col = col * (0.91 + 0.13 * fib[..., None] + 0.05 * fib2[..., None])
    # lower crescent glow (light comes from above -> lower iris brighter)
    cres = np.clip((iy - Y) / R + 0.18, 0.0, 1.0) * smoothstep(0.35, 0.55, r)
    col = col * (1 - 0.55 * cres[..., None]) + glow.reshape(1, 1, 3) * (0.55 * cres[..., None])
    # limbal ring
    limb = smoothstep(0.80, 0.99, r)
    col = col * (1 - limb[..., None]) + dark_c.reshape(1, 1, 3) * limb[..., None]
    cv.over(iris_m, col, 1.0)

    # --- pupil
    pr = e["pupil"] * ex["pupil"]
    pup = ((r <= pr) & (eye_m > 0.5)).astype(np.float32)
    cv.over(pup, (10, 7, 6), 0.97)
    # soft edge around pupil
    cv.over(blur(pup, 0.35) * eye_m, (24, 14, 10), 0.45)

    # --- catchlights (clipped to eye opening)
    ck = e.get("catch", 1.0)
    m = np.zeros((S, S), np.float32)
    stamp(m, ix - 0.34 * R, iy - 0.36 * R, 0.30 * R * ck)
    cv.over(m * eye_m, (255, 255, 255), 0.95)
    m2 = np.zeros((S, S), np.float32)
    stamp(m2, ix + 0.30 * R, iy + 0.32 * R, 0.12 * R * ck)
    cv.over(m2 * eye_m, (255, 252, 244), 0.62)
    if kind == "f":
        m3 = np.zeros((S, S), np.float32)
        stamp(m3, ix - 0.10 * R, iy + 0.22 * R, 0.07 * R * ck)
        cv.over(m3 * eye_m, (255, 250, 240), 0.55)

    # --- upper lash line / lid
    lash_band = inside & (np.abs(Y - (yU + 0.15)) < lw * 0.5 * np.maximum(arch, 0.05) ** 0.22 + 0.25)
    lash_m = lash_band.astype(np.float32) * (0.55 + 0.45 * np.minimum(1.0, arch * 3.0 + 0.25))
    cv.over(lash_m, line_col, 0.96)
    # soft liner extension at outer corner (wing for women, tiny for men)
    wing = e["wing"]
    if wing > 0.2:
        wm = np.zeros((S, S), np.float32)
        pts = [(cx + side * a * 0.90, cy - 0.2), (cx + side * (a + wing * 0.55), cy - 0.9 - 0.18 * wing),
               (cx + side * (a + wing * 1.02), cy - 1.7 - 0.40 * wing)]
        stroke(wm, pts, [lw * 0.46, lw * 0.40, 0.35])
        cv.over(wm, line_col, 0.95)
    fi = e.get("inner_flick", 0.0)
    if fi > 0.2:
        wm = np.zeros((S, S), np.float32)
        pts = [(cx - side * a * 0.90, cy - 0.6), (cx - side * (a + fi * 0.55), cy + 0.2),
               (cx - side * (a + fi), cy + 1.3)]
        stroke(wm, pts, [lw * 0.40, lw * 0.32, 0.30])
        cv.over(wm, line_col, 0.92)
    # lower lid line
    ll = inside & (np.abs(Y - yL) < 0.62 * np.maximum(arch, 0.08) ** 0.3 + 0.15)
    cv.over(ll.astype(np.float32), e["lower_line"], e["lower_line_a"] * (0.55 + 0.45 * arch))

    # --- crease line above the lid
    yC = yU - e["crease"] * arch ** 0.8 - 0.4
    cm = inside & (np.abs(Y - yC) < 0.52 + 0.25 * arch)
    cv.over(blur(cm.astype(np.float32), 0.45), darken(skin, 0.45), e["crease_a"] * (0.35 + 0.65 * arch))

    # --- lashes (female)
    if e["lash"]:
        _lashes(cv, e, cx, side, cy, a, bu, line_col, closed=None, yU=yU)

    # --- angry glare shade (upper lid inner shadow)
    if ex.get("glare"):
        gm = inside & (Y >= yU) & (Y < yU + 2.8) & (np.abs(TX) > a * 0.25)
        cv.over(blur(gm.astype(np.float32), 0.6), (60, 35, 28), 0.22)

    # --- under-eye tint (subtle warm shadow)
    ue = e.get("under_eye")
    if ue:
        cxu = 256.0 - cx if False else cx
        cv.over(blur(ellipse(cx, cy + bl + 2.2, a * 0.82, 3.4), 1.8), ue[:3], ue[3])


def _lashes(cv, e, cx, side, cy, a, bu, line_col, closed=None, yU=None):
    rnd = random.Random(int(cx * 13 + side * 7 + (1 if closed else 0)))
    m = np.zeros((S, S), np.float32)
    n = e.get("lash_n", 10); L = e.get("lash_len", 8.0)

    def emit(base_x, base_y, ang, length, r0):
        # curved lash: bend slightly upward as it goes out
        pts, rad = [], []
        steps = 6
        x, y = base_x, base_y
        for k in range(steps + 1):
            t = k / steps
            pts.append((x, y)); rad.append(r0 * (1.0 - t * 0.80) + 0.12)
            ang2 = ang + side * 0.52 * t
            x += math.cos(ang2) * length / steps * side
            y += math.sin(ang2) * length / steps
        stroke(m, pts, rad)

    if closed == "happy":
        for i in range(n + 2):
            t = -0.82 + 1.64 * i / (n + 1)
            archh = max(0.0, 1 - t * t)
            bx = cx + side * t * a
            by = cy + 1.0 - 0.85 * bu * (archh ** 0.75)
            ang = -math.pi / 2 + t * 0.9 + rnd.uniform(-0.1, 0.1)
            emit(bx, by, ang, L * (0.55 + 0.5 * abs(t)) * rnd.uniform(0.8, 1.1), 0.85)
    elif closed == "calm":
        for i in range(n):
            t = -0.75 + 1.6 * i / (n - 1)
            archh = max(0.0, 1 - t * t)
            bx = cx + side * t * a
            by = cy - 0.5 + 0.42 * bu * (archh ** 0.9)
            ang = math.pi / 2 + t * 0.5
            emit(bx, by, ang, L * 0.5 * rnd.uniform(0.8, 1.1), 0.75)
    else:
        for i in range(n):
            t = -0.80 + 1.68 * i / (n - 1)
            archh = max(0.0, 1 - t * t)
            bx = cx + side * t * a
            by = cy - bu * (archh ** 0.72) - e["tilt_u"] * 0.5 * (t * archh ** 0.4) + 0.4
            # base angle: mostly up-outward, fanning with t
            ang = -math.pi / 2 + t * 1.0 + 0.10
            length = L * (0.62 + 0.48 * abs(t) + 0.1) * rnd.uniform(0.85, 1.12)
            emit(bx, by, ang, length, 0.9 + 0.25 * abs(t))
        # a couple of inner-corner baby lashes
        for t in (-0.86, -0.70):
            archh = max(0.0, 1 - t * t)
            bx = cx + side * t * a; by = cy - bu * archh ** 0.72 + 0.4
            emit(bx, by, -math.pi / 2 + t * 0.8, L * 0.45, 0.6)
        # lower lashes (short, sparse)
        if e.get("lower_lash"):
            for i in range(5):
                t = -0.45 + 0.95 * i / 4
                archh = max(0.0, 1 - t * t)
                bx = cx + side * t * a
                by = cy + e["bl"] * ex_open(e) * (archh ** 0.95) - e["tilt_l"] * (t * archh ** 0.5) + 0.3
                ang = math.pi / 2 + t * 0.55 + 0.15
                emit(bx, by, ang, L * 0.36 * rnd.uniform(0.8, 1.1), 0.55)
    cv.over(m, line_col, 0.92)


def ex_open(e):
    return 1.0  # lower lashes use base open factor; expressions shift is small


# ------------------------------------------------------------------ eyebrows
def draw_brow(cv, st, ex, side):
    b = st["brow"]; skin = st["skin"]
    x_in = b["x_in"] if side < 0 else 256.0 - b["x_in"]
    x_out = b["x_out"] if side < 0 else 256.0 - b["x_out"]
    y_in = b["y_in"] + ex["brow_dy"] + ex["brow_in"] + ex.get("brow_l" if side < 0 else "brow_r", 0.0)
    y_out = b["y_out"] + ex["brow_dy"] + ex["brow_out"] + ex.get("brow_l" if side < 0 else "brow_r", 0.0)
    arch = b["arch"] + ex["brow_arch_add"]
    h0 = b["h0"]
    rnd = random.Random(1000 + int(x_out))
    # centerline & thickness
    m = np.zeros((S, S), np.float32)
    n = 36
    pts, hs = [], []
    for i in range(n + 1):
        t = i / n
        x = x_in + (x_out - x_in) * t
        if b["straight"]:
            y = y_in + (y_out - y_in) * t + arch * math.sin(math.pi * t) * 0.6
        else:
            y = y_in + (y_out - y_in) * t - arch * math.sin(math.pi * (t ** 0.85)) + 0.5 * arch * t
        # thickness: tapered ends, fuller near inner/mid
        if b["straight"]:
            h = h0 * (0.42 + 0.58 * math.sin(math.pi * min(1.0, t * 0.94 + 0.045)) ** 0.55)
        else:
            h = h0 * (0.20 + 0.80 * math.sin(math.pi * min(1.0, t * 0.92 + 0.07)) ** 0.7) * (1.0 - 0.25 * t)
        pts.append((x, y)); hs.append(h)
    # union of discs for soft tapered brow
    for (x, y), h in zip(pts, hs):
        stamp(m, x, y, h)
    # slight blur for soft edge, then base fill
    soft = np.clip(blur(m, 0.45) * 1.08, 0, 1)
    # base brow colour, slightly lighter toward the inner edge
    cv.over(soft, mixc(b["color"], lighten(skin, 0.1), 0.08), 0.90)
    # hair strokes (fine darker/lighter lines along the brow direction)
    sm = np.zeros((S, S), np.float32)
    ns = b.get("strokes", 100)
    for _ in range(ns):
        t = rnd.uniform(0.02, 0.97)
        i = min(n - 1, int(t * n))
        x = pts[i][0]; y = pts[i][1] + rnd.uniform(-0.85, 0.85) * hs[i]
        dx = pts[i + 1][0] - pts[i][0]; dy = pts[i + 1][1] - pts[i][1]
        ang = math.atan2(dy, dx) + rnd.uniform(-0.35, 0.35)
        L = rnd.uniform(3.0, 6.5)
        sx = x - math.cos(ang) * L * 0.5; sy = y - math.sin(ang) * L * 0.5
        ex_ = x + math.cos(ang) * L * 0.5; ey_ = y + math.sin(ang) * L * 0.5
        stroke(sm, [(sx, sy), (x, y), (ex_, ey_)], [0.30, 0.42, 0.30], 1.0)
    sm = np.minimum(sm, 0.65) * m
    hc = mixc(b["color"], (10, 7, 5), 0.25)
    cv.over(sm, hc, 0.50)
    # soft shadow of brow on skin (very light)
    cv.over(blur(m, 1.2), darken(skin, 0.25), 0.10)


# ------------------------------------------------------------------ nose
def draw_nose(cv, st, ex):
    n = st["nose"]; skin = st["skin"]
    if n.get("line", 0) > 0:
        a = n["line"]
        # subtle bridge line (identity of Sahil's old face: a soft line instead of none)
        m = np.zeros((S, S), np.float32)
        pts = [(128.0, 121.0), (128.0, 134.0), (128.0, 145.0)]
        stroke(m, pts, [1.35, 1.15, 0.9], 1.0)
        cv.over(blur(m, 0.55), darken(skin, 0.42), 0.34 * a)
        # nostril arc
        ma = np.zeros((S, S), np.float32)
        pts = [(117.0, 148.5), (122.0, 152.2), (128.0, 153.4), (134.0, 152.2), (139.0, 148.5)]
        stroke(ma, pts, [0.9, 1.25, 1.35, 1.25, 0.9], 1.0)
        cv.over(blur(ma, 0.55), darken(skin, 0.42), 0.36 * a)
    # nostril dots / shading (soft)
    for sxx in (-1, 1):
        cv.over(blur(ellipse(128 + sxx * 5.6, 147.8, 2.1, 1.5), 0.9), darken(skin, 0.42), 0.32 * n.get("tint", 1.0))
    # side shadows of the bridge (very soft)
    for sxx in (-1, 1):
        cv.over(blur(ellipse(128 + sxx * 5.2, 137.0, 2.3, 10.0), 2.2), darken(skin, 0.28), 0.18 * n.get("tint", 1.0))
    # tip highlight (soft light)
    cv.over(blur(ellipse(128, 142.0, 4.6, 3.4), 1.8), lighten(skin, 0.22), 0.22)


# ------------------------------------------------------------------ lips / mouth
def draw_mouth(cv, st, ex):
    L = st["lips"]; skin = st["skin"]
    my = L["my"]; w = L["w"] * ex["mouth_w"]
    smile = L["smile"] + ex["smile_add"]
    asym = ex["asym"]
    uh = L["uh"] * ex["mouth_h"]; lh = L["lh"] * ex["mouth_h"]
    u = (X - 128.0) / w
    au = np.abs(u)
    inside = (au < 1.0)
    arch = np.maximum(0.0, 1.0 - u * u)
    # asymmetric smile skews the arc (one corner lifts more) without shearing the lower lip into a dangling lobe
    yM = my + arch * (smile + asym * u)
    notch = 1.0 - 0.20 * np.exp(-(u / 0.16) ** 2)
    yTop = yM - uh * arch ** 0.62 * notch
    yBot = yM + lh * arch ** 0.72

    op = ex["mouth_open"]
    round_m = ex.get("round_mouth", False)
    if round_m:
        ox, oy = 128.0, my + 1.0 + smile * 0.5
        orx = max(6.0, w * 0.42)
        ory = 10.5 * max(0.9, op)
    elif op > 0.02:
        ox, oy = 128.0, my + 1.0 + smile * 0.42
        orx = w * 0.60
        ory = 8.8 * op * ex["mouth_h"]
    else:
        orx = ory = 0.0
        ox = oy = 0.0

    if orx > 0:
        ou = (X - ox) / orx
        ov = (Y - oy) / ory
        rr = ou * ou + ov * ov
        opening = rr <= 1.0
        o_top = oy - ory * np.sqrt(np.clip(1.0 - ou * ou, 0.0, 1.0))
        o_bot = oy + ory * np.sqrt(np.clip(1.0 - ou * ou, 0.0, 1.0))
        within_open_u = (np.abs(ou) < 1.0)
        yTop = np.where(within_open_u, np.minimum(yTop, o_top - 1.5 * np.clip(1 - ou * ou, 0, 1) ** 0.3 - 0.35), yTop)
        yBot = np.where(within_open_u, np.maximum(yBot, o_bot + 1.7 * np.clip(1 - ou * ou, 0, 1) ** 0.3 + 0.35), yBot)
    else:
        opening = np.zeros((S, S), bool)

    lip_u = inside & (Y >= yTop) & (Y <= yM)
    lip_l = inside & (Y > yM) & (Y <= yBot)

    # --- upper lip (darker at the outer rim, lighter toward the mouth line)
    t_u = np.clip((Y - yTop) / np.maximum(yM - yTop, 1e-3), 0.0, 1.0)
    up = np.array(L["upper"], np.float32); lo = np.array(L["lower"], np.float32)
    rim_u = np.array(darken(L["upper"], 0.34), np.float32)
    c_u = rim_u.reshape(1, 1, 3) * (1 - smoothstep(0.0, 0.72, t_u)[..., None]) + up.reshape(1, 1, 3) * smoothstep(0.0, 0.72, t_u)[..., None]
    c_u = c_u * (1 - 0.12 * smoothstep(0.8, 1.0, t_u)[..., None]) + np.array(darken(L["upper"], 0.1), np.float32).reshape(1, 1, 3) * (0.12 * smoothstep(0.8, 1.0, t_u)[..., None])
    cv.over(lip_u.astype(np.float32), c_u, 0.97)

    # --- lower lip
    t_l = np.clip((Y - yM) / np.maximum(yBot - yM, 1e-3), 0.0, 1.0)
    rim_l = np.array(darken(L["lower"], 0.25), np.float32)
    lo_l = np.array(lighten(L["lower"], 0.14), np.float32)
    c_l = rim_l.reshape(1, 1, 3) * (1 - smoothstep(0.0, 0.55, t_l)[..., None]) + lo.reshape(1, 1, 3) * smoothstep(0.0, 0.55, t_l)[..., None]
    c_l = c_l * (1 - 0.45 * smoothstep(0.55, 0.95, t_l)[..., None]) + lo_l.reshape(1, 1, 3) * (0.45 * smoothstep(0.55, 0.95, t_l)[..., None])
    cv.over(lip_l.astype(np.float32), c_l, 0.97)

    # --- opening: interior, teeth, tongue, inner rim line
    if orx > 0:
        opm = opening.astype(np.float32)
        # interior gradient: dark at top to warmer dark red at bottom
        tj = np.clip((Y - (oy - ory)) / (2 * ory), 0, 1)
        ci = np.array((44, 16, 18), np.float32).reshape(1, 1, 3) * (1 - tj[..., None]) + np.array((96, 36, 40), np.float32).reshape(1, 1, 3) * tj[..., None]
        cv.over(opm, ci, 1.0)
        if not round_m and ory > 4.0:
            # upper teeth strip
            teeth = opening & (Y <= oy - ory * 0.26) & (Y >= oy - ory * 0.92) & (np.abs(X - ox) < orx * 0.78)
            tm = teeth.astype(np.float32)
            tt = np.clip((Y - (oy - ory * 0.92)) / (ory * 0.66), 0, 1)
            ct = np.array((252, 249, 242), np.float32).reshape(1, 1, 3) * (1 - 0.25 * (1 - tt[..., None])) * (0.92 + 0.08 * tt[..., None])
            gaps = np.exp(-((np.cos(math.pi * (X - ox) / 3.9)) ** 2) * 22.0) * 0.22
            ct = ct * (1 - gaps[..., None])
            cv.over(tm, ct, 1.0)
            # tongue
            tg = ellipse(ox, oy + ory * 0.62, orx * 0.58, ory * 0.46).astype(np.float32) * opm
            ctg = np.array((196, 92, 98), np.float32).reshape(1, 1, 3) * (0.8 + 0.25 * np.clip(1 - np.abs(X - ox) / (orx * 0.58), 0, 1)[..., None])
            cv.over(tg, ctg, 0.95)
        # inner rim (line around opening)
        rim = opening & ~((rr < 0.80))
        cv.over(blur(rim.astype(np.float32), 0.35), (58, 22, 24), 0.72)
        # edge outline just outside opening (lip meets opening)
        edge = (rr > 1.0) & (rr < 1.20) & inside
        cv.over(blur(edge.astype(np.float32), 0.4), darken(L["line"], 0.05), 0.38)

    # --- mouth line
    lw = L.get("line_w", 1.3)
    line_m = inside & (np.abs(Y - yM) < lw * 0.5 * arch ** 0.22 + 0.16)
    if orx > 0:
        line_m = line_m & ~opening
    cv.over(blur(line_m.astype(np.float32), 0.35), L["line"], 0.93 * (0.45 + 0.55 * np.clip(arch * 2.2, 0, 1)))

    # --- soft outer lip edge (outline / liner)
    edge_top = inside & (Y >= yTop - 0.9) & (Y <= yTop + 0.6)
    edge_bot = inside & (Y >= yBot - 0.6) & (Y <= yBot + 0.9)
    cv.over(blur((edge_top | edge_bot).astype(np.float32), 0.55) * (arch ** 0.3), darken(L["line"], 0.1), 0.34)

    # --- gloss (lower lip)
    g = L.get("gloss", 0.0)
    if g > 0:
        gl_x = ox + 0.0 if orx > 0 else 128.0
        base_y = (oy + ory * 0.55 + lh * 0.35) if orx > 0 else (my + smile * 0.4 + lh * 0.45)
        gy0 = my + smile * 0.25 + lh * 0.48
        if orx > 0:
            gy0 = oy + ory * 0.55 + max(3.0, lh * 0.28)
        gg = np.exp(-(((X - 128.0) / (0.30 * w)) ** 2 + ((Y - gy0) / max(2.2, 0.34 * lh)) ** 2))
        gg = gg * lip_l.astype(np.float32) if orx <= 0 else gg * np.clip(lip_l.astype(np.float32) + (Y > (oy + ory * 0.95)).astype(np.float32), 0, 1)
        cv.over(blur(gg, 0.5), lighten(L["lower"], 0.65), 0.50 * g)
        # tiny specular dots
        sm = np.zeros((S, S), np.float32)
        stamp(sm, 128 - 0.30 * w * 0.45, gy0 - 0.2, 0.75)
        stamp(sm, 128 + 0.30 * w * 0.45, gy0 - 0.1, 0.62)
        cv.over(blur(sm, 0.25), (255, 250, 246), 0.62 * g)

    # --- under-lip soft shadow
    cv.over(blur(ellipse(128, my + smile * 0.2 + lh + 5.0, 0.62 * w, 2.6), 2.0), darken(skin, 0.3), 0.20)


# ------------------------------------------------------------------ extras: moles / freckles / facial hair
def draw_moles(cv, st):
    skin = st["skin"]
    for (x, y, r) in st.get("moles", []):
        m = np.zeros((S, S), np.float32)
        stamp(m, x, y, r)
        cv.over(blur(m, 0.28), (56, 38, 28), 0.90)
        # tiny highlight
        hm = np.zeros((S, S), np.float32)
        stamp(hm, x - 0.35 * r, y - 0.35 * r, r * 0.28)
        cv.over(hm, lighten(skin, 0.45), 0.35)


def draw_freckles(cv, st, ex):
    strength = st.get("freckles", 0.0)
    if strength <= 0:
        return
    rnd = random.Random(77)
    m = np.zeros((S, S), np.float32)
    # area across nose bridge and cheeks
    region = ellipse(128, 138, 46, 17) * 1.0
    xs = np.arange(0, S, 1)
    # sample points in 256-space
    tries = 0
    while tries < 900:
        tries += 1
        x = rnd.uniform(84, 172); y = rnd.uniform(124, 152)
        # density higher over the bridge (x around 128)
        wgt = math.exp(-((x - 128) / 26.0) ** 2)
        if rnd.random() > wgt:
            continue
        # keep out of eyes / lips / nostrils
        if y < 118 or y > 155 or (118 < y < 140 and abs(abs(x - 128) - 30) < 26 and y < 124):
            continue
        r = rnd.uniform(0.5, 1.05)
        stamp(m, x, y, r, rnd.uniform(0.35, 0.9))
        if tries > 300 and m.sum() > 1e5:
            pass
    m = np.clip(m, 0, 1)
    # remove freckles from eyes/mouth zones (they are drawn later anyway, but keep skin clean)
    cv.over(blur(m, 0.15), (150, 104, 78), 0.44 * strength)


def draw_sahil_facial_hair(cv, st):
    """Thin mustache crescents hugging the upper lip + pointed goatee; same shapes as SAHIL.md, softer/groomed."""
    # --- mustache base (two thin crescents)
    left = [(128, 163), (115, 158), (103, 161), (103, 164), (115, 166), (128, 167)]
    right = [(256 - x, y) for x, y in left]
    base = np.maximum(poly_mask(left), poly_mask(right))
    base_soft = blur(base, 0.55)
    cv.over(base_soft, (78, 54, 36), 0.34)
    # goatee base
    goatee = [(112, 207), (144, 207), (138, 221), (128, 231), (118, 221)]
    gbase = blur(poly_mask(goatee), 0.6)
    cv.over(gbase, (78, 54, 36), 0.36)

    # --- strands
    m = np.zeros((S, S), np.float32)
    ml = np.zeros((S, S), np.float32)
    rnd = random.Random(5)
    cols = [(38, 26, 18), (52, 36, 24), (74, 52, 34), (96, 68, 44), (118, 88, 58)]

    def in_poly(x, y, poly):
        # ray casting
        c = False
        n = len(poly)
        for i in range(n):
            x0, y0 = poly[i]; x1, y1 = poly[(i + 1) % n]
            if ((y0 > y) != (y1 > y)) and (x < (x1 - x0) * (y - y0) / (y1 - y0 + 1e-9) + x0):
                c = not c
        return c

    for poly, vx_k, vy_k, is_m in ((left, 1 / 18.0, 0.75, 1), (right, 1 / 18.0, 0.75, 1), (goatee, 0.10, 1.0, 0)):
        # collect candidate points inside polygon
        pts = []
        ymin = min(p[1] for p in poly); ymax = max(p[1] for p in poly)
        xmin = min(p[0] for p in poly); xmax = max(p[0] for p in poly)
        y = ymin
        while y <= ymax:
            x = xmin
            while x <= xmax:
                if in_poly(x, y, poly):
                    pts.append((x + rnd.uniform(-0.8, 0.8), y + rnd.uniform(-0.8, 0.8)))
                x += 1.05
            y += 1.05
        for (x, y) in pts:
            vx = ((x - 128.0) * vx_k) * (1 if x >= 128 else -1 if False else 1)
            if is_m:
                vx = max(-1.6, min(1.6, (x - 128.0) / 18.0)) * (0.75 if x > 128 else -0.75) * 0.9
                if x < 128: vx = -abs(vx) if False else vx
            L = rnd.uniform(3.4, 7.2)
            ang = math.atan2(vy_k, vx)
            ex_ = x + math.cos(ang) * L; ey_ = y + math.sin(ang) * L
            stroke(ml, [(x, y), ((x + ex_) / 2, (y + ey_) / 2 + 0.2), (ex_, ey_)], [0.42, 0.36, 0.16], 1.0)
            m = np.maximum(m, ml)
    m = np.clip(m, 0, 1)
    # hair colour: multiply a warm dark brown, lighter towards the strands' edges but readable
    cv.over(m * 0.88, (64, 44, 28), 0.84)
    # lighter strand highlights (sparse)
    hm = np.zeros((S, S), np.float32)
    rnd2 = random.Random(11)
    for poly in (left, right, goatee):
        ymin = min(p[1] for p in poly); ymax = max(p[1] for p in poly)
        xmin = min(p[0] for p in poly); xmax = max(p[0] for p in poly)
        cnt = 0
        for _ in range(400):
            x = rnd2.uniform(xmin, xmax); y = rnd2.uniform(ymin, ymax)
            if not in_poly(x, y, poly):
                continue
            cnt += 1
            if cnt > 13: break
            vx = (x - 128.0) / 18.0 if poly is not goatee else (x - 128.0) * 0.10
            vy = 0.75 if poly is not goatee else 1.0
            L = rnd2.uniform(3.5, 6.5)
            ang = math.atan2(vy, max(-1.5, min(1.5, vx)))
            ex_ = x + math.cos(ang) * L; ey_ = y + math.sin(ang) * L
            stroke(hm, [(x, y), (ex_, ey_)], [0.30, 0.14], 1.0)
    cv.over(np.clip(hm, 0, 1) * 0.6, (128, 96, 64), 0.62)


# ------------------------------------------------------------------ extras: tears
def draw_tears(cv, st, ex):
    """Glossy tears under each eye (cry expression): soft blue droplet + trail + white highlight."""
    if not ex.get("tears"):
        return
    e = st["eye"]
    for side in (-1, 1):
        cx = e["cx"] if side < 0 else 256.0 - e["cx"]
        tx = cx + side * e["a"] * 0.34
        ty = e["cy"] + e["bl"] * 0.9 + 7.0
        m = np.zeros((S, S), np.float32)
        stamp(m, tx, ty + 4.8, 2.45)
        stroke(m, [(tx, e["cy"] + e["bl"] * 0.5), (tx + side * 0.45, ty + 2.6)], [0.9, 1.25])
        cv.over(blur(m, 0.30), (146, 208, 242), 0.82)
        rim = np.zeros((S, S), np.float32)
        stamp(rim, tx, ty + 5.9, 1.5)
        cv.over(rim, (92, 160, 208), 0.35)
        hm = np.zeros((S, S), np.float32)
        stamp(hm, tx - 0.75, ty + 4.0, 0.80)
        cv.over(hm, (255, 255, 255), 0.95)
        # a second, smaller tear rolling lower on one cheek
        if side == 1:
            m2 = np.zeros((S, S), np.float32)
            stamp(m2, tx + 1.4, ty + 11.6, 1.55)
            stroke(m2, [(tx + 1.2, ty + 6.8), (tx + 1.4, ty + 10.0)], [0.5, 0.8])
            cv.over(blur(m2, 0.28), (146, 208, 242), 0.68)
            h2 = np.zeros((S, S), np.float32)
            stamp(h2, tx + 1.05, ty + 11.0, 0.5)
            cv.over(h2, (255, 255, 255), 0.9)


# ------------------------------------------------------------------ main render
def render_face(name, expr="neutral", size=1024):
    st = STYLES[name]
    ex = dict(DEFAULTS); ex.update(EXPR.get(expr, {}))
    cv = Canvas()
    draw_skin_shading(cv, st, ex)
    if st.get("freckles"):
        draw_freckles(cv, st, ex)
    draw_nose(cv, st, ex)

    close = ex["close"]
    if st.get("closed_eyes") and expr == "neutral":
        close = "happy"
    for cx, side in ((st["eye"]["cx"], -1), (256.0 - st["eye"]["cx"], 1)):
        cl = None
        if close == "happy" or close == "calm":
            cl = close
        elif close == "right" and side == 1:
            cl = "happy"
        elif close == "left" and side == -1:
            cl = "happy"
        # add the eye_open factor for lower-lid lash geometry (store temporarily)
        draw_eye(cv, st, ex, cx, side, closed=cl)

    draw_tears(cv, st, ex)
    draw_brow(cv, st, ex, -1)
    draw_brow(cv, st, ex, 1)
    if st.get("facial_hair") == "sahil":
        draw_sahil_facial_hair(cv, st)
    draw_mouth(cv, st, ex)
    draw_moles(cv, st)
    return cv.image(size)


EXPRESSIONS = ["neutral", "happy", "laugh", "talk", "angry", "shock", "sleepy", "wink", "worried",
               "sad", "cry", "smug"]

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FACES_DIR = os.path.join(ROOT, "assets", "generated", "faces")
CLASSIC_DIR = os.path.join(ROOT, "assets", "generated", "faces_classic")


def save_face_set(name, out_dir, classic_dir=None, expressions=None):
    """Render every expression for one character. Saves 1024² into out_dir and (if given) 256² into classic_dir."""
    os.makedirs(out_dir, exist_ok=True)
    if classic_dir:
        os.makedirs(classic_dir, exist_ok=True)
    for ex in (expressions or EXPRESSIONS):
        fn = name if ex == "neutral" else f"{name}_{ex}"
        im = render_face(name, ex, 1024)
        im.save(os.path.join(out_dir, fn + ".png"))
        if classic_dir:
            im.resize((256, 256), Image.LANCZOS).save(os.path.join(classic_dir, fn + ".png"))
    print("done", name, flush=True)


def sync_built_faces(chars=None):
    """Copy each character's neutral classic face into every built avatar whose spec points at it."""
    import glob
    import json
    import shutil
    n = 0
    for sp in glob.glob(os.path.join(ROOT, "avatars_classic", "*.json")):
        d = json.load(open(sp))
        face = d.get("face") or ""
        base = os.path.basename(face).replace(".png", "")
        if (not chars or base in chars) and os.path.exists(os.path.join(CLASSIC_DIR, base + ".png")):
            dst = os.path.join(ROOT, "assets", "avatars_classic", d.get("name") or os.path.basename(sp)[:-5],
                               "face.png")
            if os.path.isdir(os.path.dirname(dst)):
                shutil.copy(os.path.join(CLASSIC_DIR, base + ".png"), dst)
                n += 1
    print("synced %d built face.png" % n, flush=True)


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="Render semi-realistic character faces (1024² + classic 256²).")
    ap.add_argument("--chars", default="sahil,prashna,mona,coach", help="comma-separated character styles")
    ap.add_argument("--exprs", default=",".join(EXPRESSIONS), help="comma-separated expressions")
    ap.add_argument("--out", default=FACES_DIR, help="1024² output folder")
    ap.add_argument("--sync-built", action="store_true", help="copy neutral faces into built avatar folders")
    a = ap.parse_args()
    chars = [c.strip() for c in a.chars.split(",") if c.strip()]
    exprs = [e.strip() for e in a.exprs.split(",") if e.strip()]
    for nm in chars:
        save_face_set(nm, a.out, CLASSIC_DIR, exprs)
    if a.sync_built:
        sync_built_faces()
