#!/usr/bin/env python3
"""Detail pass for the Lookism cast: fabric folds/shading, collars, lapels, ties, buttons,
plackets, pockets, cuffs, pleats, knit ribbing, socks, shoe detail, floral prints, emblems.
Runs AFTER tools/lookism_cast_paint.py (built-only body.png edits).
Order: faces -> specs (build) -> paint -> detail -> proportions.

All geometry is in the raw (pre-proportions) body-local space: torso/arms/legs span y=-1..1,
legs span x=-0.5..0.5. Proportions are applied later, so every mask below uses those units.
"""
import json, os, sys
import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, ROOT)
import pretty_dress as pd

BUILT = os.path.join(ROOT, "assets", "avatars_classic")


def C(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def light(c, t):
    return tuple(c[i] + (255 - c[i]) * t for i in range(3))


def dark(c, t):
    return tuple(c[i] * (1 - t) for i in range(3))


def mix(a, b, t):
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


def load(name):
    d = os.path.join(BUILT, name)
    im = Image.open(os.path.join(d, "body.png")).convert("RGBA")
    arr = np.asarray(im, dtype=np.float32).copy()
    av = json.load(open(os.path.join(d, "avatar.json")))
    part, X, Y, Z, ORI = pd.rasterize(av, arr.shape[1], arr.shape[0])
    return d, arr, part, X, Y, Z, ORI


def save(d, arr):
    Image.fromarray(np.clip(arr + 0.5, 0, 255).astype(np.uint8), "RGBA").save(os.path.join(d, "body.png"))


def blend(arr, mask, col, alpha=1.0):
    m = np.clip(mask.astype(np.float32) * alpha, 0, 1)[..., None]
    arr[..., :3] = arr[..., :3] * (1 - m) + np.array(col, np.float32).reshape(1, 1, 3) * m


def mult(arr, mask, factor):
    f = (1.0 + (factor - 1.0) * mask.astype(np.float32))[..., None]
    arr[..., :3] = np.clip(arr[..., :3] * f, 0, 255)


def seg_mask(X, Y, pts, w):
    d = np.full(X.shape, 1e9, np.float32)
    for (x0, y0), (x1, y1) in zip(pts[:-1], pts[1:]):
        vx, vy = x1 - x0, y1 - y0
        L2 = vx * vx + vy * vy
        t = np.clip(((X - x0) * vx + (Y - y0) * vy) / max(L2, 1e-9), 0, 1)
        px, py = x0 + t * vx, y0 + t * vy
        d = np.minimum(d, np.sqrt((X - px) ** 2 + (Y - py) ** 2))
    return d < w


def disc(X, Y, cx, cy, r):
    return ((X - cx) ** 2 + (Y - cy) ** 2) < r * r


def inside(x0, x1, y0, y1):
    return (X > x0) & (X < x1) & (Y > y0) & (Y < y1)


# ---------------------------------------------------------------- generic detail blocks
def folds(arr, mask, X, Y, k=0.055, fx=9.0, fy=3.0):
    """Soft cloth ripple: broad shading plus a lighter crest and darker trough so folds read as relief."""
    f = np.sin(fx * X + 1.4 * np.sin(fy * Y))
    mult(arr, mask, 1.0 + k * f)
    if k > 0:
        mult(arr, mask & (f > 0.55), 1.0 + 0.45 * k)
        mult(arr, mask & (f < -0.55), 1.0 - 0.30 * k)


def crease(arr, mask, X, Y, base, cy, hw=0.012, depth=0.30, hi=0.16, slant=0.0, alpha=0.55):
    """A single fold: dark valley line at y=cy (+slant*x), light crest just above it, faint AO below."""
    d = Y - (cy + slant * X)
    blend(arr, mask & (np.abs(d) < hw), dark(base, depth), alpha)
    if hi:
        blend(arr, mask & (d > hw) & (d < hw + 0.020), light(base, hi), 0.30)
        blend(arr, mask & (d < -hw) & (d > -hw - 0.014), dark(base, depth * 0.45), alpha * 0.5)


def dashed(arr, mask, X, Y, base, spacing=0.05, duty=0.55, t=0.25, alpha=0.45):
    """Horizontal dashed stitch row (dashes vary along x)."""
    dash = mask & ((((X + 2.0) / max(spacing, 1e-6)) % 1.0) < duty)
    blend(arr, dash, dark(base, t), alpha)


def pants(arr, LEG, ORI, base, crease_=True, waistband=True):
    cl = LEG & (Y > -0.742)
    front = cl & (ORI == 0)
    back = cl & (ORI == 1)
    mult(arr, cl & (ORI == 2), 0.84)
    mult(arr, cl & (ORI == 1), 0.92)
    folds(arr, cl, X, Y, k=0.045, fx=8.0, fy=2.4)
    if crease_:
        cr = front & (np.abs(X) < 0.020)
        blend(arr, cr, light(base, 0.22), 0.5)
        mult(arr, front & (np.abs(np.abs(X) - 0.055) < 0.016), 0.955)
    seam = cl & (np.abs(np.abs(X) - 0.47) < 0.018)
    blend(arr, seam, dark(base, 0.35), 0.5)
    blend(arr, cl & (np.abs(np.abs(X) - 0.49) < 0.006), light(base, 0.15), 0.3)
    # knees: crease stack front + deeper seat/knee folds behind, ankle break above the hem
    crease(arr, front, X, Y, base, 0.112, hw=0.014, depth=0.28, hi=0.12, slant=0.035)
    crease(arr, front, X, Y, base, -0.012, hw=0.010, depth=0.20, hi=0.08, slant=-0.030)
    crease(arr, back, X, Y, base, 0.095, hw=0.016, depth=0.34, hi=0.0)
    crease(arr, back, X, Y, base, 0.020, hw=0.012, depth=0.26, hi=0.0)
    crease(arr, front, X, Y, base, -0.660, hw=0.012, depth=0.26, hi=0.10, alpha=0.5)
    hem = cl & (Y < -0.705) & (Y > -0.745)
    blend(arr, hem, dark(base, 0.35), 0.55)
    blend(arr, cl & (Y > -0.705) & (Y < -0.690), light(base, 0.10), 0.3)
    if waistband:
        wb = cl & (Y > 0.885)
        blend(arr, wb, dark(base, 0.2), 0.7)
        blend(arr, cl & (np.abs(Y - 0.885) < 0.012), dark(base, 0.45), 0.7)
        blend(arr, front & (Y > 0.845) & (Y < 0.885), dark(base, 0.18), 0.35)
        # fly seam + waist button
        blend(arr, front & (np.abs(X) < 0.010) & (Y > 0.60) & (Y < 0.885), dark(base, 0.38), 0.55)
        blend(arr, front & disc(X, Y, 0.0, 0.852, 0.020), dark(base, 0.35), 0.8)
        blend(arr, front & disc(X, Y, -0.004, 0.856, 0.011), light(base, 0.30), 0.5)
        # slash pockets
        for sx in (-1, 1):
            pk = front & seg_mask(np.abs(X), Y, [(0.285, 0.745), (0.435, 0.610)], 0.011) & (X * sx > 0)
            blend(arr, pk, dark(base, 0.32), 0.55)
            hl = front & seg_mask(np.abs(X), Y, [(0.278, 0.748), (0.428, 0.613)], 0.005) & (X * sx > 0)
            blend(arr, hl, light(base, 0.16), 0.35)
    bk = cl & (ORI == 1) & (np.abs(Y - 0.10) < 0.03)
    blend(arr, bk, dark(base, 0.25), 0.35)


def shoes(arr, LEG, ORI, shoe, sole, laces=True):
    S = LEG & (Y < -0.742) & (Y > -0.995)
    front, back, side = S & (ORI == 0), S & (ORI == 1), S & (ORI == 2)
    blend(arr, LEG & (Y < -0.925), dark(sole, 0.15), 0.85)
    blend(arr, LEG & (Y < -0.960), dark(sole, 0.35), 0.6)
    rim = LEG & (Y > -0.950) & (Y < -0.925)
    blend(arr, rim, light(shoe, 0.45), 0.65)
    dashed(arr, front & rim, X, Y, sole, spacing=0.045, duty=0.45, t=0.25, alpha=0.35)
    toe = front & (Y < -0.842) & (Y > -0.925) & (np.abs(X) < 0.36)
    blend(arr, toe, light(shoe, 0.22), 0.45)
    blend(arr, front & (np.abs(Y + 0.842) < 0.010) & (np.abs(X) < 0.38), dark(shoe, 0.35), 0.55)
    # vamp + tongue
    blend(arr, front & (np.abs(X) < 0.150) & (Y > -0.920) & (Y < -0.760), light(shoe, 0.08), 0.30)
    blend(arr, front & (np.abs(X) < 0.018) & (Y > -0.905) & (Y < -0.765), dark(shoe, 0.22), 0.35)
    blend(arr, front & (np.abs(Y + 0.765) < 0.012) & (np.abs(X) < 0.105), light(shoe, 0.20), 0.6)
    # heel counter + side panel
    blend(arr, back & (np.abs(X) < 0.028) & (Y > -0.945) & (Y < -0.750), dark(shoe, 0.35), 0.55)
    blend(arr, back & (np.abs(Y + 0.885) < 0.010) & (np.abs(X) < 0.34), dark(shoe, 0.25), 0.40)
    blend(arr, side & (np.abs(Y + 0.858) < 0.012), dark(shoe, 0.30), 0.5)
    blend(arr, side & (np.abs(Y + 0.900) < 0.008), light(shoe, 0.16), 0.3)
    if laces:
        lace_zone = front & (np.abs(X) < 0.150) & (Y > -0.918) & (Y < -0.765)
        blend(arr, lace_zone, dark(shoe, 0.18), 0.30)
        for sx in (-1, 1):
            for cy in (-0.905, -0.872, -0.839, -0.806):
                ey = lace_zone & disc(X, Y, sx * 0.132, cy, 0.013)
                blend(arr, ey, light(shoe, 0.32), 0.6)
                blend(arr, ey & disc(X, Y, sx * 0.132, cy, 0.006), dark(shoe, 0.30), 0.5)
        for cy in (-0.905, -0.872, -0.839, -0.806):
            top = cy + 0.033
            l1 = lace_zone & seg_mask(X, Y, [(-0.132, cy), (0.132, top)], 0.005)
            l2 = lace_zone & seg_mask(X, Y, [(0.132, cy), (-0.132, top)], 0.005)
            blend(arr, l1 | l2, light(shoe, 0.55), 0.60)


def socks(arr, LEG, col, top_y, rib=True):
    m = LEG & (Y < top_y) & (Y > -0.746)
    blend(arr, m, col, 0.96)
    if rib:
        mult(arr, m, 1.0 + 0.035 * np.cos(X * 95.0))
    band = LEG & (Y < top_y) & (Y > top_y - 0.035)
    blend(arr, band, light(col, 0.18), 0.6)
    blend(arr, LEG & (Y < top_y - 0.048) & (Y > top_y - 0.062), light(col, 0.14), 0.45)
    blend(arr, LEG & (Y < top_y - 0.035) & (Y > top_y - 0.050), dark(col, 0.22), 0.45)
    # ankle break just above the shoe
    blend(arr, LEG & (Y < -0.700) & (Y > -0.742), dark(col, 0.25), 0.5)
    blend(arr, LEG & (np.abs(Y + 0.700) < 0.012), light(col, 0.12), 0.45)


def skirt_short(arr, LEG, ORI, base, accent=None, pleats=7.0):
    m = LEG & (Y >= 0.30) & (Y <= 1.01)
    front = m & (ORI == 0)
    # knife pleats: crisp crest, deep valley, soft face in between
    p = ((X + 0.5) * pleats) % 1.0
    blend(arr, m & (p < 0.16), light(base, 0.18), 0.5)
    blend(arr, m & (p > 0.84), dark(base, 0.30), 0.5)
    blend(arr, m & (p > 0.16) & (p < 0.40), light(base, 0.06), 0.3)
    mult(arr, m, 1.0 + 0.035 * np.cos((X + 0.5) * np.pi * pleats))
    mult(arr, m & (ORI == 2), 0.84)
    blend(arr, m & (np.abs(np.abs(X) - 0.47) < 0.014), dark(base, 0.25), 0.4)
    if accent is not None:
        hem = m & (Y < 0.365)
        blend(arr, hem, accent, 0.75)
        blend(arr, m & (np.abs(Y - 0.385) < 0.012), accent, 0.65)
    blend(arr, m & (Y > 0.385) & (Y < 0.415), dark(base, 0.16), 0.35)
    dashed(arr, m & (Y > 0.392) & (Y < 0.402), X, Y, base, spacing=0.055, duty=0.5, t=0.28, alpha=0.4)
    wb = m & (Y > 0.925)
    blend(arr, wb, dark(base, 0.25), 0.75)
    blend(arr, m & (np.abs(Y - 0.925) < 0.010), dark(base, 0.45), 0.7)
    blend(arr, front & (Y > 0.885) & (Y < 0.925), dark(base, 0.15), 0.35)
    blend(arr, front & disc(X, Y, 0.0, 0.900, 0.022), light(base, 0.28), 0.8)
    blend(arr, front & disc(X, Y, 0.0, 0.900, 0.012), dark(base, 0.25), 0.5)


def suit(arr, T, A, ORI, base, inner, tie, trim, pocket_square=None, cuff=True, buttons=2):
    front = T & (ORI == 0)
    scoop = 0.80 - 0.16 * (1 - np.clip(np.abs(X) / 0.5, 0, 1) ** 2)
    neck = front & (np.abs(X) < 0.5) & (Y > scoop)
    rim = front & (np.abs(X) < 0.58) & (Y > scoop - 0.07) & ~neck
    clothT = T & ~(neck | rim)
    vw = (Y - 0.05) * 0.5
    v_in = front & (Y > 0.05) & (np.abs(X) < vw) & ~neck
    d = np.abs(X) - vw
    blend(arr, front & (Y > 0.08) & (d > 0.0) & (d < 0.095), light(base, 0.20), 0.55)
    blend(arr, front & (Y > 0.08) & (d > 0.095) & (d < 0.125), dark(base, 0.40), 0.65)
    blend(arr, front & (Y > 0.08) & (d > -0.022) & (d < 0.0), dark(base, 0.30), 0.55)
    # lapel roll + shadow cast on the jacket body + notch
    blend(arr, front & (Y > 0.12) & (d > -0.004) & (d < 0.014), light(base, 0.34), 0.45)
    blend(arr, front & (Y > 0.10) & (d > 0.125) & (d < 0.170), dark(base, 0.18), 0.30)
    blend(arr, front & (Y > 0.56) & (Y < 0.62) & (d > 0.095) & (d < 0.125), dark(base, 0.45), 0.6)
    # collar: AO under the band + crisp points
    blend(arr, front & (Y > scoop - 0.145) & (Y < scoop - 0.075) & (np.abs(X) < 0.54), dark(base, 0.20), 0.30)
    for sx in (-1, 1):
        cp = rim & seg_mask(np.abs(X), Y, [(0.42, 0.815), (0.52, 0.750)], 0.010) & (X * sx > 0)
        blend(arr, cp, light(base, 0.30), 0.55)
        ce = rim & seg_mask(np.abs(X), Y, [(0.425, 0.808), (0.525, 0.743)], 0.004) & (X * sx > 0)
        blend(arr, ce, dark(base, 0.35), 0.5)
    blend(arr, v_in & (vw - np.abs(X) < 0.035), dark(inner, 0.12), 0.55)
    for sx in (-1, 1):
        cm = front & seg_mask(np.abs(X), Y, [(0.03, 0.66), (0.27, 0.85)], 0.022) & (X * sx > 0)
        blend(arr, cm, light(inner, 0.15), 0.75)
        cs = front & seg_mask(np.abs(X), Y, [(0.03, 0.64), (0.29, 0.83)], 0.010) & (X * sx > 0) & (np.abs(X) > 0.05)
        blend(arr, cs, dark(inner, 0.25), 0.6)
    # shirt collar wings framing the tie
    for sx in (-1, 1):
        wing = v_in & (Y > 0.60) & (Y < 0.78) & seg_mask(np.abs(X), Y, [(0.045, 0.720), (0.155, 0.655)], 0.018) & (X * sx > 0)
        blend(arr, wing, light(inner, 0.22), 0.85)
        we = v_in & seg_mask(np.abs(X), Y, [(0.045, 0.714), (0.160, 0.649)], 0.006) & (X * sx > 0)
        blend(arr, we, dark(inner, 0.18), 0.45)
    kd = front & ((np.abs(X) / 0.085 + np.abs(Y - 0.735) / 0.080) < 1.0) & v_in
    kdo = front & ((np.abs(X) / 0.115 + np.abs(Y - 0.735) / 0.105) < 1.0) & (np.abs(X) / 0.085 + np.abs(Y - 0.735) / 0.080 >= 1.0) & v_in
    blend(arr, kdo, dark(tie, 0.45), 0.8)
    blend(arr, kd, light(tie, 0.22), 0.95)
    blend(arr, v_in & (np.abs(X) < 0.016) & (Y > 0.58) & (Y < 0.735), dark(tie, 0.20), 0.4)
    sheen = v_in & (Y < 0.66) & (Y > -0.22) & (np.abs(X) < 0.105) & (np.abs(((X * 2.2 + Y) * 9.0) % 1.0 - 0.5) < 0.10)
    blend(arr, sheen, light(tie, 0.40), 0.35)
    for i in range(buttons):
        cy = -0.34 - 0.22 * i
        bn = front & (np.abs(X - 0.045) < 0.050) & (np.abs(Y - cy) < 0.050)
        ring = front & ((X - 0.045) ** 2 + (Y - cy) ** 2 < 0.050 ** 2)
        blend(arr, ring, dark(base, 0.45), 0.75)
        blend(arr, bn, light(base, 0.38), 0.9)
        blend(arr, front & ((X - 0.043) ** 2 + (Y - cy - 0.008) ** 2 < 0.018 ** 2), light(base, 0.75), 0.8)
        bh = front & (np.abs(X - 0.118) < 0.009) & (np.abs(Y - cy) < 0.016)
        blend(arr, bh, dark(base, 0.5), 0.55)
    blend(arr, front & (np.abs(X - 0.012) < 0.007) & (Y < -0.08), dark(base, 0.34), 0.45)
    blend(arr, front & inside(0.24, 0.47, 0.31, 0.345), dark(base, 0.4), 0.7)
    blend(arr, front & inside(0.24, 0.47, 0.345, 0.36), light(base, 0.25), 0.55)
    for sx in (-1, 1):
        fx = np.where(X * sx > 0, np.abs(X), 9.0)
        pocket = front & seg_mask(fx, Y, [(0.30, -0.52), (0.55, -0.48)], 0.028)
        blend(arr, pocket, dark(base, 0.38), 0.65)
        st = front & seg_mask(fx, Y, [(0.295, -0.545), (0.545, -0.505)], 0.006)
        blend(arr, st, light(base, 0.18), 0.35)
    if pocket_square:
        ps = front & ((Y - 0.45) / 0.075 + np.abs(X - 0.34) / 0.12 < 1.0) & (Y > 0.40) & (X > 0.24) & (X < 0.46)
        blend(arr, ps, pocket_square, 0.95)
        blend(arr, front & inside(0.24, 0.46, 0.36, 0.40), dark(base, 0.4), 0.7)
    blend(arr, clothT & front & (Y < -0.945), dark(base, 0.35), 0.6)
    blend(arr, front & (np.abs(X) < 0.010) & (Y < -0.86) & (Y > -0.945), dark(base, 0.35), 0.5)
    blend(arr, front & (np.abs(Y + 0.905) < 0.010) & (np.abs(X) < 0.04), light(base, 0.20), 0.3)
    mult(arr, clothT & (ORI == 2), 0.86); mult(arr, clothT & (ORI == 1), 0.93)
    folds(arr, clothT & front, X, Y, k=0.035, fx=7.0, fy=2.0)
    if cuff:
        for p in (1, 2):
            am = (part == p)
            blend(arr, am & (Y > -0.685) & (Y < -0.60), light(inner, 0.05), 0.95)
            blend(arr, am & (np.abs(Y + 0.685) < 0.010), dark(inner, 0.3), 0.6)
            blend(arr, am & (Y > -0.652) & (Y < -0.644), light(inner, 0.25), 0.4)
            mult(arr, am & (Y > -0.60), 0.95 + 0.05 * np.sin(5.0 * Y + X))
            blend(arr, am & (ORI == 0) & disc(X, Y, 0.20, -0.645, 0.030), dark(trim, 0.1), 0.85)
            blend(arr, am & (ORI == 0) & disc(X, Y, 0.20, -0.645, 0.014), light(trim, 0.25), 0.5)
            crease(arr, am & (ORI == 0), X, Y, base, 0.10, hw=0.010, depth=0.16, hi=0.08, alpha=0.35)
    blend(arr, rim, trim, 0.90)


def shirt_tie(arr, T, A, ORI, base, tie, trim, bow=False):
    front = T & (ORI == 0)
    scoop = 0.80 - 0.16 * (1 - np.clip(np.abs(X) / 0.5, 0, 1) ** 2)
    neck = front & (np.abs(X) < 0.5) & (Y > scoop)
    rim = front & (np.abs(X) < 0.58) & (Y > scoop - 0.07) & ~neck
    clothT = T & ~(neck | rim)
    for sx in (-1, 1):
        wm = front & seg_mask(np.abs(X), Y, [(0.045, 0.655), (0.25, 0.84)], 0.030) & (X * sx > 0)
        shade = seg_mask(np.abs(X), Y, [(0.045, 0.64), (0.27, 0.83)], 0.010) & (X * sx > 0)
        edge = seg_mask(np.abs(X), Y, [(0.045, 0.67), (0.25, 0.855)], 0.010) & (X * sx > 0)
        blend(arr, wm, light(base, 0.30), 0.85)
        blend(arr, front & shade, dark(base, 0.28), 0.7)
        blend(arr, front & edge, dark(base, 0.22), 0.6)
        tip = front & seg_mask(np.abs(X), Y, [(0.245, 0.845), (0.285, 0.805)], 0.008) & (X * sx > 0)
        blend(arr, tip, dark(base, 0.28), 0.5)
        tip_hi = front & seg_mask(np.abs(X), Y, [(0.238, 0.850), (0.278, 0.810)], 0.004) & (X * sx > 0)
        blend(arr, tip_hi, light(base, 0.20), 0.4)
    blend(arr, front & (Y > 0.575) & (Y < 0.645) & (np.abs(X) > 0.05) & (np.abs(X) < 0.31), dark(base, 0.13), 0.30)
    if bow:
        for sx in (-1, 1):
            cx = sx * 0.145
            wing = front & ((((X - cx) / 0.115) ** 2 + ((Y - 0.735) / 0.072) ** 2) < 1.0)
            blend(arr, wing, light(tie, 0.12), 0.95)
            blend(arr, wing & ((((X - cx) / 0.075) ** 2 + ((Y - 0.735) / 0.042) ** 2) < 1.0), light(tie, 0.32), 0.5)
            crease(arr, front & wing, X, Y, tie, 0.700, hw=0.006, depth=0.22, hi=0.0, alpha=0.4)
        knot = front & (((X / 0.060) ** 2 + ((Y - 0.735) / 0.075) ** 2) < 1.0)
        blend(arr, knot, dark(tie, 0.18), 0.95)
        blend(arr, knot & (((X / 0.032) ** 2 + ((Y - 0.735) / 0.042) ** 2) < 1.0), light(tie, 0.3), 0.7)
        blend(arr, knot & (np.abs(Y - 0.700) < 0.010), dark(tie, 0.35), 0.5)
    else:
        kd = front & ((np.abs(X) / 0.088 + np.abs(Y - 0.735) / 0.082) < 1.0)
        kdo = front & ((np.abs(X) / 0.115 + np.abs(Y - 0.735) / 0.105) < 1.0) & (np.abs(X) / 0.088 + np.abs(Y - 0.735) / 0.082 >= 1.0)
        blend(arr, kdo, dark(tie, 0.45), 0.75)
        blend(arr, kd, light(tie, 0.22), 0.95)
        blend(arr, front & (np.abs(X) < 0.014) & (Y > 0.62) & (Y < 0.735), dark(tie, 0.22), 0.4)
        blend(arr, front & (np.abs(X) < 0.075) & (np.abs(Y + 0.08) < 0.012), dark(tie, 0.30), 0.45)
        blend(arr, front & (np.abs(X) < 0.052) & (np.abs(Y + 0.08) < 0.007), light(tie, 0.15), 0.3)
        blend(arr, front & (Y < -0.20) & (Y > -0.225) & (np.abs(X) < 0.06), dark(tie, 0.25), 0.4)
    sheen = front & (Y < 0.655) & (Y > -0.22) & (np.abs(X) < 0.105) & (np.abs(((X * 2.2 + Y) * 9.0) % 1.0 - 0.5) < 0.10)
    blend(arr, sheen, light(tie, 0.4), 0.32)
    blend(arr, front & (np.abs(np.abs(X) - 0.018) < 0.008) & (Y > -0.88) & (Y < 0.55), dark(base, 0.28), 0.65)
    for ox in (-0.052, 0.052):
        blend(arr, front & (np.abs(X - ox) < 0.004) & (Y > -0.88) & (Y < 0.55), dark(base, 0.18), 0.35)
    for cy in (-0.28, -0.49, -0.70):
        ring = front & (X ** 2 + (Y - cy) ** 2 < 0.045 ** 2)
        blend(arr, ring, dark(base, 0.4), 0.75)
        blend(arr, front & (X ** 2 + (Y - cy) ** 2 < 0.030 ** 2), light(base, 0.5), 0.85)
        blend(arr, front & (np.abs(X - 0.048) < 0.008) & (np.abs(Y - cy) < 0.014), dark(base, 0.5), 0.5)
    blend(arr, front & (Y < -0.935), dark(base, 0.26), 0.55)
    blend(arr, front & (Y > -0.935) & (Y < -0.905), light(base, 0.07), 0.3)
    mult(arr, clothT & (ORI == 2), 0.86); mult(arr, clothT & (ORI == 1), 0.93)
    folds(arr, clothT & front, X, Y, k=0.035, fx=7.0, fy=2.0)
    for p in (1, 2):
        am = (part == p)
        cm = am & (Y > -0.71) & (Y < -0.60)
        blend(arr, cm, light(base, 0.18), 0.35)
        blend(arr, am & (np.abs(Y + 0.70) < 0.012), dark(base, 0.25), 0.6)
        blend(arr, am & (np.abs(Y + 0.640) < 0.007), dark(base, 0.14), 0.3)
        blend(arr, am & (np.abs(Y + 0.685) < 0.008) & (ORI == 0), light(base, 0.30), 0.35)
        blend(arr, am & (ORI == 0) & disc(X, Y, 0.19, -0.66, 0.028), dark(base, 0.35), 0.75)
        blend(arr, am & (ORI == 0) & disc(X, Y, 0.19, -0.66, 0.013), light(base, 0.30), 0.45)


def jacket_open(arr, T, A, ORI, base, inner, leather=False, hoodie=False, zip_detail=True):
    front = T & (ORI == 0)
    scoop = 0.80 - 0.16 * (1 - np.clip(np.abs(X) / 0.5, 0, 1) ** 2)
    neck = front & (np.abs(X) < 0.5) & (Y > scoop)
    rim = front & (np.abs(X) < 0.58) & (Y > scoop - 0.07) & ~neck
    clothT = T & ~(neck | rim)
    vw = (Y - 0.05) * 0.5
    v_in = front & (Y > 0.05) & (np.abs(X) < vw) & ~neck
    d = np.abs(X) - vw
    if leather:
        blend(arr, front & (Y > 0.08) & (d > 0.0) & (d < 0.06), light(base, 0.42), 0.55)
        blend(arr, front & (Y > 0.08) & (d > 0.06) & (d < 0.09), dark(base, 0.45), 0.65)
        hl = front & (Y > 0.30) & (np.abs(X) > 0.35) & (np.abs(X) < 0.70)
        blend(arr, hl, (92, 98, 118), 0.35)
        streak = front & (Y < 0.30) & (Y > -0.55) & (np.exp(-((np.abs(X) - (0.42 - 0.18 * (Y + 0.5))) / 0.09) ** 2) > 0.5)
        blend(arr, streak, (78, 84, 104), 0.28)
        for p in (1, 2):
            am = (part == p) & (Y > -0.58)
            blend(arr, am & (ORI == 0) & (np.abs(X - 0.10) < 0.10), (84, 90, 110), 0.26)
            blend(arr, am & (Y < -0.505), light(base, 0.28), 0.5)
            blend(arr, am & (np.abs(Y + 0.50) < 0.012), dark(base, 0.45), 0.7)
    else:
        blend(arr, front & (Y > 0.08) & (d > 0.0) & (d < 0.045), light(base, 0.20), 0.5)
        blend(arr, front & (Y > 0.08) & (d > 0.045) & (d < 0.07), dark(base, 0.40), 0.6)
        blend(arr, front & (Y > 0.12) & (d > -0.004) & (d < 0.012), light(base, 0.32), 0.4)
        blend(arr, front & (Y > 0.10) & (d > 0.070) & (d < 0.110), dark(base, 0.18), 0.30)
        for p in (1, 2):
            am = (part == p)
            blend(arr, am & (Y > -0.66) & (Y < -0.60), light(base, 0.16), 0.35)
            blend(arr, am & (np.abs(Y + 0.66) < 0.010), dark(base, 0.35), 0.6)
            blend(arr, am & (Y > -0.66) & (Y < -0.62), dark(base, 0.12), 0.25)
            blend(arr, am & (Y > 0.86) & (Y < 0.90), dark(base, 0.16), 0.30)
            crease(arr, am & (ORI == 0), X, Y, base, 0.02, hw=0.012, depth=0.18, hi=0.06, alpha=0.4)
    blend(arr, v_in & (vw - np.abs(X) < 0.045), dark(inner, 0.24), 0.75)
    if inner[0] > 180:
        blend(arr, v_in & (np.abs(X) < 0.016) & (Y < 0.60), dark(inner, 0.22), 0.5)
        for sx in (-1, 1):
            cm = front & seg_mask(np.abs(X), Y, [(0.03, 0.66), (0.20, 0.82)], 0.018) & (X * sx > 0) & v_in
            blend(arr, cm, dark(inner, 0.22), 0.55)
    if zip_detail:
        zc = front & (np.abs(X) < 0.020) & (Y <= 0.06) & (Y > -0.93)
        blend(arr, zc, (52, 54, 62) if not leather else (120, 126, 142), 0.85)
        teeth = zc & (((Y + 1.0) * 26.0) % 1.0 < 0.42)
        blend(arr, teeth, (168, 172, 182), 0.8)
        blend(arr, front & (np.abs(X) < 0.022) & (Y > -0.94) & (Y < -0.915), (150, 154, 164), 0.7)
        blend(arr, front & (np.abs(X) < 0.014) & (Y > 0.06) & (Y < 0.62), (150, 154, 164), 0.8)
    for sx in (-1, 1):
        fx = np.where(X * sx > 0, np.abs(X), 9.0)
        pm = front & seg_mask(fx, Y, [(0.26, -0.36), (0.54, -0.50)], 0.030)
        blend(arr, pm, dark(base, 0.42), 0.75)
        ph = front & seg_mask(fx, Y, [(0.26, -0.385), (0.54, -0.525)], 0.012)
        blend(arr, ph, light(base, 0.22), 0.5)
        pst = front & seg_mask(fx, Y, [(0.255, -0.345), (0.545, -0.487)], 0.005)
        blend(arr, pst, light(base, 0.14), 0.3)
        pbt = front & disc(fx, Y, 0.50, -0.455, 0.010)
        blend(arr, pbt, dark(base, 0.30), 0.5)
    if hoodie:
        hood = front & (Y > 0.58) & (Y < 0.93) & (np.abs(X) > vw + 0.035) & (np.abs(X) < vw + 0.46) & ~rim & ~neck
        blend(arr, hood, light(base, 0.10), 0.6)
        blend(arr, front & seg_mask(np.abs(X), Y, [(0.42, 0.90), (0.50, 0.62)], 0.016), dark(base, 0.4), 0.6)
        hem = clothT & front & (Y < -0.88)
        blend(arr, hem, dark(base, 0.18), 0.7)
        mult(arr, hem, 1.0 + 0.05 * np.cos(X * 70.0))
        for sx in (-1, 1):
            dm = front & (np.abs(X - sx * 0.16) < 0.018) & (Y < 0.60) & (Y > 0.22)
            blend(arr, dm, (228, 228, 224), 0.85)
    mult(arr, clothT & (ORI == 2), 0.86); mult(arr, clothT & (ORI == 1), 0.93)
    folds(arr, clothT & front, X, Y, k=0.04, fx=7.0, fy=2.0)
    blend(arr, clothT & front & (Y < -0.94), dark(base, 0.3), 0.6)
    foil = (dark(base, 0.2) if not leather else dark(base, 0.25))
    blend(arr, rim, foil, 0.85)
    blend(arr, front & (Y > scoop - 0.14) & (Y < scoop - 0.075) & (np.abs(X) < 0.56), dark(base, 0.16), 0.25)
    for sx in (-1, 1):
        cp = rim & seg_mask(np.abs(X), Y, [(0.42, 0.812), (0.52, 0.748)], 0.009) & (X * sx > 0)
        blend(arr, cp, light(base, 0.26), 0.5)


# ---------------------------------------------------------------- new detail blocks (reference sheet pass)
def short_sleeves(arr, A, ORI, cloth, skin, cut=-0.22):
    blend(arr, A & (Y <= cut), skin, 0.98)
    blend(arr, A & (Y > cut), cloth, 0.98)
    band = A & (Y > cut) & (Y < cut + 0.055)
    blend(arr, band, light(cloth, 0.12), 0.45)
    blend(arr, A & (np.abs(Y - cut) < 0.018), dark(cloth, 0.28), 0.7)
    blend(arr, A & (np.abs(Y - (cut + 0.055)) < 0.008), dark(cloth, 0.18), 0.4)
    blend(arr, A & (Y > cut + 0.14) & (Y < cut + 0.20), dark(cloth, 0.10), 0.25)
    blend(arr, A & (np.abs(Y - (cut - 0.012)) < 0.010), light(skin, 0.10), 0.3)
    mult(arr, A & (ORI == 2), 0.88); mult(arr, A & (ORI == 1), 0.94)
    mult(arr, A & (Y > cut), 1.0 + 0.03 * np.sin(6.0 * Y + X))


def shirt_short(arr, T, A, ORI, base, trim, skin, tie=None, pocket=True, two_pockets=False, cut=-0.22):
    front = T & (ORI == 0)
    blend(arr, T, base, 0.97)
    scoop = 0.80 - 0.16 * (1 - np.clip(np.abs(X) / 0.5, 0, 1) ** 2)
    blend(arr, front & (np.abs(X) < 0.5) & (Y > scoop), skin, 0.97)
    # collar edge: light band along the neckline, shadow below it
    collar = front & (Y > scoop - 0.055) & (Y < scoop) & (np.abs(X) > 0.28) & (np.abs(X) < 0.52)
    blend(arr, collar, light(base, 0.20), 0.5)
    blend(arr, front & (Y > scoop - 0.085) & (Y < scoop - 0.055) & (np.abs(X) > 0.28), dark(base, 0.16), 0.4)
    for sx in (-1, 1):
        wm = front & seg_mask(np.abs(X), Y, [(0.045, 0.655), (0.25, 0.84)], 0.030) & (X * sx > 0)
        blend(arr, wm, light(base, 0.30), 0.85)
        sh = front & seg_mask(np.abs(X), Y, [(0.045, 0.64), (0.27, 0.83)], 0.010) & (X * sx > 0)
        blend(arr, sh, dark(base, 0.28), 0.7)
    blend(arr, front & (np.abs(X) < 0.018) & (Y > -0.93) & (Y < 0.62), dark(base, 0.26), 0.65)
    for ox in (-0.045, 0.045):
        blend(arr, front & (np.abs(X - ox) < 0.004) & (Y > -0.92) & (Y < 0.60), dark(base, 0.14), 0.35)
    for cy in (0.52, 0.28, 0.04, -0.20, -0.44, -0.68):
        ring = front & (X ** 2 + (Y - cy) ** 2 < 0.040 ** 2)
        blend(arr, ring, dark(base, 0.38), 0.75)
        blend(arr, front & (X ** 2 + (Y - cy) ** 2 < 0.026 ** 2), light(base, 0.45), 0.85)
        blend(arr, front & (np.abs(X - 0.044) < 0.007) & (np.abs(Y - cy) < 0.012), dark(base, 0.5), 0.45)
    if pocket or two_pockets:
        for sx in ((1,) if not two_pockets else (1, -1)):
            cx = sx * 0.34
            pk = front & (np.abs(X - cx) < 0.13) & (Y > 0.14) & (Y < 0.40)
            edge = pk & ((np.abs(np.abs(X - cx) - 0.13) < 0.016) | (np.abs(Y - 0.14) < 0.015) | (np.abs(Y - 0.40) < 0.015))
            blend(arr, edge, dark(base, 0.30), 0.65)
            flap = front & (np.abs(X - cx) < 0.13) & (Y > 0.28) & (Y < 0.40)
            blend(arr, flap, light(base, 0.08), 0.3)
            blend(arr, front & (np.abs(Y - 0.28) < 0.010) & (np.abs(X - cx) < 0.13), dark(base, 0.25), 0.45)
            blend(arr, pk & (np.abs(Y - 0.375) < 0.010), dark(base, 0.22), 0.5)
            blend(arr, front & disc(X, Y, cx, 0.31, 0.011), dark(base, 0.35), 0.55)
    if tie is not None:
        blade = front & (np.abs(X) < 0.085 + 0.05 * (0.9 - Y)) & (Y > -0.22) & (Y < 0.70)
        blend(arr, blade, tie, 0.96)
        kd = front & ((np.abs(X) / 0.090 + np.abs(Y - 0.735) / 0.085) < 1.0)
        kdo = front & ((np.abs(X) / 0.118 + np.abs(Y - 0.735) / 0.108) < 1.0) & ~kd
        blend(arr, kdo, dark(tie, 0.45), 0.8)
        blend(arr, kd, light(tie, 0.22), 0.95)
        blend(arr, front & (np.abs(X) < 0.014) & (Y > 0.62) & (Y < 0.735), dark(tie, 0.22), 0.4)
        blend(arr, front & (Y < -0.20) & (Y > -0.225) & (np.abs(X) < 0.06), dark(tie, 0.25), 0.4)
        sheen = blade & (Y < 0.64) & (Y > -0.18) & (np.abs(((X * 2.2 + Y) * 9.0) % 1.0 - 0.5) < 0.10)
        blend(arr, sheen, light(tie, 0.40), 0.32)
    blend(arr, front & (Y < -0.935), dark(base, 0.26), 0.55)
    blend(arr, front & (Y > -0.935) & (Y < -0.905), light(base, 0.07), 0.3)
    mult(arr, T & (ORI == 2), 0.86); mult(arr, T & (ORI == 1), 0.93)
    folds(arr, front, X, Y, k=0.035, fx=7.0, fy=2.0)
    short_sleeves(arr, A, ORI, base, skin, cut=cut)


def open_shirt(arr, T, A, ORI, base, inner, skin, cut=-0.20, pocket=True):
    front = T & (ORI == 0)
    blend(arr, T, base, 0.97)
    strip = front & (np.abs(X) < 0.22) & (Y > -0.93)
    blend(arr, strip, inner, 0.97)
    blend(arr, front & (np.abs(X) < 0.20) & (Y > 0.80), skin, 0.97)
    blend(arr, front & (np.abs(X) > 0.13) & (np.abs(X) < 0.22) & (Y > 0.76) & (Y < 0.80), dark(inner, 0.12), 0.45)
    blend(arr, front & (np.abs(np.abs(X) - 0.22) < 0.016) & (Y > -0.93), dark(base, 0.32), 0.75)
    blend(arr, front & (np.abs(np.abs(X) - 0.245) < 0.012) & (Y > -0.93), light(base, 0.25), 0.5)
    for sx in (-1, 1):
        wm = front & seg_mask(np.abs(X), Y, [(0.24, 0.78), (0.46, 0.90)], 0.030) & (X * sx > 0)
        blend(arr, wm, light(base, 0.30), 0.85)
        sh = front & seg_mask(np.abs(X), Y, [(0.24, 0.765), (0.47, 0.885)], 0.010) & (X * sx > 0)
        blend(arr, sh, dark(base, 0.28), 0.7)
        st = front & (np.abs(np.abs(X) - 0.255) < 0.004) & (Y > -0.90) & (Y < 0.72)
        blend(arr, st, dark(base, 0.18), 0.4)
        cp = front & seg_mask(np.abs(X), Y, [(0.235, 0.858), (0.355, 0.800)], 0.020) & (X * sx > 0)
        blend(arr, cp, light(base, 0.18), 0.5)
        ce = front & seg_mask(np.abs(X), Y, [(0.235, 0.850), (0.360, 0.793)], 0.006) & (X * sx > 0)
        blend(arr, ce, dark(base, 0.20), 0.45)
    for cy in (0.45, 0.20, -0.05, -0.30, -0.55, -0.80):
        ring = front & ((X + 0.32) ** 2 + (Y - cy) ** 2 < 0.036 ** 2)
        blend(arr, ring, dark(base, 0.38), 0.75)
        blend(arr, front & ((X + 0.32) ** 2 + (Y - cy) ** 2 < 0.023 ** 2), light(base, 0.45), 0.85)
        blend(arr, front & (np.abs(X + 0.28) < 0.006) & (np.abs(Y - cy) < 0.010), dark(base, 0.5), 0.4)
    if pocket:
        cx = 0.36
        pk = front & (np.abs(X - cx) < 0.13) & (Y > 0.14) & (Y < 0.40)
        edge = pk & ((np.abs(np.abs(X - cx) - 0.13) < 0.016) | (np.abs(Y - 0.14) < 0.015) | (np.abs(Y - 0.40) < 0.015))
        blend(arr, edge, dark(base, 0.30), 0.65)
        blend(arr, pk & (Y > 0.28) & (Y < 0.40), light(base, 0.08), 0.3)
        blend(arr, front & (np.abs(Y - 0.28) < 0.010) & (np.abs(X - cx) < 0.13), dark(base, 0.25), 0.45)
        blend(arr, front & disc(X, Y, cx, 0.31, 0.011), dark(base, 0.35), 0.55)
    blend(arr, front & (Y < -0.935), dark(base, 0.26), 0.55)
    blend(arr, front & (Y > -0.935) & (Y < -0.905), light(base, 0.07), 0.3)
    mult(arr, T & (ORI == 2), 0.86); mult(arr, T & (ORI == 1), 0.93)
    folds(arr, front, X, Y, k=0.035, fx=7.0, fy=2.0)
    short_sleeves(arr, A, ORI, base, skin, cut=cut)


def floral_pattern(arr, mask, X, Y, petal, center, leaf, spacing=0.28, row=0.26, r=0.050):
    u = X / spacing
    v = Y / row
    rowi = np.floor(v)
    u2 = u + 0.5 * (rowi % 2)
    fu = (u2 - np.floor(u2) - 0.5) * spacing
    fv = (v - rowi - 0.5) * row
    d = np.sqrt(fu * fu + fv * fv)
    petal_d = np.full_like(d, 1e9)
    for k in range(5):
        a = k * 2 * np.pi / 5 + 0.3
        px, py = r * 0.85 * np.cos(a), r * 0.85 * np.sin(a)
        petal_d = np.minimum(petal_d, np.sqrt((fu - px) ** 2 + (fv - py) ** 2))
    blend(arr, mask & (petal_d < r * 0.62), petal, 0.88)
    blend(arr, mask & (d < r * 0.42), center, 0.9)
    leaf_d = np.minimum(np.sqrt((fu - r * 2.1) ** 2 + (fv - r * 1.7) ** 2),
                        np.sqrt((fu + r * 2.1) ** 2 + (fv + r * 1.7) ** 2))
    blend(arr, mask & (leaf_d < r * 0.42), leaf, 0.72)


def cardigan_floral(arr, T, A, LEG, ORI, card, dress, petal, center, leaf, skin):
    front = T & (ORI == 0)
    blend(arr, T, card, 0.97)
    panel = front & (np.abs(X) < 0.36) & (Y > -0.93)
    blend(arr, panel, dress, 0.97)
    floral_pattern(arr, panel, X, Y, petal, center, leaf)
    blend(arr, front & (np.abs(X) < 0.24) & (Y > 0.82), skin, 0.97)
    blend(arr, front & (np.abs(np.abs(X) - 0.36) < 0.020) & (Y > -0.93), dark(card, 0.35), 0.75)
    blend(arr, front & (np.abs(np.abs(X) - 0.385) < 0.012) & (Y > -0.93), light(card, 0.25), 0.5)
    # knit placket edges + buttons on the right panel
    for sx in (-1, 1):
        blend(arr, front & (np.abs(np.abs(X) - 0.405) < 0.004) & (Y > -0.93) & (Y < 0.78), light(card, 0.10), 0.35)
    for cy in (0.42, 0.06, -0.30, -0.66):
        b = front & disc(X, Y, 0.405, cy, 0.024)
        blend(arr, b, dark(card, 0.35), 0.8)
        blend(arr, front & disc(X, Y, 0.398, cy - 0.004, 0.011), light(card, 0.35), 0.6)
    # collar band
    blend(arr, front & (np.abs(X) > 0.235) & (np.abs(X) < 0.375) & (Y > 0.760), light(card, 0.06), 0.45)
    blend(arr, front & (np.abs(Y - 0.760) < 0.012) & (np.abs(X) > 0.235) & (np.abs(X) < 0.390), dark(card, 0.22), 0.45)
    # cardigan pockets
    for sx in (-1, 1):
        pk = front & (np.abs(X) > 0.46) & (np.abs(X) < 0.70) & (Y > -0.42) & (Y < -0.16) & (X * sx > 0)
        blend(arr, pk & (np.abs(Y + 0.16) < 0.012), dark(card, 0.28), 0.45)
        blend(arr, pk & (np.abs(np.abs(X) - 0.58) < 0.010) & (Y > -0.42) & (Y < -0.16), dark(card, 0.20), 0.3)
    mult(arr, T & (ORI != 3), 1.0 + 0.025 * np.cos(X * 85.0))
    hem = front & (Y < -0.86) & (np.abs(X) >= 0.36)
    blend(arr, hem, dark(card, 0.14), 0.6)
    mult(arr, hem, 1.0 + 0.06 * np.cos(X * 95.0))
    blend(arr, front & (np.abs(Y + 0.86) < 0.012) & (np.abs(X) >= 0.36), dark(card, 0.32), 0.5)
    blend(arr, A & (Y > -0.68), card, 0.97)
    mult(arr, A & (Y > -0.68), 1.0 + 0.03 * np.cos(X * 85.0))
    blend(arr, A & (Y < -0.60) & (Y > -0.70), dark(card, 0.14), 0.55)
    blend(arr, A & (np.abs(Y + 0.60) < 0.012), dark(card, 0.32), 0.65)
    blend(arr, A & (np.abs(Y + 0.70) < 0.012), dark(card, 0.30), 0.6)
    mult(arr, A & (Y < -0.60) & (Y > -0.70), 1.0 + 0.05 * np.cos(X * 95.0))
    blend(arr, A & (Y <= -0.70), skin, 0.98)
    dress_leg = LEG & (Y > -0.72)
    blend(arr, dress_leg, dress, 0.97)
    floral_pattern(arr, dress_leg, X, Y, petal, center, leaf)
    blend(arr, LEG & (Y < -0.69) & (Y > -0.72), dark(dress, 0.22), 0.6)
    dashed(arr, LEG & (Y > -0.665) & (Y < -0.655), X, Y, dress, spacing=0.055, duty=0.5, t=0.28, alpha=0.35)
    mult(arr, LEG & (ORI == 2), 0.86); mult(arr, LEG & (ORI == 1), 0.93)
    folds(arr, dress_leg & front, X, Y, k=0.03, fx=6.0, fy=2.0)


def zip_jacket(arr, T, A, ORI, base, skin, vcol):
    front = T & (ORI == 0)
    blend(arr, T, base, 0.97)
    blend(arr, front & (Y > 0.80) & (np.abs(X) < 0.46), dark(base, 0.25), 0.9)
    blend(arr, front & (np.abs(Y - 0.80) < 0.018) & (np.abs(X) < 0.46), light(base, 0.22), 0.6)
    blend(arr, front & (np.abs(Y - 0.775) < 0.008) & (np.abs(X) < 0.46), dark(base, 0.18), 0.4)
    zc = front & (np.abs(X) < 0.022) & (Y > -0.93) & (Y < 0.80)
    blend(arr, zc, (176, 180, 190), 0.92)
    teeth = zc & (((Y + 1.0) * 30.0) % 1.0 < 0.45)
    blend(arr, teeth, (96, 100, 112), 0.85)
    blend(arr, front & (np.abs(X) < 0.045) & (Y > 0.50) & (Y < 0.60), (206, 208, 216), 0.9)
    blend(arr, front & (np.abs(X) < 0.022) & (Y > 0.42) & (Y < 0.50), (150, 154, 164), 0.85)
    blend(arr, front & (np.abs(X) < 0.010) & (Y > 0.40) & (Y < 0.42), (120, 124, 134), 0.7)
    blend(arr, zc & (Y > -0.945) & (Y < -0.925), (150, 154, 164), 0.8)
    cx, cy = 0.34, 0.42
    v1 = front & seg_mask(X, Y, [(cx - 0.10, cy + 0.11), (cx, cy - 0.11)], 0.036)
    v2 = front & seg_mask(X, Y, [(cx, cy - 0.11), (cx + 0.10, cy + 0.11)], 0.036)
    for a, b in (((cx - 0.10, cy + 0.11), (cx, cy - 0.11)), ((cx, cy - 0.11), (cx + 0.10, cy + 0.11))):
        outline = front & seg_mask(X, Y, [a, b], 0.044) & ~(v1 | v2)
        blend(arr, outline, dark(base, 0.35), 0.6)
    blend(arr, v1 | v2, vcol, 0.96)
    blend(arr, (v1 | v2) & (np.abs(Y - cy) < 0.014), light(vcol, 0.20), 0.4)
    for sx in (-1, 1):
        fx = np.where(X * sx > 0, np.abs(X), 9.0)
        pm = front & seg_mask(fx, Y, [(0.26, -0.36), (0.54, -0.50)], 0.028)
        blend(arr, pm, dark(base, 0.42), 0.75)
        ph = front & seg_mask(fx, Y, [(0.26, -0.385), (0.54, -0.525)], 0.011)
        blend(arr, ph, light(base, 0.22), 0.5)
        pst = front & seg_mask(fx, Y, [(0.255, -0.345), (0.545, -0.487)], 0.005)
        blend(arr, pst, light(base, 0.14), 0.3)
    hem = front & (Y < -0.88)
    blend(arr, hem, dark(base, 0.16), 0.7)
    mult(arr, hem, 1.0 + 0.06 * np.cos(X * 80.0))
    blend(arr, front & (np.abs(Y + 0.88) < 0.012), dark(base, 0.32), 0.5)
    mult(arr, T & (ORI == 2), 0.86); mult(arr, T & (ORI == 1), 0.93)
    folds(arr, front, X, Y, k=0.035, fx=7.0, fy=2.0)
    blend(arr, A & (Y > -0.70), base, 0.97)
    blend(arr, A & (Y <= -0.70), skin, 0.98)
    blend(arr, A & (np.abs(Y + 0.70) < 0.015), dark(base, 0.35), 0.7)
    blend(arr, A & (Y > -0.70) & (Y < -0.62), light(base, 0.10), 0.35)
    blend(arr, A & (np.abs(Y + 0.62) < 0.008), dark(base, 0.18), 0.4)
    for p in (1, 2):
        am = (part == p)
        blend(arr, am & (Y > 0.86) & (Y < 0.90), dark(base, 0.16), 0.30)
        crease(arr, am & (ORI == 0), X, Y, base, 0.02, hw=0.012, depth=0.18, hi=0.06, alpha=0.4)
    mult(arr, A & (ORI == 2), 0.86); mult(arr, A & (ORI == 1), 0.93)


def compression_shirt(arr, T, A, ORI, base, skin):
    front = T & (ORI == 0)
    blend(arr, T, base, 0.97)
    scoop = 0.86 - 0.10 * (1 - np.clip(np.abs(X) / 0.42, 0, 1) ** 2)
    blend(arr, front & (np.abs(X) < 0.42) & (Y > scoop), skin, 0.97)
    blend(arr, front & (np.abs(X) < 0.47) & (Y > scoop - 0.05) & ~((np.abs(X) < 0.42) & (Y > scoop)), dark(base, 0.25), 0.8)
    blend(arr, front & (np.abs(X) < 0.43) & (Y > scoop - 0.075) & (Y < scoop - 0.045), dark(base, 0.18), 0.4)
    for cy in (0.18, 0.02, -0.14):
        cut = front & (np.abs(Y - cy) < 0.016) & (np.abs(X) < 0.30)
        blend(arr, cut, light(base, 0.16), 0.45)
        crease(arr, front & (np.abs(X) < 0.32), X, Y, base, cy - 0.020, hw=0.008, depth=0.14, hi=0.08, alpha=0.4)
    blend(arr, front & (np.abs(X) < 0.014) & (Y > -0.20) & (Y < 0.80), light(base, 0.14), 0.45)
    pec = front & (np.abs(np.abs(X) - 0.30) < 0.014) & (Y > 0.30) & (Y < 0.80)
    blend(arr, pec, light(base, 0.14), 0.4)
    for sx in (-1, 1):
        rg = front & seg_mask(np.abs(X), Y, [(0.10, 0.86), (0.46, 0.66)], 0.010) & (X * sx > 0)
        blend(arr, rg, light(base, 0.12), 0.30)
    blend(arr, front & (np.abs(np.abs(X) - 0.47) < 0.010), dark(base, 0.18), 0.30)
    blend(arr, front & (Y < -0.90), dark(base, 0.2), 0.6)
    blend(arr, front & (np.abs(Y + 0.90) < 0.010), light(base, 0.10), 0.35)
    mult(arr, T & (ORI == 2), 0.86); mult(arr, T & (ORI == 1), 0.93)
    folds(arr, front, X, Y, k=0.014, fx=7.0, fy=2.0)
    cut = 0.62
    blend(arr, A & (Y > cut), base, 0.97)
    blend(arr, A & (Y <= cut), skin, 0.98)
    blend(arr, A & (np.abs(Y - cut) < 0.018), dark(base, 0.3), 0.75)
    blend(arr, A & (Y > 0.54) & (Y < cut), light(base, 0.10), 0.35)
    blend(arr, A & (np.abs(Y - 0.54) < 0.008), dark(base, 0.20), 0.4)
    mult(arr, A & (Y <= cut), 1.0 + 0.04 * np.cos(X * 40.0))
    mult(arr, A & (ORI == 2), 0.88); mult(arr, A & (ORI == 1), 0.94)


def floral_shirt(arr, T, A, ORI, base, petal, center, leaf, skin):
    front = T & (ORI == 0)
    blend(arr, T, base, 0.97)
    blend(arr, A & (Y > -0.70), base, 0.97)
    blend(arr, A & (Y <= -0.70), skin, 0.98)
    blend(arr, A & (np.abs(Y + 0.70) < 0.015), dark(base, 0.4), 0.7)
    blend(arr, A & (Y > -0.70) & (Y < -0.64), light(base, 0.10), 0.3)
    cloth = T | (A & (Y > -0.70))
    floral_pattern(arr, cloth, X, Y, petal, center, leaf, spacing=0.30, row=0.28, r=0.060)
    scoop = 0.80 - 0.16 * (1 - np.clip(np.abs(X) / 0.5, 0, 1) ** 2)
    blend(arr, front & (np.abs(X) < 0.5) & (Y > scoop), skin, 0.97)
    blend(arr, front & (Y > scoop - 0.055) & (Y < scoop) & (np.abs(X) > 0.28), light(base, 0.20), 0.45)
    for sx in (-1, 1):
        wm = front & seg_mask(np.abs(X), Y, [(0.045, 0.655), (0.25, 0.84)], 0.030) & (X * sx > 0)
        blend(arr, wm, light(base, 0.35), 0.85)
        sh = front & seg_mask(np.abs(X), Y, [(0.045, 0.64), (0.27, 0.83)], 0.010) & (X * sx > 0)
        blend(arr, sh, dark(base, 0.35), 0.7)
    blend(arr, front & (np.abs(X) < 0.018) & (Y > -0.93) & (Y < 0.62), dark(base, 0.35), 0.7)
    for ox in (-0.045, 0.045):
        blend(arr, front & (np.abs(X - ox) < 0.004) & (Y > -0.92) & (Y < 0.60), light(base, 0.08), 0.3)
    for cy in (0.50, 0.26, 0.02, -0.22, -0.46, -0.70):
        ring = front & (X ** 2 + (Y - cy) ** 2 < 0.036 ** 2)
        blend(arr, ring, (188, 158, 102), 0.85)
    blend(arr, front & (Y < -0.935), dark(base, 0.26), 0.5)
    mult(arr, T & (ORI == 2), 0.86); mult(arr, T & (ORI == 1), 0.93)
    mult(arr, A & (ORI == 2), 0.86); mult(arr, A & (ORI == 1), 0.93)


def belt(arr, T, ORI, buckle=True):
    front = T & (ORI == 0)
    band = T & (Y < -0.80) & (Y > -0.94)
    blend(arr, band, (26, 26, 30), 0.92)
    blend(arr, band & (np.abs(Y + 0.80) < 0.014), (128, 118, 100), 0.55)
    blend(arr, band & (np.abs(Y + 0.94) < 0.014), (110, 102, 88), 0.45)
    # edge stitching + belt loops
    for yy in (-0.814, -0.926):
        st = front & band & (np.abs(Y - yy) < 0.005) & ((((X + 2.0) / 0.050) % 1.0) < 0.5)
        blend(arr, st, (78, 72, 62), 0.35)
    for lx in (-0.46, -0.23, 0.0, 0.23, 0.46):
        loop = T & (np.abs(X - lx) < 0.013) & (Y < -0.786) & (Y > -0.952)
        blend(arr, loop, (40, 40, 46), 0.85)
        blend(arr, loop & (np.abs(Y + 0.786) < 0.006), (18, 18, 22), 0.6)
        blend(arr, loop & (np.abs(Y + 0.952) < 0.006), (18, 18, 22), 0.6)
    if buckle:
        b = front & (np.abs(X) < 0.115) & (Y < -0.815) & (Y > -0.925)
        blend(arr, b, (198, 200, 208), 0.95)
        blend(arr, b & (np.abs(X) < 0.075) & (Y < -0.845) & (Y > -0.895), (36, 36, 40), 0.95)
        blend(arr, b & (np.abs(X) < 0.016) & (Y > -0.925) & (Y < -0.815), (150, 152, 160), 0.8)
        blend(arr, b & (np.abs(X) < 0.012) & (np.abs(Y + 0.868) < 0.030), (120, 122, 130), 0.9)
        blend(arr, b & (np.abs(Y + 0.925) < 0.006), (150, 152, 160), 0.6)
        # keeper loop beside the buckle
        keep = front & (np.abs(X - 0.155) < 0.014) & (Y < -0.805) & (Y > -0.940)
        blend(arr, keep, (40, 40, 46), 0.85)


def polish(arr, T, A, LEG, ORI):
    """Soft 3D form shading: lit fronts, shaded flanks, neck shadow, inner-leg AO, cloth sheen."""
    front = ORI == 0
    side = ORI != 0
    # torso: cylindrical front shading + top-to-bottom light falloff + shoulder highlight
    mult(arr, T & front, 1.06 - 0.13 * np.clip(np.abs(X) / 1.05, 0, 1) ** 2)
    mult(arr, T & front, 1.0 + 0.035 * np.clip(Y, -1.0, 1.0))
    mult(arr, T & front & (Y > 0.74), 1.04)
    mult(arr, T & (np.abs(X) > 0.80), 0.92)
    mult(arr, T & side, 0.97)
    mult(arr, T & front & (Y > 0.62) & (Y < 0.86) & (np.abs(X) < 0.55), 0.89)
    mult(arr, T & front & (Y < -0.86), 0.95)
    mult(arr, T & front & (Y > -0.86) & (Y < -0.80) & (np.abs(X) < 0.60), 0.96)
    # arms: cylindrical shading, wrist falloff, shoulder cap light, elbow relief
    mult(arr, A, 1.06 - 0.13 * np.clip(np.abs(X) / 0.58, 0, 1) ** 2)
    mult(arr, A, 1.0 + 0.03 * np.clip(Y, -1.0, 1.0))
    mult(arr, A & (Y > 0.80), 1.04)
    mult(arr, A & (Y < -0.78), 0.93)
    mult(arr, A & side, 0.97)
    mult(arr, A & front & (np.abs(Y - 0.02) < 0.012), 0.965)
    mult(arr, A & front & (Y > 0.045) & (Y < 0.075), 1.015)
    # legs: cylindrical shading, inner-thigh AO, ankle falloff, knee relief
    mult(arr, LEG & front, 1.05 - 0.12 * np.clip(np.abs(X) / 0.58, 0, 1) ** 2)
    mult(arr, LEG & (np.abs(X) < 0.12) & (Y > -0.72), 0.92)
    mult(arr, LEG & (Y < -0.66), 0.94)
    mult(arr, LEG & side, 0.97)
    mult(arr, LEG & front & (np.abs(Y - 0.06) < 0.014), 0.965)
    mult(arr, LEG & front & (Y > 0.10) & (Y < 0.14), 1.015)


# ---------------------------------------------------------------- per-character configs
WHITE_SHOE, WHITE_SOLE = C("#F2F0EB"), C("#C9C9C4")
BLACK_SHOE, BLACK_SOLE = C("#1C1C22"), C("#0D0D10")


def run(name):
    global X, Y, part
    d, arr, part, X, Y, Z, ORI = load(name)
    T = part == 0; ARM = (part == 1) | (part == 2); LEG = (part == 3) | (part == 4)
    if name == "daniel":
        shirt_short(arr, T, ARM, ORI, C("#F2F0EB"), C("#DAD4C8"), C("#E8B58C"), tie=None, pocket=True)
        pants(arr, LEG, ORI, C("#1B1C22"))
        shoes(arr, LEG, ORI, WHITE_SHOE, WHITE_SOLE)
    elif name == "daniel_new":
        suit(arr, T, ARM, ORI, C("#17181E"), C("#F5F3EE"), C("#101116"), C("#0E0F13"))
        pants(arr, LEG, ORI, C("#15161B"))
        shoes(arr, LEG, ORI, WHITE_SHOE, WHITE_SOLE)
    elif name == "logan":
        jacket_open(arr, T, ARM, ORI, C("#1A1B21"), C("#F5F3EE"))
        pants(arr, LEG, ORI, C("#17181D"))
        shoes(arr, LEG, ORI, WHITE_SHOE, WHITE_SOLE)
    elif name == "mrs_park":
        cardigan_floral(arr, T, ARM, LEG, ORI, C("#D8C4A2"), C("#F4EFE6"), (214, 120, 130), (176, 70, 84), (150, 170, 130), C("#E7B58E"))
        shoes(arr, LEG, ORI, WHITE_SHOE, C("#D9D9D4"), laces=False)
    elif name == "zack":
        open_shirt(arr, T, ARM, ORI, C("#F2F0EB"), C("#1A1B20"), C("#E5B089"), cut=-0.20, pocket=True)
        pants(arr, LEG, ORI, C("#1B1C22"))
        shoes(arr, LEG, ORI, WHITE_SHOE, WHITE_SOLE)
    elif name == "mira":
        shirt_tie(arr, T, ARM, ORI, C("#F4F2EE"), C("#8E2430"), C("#D8D3C8"), bow=True)
        skirt_short(arr, LEG, ORI, C("#232E52"))
        socks(arr, LEG, C("#F2F0EB"), 0.02)
        shoes(arr, LEG, ORI, BLACK_SHOE, BLACK_SOLE, laces=False)
    elif name == "vasco":
        zip_jacket(arr, T, ARM, ORI, C("#1A1B20"), C("#D9A074"), (242, 242, 238))
        pants(arr, LEG, ORI, C("#17181D"))
        shoes(arr, LEG, ORI, WHITE_SHOE, WHITE_SOLE)
    elif name == "hyeji":
        shirt_tie(arr, T, ARM, ORI, C("#F4F2EE"), C("#A32632"), C("#D8D3C8"), bow=False)
        skirt_short(arr, LEG, ORI, C("#232E52"))
        socks(arr, LEG, C("#1C1C22"), 0.02)
        shoes(arr, LEG, ORI, BLACK_SHOE, BLACK_SOLE, laces=False)
    elif name == "mae":
        shirt_tie(arr, T, ARM, ORI, C("#F4F2EE"), C("#A32632"), C("#D8D3C8"), bow=False)
        skirt_short(arr, LEG, ORI, C("#232E52"))
        socks(arr, LEG, C("#F2F0EB"), 0.02)
        shoes(arr, LEG, ORI, BLACK_SHOE, BLACK_SOLE, laces=False)
    elif name == "beom":
        shirt_short(arr, T, ARM, ORI, C("#F4F2EE"), C("#D8D3C8"), C("#F0C29F"), tie=C("#15161B"), pocket=True)
        pants(arr, LEG, ORI, C("#1B1C22"))
        shoes(arr, LEG, ORI, WHITE_SHOE, WHITE_SOLE)
    elif name == "soojin":
        shirt_tie(arr, T, ARM, ORI, C("#F4F2EE"), C("#1A1B22"), C("#D8D3C8"), bow=True)
        skirt_short(arr, LEG, ORI, C("#232E52"))
        socks(arr, LEG, C("#1C1C22"), 0.02)
        shoes(arr, LEG, ORI, BLACK_SHOE, BLACK_SOLE, laces=False)
    elif name == "gun":
        compression_shirt(arr, T, ARM, ORI, C("#16171C"), C("#E9B98F"))
        pants(arr, LEG, ORI, C("#121318"))
        shoes(arr, LEG, ORI, WHITE_SHOE, WHITE_SOLE)
    elif name == "james":
        suit(arr, T, ARM, ORI, C("#15161C"), C("#F6F4EF"), C("#101116"), C("#0C0D11"))
        pants(arr, LEG, ORI, C("#15161C"))
        shoes(arr, LEG, ORI, WHITE_SHOE, WHITE_SOLE)
    elif name == "johan":
        shirt_short(arr, T, ARM, ORI, C("#F2F0EB"), C("#DAD4C8"), C("#F2C4A2"), tie=None, two_pockets=True)
        pants(arr, LEG, ORI, C("#1B1C22"))
        shoes(arr, LEG, ORI, WHITE_SHOE, WHITE_SOLE)
    elif name == "jake":
        suit(arr, T, ARM, ORI, C("#15161C"), C("#F6F4EF"), C("#101116"), C("#0C0D11"))
        pants(arr, LEG, ORI, C("#15161C"))
        shoes(arr, LEG, ORI, WHITE_SHOE, WHITE_SOLE)
    elif name == "goo":
        floral_shirt(arr, T, ARM, ORI, C("#1E1A18"), (190, 160, 104), (120, 92, 52), (150, 120, 70), C("#EBC09A"))
        pants(arr, LEG, ORI, C("#14151A"))
        shoes(arr, LEG, ORI, WHITE_SHOE, WHITE_SOLE)
    if name in ("daniel_new", "logan", "james", "jake", "gun", "goo"):
        belt(arr, T, ORI)
    polish(arr, T, ARM, LEG, ORI)
    save(d, arr)
    print("detailed", name)


if __name__ == "__main__":
    names = sys.argv[1:] or ["daniel", "daniel_new", "logan", "mrs_park", "zack", "mira", "vasco", "hyeji", "mae",
                             "beom", "soojin", "gun", "james", "johan", "jake", "goo"]
    for n in names:
        run(n)
    print("DETAIL_DONE")
