#!/usr/bin/env python3
"""Soft-glam / "Bloxburg baddie" R15 face decal painter for Prashna.

Paints a 1024x1024 transparent RGBA decal (features in 256-space, drawn on a 2048 canvas,
downsampled with Lanczos) for the planar R15 head UV mapping (u = 0.5 - x/1.185, v = 0.5 - y/1.2).

Layers are built with PIL masks / RGBA layers and ImageFilter.GaussianBlur at varying radii so
makeup melts into the #F5D6C5 skin; only tightlined lash roots, catchlights and lip gloss stay crisp.
"""
import os, sys, math, tempfile
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageChops

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORK = os.environ.get("R15_WORK", os.path.expanduser("~/r15work"))
OUT = os.path.join(ROOT, "assets", "avatars_classic", "prashna_r15")
os.makedirs(WORK, exist_ok=True)
os.makedirs(OUT, exist_ok=True)

S = 2048
U = S / 256.0
CANVAS = Image.new("RGBA", (S, S), (0, 0, 0, 0))


def px(x, y):
    return (x * U, y * U)


def blur_layer(layer, r256):
    return layer.filter(ImageFilter.GaussianBlur(r256 * U)) if r256 > 0 else layer


def mask_new():
    return Image.new("L", (S, S), 0)


def add_mask(mask, color, blur=0.0, alpha=1.0, clip=None):
    """Composite a coloured L-mask onto CANVAS with optional blur, opacity and clip mask."""
    m = blur_layer(mask, blur)
    if clip is not None:
        m = ImageChops.multiply(m, clip)
    if alpha < 1.0:
        m = m.point(lambda v: int(v * alpha))
    a = np.asarray(m, dtype=np.uint8)
    layer = np.empty((S, S, 4), np.uint8)
    layer[..., 0] = color[0]; layer[..., 1] = color[1]; layer[..., 2] = color[2]; layer[..., 3] = a
    CANVAS.alpha_composite(Image.fromarray(layer, "RGBA"))


def add_rgba(img, clip=None, opacity=1.0):
    """Composite an RGBA layer (same size or already full canvas) with optional clip mask."""
    if clip is not None:
        arr = np.asarray(img).copy()
        arr[..., 3] = (arr[..., 3].astype(np.float32) * np.asarray(clip, dtype=np.float32) / 255.0 * opacity).astype(np.uint8)
        img = Image.fromarray(arr, "RGBA")
    elif opacity < 1.0:
        arr = np.asarray(img).copy()
        arr[..., 3] = (arr[..., 3].astype(np.float32) * opacity).astype(np.uint8)
        img = Image.fromarray(arr, "RGBA")
    CANVAS.alpha_composite(img)


def stroke(mask, pts, radii, val=255):
    """Stamp antialiased discs along a polyline on an L mask (tapered stroke)."""
    d = ImageDraw.Draw(mask)
    for i in range(len(pts) - 1):
        (x0, y0), (x1, y1) = pts[i], pts[i + 1]
        r0, r1 = radii[i], radii[i + 1]
        dist = math.hypot(x1 - x0, y1 - y0)
        n = max(2, int(dist / max(0.16, 0.28 * min(r0, r1 + 1e-6))))
        for k in range(n + 1):
            t = k / n
            cx = x0 + (x1 - x0) * t; cy = y0 + (y1 - y0) * t
            r = r0 + (r1 - r0) * t
            X0, Y0 = px(cx, cy); R = r * U
            d.ellipse([X0 - R, Y0 - R, X0 + R, Y0 + R], fill=val)


def bez(p0, p1, p2, p3, t):
    mt = 1 - t
    return (mt ** 3 * p0[0] + 3 * mt * mt * t * p1[0] + 3 * mt * t * t * p2[0] + t ** 3 * p3[0],
            mt ** 3 * p0[1] + 3 * mt * mt * t * p1[1] + 3 * mt * t * t * p2[1] + t ** 3 * p3[1])


def blur_mask(mask_img, r256):
    return blur_layer(mask_img, r256)


# ============================================================================
# 1. skin finish: blush, under-eye brightening, contour, freckles
# ============================================================================
def skin_finish():
    # rosy-peach blush high on the cheekbones (deepened so studio lights don't wash it out)
    for cx, cy, rx, ry, col, a, bl in [
        (96.5, 137.5, 18.0, 9.0, (218, 98, 92), 0.40, 5.0),
        (159.5, 137.5, 18.0, 9.0, (218, 98, 92), 0.40, 5.0),
        (97.5, 136.5, 10.0, 5.3, (204, 78, 84), 0.28, 3.2),
        (158.5, 136.5, 10.0, 5.3, (204, 78, 84), 0.28, 3.2),
        # blush dusted lightly across the nose bridge
        (128.0, 133.0, 9.0, 4.0, (218, 102, 94), 0.24, 3.6),
    ]:
        m = mask_new(); d = ImageDraw.Draw(m)
        X0, Y0 = px(cx - rx, cy - ry); X1, Y1 = px(cx + rx, cy + ry)
        d.ellipse([X0, Y0, X1, Y1], fill=255)
        add_mask(m, col, blur=bl, alpha=a)

    # under-eye brightening (soft light-peach lift, follows the lowered wider eyes)
    m = mask_new(); d = ImageDraw.Draw(m)
    for cx in (128.0 - E_EX, 128.0 + E_EX):
        X0, Y0 = px(cx - 15.4, CY + 15.3); X1, Y1 = px(cx + 15.4, CY + 21.1)
        d.ellipse([X0, Y0, X1, Y1], fill=255)
    add_mask(m, (246, 212, 180), blur=3.0, alpha=0.24)

    # soft jaw / chin shadow + forehead light
    m = mask_new(); d = ImageDraw.Draw(m)
    X0, Y0 = px(128 - 8, 206); X1, Y1 = px(128 + 8, 211)
    d.ellipse([X0, Y0, X1, Y1], fill=255)
    add_mask(m, (150, 98, 74), blur=2.8, alpha=0.22)
    m = mask_new(); d = ImageDraw.Draw(m)
    X0, Y0 = px(128 - 24, 36); X1, Y1 = px(128 + 24, 54)
    d.ellipse([X0, Y0, X1, Y1], fill=255)
    add_mask(m, (248, 220, 190), blur=4.5, alpha=0.14)

    # faint asymmetrical freckles across the nose bridge and upper cheeks
    rng = np.random.default_rng(11)
    freck = [(116.5, 132.5, .62), (121.0, 129.5, .5), (126.0, 134.0, .7), (129.5, 130.0, .55),
             (133.0, 134.5, .62), (138.5, 130.5, .5), (143.0, 135.0, .6), (112.0, 136.5, .48),
             (148.0, 137.0, .52), (123.0, 137.5, .42), (131.5, 138.5, .45), (107.5, 137.0, .5),
             (152.5, 135.5, .46), (119.0, 136.0, .38), (137.0, 137.5, .4)]
    for x, y, r in freck:
        m = mask_new(); d = ImageDraw.Draw(m)
        X0, Y0 = px(x - r, y - r); X1, Y1 = px(x + r, y + r)
        d.ellipse([X0, Y0, X1, Y1], fill=255)
        add_mask(m, (122, 76, 52), blur=0.45, alpha=0.46)
    # asymmetric extra dusting on the left cheek (viewer-left)
    for _ in range(10):
        x = 91 + rng.normal(0, 5.5); y = 135.0 + rng.normal(0, 3.6); r = 0.34 + rng.random() * 0.26
        m = mask_new(); d = ImageDraw.Draw(m)
        X0, Y0 = px(x - r, y - r); X1, Y1 = px(x + r, y + r)
        d.ellipse([X0, Y0, X1, Y1], fill=255)
        add_mask(m, (128, 82, 56), blur=0.4, alpha=0.42)


# ============================================================================
# 2. eyes + lids + brows
# ============================================================================
CY = 118.5          # eye line around the vertical centre of the visible face (pre-scale)
E_ES = 1.44         # almond eye scale
E_EX = 34.8         # wide-set eyes; group x-scale adds the final outward nudge
E_BY = 83.0         # brows lifted clear of the winged lashes
E_BS = 1.26         # brow length scale framing the eyes

# Final UV-space fit: scale the whole painted feature group up slightly and push the
# eyes outward a touch without redrawing every stroke. Applied as a premultiplied affine
# transform on the finished canvas (see bottom of file).
GROUP_SX, GROUP_SY = 1.055, 1.10
GROUP_CX, GROUP_CY = 128.0, 139.0
EYES = [(128.0 - E_EX, -1), (128.0 + E_EX, +1)]   # side=-1 viewer-left eye, +1 viewer-right


def eye_geom(cx, s):
    es = E_ES
    inner = (cx - s * 16.0 * es, CY + 2.8 * es)
    outer = (cx + s * 19.5 * es, CY - 3.0 * es)
    # half-lidded upper arc (lid rests across the top of the iris) + soft lower curve
    top = (inner, (cx - s * 4.5 * es, CY - 9.4 * es), (cx + s * 11.5 * es, CY - 9.2 * es), outer)
    bot = (inner, (cx - s * 4.5 * es, CY + 11.2 * es), (cx + s * 13.0 * es, CY + 9.0 * es), outer)
    return inner, outer, top, bot


def eyeshadow():
    es = E_ES
    for cx, s in EYES:
        inner, outer, top, bot = eye_geom(cx, s)
        # soft smoky rose-brown wash above the lid
        m = mask_new(); d = ImageDraw.Draw(m)
        poly = [px(*inner)] + [px(*bez(*top, t)) for t in np.linspace(0.05, 1.0, 18)]
        outer_ext = (outer[0] + s * 9.0 * es, outer[1] - 2.8 * es)
        upper = [(outer_ext[0], outer_ext[1] - 1.0 * es), (cx + s * 12 * es, CY - 11.5 * es),
                 (cx + s * 1 * es, CY - 12.6 * es), (cx - s * 10 * es, CY - 10.4 * es),
                 (inner[0] - s * 2.0 * es, inner[1] - 3.4 * es)]
        poly += [px(*upper[0]), px(*upper[1]), px(*upper[2]), px(*upper[3]), px(*upper[4])]
        d.polygon(poly, fill=255)
        add_mask(m, (132, 74, 66), blur=4.6, alpha=0.52)
        # deeper smoked umber at the outer V
        m = mask_new(); d = ImageDraw.Draw(m)
        vx, vy = cx + s * 15.0 * es, CY - 4.0 * es
        X0, Y0 = px(vx - 10.5 * es, vy - 6.0 * es); X1, Y1 = px(vx + 10.5 * es, vy + 6.0 * es)
        d.ellipse([X0, Y0, X1, Y1], fill=255)
        add_mask(m, (74, 42, 38), blur=4.6, alpha=0.54)
        # smoky lower-lid shadow wrapping the outer corner (sultry under-eye)
        m = mask_new(); d = ImageDraw.Draw(m)
        pts = [bez(*bot, t) for t in np.linspace(0.32, 1.0, 14)]
        stroke(m, pts, [2.2 * es] * len(pts))
        add_mask(m, (108, 62, 54), blur=3.0, alpha=0.46)
        # very soft warm lid sheen
        m = mask_new(); d = ImageDraw.Draw(m)
        sx, sy = cx + s * 1.5 * es, CY - 8.6 * es
        X0, Y0 = px(sx - 7.0 * es, sy - 2.2 * es); X1, Y1 = px(sx + 7.0 * es, sy + 2.2 * es)
        d.ellipse([X0, Y0, X1, Y1], fill=255)
        add_mask(m, (216, 168, 132), blur=2.4, alpha=0.16)


def draw_brows():
    BY = E_BY
    BS = E_BS
    for cx, s in EYES:
        # brow spine: soft lifted inner -> gentle arch -> thin tapered outer tail
        pts = [(cx - s * 16.5 * BS, BY + 0.3), (cx - s * 8.0 * BS, BY - 2.0), (cx + s * 2.0 * BS, BY - 4.4),
               (cx + s * 11.0 * BS, BY - 4.8), (cx + s * 19.5 * BS, BY - 2.8), (cx + s * 26.5 * BS, BY + 0.8)]
        # soft bushy inner/body, tapered outer tail
        wid = [2.3, 4.0, 4.6, 4.0, 2.6, 0.35]
        # interpolate a dense spine with widths
        dense, dw = [], []
        n = 40
        for i in range(n + 1):
            u = i / n * (len(pts) - 1)
            k = min(int(u), len(pts) - 2); f = u - k
            x = pts[k][0] * (1 - f) + pts[k + 1][0] * f
            y = pts[k][1] * (1 - f) + pts[k + 1][1] * f
            w = wid[k] * (1 - f) + wid[k + 1] * f
            dense.append((x, y)); dw.append(w)
        # mask: thick soft body
        m = mask_new()
        stroke(m, dense, dw)
        m_soft = blur_mask(m, 1.25)
        # gradient fill: lighter/softer inner -> deep warm brown arch/tail
        xs = np.arange(S, dtype=np.float32) / U
        x_in, x_tail = pts[0][0], pts[-1][0]
        tgrad = np.clip((xs - x_in) / (x_tail - x_in), 0, 1)
        rr = (116 * (1 - tgrad) + 50 * tgrad)
        gg = (84 * (1 - tgrad) + 34 * tgrad)
        bb = (64 * (1 - tgrad) + 26 * tgrad)
        arr = np.empty((S, S, 4), np.uint8)
        arr[..., 0] = rr[None, :]; arr[..., 1] = gg[None, :]; arr[..., 2] = bb[None, :]
        arr[..., 3] = np.asarray(m_soft, dtype=np.uint8)
        add_rgba(Image.fromarray(arr, "RGBA"), opacity=0.88)

        # feathered hair strokes (lighter at inner, crisper at the arch & tail)
        rng = np.random.default_rng(3 if s < 0 else 5)
        sm = mask_new()
        for j in range(95):
            u = (j + rng.random()) / 96.0
            k = min(int(u * n), n - 1); f = u * n - k
            bx = dense[k][0] * (1 - f) + dense[k + 1][0] * f
            by = dense[k][1] * (1 - f) + dense[k + 1][1] * f
            w = dw[k] * (1 - f) + dw[k + 1] * f
            off = (rng.random() - 0.5) * 1.7 * w
            ln = (2.2 + 3.8 * u) * (0.6 + 0.5 * rng.random())
            ang = math.radians((-26 if s < 0 else 206) - 24 * u + rng.normal(0, 7))
            dx, dy = math.cos(ang), math.sin(ang)
            # hair grows toward the tail
            pth = [(bx + off * 0.2, by + off * 0.4),
                   (bx + off * 0.2 + dx * ln * 0.5, by + off * 0.4 + dy * ln * 0.5 - 0.5),
                   (bx + off * 0.2 + dx * ln, by + off * 0.4 + dy * ln - 0.4)]
            stroke(sm, pth, [0.42, 0.36, 0.12])
        add_mask(sm, (44, 28, 20), blur=0.38, alpha=0.42)
        # a few pale feathering strokes at the inner edge for a soft gradient
        sm2 = mask_new()
        for j in range(26):
            u = rng.random() * 0.32
            k = min(int(u * n), n - 1)
            bx, by = dense[k]; w = dw[k]
            off = (rng.random() - 0.5) * 1.8 * w
            ang = math.radians((-26 if s < 0 else 206) - 18 * u + rng.normal(0, 8))
            ln = 1.8 + 2.2 * rng.random()
            pth = [(bx, by + off), (bx + math.cos(ang) * ln, by + off + math.sin(ang) * ln)]
            stroke(sm2, pth, [0.4, 0.12])
        add_mask(sm2, (126, 92, 72), blur=0.5, alpha=0.35)


def draw_eye(cx, s):
    inner, outer, top, bot = eye_geom(cx, s)

    # --- eye-opening mask (clips sclera shading, iris, catchlights) ---
    eye_mask = mask_new(); d = ImageDraw.Draw(eye_mask)
    poly = [px(*bez(*top, t)) for t in np.linspace(0, 1, 34)] + \
           [px(*bez(*bot, t)) for t in np.linspace(1, 0, 34)]
    d.polygon(poly, fill=255)
    eye_clip = blur_mask(eye_mask, 0.45)

    # --- sclera ---
    m = mask_new(); d = ImageDraw.Draw(m)
    d.polygon(poly, fill=255)
    add_mask(m, (246, 242, 236), blur=0.55, alpha=0.97)

    # top-lid drop shadow across the sclera (keeps the eye from looking pasted on)
    sh = mask_new(); d = ImageDraw.Draw(sh)
    top_band = [px(*bez(*top, t)) for t in np.linspace(0, 1, 26)] + \
               [px(*(lambda p: (p[0], p[1] + 4.4 * E_ES))(bez(*top, t))) for t in np.linspace(1, 0, 26)]
    d.polygon(top_band, fill=255)
    add_mask(sh, (118, 84, 80), blur=2.6, alpha=0.36, clip=eye_clip)
    # faint warm corner shadow
    m = mask_new(); d = ImageDraw.Draw(m)
    X0, Y0 = px(outer[0] - 6.0 * E_ES, outer[1] - 4.5 * E_ES); X1, Y1 = px(outer[0] + 6.0 * E_ES, outer[1] + 4.5 * E_ES)
    d.ellipse([X0, Y0, X1, Y1], fill=255)
    add_mask(m, (150, 110, 108), blur=3.0, alpha=0.28, clip=eye_clip)

    # --- iris with dark chocolate radial gradient + warm lower bounce + subtle fibers ---
    icx, icy = cx + s * 1.2 * E_ES, CY - 0.6 * E_ES
    R = 12.4 * E_ES
    x0 = int((icx - R - 1.0) * U); x1 = int((icx + R + 1.0) * U) + 1
    y0 = int((icy - R - 1.0) * U); y1 = int((icy + R + 1.0) * U) + 1
    ys, xs = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    dx = (xs + 0.5) / U - icx; dy = (ys + 0.5) / U - icy
    r = np.sqrt(dx * dx + dy * dy) / R
    ang = np.arctan2(dy, dx)
    stops_r = [0.0, 0.40, 0.45, 0.56, 0.70, 0.83, 0.92, 1.0]
    stops_c = [(10, 6, 5), (16, 9, 7), (52, 26, 12), (92, 48, 20), (136, 76, 30),
               (104, 54, 24), (50, 24, 12), (24, 12, 8)]
    rgb = np.zeros((y1 - y0, x1 - x0, 3), np.float32)
    for k in range(len(stops_r) - 1):
        a, b = stops_r[k], stops_r[k + 1]
        w = np.clip((r - a) / (b - a), 0, 1)
        sel = (r >= a - 0.02) & (r <= b + 0.02)
        for c in range(3):
            seg = stops_c[k][c] + (stops_c[k + 1][c] - stops_c[k][c]) * np.clip((r - a) / (b - a), 0, 1)
            rgb[..., c] = np.where(sel & ((r >= a) | (k == 0)), seg, rgb[..., c])
    # radial fibers (subtle)
    fib = 0.5 + 0.5 * np.cos(ang * 28.0 + 2.2 * np.sin(ang * 7.0 + 0.6))
    fib = (fib - 0.5) * 7.0 * np.clip((r - 0.44) / 0.2, 0, 1) * np.clip((0.97 - r) / 0.12, 0, 1)
    rgb += fib[..., None]
    # lower crescent bounce light (soft warm chestnut reflection, not bright amber)
    low = np.clip((dy / R - 0.02) / 0.45, 0, 1)
    crescent = np.exp(-((r - 0.68) / 0.15) ** 2) * low * 0.52
    bounce = np.array([206, 126, 58], np.float32)
    rgb = rgb * (1 - crescent[..., None]) + bounce[None, None, :] * crescent[..., None]
    # soft outer limbal softening
    alpha = np.clip((1.0 - r) * R * U + 0.5, 0, 1) * 255.0
    iris = np.empty((y1 - y0, x1 - x0, 4), np.uint8)
    iris[..., :3] = np.clip(rgb, 0, 255).astype(np.uint8)
    iris[..., 3] = alpha.astype(np.uint8)
    layer = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    layer.paste(Image.fromarray(iris, "RGBA"), (x0, y0))
    arr = np.asarray(layer).copy()
    arr[..., 3] = (arr[..., 3].astype(np.float32) * np.asarray(eye_clip, dtype=np.float32) / 255.0).astype(np.uint8)
    CANVAS.alpha_composite(Image.fromarray(arr, "RGBA"))

    # dark iris rim / tight upper-lid contact shadow on the iris top
    rim = mask_new(); d = ImageDraw.Draw(rim)
    top_ish = [px(*bez(*top, t)) for t in np.linspace(0, 1, 26)] + \
              [px(*(lambda p: (p[0], p[1] + 2.4 * E_ES))(bez(*top, t))) for t in np.linspace(1, 0, 26)]
    d.polygon(top_ish, fill=255)
    add_mask(rim, (22, 15, 13), blur=1.1, alpha=0.48, clip=eye_clip)

    # --- crisp bright catchlights (scaled with the larger iris) ---
    # big upper-left oval, slightly rotated
    big = Image.new("L", (S, S), 0); db = ImageDraw.Draw(big)
    cxb, cyb = icx - 5.2, icy - 5.8
    db.ellipse([*px(cxb - 4.2, cyb - 3.1), *px(cxb + 4.2, cyb + 3.1)], fill=255)
    big = big.rotate(-18 if s < 0 else 18, center=px(icx, icy), resample=Image.BICUBIC)
    big = blur_mask(big, 0.26)
    big = ImageChops.multiply(big, eye_clip)
    a = np.empty((S, S, 4), np.uint8)
    a[..., :3] = 255; a[..., 3] = (np.asarray(big, np.float32) * 1.0).astype(np.uint8)
    CANVAS.alpha_composite(Image.fromarray(a, "RGBA"))
    # small lower-right catchlight
    m = mask_new(); d = ImageDraw.Draw(m)
    X0, Y0 = px(icx + 5.2 - 2.0, icy + 4.8 - 2.0); X1, Y1 = px(icx + 5.2 + 2.0, icy + 4.8 + 2.0)
    d.ellipse([X0, Y0, X1, Y1], fill=255)
    add_mask(m, (255, 255, 255), blur=0.22, alpha=0.96, clip=eye_clip)
    # tiny upper-right sparkle for a brighter, wetter eye
    m = mask_new(); d = ImageDraw.Draw(m)
    X0, Y0 = px(icx + 3.4 - 1.0, icy - 6.6 - 1.0); X1, Y1 = px(icx + 3.4 + 1.0, icy - 6.6 + 1.0)
    d.ellipse([X0, Y0, X1, Y1], fill=255)
    add_mask(m, (255, 255, 255), blur=0.18, alpha=0.92, clip=eye_clip)

    # --- bold sultry winged upper eyeliner with smoky outer flick ---
    e = Image.new("L", (S, S), 0)
    ts = np.linspace(0, 1, 26)
    wid = [1.35 + 2.75 * (t ** 1.75) for t in ts]
    pts = [bez(*top, t) for t in ts]
    stroke(e, pts, wid)
    # thick wing flick lifting past the outer corner
    wing = [(outer[0] - s * 2.4 * E_ES, outer[1] + 0.2 * E_ES),
            (outer[0] + s * 5.4 * E_ES, outer[1] - 1.0 * E_ES),
            (outer[0] + s * 11.2 * E_ES, outer[1] - 3.0 * E_ES),
            (outer[0] + s * 16.2 * E_ES, outer[1] - 5.9 * E_ES)]
    stroke(e, wing, [4.0, 3.55, 2.0, 0.12])
    # inner corner tightline taper
    inner_t = [(inner[0] - s * 1.2 * E_ES, inner[1] + 0.2 * E_ES), bez(*top, 0.06), bez(*top, 0.14)]
    stroke(e, inner_t, [0.32, 0.95, 1.4])
    add_mask(e, (14, 9, 8), blur=0.42, alpha=0.97)
    # extra smoky outer wing wash under the crisp flick
    m = mask_new(); d = ImageDraw.Draw(m)
    X0, Y0 = px(outer[0] + s * 0.6 * E_ES - 6.5 * E_ES, outer[1] - 2.6 * E_ES)
    X1, Y1 = px(outer[0] + s * 0.6 * E_ES + 6.5 * E_ES, outer[1] + 0.8 * E_ES)
    d.ellipse([X0, Y0, X1, Y1], fill=255)
    add_mask(m, (58, 32, 28), blur=2.1, alpha=0.48, clip=None)

    # --- long separated wispy upper lashes, fanned out toward the outer corner ---
    rng = np.random.default_rng(21 if s < 0 else 24)
    la = mask_new()
    # main row: distinct long curved spikes
    for j, t in enumerate(np.linspace(0.30, 0.985, 15)):
        p = bez(*top, t)
        u = (t - 0.30) / 0.685
        fan = math.radians(u ** 1.25 * 68 + 4)
        dxo, dyo = s * math.sin(fan), -math.cos(fan)
        L = 6.0 + 10.4 * (u ** 1.12) + rng.normal(0, 0.55)
        root = (p[0] + s * 0.2, p[1] - 0.4)
        ctrl = (root[0] + dxo * L * 0.55 + s * 0.45, root[1] + dyo * L * 0.52)
        tip = (root[0] + dxo * L + s * 0.95 * u, root[1] + dyo * L + 0.5 * u)
        mid = (0.5 * (root[0] + tip[0]) * 0.55 + ctrl[0] * 0.45, 0.5 * (root[1] + tip[1]) * 0.55 + ctrl[1] * 0.45)
        stroke(la, [root, mid, tip], [1.35, 0.85, 0.08])
    # outer-corner accent lashes: extra-long fanned wisps
    for j, (t, fan_deg, L) in enumerate([(0.86, 58, 14.2), (0.93, 67, 16.4), (0.985, 76, 18.6)]):
        p = bez(*top, t)
        fan = math.radians(fan_deg + (j * 2.5))
        dxo, dyo = s * math.sin(fan), -math.cos(fan)
        root = (p[0] + s * 0.4, p[1] - 0.3)
        c2 = (root[0] + dxo * L * 0.58 + s * 0.45, root[1] + dyo * L * 0.5)
        tip = (root[0] + dxo * L + s * 1.1, root[1] + dyo * L + 0.7)
        mid = (0.5 * (root[0] + tip[0]) * 0.5 + c2[0] * 0.5, 0.5 * (root[1] + tip[1]) * 0.5 + c2[1] * 0.5)
        stroke(la, [root, mid, tip], [1.45, 0.9, 0.08])
    # inner/second staggered short row for density
    for t in np.linspace(0.18, 0.94, 13):
        p = bez(*top, t)
        u = np.clip((t - 0.18) / 0.76, 0, 1)
        fan = math.radians(u * 46 + 3)
        dxo, dyo = s * math.sin(fan), -math.cos(fan)
        L = 3.0 + 4.0 * u + rng.normal(0, 0.35)
        root = (p[0], p[1] - 0.3)
        tip = (root[0] + dxo * L + s * 0.3 * u, root[1] + dyo * L)
        stroke(la, [root, (0.5 * (root[0] + tip[0]) + s * 0.18, 0.5 * (root[1] + tip[1])), tip], [0.95, 0.62, 0.08])
    add_mask(la, (16, 9, 8), blur=0.30, alpha=0.95)

    # --- lower liner + separated lower-lash spikes ---
    ll = mask_new()
    ts = np.linspace(0.32, 1.0, 16)
    stroke(ll, [bez(*bot, t) for t in ts], [0.36 + 0.86 * ((t - 0.32) / 0.68) for t in ts])
    add_mask(ll, (92, 54, 44), blur=0.95, alpha=0.66)
    lla = mask_new()
    for t in np.linspace(0.36, 0.985, 12):
        p = bez(*bot, t)
        u = (t - 0.36) / 0.625
        dxo, dyo = s * (0.30 + 0.42 * u), 1.0
        nrm = math.hypot(dxo, dyo); dxo /= nrm; dyo /= nrm
        L = 2.4 + 2.7 * u + rng.normal(0, 0.25)
        root = (p[0], p[1] + 0.25 * E_ES)
        tip = (root[0] + dxo * L, root[1] + dyo * L)
        stroke(lla, [root, tip], [0.58, 0.07])
    add_mask(lla, (32, 20, 16), blur=0.28, alpha=0.84)

    # --- pale shimmer dot at the inner tear duct ---
    m = mask_new(); d = ImageDraw.Draw(m)
    tcx, tcy = inner[0] + s * 2.6 * 1.25, inner[1] - 0.5 * 1.25
    X0, Y0 = px(tcx - 1.8, tcy - 1.55); X1, Y1 = px(tcx + 1.8, tcy + 1.55)
    d.ellipse([X0, Y0, X1, Y1], fill=255)
    add_mask(m, (255, 246, 236), blur=0.9, alpha=0.78)


# ============================================================================
# 3. nose: airbrushed warm-taupe contour, tiny highlight on the tip
# ============================================================================
def draw_nose():
    # bridge side contour (two soft curved strokes)
    m = mask_new(); d = ImageDraw.Draw(m)
    for sx in (-1, 1):
        pts = [(128 + sx * (3.2 + 1.6 * t), 98.5 + t * 36) for t in np.linspace(0, 1, 10)]
        stroke(m, pts, [1.4 + 1.3 * t for t in np.linspace(0, 1, 10)])
    add_mask(m, (148, 94, 68), blur=3.2, alpha=0.34)
    # underside of a small button nose
    m = mask_new(); d = ImageDraw.Draw(m)
    X0, Y0 = px(128 - 7.6, 144.7 - 2.8); X1, Y1 = px(128 + 7.6, 144.7 + 2.8)
    d.ellipse([X0, Y0, X1, Y1], fill=255)
    add_mask(m, (136, 82, 58), blur=2.4, alpha=0.52)
    # nostril hints (soft)
    m = mask_new(); d = ImageDraw.Draw(m)
    for sx in (-1, 1):
        X0, Y0 = px(128 + sx * 4.9 - 1.25, 144.1 - 0.85); X1, Y1 = px(128 + sx * 4.9 + 1.25, 144.1 + 0.85)
        d.ellipse([X0, Y0, X1, Y1], fill=255)
    add_mask(m, (118, 68, 50), blur=0.9, alpha=0.56)
    # bridge highlight + tip highlight
    m = mask_new(); d = ImageDraw.Draw(m)
    stroke(m, [(128.3, 104.5), (128.5, 118.5), (128.4, 130.5)], [1.0, 1.35, 1.0])
    add_mask(m, (252, 230, 206), blur=1.9, alpha=0.34)
    m = mask_new(); d = ImageDraw.Draw(m)
    X0, Y0 = px(128.4 - 1.8, 138.7 - 1.55); X1, Y1 = px(128.4 + 1.8, 138.7 + 1.55)
    d.ellipse([X0, Y0, X1, Y1], fill=255)
    add_mask(m, (252, 232, 208), blur=0.85, alpha=0.62)


# ============================================================================
# 4. lips: plump glossy pout
# ============================================================================
def draw_lips():
    MY = 181.5
    W = 29.5 * 1.15   # full, plump pout widened ~9% to balance the jaw
    WS = W / 26.0
    # contours, corners lifted into a soft cat-like smile
    def upper_edge(t):  # t 0..1 from right corner -> cupid's bow -> left corner
        x = 128 + W * (1 - 2 * t)
        u = 2 * t - 1  # -1..1
        y = MY - 9.4 + 4.2 * (abs(u) ** 1.6) - 2.8 * math.exp(-((abs(u) - 0.24) / 0.15) ** 2) + 1.9 * math.exp(-(u / 0.10) ** 2)
        return (x, y)
    def mouth_line(u):  # u -1..1 left->right
        return (128 + u * W, MY + 1.2 - 1.3 * (u ** 2) - 1.9 * (u ** 2) ** 2)  # corners lifted
    def lower_edge(t):  # t 0..1 left corner -> bottom center -> right corner
        u = 2 * t - 1
        x = 128 + u * W * (1 - 0.04 * abs(u))
        y = MY + 1.2 + (15.0 * (1 - abs(u) ** 1.8)) * (0.70 + 0.30 * math.cos(u * math.pi / 2))
        return (x, y)

    # --- 1. soft blurred lip-liner perimeter (slightly inflated, deep rose-brown) ---
    m = mask_new(); d = ImageDraw.Draw(m)
    up = [px(*upper_edge(t)) for t in np.linspace(0, 1, 40)]
    lo = [px(*lower_edge(t)) for t in np.linspace(1, 0, 40)]
    d.polygon(up + lo, fill=255)
    add_mask(m, (98, 36, 48), blur=2.2, alpha=0.86)
    # corners deepen
    for sx in (-1, 1):
        m = mask_new(); d = ImageDraw.Draw(m)
        X0, Y0 = px(128 + sx * W - 2.0, MY - 2.6); X1, Y1 = px(128 + sx * W + 2.0, MY + 2.0)
        d.ellipse([X0, Y0, X1, Y1], fill=255)
        add_mask(m, (74, 24, 34), blur=1.6, alpha=0.68)

    # --- 2. upper lip base (rich muted rose) ---
    m = mask_new(); d = ImageDraw.Draw(m)
    up_fill = [px(*upper_edge(t)) for t in np.linspace(0, 1, 36)]
    ml_rev = [px(*mouth_line(u)) for u in np.linspace(1, -1, 36)]
    d.polygon(up_fill + ml_rev, fill=255)
    add_mask(m, (166, 60, 74), blur=0.75, alpha=0.96)
    # --- 3. lower lip base (warm rosy red) ---
    m = mask_new(); d = ImageDraw.Draw(m)
    ml = [px(*mouth_line(u)) for u in np.linspace(-1, 1, 36)]
    lo_fill = [px(*lower_edge(t)) for t in np.linspace(1, 0, 36)]
    d.polygon(ml + lo_fill, fill=255)
    add_mask(m, (192, 76, 90), blur=0.75, alpha=0.96)

    # --- 4. inner-mouth parting shadow + overhang shadow ---
    m = mask_new()
    pts = [(128 + u * W, mouth_line(u)[1]) for u in np.linspace(-1, 1, 25)]
    radii = [0.35 + 1.85 * (1 - abs(2 * i / 24 - 1) ** 1.4) for i in range(25)]
    stroke(m, pts, radii)
    add_mask(m, (56, 16, 26), blur=0.9, alpha=0.95)
    # shadow cast by the upper lip onto the lower lip
    m = mask_new(); d = ImageDraw.Draw(m)
    X0, Y0 = px(128 - 13.5 * WS, MY + 1.2); X1, Y1 = px(128 + 13.5 * WS, MY + 5.0)
    d.ellipse([X0, Y0, X1, Y1], fill=255)
    add_mask(m, (90, 30, 42), blur=2.0, alpha=0.56)

    # --- 5. tonal shading: glossy bright center, deeper edges ---
    m = mask_new(); d = ImageDraw.Draw(m)
    X0, Y0 = px(128 - 9.5 * WS, MY + 6.2); X1, Y1 = px(128 + 9.5 * WS, MY + 12.4)
    d.ellipse([X0, Y0, X1, Y1], fill=255)
    add_mask(m, (236, 118, 122), blur=2.8, alpha=0.50)
    # wet glossy sheen across the lower-lip center
    m = mask_new(); d = ImageDraw.Draw(m)
    X0, Y0 = px(128 - 11.0 * WS, MY + 7.4); X1, Y1 = px(128 + 11.0 * WS, MY + 12.8)
    d.ellipse([X0, Y0, X1, Y1], fill=255)
    add_mask(m, (250, 166, 166), blur=3.2, alpha=0.30)
    # soft lower-lip rim shadow
    m = mask_new()
    pts = [px(*lower_edge(t)) for t in np.linspace(0.15, 0.85, 18)]
    stroke(m, pts, [1.15] * len(pts))
    add_mask(m, (128, 46, 62), blur=1.5, alpha=0.44)
    # upper lip soft center tint
    m = mask_new(); d = ImageDraw.Draw(m)
    X0, Y0 = px(128 - 12 * WS, MY - 8.4); X1, Y1 = px(128 + 12 * WS, MY - 1.8)
    d.ellipse([X0, Y0, X1, Y1], fill=255)
    add_mask(m, (202, 86, 100), blur=2.2, alpha=0.40)

    # --- 6. crisp curved gloss highlights (scaled with the pout) ---
    def lx(x):
        return 128.0 + (x - 128.0) * WS
    gl = mask_new()
    # main lower-lip gloss arc (offsets follow MY so lip nudges keep it aligned)
    arc = [(lx(116.5), MY + 9.4), (lx(122.0), MY + 7.7), (lx(128.0), MY + 7.2),
           (lx(134.0), MY + 7.7), (lx(139.5), MY + 9.4)]
    stroke(gl, arc, [0.4, 1.15, 1.55, 1.15, 0.4])
    # secondary small gloss drop right of center
    stroke(gl, [(lx(137.5), MY + 4.7), (lx(140.2), MY + 5.2)], [0.7, 0.32])
    # Cupid's bow crisp highlight
    stroke(gl, [(lx(125.3), MY - 6.3), (lx(128.0), MY - 7.6), (lx(130.7), MY - 6.3)], [0.4, 0.85, 0.4])
    add_mask(gl, (255, 248, 246), blur=0.30, alpha=0.96)
    # faint soft bloom around gloss
    gb = mask_new()
    stroke(gb, arc, [1.0, 2.0, 2.5, 2.0, 1.0])
    add_mask(gb, (255, 218, 214), blur=1.6, alpha=0.30)


# ============================================================================
# 5. beauty marks (like the reference)
# ============================================================================
def draw_moles():
    # single clean beauty mark under the viewer-right eye on the upper cheek
    m = mask_new(); d = ImageDraw.Draw(m)
    X0, Y0 = px(172.5 - 1.12, 146.0 - 1.12); X1, Y1 = px(172.5 + 1.12, 146.0 + 1.12)
    d.ellipse([X0, Y0, X1, Y1], fill=255)
    add_mask(m, (68, 43, 34), blur=0.25, alpha=0.88)


# ============================================================================
# run
# ============================================================================
skin_finish()
eyeshadow()
draw_brows()
draw_nose()
for cx, s in EYES:
    draw_eye(cx, s)
draw_lips()
draw_moles()

# ---- final UV-space fit: scale the whole decal about (GROUP_CX, GROUP_CY) ----
# Done premultiplied so transparent edges don't pick up a dark fringe from bicubic filtering.
if GROUP_SX != 1.0 or GROUP_SY != 1.0:
    arr = np.asarray(CANVAS, dtype=np.float32)
    pm = np.empty_like(arr)
    a = arr[..., 3:4] / 255.0
    pm[..., :3] = arr[..., :3] * a
    pm[..., 3:4] = arr[..., 3:4]
    M = (1.0 / GROUP_SX, 0.0, GROUP_CX * U * (1.0 - 1.0 / GROUP_SX),
         0.0, 1.0 / GROUP_SY, GROUP_CY * U * (1.0 - 1.0 / GROUP_SY))
    chans = []
    for c in range(4):
        ch = Image.fromarray(pm[..., c], mode="F").transform((S, S), Image.AFFINE, M, resample=Image.BICUBIC)
        chans.append(np.asarray(ch, dtype=np.float32))
    o = np.stack(chans, axis=-1)
    o[..., 3] = np.clip(o[..., 3], 0.0, 255.0)
    al = np.maximum(o[..., 3:4], 1e-3)
    o[..., :3] = np.where(o[..., 3:4] > 1e-3, np.clip(o[..., :3] * 255.0 / al, 0.0, 255.0), 0.0)
    CANVAS = Image.fromarray(np.clip(o, 0.0, 255.0).astype(np.uint8), "RGBA")

out = CANVAS.resize((1024, 1024), Image.LANCZOS)
out.save(os.path.join(WORK, "face_r15.png"))
out.save(os.path.join(OUT, "face.png"))

# preview on the character skin tone
bg = Image.new("RGBA", (1024, 1024), (214, 164, 127, 255))
bg.alpha_composite(out)
preview_path = os.environ.get("R15_FACE_PREVIEW", os.path.join(tempfile.gettempdir(), "face_r15_preview.png"))
try:
    bg.convert("RGB").save(preview_path)
except Exception:
    pass
print("face written", out.size)
