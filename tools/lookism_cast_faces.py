#!/usr/bin/env python3
"""Generate Lookism character faces (256 classic + 1024 expression face) with the engine's pretty_faces painter."""
import copy, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import pretty_faces as pf
from PIL import Image, ImageDraw, ImageFilter

FC = os.path.join(ROOT, "assets", "generated", "faces_classic")
F = os.path.join(ROOT, "assets", "generated", "faces")


def style_from(base, **over):
    st = copy.deepcopy(pf.STYLES[base])
    for k, v in over.items():
        if isinstance(v, dict) and isinstance(st.get(k), dict):
            st[k].update(v)
        else:
            st[k] = v
    st["facial_hair"] = over.get("facial_hair", None)
    return st


def eye_dark(base=(60, 40, 26), R=11.9, light=1.62, dark=0.22, glow=1.95):
    """Big manhwa iris: bright inner ring, deep limbal ring, warm lower glow."""
    return dict(R=R, base=base,
                light=tuple(min(255, int(c * light)) for c in base),
                dark=tuple(int(c * dark) for c in base),
                glow=tuple(min(255, int(c * glow)) for c in base))


# Big, wide-set, almond eyes with a heavy lashline. Kept large on purpose: the Roblox head UV compresses them.
MEN_EYE = dict(cx=98.0, cy=100.4, a=21.0, bu=10.4, bl=9.6, lid=0.18, tilt_u=2.8, tilt_l=1.2,
               inner_flick=2.2, line=(16, 11, 8), line_w=4.8, wing=3.8, lash=False, lower_lash=False,
               lower_line=(58, 34, 24), lower_line_a=0.62, crease=3.8, crease_a=0.55, gaze=(0.0, 0.25),
               under_eye=(150, 90, 70, 0.10), eyeshadow=None, catch=1.18, pupil=0.46)

WOMEN_EYE = dict(cx=102.0, cy=101.0, a=21.2, bu=12.4, bl=11.2, lid=0.0, tilt_u=2.4, tilt_l=1.3,
                 inner_flick=1.6, line=(19, 13, 11), line_w=4.4, wing=5.0, lash=True, lower_lash=True,
                 lower_line=(112, 72, 58), lower_line_a=0.56, crease=3.6, crease_a=0.50, gaze=(0.0, 0.25),
                 under_eye=(190, 110, 100, 0.10), eyeshadow=(150, 100, 96, 0.32), catch=1.15, pupil=0.44,
                 lash_len=11.0, lash_n=12)

MEN_BROW = dict(color=(18, 13, 10), x_in=122.0, x_out=75.5, y_in=68.0, y_out=64.0, arch=2.0,
                h0=5.9, straight=True, strokes=170)
WOMEN_BROW = dict(color=(44, 30, 22), x_in=120.5, x_out=78.0, y_in=68.8, y_out=66.8, arch=4.4,
                  h0=3.4, straight=False, strokes=110)

MEN_LIPS = dict(my=181.0, w=29.0, uh=5.8, lh=8.4, smile=0.6, gloss=0.06,
                upper=(146, 88, 74), lower=(172, 106, 90), line=(78, 40, 32), line_w=1.6)
WOMEN_LIPS = dict(my=181.0, w=26.0, uh=8.7, lh=12.0, smile=2.6, gloss=0.62,
                  upper=(178, 102, 96), lower=(206, 126, 120), line=(100, 50, 46), line_w=1.5)


def eye(base, iris_base=(60, 40, 26), **over):
    """Start from the shared men/women eye, install a fresh iris, then apply overrides.

    iris={R, light, dark, glow} treats light/dark/glow as multipliers on the base colour.
    """
    e = copy.deepcopy(base)
    iover = over.pop("iris", {})
    iseed = {k: iover.pop(k) for k in ("R", "light", "dark", "glow") if k in iover}
    e["iris"] = eye_dark(iris_base, **iseed)
    e["iris"].update(iover)
    e.update(over)
    return e


def brow(base, **over):
    b = copy.deepcopy(base)
    b.update(over)
    return b


def build_styles():
    S = {}
    # ---- Daniel Park, original body (soft, tired, timid: worried inner-high brows, big hesitant eyes)
    S["daniel"] = style_from(
        "sahil", skin=pf.hx("#E8B58C"),
        brow=brow(MEN_BROW, x_in=121.5, x_out=76.0, y_in=64.8, y_out=67.8, arch=1.2, h0=4.8, straight=False),
        eye=eye(MEN_EYE, (76, 52, 32), a=20.6, bu=10.8, bl=9.8, lid=0.14, tilt_u=1.4, tilt_l=1.0,
                inner_flick=1.2, line_w=4.4, wing=2.8, crease=3.4, crease_a=0.42,
                under_eye=(150, 90, 70, 0.16), catch=1.20, iris=dict(R=11.6, glow=2.0)),
        nose=dict(line=0.9, tint=0.95),
        lips=dict(MEN_LIPS, w=27.0, uh=5.6, lh=8.2, smile=-1.4, gloss=0.10,
                  upper=(150, 92, 78), lower=(176, 110, 94), line=(86, 44, 38), line_w=1.5),
        blush=dict(a=0.07), contour=0.12, moles=[])
    # ---- Daniel Park, second body (clean, calm, confident: straight brows, bright amber eyes)
    S["daniel_new"] = style_from(
        "sahil", skin=pf.hx("#EBC19C"),
        brow=brow(MEN_BROW, x_in=121.5, x_out=76.0, y_in=66.0, y_out=64.8, arch=2.6, h0=5.4),
        eye=eye(MEN_EYE, (88, 60, 34), a=21.4, bu=10.6, bl=9.8, lid=0.10, tilt_u=2.4, tilt_l=1.2,
                inner_flick=2.0, line_w=4.8, wing=3.4, crease=3.6, crease_a=0.50,
                under_eye=(150, 90, 70, 0.06), catch=1.25, iris=dict(R=12.4, glow=2.1)),
        nose=dict(line=1.1, tint=1.15),
        lips=dict(MEN_LIPS, w=28.5, uh=6.0, lh=8.6, smile=2.2, gloss=0.16,
                  upper=(158, 96, 82), lower=(188, 118, 100), line=(92, 48, 40)),
        blush=dict(a=0.06), contour=0.16, moles=[])
    # ---- Logan Lee (rough, smug: hooded eyes, thick arched brows, wide grin)
    S["logan"] = style_from(
        "sahil", skin=pf.hx("#E3AE84"),
        brow=brow(MEN_BROW, x_in=122.0, x_out=75.5, y_in=70.0, y_out=63.2, arch=2.4, h0=6.6, straight=False),
        eye=eye(MEN_EYE, (58, 38, 24), a=21.0, bu=10.2, bl=9.6, lid=0.34, tilt_u=3.2, tilt_l=1.3,
                inner_flick=2.2, line_w=4.9, wing=3.8, under_eye=(150, 86, 66, 0.16),
                iris=dict(R=12.0, glow=1.9)),
        nose=dict(line=1.35, tint=1.35),
        lips=dict(MEN_LIPS, w=29.5, uh=5.2, lh=8.0, smile=4.0, gloss=0.08,
                  upper=(146, 88, 74), lower=(172, 106, 90), line=(74, 36, 30)),
        blush=dict(a=0.04), contour=0.26, moles=[])
    # ---- Mrs. Park (kind, tired, older: soft thin brows, drooping lids, deep under-eye bags)
    S["mrs_park"] = style_from(
        "prashna", skin=pf.hx("#E7B58E"),
        brow=brow(WOMEN_BROW, color=(58, 42, 32), x_in=121.0, x_out=79.0, y_in=69.0, y_out=67.6,
                  arch=3.0, h0=2.6, strokes=75),
        eye=eye(WOMEN_EYE, (80, 56, 36), a=20.8, bu=12.0, bl=11.0, lid=0.30, tilt_u=1.6, tilt_l=1.0,
                lash=False, lower_lash=False, line_w=4.0, wing=2.0, inner_flick=1.0, crease=3.2,
                crease_a=0.50, under_eye=(150, 92, 74, 0.22), eyeshadow=None,
                iris=dict(R=12.0, glow=1.85)),
        nose=dict(line=0.55, tint=0.9),
        lips=dict(WOMEN_LIPS, w=26.5, uh=7.6, lh=10.8, smile=2.2, gloss=0.30,
                  upper=(156, 94, 86), lower=(178, 112, 102), line=(96, 50, 44)),
        blush=dict(a=0.12), contour=0.24, freckles=0.0, moles=[(198.0, 132.0, 1.4)])
    # ---- Zack Lee (hot-headed boxer: V brows, narrow glare, frown, flushed)
    S["zack"] = style_from(
        "sahil", skin=pf.hx("#E5B089"),
        brow=brow(MEN_BROW, x_in=122.0, x_out=75.0, y_in=71.5, y_out=62.6, arch=1.4, h0=6.5),
        eye=eye(MEN_EYE, (70, 44, 26), a=21.2, bu=9.8, bl=9.4, lid=0.26, tilt_u=3.6, tilt_l=1.3,
                inner_flick=2.4, line_w=4.9, wing=4.0, under_eye=(140, 84, 64, 0.16),
                iris=dict(R=12.0, glow=1.9)),
        nose=dict(line=1.35, tint=1.35),
        lips=dict(MEN_LIPS, w=29.5, uh=5.0, lh=7.8, smile=-3.2, gloss=0.04,
                  upper=(148, 86, 72), lower=(174, 104, 88), line=(70, 34, 28), line_w=1.65),
        blush=dict(a=0.09), contour=0.24, moles=[])
    # ---- Mira Kim (warm, bright: biggest soft eyes, high gloss, high blush)
    S["mira"] = style_from(
        "prashna", skin=pf.hx("#F3C6A5"),
        brow=brow(WOMEN_BROW, x_in=120.5, x_out=78.5, y_in=68.4, y_out=66.8, arch=4.8, h0=3.3),
        eye=eye(WOMEN_EYE, (96, 62, 32), a=22.0, bu=13.0, bl=11.6, tilt_u=2.2, tilt_l=1.2,
                lash_len=11.5, wing=5.2, eyeshadow=(162, 110, 94, 0.28), under_eye=(190, 110, 100, 0.08),
                catch=1.22, iris=dict(R=12.8, glow=2.1)),
        nose=dict(line=0.4, tint=0.7),
        lips=dict(WOMEN_LIPS, w=25.5, uh=8.8, lh=12.0, smile=3.4, gloss=0.70,
                  upper=(186, 108, 102), lower=(212, 132, 126), line=(104, 52, 48)),
        blush=dict(a=0.24), contour=0.10, freckles=0.0, moles=[])
    # ---- Vasco (calm, powerful, older-looking: heavy V brows, scar, near-black eyes)
    S["vasco"] = style_from(
        "sahil", skin=pf.hx("#D9A074"),
        brow=brow(MEN_BROW, x_in=122.5, x_out=75.0, y_in=70.0, y_out=63.0, arch=1.4, h0=6.8),
        eye=eye(MEN_EYE, (52, 34, 22), a=21.0, bu=9.4, bl=9.6, lid=0.32, tilt_u=2.4, tilt_l=1.2,
                inner_flick=1.8, line_w=4.9, wing=3.2, under_eye=(120, 68, 52, 0.22),
                iris=dict(R=12.0, glow=1.75)),
        nose=dict(line=1.4, tint=1.4),
        lips=dict(MEN_LIPS, w=30.0, uh=5.4, lh=8.2, smile=0.6, gloss=0.04,
                  upper=(132, 78, 62), lower=(156, 94, 76), line=(62, 32, 24), line_w=1.7),
        blush=dict(a=0.03), contour=0.28, moles=[], facial_hair="sahil")
    # ---- Hyeji (cold, sharp: straight sharp brows, wing liner, dark plum lips)
    S["hyeji"] = style_from(
        "prashna", skin=pf.hx("#F5CBA9"),
        brow=brow(WOMEN_BROW, color=(38, 27, 22), x_in=121.0, x_out=77.5, y_in=69.2, y_out=66.0,
                  arch=2.6, h0=3.1),
        eye=eye(WOMEN_EYE, (58, 40, 32), a=21.8, bu=11.4, bl=10.8, lid=0.12, tilt_u=3.4, tilt_l=1.4,
                lash_len=11.0, wing=5.6, line_w=4.6, eyeshadow=(120, 84, 110, 0.38),
                under_eye=(190, 110, 110, 0.06), iris=dict(R=12.6, glow=1.8)),
        nose=dict(line=0.45, tint=0.75),
        lips=dict(WOMEN_LIPS, w=24.5, uh=8.2, lh=11.4, smile=-0.2, gloss=0.55,
                  upper=(152, 62, 74), lower=(178, 78, 92), line=(92, 32, 42)),
        blush=dict(a=0.09), contour=0.14, freckles=0.0, moles=[])
    # ---- Mae Kim (shifty follower: nervous flat brows, glanced-away eyes)
    S["mae"] = style_from(
        "sahil", skin=pf.hx("#E8B48C"),
        brow=brow(MEN_BROW, x_in=121.0, x_out=78.0, y_in=66.0, y_out=67.6, arch=1.6, h0=4.2),
        eye=eye(MEN_EYE, (66, 44, 28), a=20.6, bu=10.4, bl=9.8, lid=0.28, tilt_u=2.2, tilt_l=1.0,
                inner_flick=1.4, line_w=4.4, wing=3.2, gaze=(-1.4, 0.6),
                under_eye=(150, 92, 70, 0.14), iris=dict(R=11.8)),
        nose=dict(line=1.0, tint=1.05),
        lips=dict(MEN_LIPS, w=27.0, uh=5.4, lh=8.0, smile=1.6, gloss=0.12,
                  upper=(150, 90, 76), lower=(176, 108, 92), line=(84, 44, 34)),
        blush=dict(a=0.07), contour=0.12, moles=[])
    # ---- Beom Kim (soft, sleepy music student: heavy lids, gentle brows)
    S["beom"] = style_from(
        "sahil", skin=pf.hx("#F0C29F"),
        brow=brow(MEN_BROW, color=(44, 31, 22), x_in=121.0, x_out=77.5, y_in=67.0, y_out=65.6,
                  arch=2.8, h0=4.6, straight=False, strokes=130),
        eye=eye(MEN_EYE, (92, 62, 38), a=21.0, bu=10.8, bl=10.2, lid=0.46, tilt_u=1.8, tilt_l=1.0,
                inner_flick=1.6, line_w=4.5, wing=3.0, under_eye=(150, 92, 72, 0.10),
                iris=dict(R=12.2, glow=2.05)),
        nose=dict(line=0.9, tint=0.95),
        lips=dict(MEN_LIPS, w=27.5, uh=5.8, lh=8.6, smile=1.6, gloss=0.16,
                  upper=(158, 96, 82), lower=(184, 114, 98), line=(88, 46, 38)),
        blush=dict(a=0.08), contour=0.10, moles=[])
    # ---- Soojin (bright, starstruck: huge sparkling eyes, highest blush/gloss)
    S["soojin"] = style_from(
        "prashna", skin=pf.hx("#F4C8A8"),
        brow=brow(WOMEN_BROW, x_in=120.0, x_out=78.0, y_in=68.0, y_out=66.0, arch=5.2, h0=3.3),
        eye=eye(WOMEN_EYE, (104, 68, 38), a=22.2, bu=13.2, bl=11.8, tilt_u=2.2, tilt_l=1.2,
                lash_len=11.8, wing=5.0, eyeshadow=(162, 112, 104, 0.26),
                under_eye=(190, 110, 100, 0.08), catch=1.30, iris=dict(R=13.0, glow=2.1)),
        nose=dict(line=0.4, tint=0.7),
        lips=dict(WOMEN_LIPS, w=25.0, uh=8.9, lh=12.2, smile=4.0, gloss=0.75,
                  upper=(188, 108, 102), lower=(214, 132, 126), line=(108, 54, 50)),
        blush=dict(a=0.30), contour=0.08, freckles=0.0, moles=[])
    # ---- Gun Park (cold, intimidating: flattest V brows, steely grey glare, dry lips)
    S["gun"] = style_from(
        "sahil", skin=pf.hx("#E9B98F"),
        brow=brow(MEN_BROW, x_in=122.5, x_out=74.5, y_in=71.5, y_out=62.0, arch=1.0, h0=6.8),
        eye=eye(MEN_EYE, (54, 50, 52),
                a=21.2, bu=9.0, bl=9.2, lid=0.38, tilt_u=3.8, tilt_l=1.4,
                inner_flick=2.4, line_w=5.2, wing=4.4, under_eye=(116, 66, 54, 0.24),
                crease_a=0.60, catch=1.25, iris=dict(R=12.0, light=1.5, dark=0.20, glow=1.65)),
        nose=dict(line=1.45, tint=1.45),
        lips=dict(MEN_LIPS, w=29.5, uh=4.8, lh=7.6, smile=-2.0, gloss=0.02,
                  upper=(140, 84, 70), lower=(164, 98, 82), line=(60, 30, 24), line_w=1.7),
        blush=dict(a=0.02), contour=0.28, moles=[])
    # ---- James Lee (composed, polished: clean straight brows, elegant winged eyes)
    S["james"] = style_from(
        "sahil", skin=pf.hx("#EBC19C"),
        brow=brow(MEN_BROW, x_in=121.0, x_out=77.0, y_in=67.0, y_out=64.6, arch=3.4, h0=4.8),
        eye=eye(MEN_EYE, (66, 44, 28), a=21.6, bu=9.8, bl=9.4, lid=0.16, tilt_u=2.6, tilt_l=1.2,
                inner_flick=2.2, line_w=4.7, wing=4.2, crease=3.8, crease_a=0.55,
                under_eye=(150, 90, 70, 0.06), catch=1.20, iris=dict(R=12.2, glow=2.05)),
        nose=dict(line=1.15, tint=1.2),
        lips=dict(MEN_LIPS, w=28.0, uh=5.8, lh=8.4, smile=0.8, gloss=0.20,
                  upper=(152, 92, 78), lower=(178, 110, 94), line=(80, 40, 34)),
        blush=dict(a=0.05), contour=0.18, moles=[])
    # ---- Johan Seong (sharp, friendly: heavy lids, warm sharp eyes)
    S["johan"] = style_from(
        "sahil", skin=pf.hx("#F2C4A2"),
        brow=brow(MEN_BROW, color=(48, 34, 26), x_in=121.0, x_out=77.5, y_in=67.5, y_out=64.4,
                  arch=2.8, h0=5.4, straight=False, strokes=150),
        eye=eye(MEN_EYE, (84, 56, 32), a=21.4, bu=10.2, bl=9.8, lid=0.30, tilt_u=2.8, tilt_l=1.2,
                inner_flick=2.0, line_w=4.8, wing=3.8, under_eye=(160, 96, 72, 0.10),
                iris=dict(R=12.4, glow=2.05)),
        nose=dict(line=1.1, tint=1.15),
        lips=dict(MEN_LIPS, w=28.0, uh=6.0, lh=8.8, smile=2.0, gloss=0.18,
                  upper=(160, 98, 86), lower=(186, 116, 102), line=(88, 46, 38)),
        blush=dict(a=0.09), contour=0.14, moles=[])
    # ---- Jake Kim (tough, warm leader: strong brows, warm grin, scar)
    S["jake"] = style_from(
        "sahil", skin=pf.hx("#E3AE85"),
        brow=brow(MEN_BROW, x_in=122.5, x_out=74.5, y_in=68.6, y_out=63.6, arch=2.8, h0=6.2),
        eye=eye(MEN_EYE, (72, 46, 26), a=21.4, bu=10.4, bl=9.8, lid=0.20, tilt_u=2.6, tilt_l=1.2,
                inner_flick=2.2, line_w=4.8, wing=3.6, under_eye=(150, 90, 68, 0.12),
                iris=dict(R=12.4, glow=2.0)),
        nose=dict(line=1.3, tint=1.3),
        lips=dict(MEN_LIPS, w=29.0, uh=6.0, lh=8.8, smile=2.0, gloss=0.12,
                  upper=(146, 88, 74), lower=(172, 106, 90), line=(76, 38, 30), line_w=1.65),
        blush=dict(a=0.05), contour=0.24, moles=[])
    # ---- Goo Kim (cunning, playful: sly arched brows, hooded eyes, wide smirk)
    S["goo"] = style_from(
        "sahil", skin=pf.hx("#EBC09A"),
        brow=brow(MEN_BROW, x_in=121.0, x_out=77.5, y_in=67.0, y_out=64.0, arch=3.8, h0=5.2,
                  straight=False, strokes=150),
        eye=eye(MEN_EYE, (84, 50, 30), a=21.4, bu=10.2, bl=9.6, lid=0.30, tilt_u=3.2, tilt_l=1.4,
                inner_flick=2.0, line_w=4.8, wing=4.2, under_eye=(150, 92, 70, 0.08),
                iris=dict(R=12.2, glow=2.1)),
        nose=dict(line=1.15, tint=1.2),
        lips=dict(MEN_LIPS, w=29.0, uh=6.0, lh=8.6, smile=5.0, gloss=0.18,
                  upper=(152, 92, 78), lower=(178, 110, 94), line=(78, 40, 32)),
        blush=dict(a=0.06), contour=0.18, moles=[])
    return S


def _soft_line(layer, pts, width, blur_r, col, alpha):
    """Composite a tapered-free soft shadow line (256-space coords) onto an RGBA layer."""
    U = 4
    mask = Image.new("L", (1024, 1024), 0)
    md = ImageDraw.Draw(mask)
    md.line([(x * U, y * U) for x, y in pts], fill=255, width=int(round(width * U)), joint="curve")
    mask = mask.filter(ImageFilter.GaussianBlur(blur_r * U))
    tint = Image.new("RGBA", (1024, 1024), tuple(col) + (0,))
    tint.putalpha(mask.point(lambda v: int(v * alpha)))
    return Image.alpha_composite(layer, tint)


def _soft_poly(layer, pts, blur_r, col, alpha):
    U = 4
    mask = Image.new("L", (1024, 1024), 0)
    ImageDraw.Draw(mask).polygon([(x * U, y * U) for x, y in pts], fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(blur_r * U))
    tint = Image.new("RGBA", (1024, 1024), tuple(col) + (0,))
    tint.putalpha(mask.point(lambda v: int(v * alpha)))
    return Image.alpha_composite(layer, tint)


def _soft_ellipse(layer, cx, cy, rx, ry, blur_r, col, alpha):
    U = 4
    mask = Image.new("L", (1024, 1024), 0)
    ImageDraw.Draw(mask).ellipse([(cx - rx) * U, (cy - ry) * U, (cx + rx) * U, (cy + ry) * U], fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(blur_r * U))
    tint = Image.new("RGBA", (1024, 1024), tuple(col) + (0,))
    tint.putalpha(mask.point(lambda v: int(v * alpha)))
    return Image.alpha_composite(layer, tint)


def _skin_polish(im, name):
    """Angular manhwa cheek/jaw shading for the men, tired smile lines for Mrs. Park."""
    st = pf.STYLES.get(name)
    if not st:
        return im
    skin = tuple(int(c) for c in st["skin"])
    shade = tuple(int(c * 0.55) for c in skin)
    contour = st.get("contour", 0.12)
    layer = Image.new("RGBA", (1024, 1024), (0, 0, 0, 0))

    def mirrored(pts):
        return [(256.0 - x, y) for x, y in pts]

    if st.get("kind") == "m":
        s = min(1.35, contour / 0.18)
        cheek = [(70, 138), (92, 146), (90, 164), (70, 158)]
        jaw = [(82, 176), (98, 190), (90, 198), (78, 184)]
        for pts in (cheek, mirrored(cheek)):
            layer = _soft_poly(layer, pts, 7.0, shade, 0.11 * s)
        for pts in (jaw, mirrored(jaw)):
            layer = _soft_poly(layer, pts, 6.0, shade, 0.055 * s)
        layer = _soft_ellipse(layer, 128, 197, 11, 5, 4.0, shade, 0.05 * s)
    elif name == "mrs_park":
        for pts in ([(120, 157), (114, 166), (110, 176)], mirrored([(120, 157), (114, 166), (110, 176)])):
            layer = _soft_line(layer, pts, 3.2, 1.4, shade, 0.11)
    return Image.alpha_composite(im, layer)


def draw_extras(im1024, name):
    """PIL overlay for marks that pretty_faces doesn't model. Coordinates are in 256-space, x4 for 1024."""
    im1024 = _skin_polish(im1024, name)
    U = 4
    layer = Image.new("RGBA", (1024, 1024), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)

    def line(pts, fill, w):
        d.line([(x * U, y * U) for x, y in pts], fill=fill, width=int(round(w * U)), joint="curve")

    if name == "daniel":
        # bruise on the cheek (viewer-left side)
        br = Image.new("RGBA", (1024, 1024), (0, 0, 0, 0))
        bd = ImageDraw.Draw(br)
        def ell(cx, cy, rx, ry, col):
            bd.ellipse([(cx - rx) * U, (cy - ry) * U, (cx + rx) * U, (cy + ry) * U], fill=col)
        ell(89, 147, 8, 5.5, (120, 86, 140, 48))
        ell(92, 149, 4.5, 3, (82, 58, 110, 78))
        ell(86, 144, 5, 3, (172, 134, 150, 40))
        br = br.filter(ImageFilter.GaussianBlur(3.0 * U))
        layer = Image.alpha_composite(layer, br)
        d = ImageDraw.Draw(layer)
    elif name == "logan":
        # scar cutting through the character's left eyebrow (viewer-right)
        line([(154, 57), (169, 74)], (236, 190, 160, 210), 1.9)
        line([(155, 58), (168, 73)], (214, 150, 132, 150), 0.8)
    elif name == "zack":
        # small scar on the chin
        line([(144, 207), (154, 198)], (232, 182, 156, 200), 1.7)
        line([(145, 206), (153, 199)], (206, 140, 120, 130), 0.7)
    elif name == "jake":
        # small scar on the left cheek (viewer-right)
        line([(172, 147), (181, 158)], (230, 180, 156, 200), 1.7)
        line([(173, 148), (180, 157)], (204, 140, 122, 120), 0.7)
    elif name == "vasco":
        # small scar across the right brow (viewer-left) - subtle
        line([(108, 61), (96, 74)], (226, 176, 148, 170), 1.5)
    return Image.alpha_composite(im1024, layer)


def main():
    S = build_styles()
    for n, st in S.items():
        e = st["eye"]
        e["a"] = e["a"] * 1.06
        e["bu"] = e["bu"] * 1.07
        e["bl"] = e["bl"] * 1.07
        if isinstance(e.get("iris"), dict):
            e["iris"]["R"] = e["iris"]["R"] * 1.06
        st["brow"]["h0"] = st["brow"]["h0"] * 1.10
        st["contour"] = st.get("contour", 0.12) * 1.10
        pf.STYLES[n] = st
    os.makedirs(FC, exist_ok=True)
    os.makedirs(F, exist_ok=True)
    only = sys.argv[1:] or list(S)
    all_expr = bool(os.environ.get("ALL_EXPR"))
    for n in only:
        if all_expr:
            for expr in pf.EXPRESSIONS:
                if expr == "neutral":
                    continue
                im = pf.render_face(n, expr, 1024)
                im = draw_extras(im, n)
                im.save(os.path.join(F, n + "_" + expr + ".png"))
            print("expressions wrote", n)
        else:
            im = pf.render_face(n, "neutral", 1024)
            im = draw_extras(im, n)
            im.save(os.path.join(F, n + ".png"))
            im.resize((256, 256), Image.LANCZOS).save(os.path.join(FC, n + ".png"))
            print("face wrote", n)


if __name__ == "__main__":
    main()
