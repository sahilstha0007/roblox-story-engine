"""Rebuild Roblox's R6 body texture atlas (1024x512) the way the engine does:
body-colour base layers, then pants, then shirt, drawn with Roblox's own
compositing meshes (content/avatar/compositing/*.mesh).
"""
import glob
import json
import os

import numpy as np
from PIL import Image

from .mesh import parse_mesh

ATLAS_W, ATLAS_H = 1024, 512

# Portable copy of Roblox's R6 compositing meshes (extracted once from the local
# install): lets the atlas be rebuilt on any machine, with or without Roblox.
BUNDLED_MESHES = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                              "assets", "characters", "templates", "compositing.json")
_BUNDLED = None


def roblox_content_dir():
    base = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Roblox", "Versions")
    hits = glob.glob(os.path.join(base, "*", "content", "avatar", "compositing"))
    if not hits:
        raise FileNotFoundError("Roblox install not found under %s" % base)
    return os.path.dirname(os.path.dirname(hits[0]))


def _load(name):
    global _BUNDLED
    try:
        path = os.path.join(roblox_content_dir(), "avatar", "compositing", name + ".mesh")
        return parse_mesh(open(path, "rb").read())
    except FileNotFoundError:
        if _BUNDLED is None:
            _BUNDLED = json.load(open(BUNDLED_MESHES)) if os.path.exists(BUNDLED_MESHES) else {}
        if name not in _BUNDLED:
            raise FileNotFoundError("compositing mesh %s is not bundled in %s" % (name, BUNDLED_MESHES))
        return _BUNDLED[name]


def _sample(src, u, v):
    """Bilinear sample src (H,W,4 float) at uv arrays (v=0 top)."""
    h, w = src.shape[:2]
    x = np.clip(u * w - 0.5, 0, w - 1.001)
    y = np.clip(v * h - 0.5, 0, h - 1.001)
    x0, y0 = x.astype(int), y.astype(int)
    fx, fy = (x - x0)[:, None], (y - y0)[:, None]
    a = src[y0, x0]; b = src[y0, x0 + 1]; c = src[y0 + 1, x0]; d = src[y0 + 1, x0 + 1]
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy


def draw(dst, mesh, scale, src=None, color=None):
    """Rasterise a compositing mesh into dst (H,W,4 float, premultiplied-free 'over')."""
    H, W = dst.shape[:2]
    # compositing meshes are y-up; image rows are y-down
    P = np.array([(v[0] * scale, (ATLAS_H - v[1]) * scale) for v in mesh["verts"]])
    T = np.array(mesh["uvs"])
    for f in mesh["faces"]:
        (x0, y0), (x1, y1), (x2, y2) = P[f[0]], P[f[1]], P[f[2]]
        area = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
        if abs(area) < 1e-9:
            continue
        xa, xb = max(int(np.floor(min(x0, x1, x2))), 0), min(int(np.ceil(max(x0, x1, x2))), W)
        ya, yb = max(int(np.floor(min(y0, y1, y2))), 0), min(int(np.ceil(max(y0, y1, y2))), H)
        if xa >= xb or ya >= yb:
            continue
        gx, gy = np.meshgrid(np.arange(xa, xb) + 0.5, np.arange(ya, yb) + 0.5)
        w1 = ((gx - x0) * (y2 - y0) - (x2 - x0) * (gy - y0)) / area
        w2 = ((x1 - x0) * (gy - y0) - (gx - x0) * (y1 - y0)) / area
        w0 = 1 - w1 - w2
        eps = -1e-4
        m = (w0 >= eps) & (w1 >= eps) & (w2 >= eps)
        if not m.any():
            continue
        yy, xx = np.nonzero(m)
        if color is not None:
            px = np.tile(np.array(color, dtype=np.float64), (len(yy), 1))
        else:
            b0, b1, b2 = w0[m], w1[m], w2[m]
            u = b0 * T[f[0], 0] + b1 * T[f[1], 0] + b2 * T[f[2], 0]
            v = b0 * T[f[0], 1] + b1 * T[f[1], 1] + b2 * T[f[2], 1]
            px = _sample(src, u, v)
        a = px[:, 3:4]
        cur = dst[yy + ya, xx + xa]
        out = cur.copy()
        out[:, :3] = px[:, :3] * a + cur[:, :3] * (1 - a)
        out[:, 3:4] = a + cur[:, 3:4] * (1 - a)
        dst[yy + ya, xx + xa] = out


def _img(path_or_bytes):
    import io
    im = Image.open(io.BytesIO(path_or_bytes) if isinstance(path_or_bytes, bytes) else path_or_bytes)
    return np.asarray(im.convert("RGBA"), dtype=np.float64) / 255.0


def build_atlas(body_colors, shirt=None, pants=None, scale=2):
    """body_colors: dict torso/left_arm/right_arm/left_leg/right_leg -> (r,g,b) 0..1.
    shirt / pants: PNG bytes (or path) of the classic 585x559 templates, or None."""
    dst = np.zeros((ATLAS_H * scale, ATLAS_W * scale, 4))
    for key, name in (("torso", "CompositTorsoBase"), ("left_arm", "CompositLeftArmBase"),
                      ("right_arm", "CompositRightArmBase"), ("left_leg", "CompositLeftLegBase"),
                      ("right_leg", "CompositRightLegBase")):
        draw(dst, _load(name), scale, color=tuple(body_colors[key]) + (1.0,))
    if pants is not None:
        draw(dst, _load("CompositPantsTemplate"), scale, src=_img(pants))
    if shirt is not None:
        draw(dst, _load("CompositShirtTemplate"), scale, src=_img(shirt))
    # bleed colours into empty texels so mip-mapping never pulls in black seams
    rgb, a = dst[:, :, :3], dst[:, :, 3]
    filled = a > 0.5
    for _ in range(6):
        if filled.all():
            break
        acc = np.zeros_like(rgb); cnt = np.zeros(a.shape)
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            sh = np.roll(filled, (dy, dx), (0, 1))
            acc += np.roll(rgb, (dy, dx), (0, 1)) * sh[:, :, None]; cnt += sh
        new = (~filled) & (cnt > 0)
        rgb[new] = acc[new] / cnt[new][:, None]
        filled = filled | new
    out = np.dstack([rgb, np.ones(a.shape)])
    return Image.fromarray((np.clip(out, 0, 1) * 255 + 0.5).astype(np.uint8), "RGBA")
