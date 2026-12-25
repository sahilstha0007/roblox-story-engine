"""Cloth pipeline for R6 avatars: 585x559 Roblox templates -> 2K PBR body atlas.

    585x559 shirt/pants template (yours, or generated from an outfit spec)
        -> fabric synthesis in template space (weave mapped at 64 px = 1 stud):
           albedo + normal + roughness + AO
        -> warped into the 1024x512 atlas layout (x2 = 2048x1024) with Roblox's
           own compositing meshes (assets/characters/templates/compositing.json)
        -> 6-step edge bleed so mip-mapping never pulls in black

Outputs (in the avatar folder, next to avatar.json):
    body_albedo.png  body_normal.png  body_rough.png  body_ao.png

The template-space panel table below is asserted against the compositing meshes
(see --check), so procedural outfits land on the right faces of the body.
CLI:  python -m bounce.characters.clothing --check
      python -m bounce.characters.clothing --demo <outdir>   (writes demo PNGs)
"""
import json
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from rbx import composite
from . import materials as M

ROOT = M.ROOT
TEMPLATE_W, TEMPLATE_H = 585, 559
PX_PER_STUD = 64.0
ATLAS_W, ATLAS_H = composite.ATLAS_W, composite.ATLAS_H

BASE_MESHES = (
    ("torso", "CompositTorsoBase"),
    ("left_arm", "CompositLeftArmBase"),
    ("right_arm", "CompositRightArmBase"),
    ("left_leg", "CompositLeftLegBase"),
    ("right_leg", "CompositRightLegBase"),
)
TEMPLATE_MESHES = {"shirt": "CompositShirtTemplate", "pants": "CompositPantsTemplate"}

# name -> template rect (x, y, w, h) in the 585x559 template
SHIRT_PANELS = {
    "torso_front": (231, 74, 128, 128),
    "torso_back": (427, 74, 128, 128),
    "torso_top": (231, 8, 128, 64),
    "torso_bottom": (231, 204, 128, 64),
    "torso_right_side": (165, 74, 64, 128),
    "torso_left_side": (361, 74, 64, 128),
    "arm_left_a": (19, 355, 64, 128),
    "arm_left_b": (85, 355, 64, 128),
    "arm_left_c": (151, 355, 64, 128),
    "arm_right_a": (374, 355, 64, 128),
    "arm_right_b": (440, 355, 64, 128),
    "arm_right_c": (506, 355, 64, 128),
    "left_hand_front": (217, 289, 64, 64),
    "left_hand_back": (217, 485, 64, 64),
    "right_hand_front": (308, 289, 64, 64),
    "right_hand_back": (308, 485, 64, 64),
}
PANTS_PANELS = {
    "torso_front": (231, 74, 128, 128),
    "torso_back": (427, 74, 128, 128),
    "torso_top": (231, 8, 128, 64),
    "torso_bottom": (231, 204, 128, 64),
    "torso_right_side": (165, 74, 64, 128),
    "torso_left_side": (361, 74, 64, 128),
    "leg_left_a": (19, 355, 64, 128),
    "leg_left_b": (85, 355, 64, 128),
    "leg_left_c": (151, 355, 64, 128),
    "leg_right_a": (374, 355, 64, 128),
    "leg_right_b": (440, 355, 64, 128),
    "leg_right_c": (506, 355, 64, 128),
    "left_foot_front": (217, 289, 64, 64),
    "left_foot_back": (217, 485, 64, 64),
    "right_foot_front": (308, 289, 64, 64),
    "right_foot_back": (308, 485, 64, 64),
}
PANELS = {"shirt": SHIRT_PANELS, "pants": PANTS_PANELS}


# --------------------------------------------------------------------------- panel table
def _mesh_rects(mesh_name):
    """Major template rects of a compositing template mesh -> (template rect, atlas rect)."""
    m = composite._load(mesh_name)
    V = np.asarray(m["verts"], dtype=np.float64)
    T = np.asarray(m["uvs"], dtype=np.float64) * np.array([TEMPLATE_W, TEMPLATE_H])
    A = np.stack([V[:, 0], ATLAS_H - V[:, 1]], 1) * 2.0     # atlas px at 2048x1024
    F = np.asarray(m["faces"], dtype=np.int64)
    groups = {}
    for f in F:
        x0, y0 = T[f, 0].min(), T[f, 1].min()
        x1, y1 = T[f, 0].max(), T[f, 1].max()
        if x1 - x0 < 31.5 or y1 - y0 < 31.5:
            continue
        key = (int(round(x0)), int(round(y0)), int(round(x1 - x0)), int(round(y1 - y0)))
        g = groups.setdefault(key, [A[f].reshape(-1, 2)])
        g.append(A[f].reshape(-1, 2))
    return {k: np.concatenate(v).min(0).tolist() + np.concatenate(v).max(0).tolist() for k, v in groups.items()}


def panel_table(kind):
    """Named panel table with derived atlas rects (2048x1024 atlas space, x0,y0,x1,y1)."""
    rects = _mesh_rects(TEMPLATE_MESHES[kind])
    out = {}
    for name, r in PANELS[kind].items():
        if r not in rects:
            raise AssertionError("%s panel %s rect %s not found in compositing mesh (have %s)" % (
                kind, name, r, sorted(rects)))
        out[name] = dict(rect=list(r), atlas_rect=[round(v, 1) for v in rects[r]])
    return out


# --------------------------------------------------------------------------- template generation
def _rgb(h):
    return np.array(M.hex_rgb(h), dtype=np.float32)


def _shade(c, k):
    c = np.asarray(c, dtype=np.float32)
    return c * (1 + k) if k < 0 else c + (1 - c) * k


def make_template(kind, color, fabric="cotton", style=None, skin="#E0AC86", **opts):
    """Generate a 585x559 Roblox clothing template (float RGB 0..1) from a short outfit spec.

    shirt styles: tee, polo, shirt (button-up), sweater, hoodie, stripes, jacket
    pants styles: jeans, chinos, shorts
    opts: trim, inner, tie, shoes, sole, stripes, pattern ("plaid"|None)
    """
    assert kind in ("shirt", "pants")
    panels = PANELS[kind]
    base = _rgb(color)
    skin = _rgb(opts.get("skin", skin))
    trim = _rgb(opts["trim"]) if opts.get("trim") else _shade(base, -0.18)
    inner = _rgb(opts.get("inner", "#F2F2F2"))
    W, H = TEMPLATE_W, TEMPLATE_H
    # fabric-coloured base everywhere = free edge bleed
    img = np.tile(base, (H, W, 1)).astype(np.float32)

    def fill(name, col, y0=None, y1=None):
        x, y, w, h = panels[name]
        if y0 is not None or y1 is not None:
            a = y + (y0 or 0) * h
            b = y + (y1 if y1 is not None else 1.0) * h
            img[int(a):int(b), x:x + w] = col
        else:
            img[y:y + h, x:x + w] = col

    # side panels a touch darker so the block reads 3D even before lighting
    for side in ("torso_right_side", "torso_left_side"):
        fill(side, _shade(base, -0.10))
    if kind == "shirt":
        style = style or "tee"
        long_sleeve = style in ("shirt", "sweater", "hoodie", "jacket")
        arm_names = ["arm_left_a", "arm_left_b", "arm_left_c", "arm_right_a", "arm_right_b", "arm_right_c"]
        for an in arm_names:
            if not long_sleeve:
                fill(an, skin, 0.5, 1.0)                 # bare forearm below the sleeve
                fill(an, trim, 0.46, 0.54)               # sleeve hem
            else:
                fill(an, trim, 0.88, 1.0)                # cuff
            if style == "stripes":
                for i in range(8):
                    if i % 2 == 0:
                        fill(an, trim, i / 16.0, (i + 1) / 16.0)
        if style == "stripes":
            fill("torso_front", base)
            for i in range(8):
                if i % 2 == 0:
                    fill("torso_front", trim, i / 16.0, (i + 1) / 16.0)
                    fill("torso_back", trim, i / 16.0, (i + 1) / 16.0)
        im = Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8))
        d = ImageDraw.Draw(im)
        fx, fy, fw, fh = panels["torso_front"]
        bx, by, bw, bh = panels["torso_back"]
        if style in ("polo", "shirt"):
            # collar band + placket + buttons on the front neckline
            d.rectangle([fx + 34, fy, fx + 94, fy + 12], fill=tuple(int(v * 255) for v in trim))
            neck = [(fx + 46, fy + 12), (fx + 82, fy + 12), (fx + 64, fy + 30)]
            d.polygon(neck, fill=tuple(int(v * 255) for v in _shade(base, -0.35)))
            if style == "shirt":
                d.rectangle([fx + 60, fy + 12, fx + 68, fy + 128], fill=tuple(int(v * 255) for v in _shade(base, -0.16)))
                for yy in range(fy + 30, fy + 122, 22):
                    d.ellipse([fx + 62, yy - 2, fx + 66, yy + 2], fill=(245, 242, 235))
                # chest pocket
                d.rectangle([fx + 86, fy + 42, fx + 110, fy + 62], outline=tuple(int(v * 255) for v in _shade(base, -0.3)), width=2)
            d.rectangle([bx + 40, by, bx + 88, by + 10], fill=tuple(int(v * 255) for v in trim))
        elif style == "tee":
            d.arc([fx + 40, fy - 16, fx + 88, fy + 16], 0, 180, fill=tuple(int(v * 255) for v in trim), width=6)
            d.arc([bx + 42, by - 14, bx + 86, by + 12], 0, 180, fill=tuple(int(v * 255) for v in trim), width=6)
        elif style == "sweater":
            d.rectangle([fx, fy + fh - 12, fx + fw, fy + fh], fill=tuple(int(v * 255) for v in trim))
            d.rectangle([bx, by + bh - 12, bx + bw, by + bh], fill=tuple(int(v * 255) for v in trim))
        elif style == "hoodie":
            d.rectangle([fx + 34, fy - 2, fx + 94, fy + 16], fill=tuple(int(v * 255) for v in _shade(base, -0.12)))
            d.rectangle([fx + 30, fy + 76, fx + 98, fy + 118], outline=tuple(int(v * 255) for v in _shade(base, -0.28)), width=3)
            for sx in (fx + 52, fx + 72):
                d.line([sx, fy + 16, sx, fy + 58], fill=(238, 238, 238), width=3)
        elif style == "jacket":
            d.rectangle([fx + 56, fy, fx + 72, fy + fh], fill=tuple(int(v * 255) for v in inner))
            for sx in (fx + 46, fx + 82):
                d.line([sx, fy, fx + 64, fy + 34], fill=tuple(int(v * 255) for v in _shade(base, -0.3)), width=4)
            d.rectangle([fx, fy + fh - 10, fx + fw, fy + fh], fill=tuple(int(v * 255) for v in trim))
        if opts.get("pattern") == "plaid":
            for y in range(0, H, 32):
                d.line([0, y, W, y], fill=tuple(int(v * 255) for v in _shade(base, 0.25)), width=2)
            for x in range(0, W, 32):
                d.line([x, 0, x, H], fill=tuple(int(v * 255) for v in _shade(base, 0.25)), width=2)
        img = np.asarray(im, dtype=np.float32) / 255.0
    else:
        style = style or "jeans"
        shoes = _rgb(opts.get("shoes", "#F2F2F2"))
        sole = _rgb(opts.get("sole", "#FFFFFF"))
        leg_names = [n for n in panels if n.startswith("leg_")]
        foot_names = [n for n in panels if n.startswith(("left_foot", "right_foot"))]
        for ln in leg_names:
            fill(ln, _shade(base, -0.08), 0.0, 0.04)            # waistband join
            if style == "shorts":
                fill(ln, trim, 0.40, 0.44)
                fill(ln, skin, 0.44, 0.74)
                fill(ln, np.array([0.95, 0.95, 0.95]), 0.74, 0.86)   # sock
                fill(ln, shoes, 0.86, 0.965)
                fill(ln, sole, 0.965, 1.0)
            else:
                fill(ln, trim, 0.70, 0.735)                      # trouser hem
                fill(ln, shoes, 0.735, 0.955)
                fill(ln, sole, 0.955, 1.0)
        for fn in foot_names:                                    # extra foot squares = shoes
            fill(fn, shoes)
        im = Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8))
        d = ImageDraw.Draw(im)
        fx, fy, fw, fh = panels["torso_front"]
        bx, by, bw, bh = panels["torso_back"]
        d.rectangle([fx, fy, fx + fw - 1, fy + 8], fill=tuple(int(v * 255) for v in trim))      # waistband
        d.line([fx + 64, fy + 8, fx + 64, fy + fh], fill=tuple(int(v * 255) for v in _shade(base, -0.3)), width=2)  # fly
        if style in ("jeans", "chinos"):
            for sx in (fx + 6, fx + 104):                        # front pockets
                d.line([sx, fy + 8, sx + 18 if sx < fx + 64 else sx - 18, fy + 26], fill=tuple(int(v * 255) for v in _shade(base, -0.25)), width=2)
        if style == "jeans":
            d.line([fx + fw // 2 - 8, fy + 6, fx + fw // 2 + 8, fy + 6], fill=(226, 190, 110), width=2)
        d.rectangle([fx, fy + fh - 8, fx + fw, fy + fh], fill=tuple(int(v * 255) for v in _shade(base, -0.10)))
        if opts.get("pattern") == "plaid":
            for y in range(0, H, 32):
                d.line([0, y, W, y], fill=tuple(int(v * 255) for v in _shade(base, 0.25)), width=2)
            for x in range(0, W, 32):
                d.line([x, 0, x, H], fill=tuple(int(v * 255) for v in _shade(base, 0.25)), width=2)
        img = np.asarray(im, dtype=np.float32) / 255.0
    return img


def load_template(src):
    """Path / PIL image / bytes / float array -> float RGB (559,585,3)."""
    if isinstance(src, np.ndarray):
        return np.clip(src.astype(np.float32), 0, 1)
    im = Image.open(src) if not hasattr(src, "convert") else src
    im = im.convert("RGB").resize((TEMPLATE_W, TEMPLATE_H), Image.LANCZOS)
    return np.asarray(im, dtype=np.float32) / 255.0


# --------------------------------------------------------------------------- fabric synthesis (template space)
def _panel_edge_ao(template, kind, width=4, depth=0.22):
    """Seam / cuff / hem occlusion: darken a thin band just inside every panel border."""
    H, W = template.shape[:2]
    ao = np.ones((H, W), dtype=np.float32)
    for name, (x, y, w, h) in PANELS[kind].items():
        ys, xs = slice(y, min(y + h, H)), slice(x, min(x + w, W))
        d = np.minimum.reduce([
            np.arange(w)[None, :].repeat(min(h, H - y), 0),
            (w - 1 - np.arange(w))[None, :].repeat(min(h, H - y), 0),
            np.arange(min(h, H - y))[:, None].repeat(w, 1),
            (min(h, H - y) - 1 - np.arange(min(h, H - y)))[:, None].repeat(w, 1),
        ]).astype(np.float32)
        band = 1.0 - depth * np.clip(1.0 - d / float(width), 0, 1) ** 1.5
        ao[ys, xs] = np.minimum(ao[ys, xs], band)
    return ao


def synthesize_maps(template, preset, kind, seed=0, tile_size=1024):
    """Template (H,W,3 float) -> dict of template-space float maps: albedo, normal, rough, ao."""
    p = M.PRESETS[preset]
    assert p.get("tiles") and M.has_tile(preset), "fabric preset %r has no tile" % preset
    H, W = template.shape[:2]
    ys, xs = np.mgrid[0:H, 0:W].astype(np.float32)
    # weave mapped in stud space: 64 template px = 1 stud, one tile repeat = tile_studs studs
    rep_px = p["tile_studs"] * PX_PER_STUD
    detail, nrm, rz, ao = M.sample_tile_maps(preset, xs / rep_px * tile_size, ys / rep_px * tile_size, size=512)
    lo, hi = p["rough"]
    spread = (hi - lo) * 0.30
    albedo = np.clip(template * detail[..., None], 0, 1)
    rough = np.clip(p["rough_base"] + rz * spread, lo, hi)
    normal = np.clip(nrm, 0, 1)
    # seam/cuff/hem AO + slight cavity from darker template ink
    edge = _panel_edge_ao(template, kind)
    ao = np.clip(ao * edge * (0.92 + 0.08 * np.clip(detail, 0, 1.25)), 0.45, 1.0)
    return dict(albedo=albedo.astype(np.float32), normal=normal.astype(np.float32),
                rough=rough.astype(np.float32), ao=ao.astype(np.float32))


# --------------------------------------------------------------------------- atlas warp + bake
def _to_rgba(a):
    if a.ndim == 2:
        return np.dstack([a, a, a, np.ones_like(a)]).astype(np.float64)
    return np.dstack([a[..., :3], np.ones(a.shape[:2])]).astype(np.float64)


def warp_to_atlas(maps, mesh_name, scale=2):
    """Warp template-space float maps into the atlas with a compositing mesh. maps: HxW or HxWx3."""
    dst = np.zeros((ATLAS_H * scale, ATLAS_W * scale, 4), dtype=np.float64)
    composite.draw(dst, composite._load(mesh_name), scale, src=_to_rgba(maps))
    return dst[..., :3].astype(np.float32), dst[..., 3] > 0.5


def _bleed(rgb, filled, steps=8):
    rgb = rgb.copy()
    for _ in range(steps):
        todo = ~filled
        if not todo.any():
            break
        acc = np.zeros_like(rgb)
        cnt = np.zeros(filled.shape, dtype=np.float32)
        w = (lambda s: s[..., None]) if rgb.ndim == 3 else (lambda s: s)
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            sh = np.roll(filled, (dy, dx), (0, 1))
            acc += np.roll(rgb, (dy, dx), (0, 1)) * w(sh)
            cnt += sh
        new = todo & (cnt > 0)
        rgb[new] = acc[new] / w(cnt)[new]
        filled = filled | new
    return rgb


def bake_atlas(shirt_maps=None, pants_maps=None, skin="#E0AC86", scale=2, mesh_scale=1.0):
    """Bake the R6 body atlas maps.

    shirt_maps / pants_maps: outputs of synthesize_maps() (template space) or None.
    Returns dict of float arrays: albedo (H,W,3), normal (H,W,3), rough (H,W), ao (H,W)
    at (512*scale, 1024*scale).
    """
    H, W = ATLAS_H * scale, ATLAS_W * scale
    skin_rgb = np.array(M.hex_rgb(skin), dtype=np.float32)
    out = dict(
        albedo=np.tile(skin_rgb, (H, W, 1)).astype(np.float32),
        normal=np.tile(np.array([0.5, 0.5, 1.0], dtype=np.float32), (H, W, 1)),
        rough=np.full((H, W), 0.5, dtype=np.float32),
        ao=np.ones((H, W), dtype=np.float32),
    )
    filled = np.zeros((H, W), dtype=bool)
    # body skin base (all 5 base sheets)
    base_fill = {
        "albedo": (float(skin_rgb[0]), float(skin_rgb[1]), float(skin_rgb[2]), 1.0),
        "normal": (0.5, 0.5, 1.0, 1.0),
        "rough": (0.5, 0.5, 0.5, 1.0),
        "ao": (1.0, 1.0, 1.0, 1.0),
    }
    for key, mname in BASE_MESHES:
        for k, col in base_fill.items():
            dst = np.zeros((H, W, 4))
            composite.draw(dst, composite._load(mname), scale, color=col)
            m = dst[..., 3] > 0.5
            out[k][m] = dst[..., :3][m] if k in ("albedo", "normal") else dst[..., 0][m]
            if k == "albedo":
                filled |= m
    for layer, mesh_name in ((pants_maps, TEMPLATE_MESHES["pants"]), (shirt_maps, TEMPLATE_MESHES["shirt"])):
        if layer is None:
            continue
        # albedo + normal: RGB warp
        for k in ("albedo", "normal"):
            w, m = warp_to_atlas(layer[k], mesh_name, scale)
            out[k][m] = w[m]
        for k in ("rough", "ao"):
            w, m = warp_to_atlas(layer[k], mesh_name, scale)
            out[k][m] = w[..., 0][m]
    for k in out:
        out[k] = _bleed(out[k], filled.copy(), steps=8)
    out["ao"] = np.clip(out["ao"], 0, 1)
    return out


def save_maps(maps, out_dir, prefix="body"):
    os.makedirs(out_dir, exist_ok=True)

    def u8(a):
        return (np.clip(a, 0, 1) * 255.0 + 0.5).astype(np.uint8)

    paths = {
        "albedo": os.path.join(out_dir, prefix + "_albedo.png"),
        "normal": os.path.join(out_dir, prefix + "_normal.png"),
        "rough": os.path.join(out_dir, prefix + "_rough.png"),
        "ao": os.path.join(out_dir, prefix + "_ao.png"),
    }
    Image.fromarray(u8(maps["albedo"]), "RGB").save(paths["albedo"])
    Image.fromarray(u8(maps["normal"]), "RGB").save(paths["normal"])
    Image.fromarray(u8(maps["rough"]), "L").save(paths["rough"])
    Image.fromarray(u8(maps["ao"]), "L").save(paths["ao"])
    return paths


def bake_r6_outfit(spec, out_dir, scale=2):
    """Full R6 cloth bake from a character spec dict. Returns saved map paths."""
    skin = spec.get("skin", "#E0AC86")
    layers = {}
    for kind in ("pants", "shirt"):
        o = spec.get(kind)
        if not o:
            layers[kind] = None
            continue
        if isinstance(o, str):
            o = {"template": o, "fabric": "cotton"}
        preset = o.get("fabric", "cotton")
        if o.get("template"):
            tmpl = load_template(o["template"])
        else:
            extra = {k: o[k] for k in ("trim", "inner", "shoes", "sole", "pattern") if k in o}
            tmpl = make_template(kind, o["color"], fabric=preset, style=o.get("style"),
                                 skin=o.get("skin", skin), **extra)
        layers[kind] = synthesize_maps(tmpl, preset, kind)
    maps = bake_atlas(layers["shirt"], layers["pants"], skin=skin, scale=scale)
    return save_maps(maps, out_dir, "body")


# --------------------------------------------------------------------------- check / demo
def _check():
    for kind in ("shirt", "pants"):
        table = panel_table(kind)
        assert len(table) == 16, (kind, len(table))
        for name, e in table.items():
            r = e["rect"]
            assert 0 <= r[0] < TEMPLATE_W and 0 <= r[1] < TEMPLATE_H, (kind, name, r)
            a = e["atlas_rect"]
            assert a[2] > a[0] and a[3] > a[1], (kind, name, a)
    # procedural template has colour + detail per style, no transparent/collapsed panels
    for kind, styles in (("shirt", ("tee", "polo", "shirt", "sweater", "hoodie", "stripes", "jacket")),
                         ("pants", ("jeans", "chinos", "shorts"))):
        for st in styles:
            t = make_template(kind, "#3E5B80", style=st)
            assert t.shape == (TEMPLATE_H, TEMPLATE_W, 3) and np.isfinite(t).all()
    # synthesis + warp: weave produces real normal/roughness detail, AO never crushes to 0
    tmpl = make_template("shirt", "#C23B32", style="shirt")
    mp = synthesize_maps(tmpl, "cotton", "shirt")
    assert mp["normal"].std() > 0.01 and mp["rough"].std() > 0.005 and mp["rough"].mean() > 0.8
    assert float(mp["ao"].min()) > 0.4 and mp["albedo"].std() > 0.02
    w, m = warp_to_atlas(mp["normal"], TEMPLATE_MESHES["shirt"], 2)
    assert m.sum() > 100000 and float(w[m].mean()) > 0.3
    print("clothing check OK: 16 panels/sheet, 10 styles, 2K warp %d covered texels" % int(m.sum()))


def _demo(out_dir):
    os.makedirs(out_dir, exist_ok=True)
    spec = dict(skin="#E0AC86",
                shirt=dict(color="#C23B32", fabric="cotton", style="shirt"),
                pants=dict(color="#3B4C63", fabric="denim", style="jeans", shoes="#2B2B2E", sole="#D8D4CC"))
    tmpl = make_template("shirt", "#C23B32", style="shirt")
    Image.fromarray((tmpl * 255).astype(np.uint8)).save(os.path.join(out_dir, "demo_shirt_template.png"))
    paths = bake_r6_outfit(spec, out_dir, scale=2)
    prev = Image.open(paths["albedo"]).resize((1024, 512), Image.LANCZOS)
    prev.save(os.path.join(out_dir, "demo_body_albedo_preview.png"))
    print("demo written to", out_dir, list(os.path.basename(p) for p in paths.values()))


if __name__ == "__main__":
    import sys
    if "--check" in sys.argv:
        _check()
    elif "--demo" in sys.argv:
        _demo(sys.argv[sys.argv.index("--demo") + 1])
    else:
        print(__doc__)
