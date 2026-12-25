#!/usr/bin/env python3
"""Box-aware 3-zone R15 UV unwrapper, Korean Manhwa 1024x1024 face renderer, and inner garment textures."""
import os
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter


def hex2rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def _mix(a, b, t):
    return tuple(int(round(a[k] * (1.0 - t) + b[k] * t)) for k in range(len(a)))


def _unwrap_3col(part, wx_arr, wy_arr, wz_arr, x_max, y0, y1, z_max):
    """Split boundary vertices and unwrap faces into 3 non-overlapping UV columns:
    Col 1 [0.02..0.31] = Front (-Z), Col 2 [0.35..0.64] = Back (+Z), Col 3 [0.68..0.98] = Sides & Caps.
    """
    V = np.array(part["verts"], dtype=np.float64)
    N = np.array(part["normals"], dtype=np.float64)
    faces = part["faces"]

    new_verts, new_norms, new_uvs, new_faces = [], [], [], []
    cache = {}

    for f in faces:
        fn = N[f].mean(axis=0)
        if fn[2] <= -0.35:
            zone = 0
        elif fn[2] >= 0.35:
            zone = 1
        else:
            zone = 2

        nf = []
        for vi in f:
            key = (vi, zone)
            idx = cache.get(key)
            if idx is None:
                wx, wy, wz = wx_arr[vi], wy_arr[vi], wz_arr[vi]
                v = 0.96 - 0.92 * (wy - y0) / max(y1 - y0, 1e-4)
                if zone == 0:
                    u = 0.165 + 0.140 * np.clip(wx / max(x_max, 1e-4), -1.0, 1.0)
                elif zone == 1:
                    u = 0.495 - 0.140 * np.clip(wx / max(x_max, 1e-4), -1.0, 1.0)
                else:
                    u = 0.830 + 0.140 * np.clip(wz / max(z_max, 1e-4), -1.0, 1.0)
                idx = len(new_verts)
                cache[key] = idx
                new_verts.append(V[vi].tolist())
                new_norms.append(N[vi].tolist())
                new_uvs.append([round(float(u), 5), round(float(v), 5)])
            nf.append(idx)
        new_faces.append(nf)

    part["verts"] = new_verts
    part["normals"] = new_norms
    part["uvs"] = new_uvs
    part["faces"] = new_faces


def assign_planar_uvs(d):
    """Assign 3-zone (Front | Back | Side) box-aware UVs to torso, arms, hands, and legs."""
    parts = d["parts"]

    torso_parts = [parts[n] for n in ("LowerTorso", "UpperTorso")]
    ys = np.concatenate([np.array(p["verts"])[:, 1] + p["center"][1] for p in torso_parts])
    xs = np.concatenate([np.array(p["verts"])[:, 0] + p["center"][0] for p in torso_parts])
    zs = np.concatenate([np.array(p["verts"])[:, 2] + p["center"][2] for p in torso_parts])
    ty0, ty1 = float(ys.min()), float(ys.max())
    tx_max = max(float(np.abs(xs).max()), 1e-4)
    tz_max = max(float(np.abs(zs).max()), 1e-4)
    for p in torso_parts:
        V = np.array(p["verts"], dtype=np.float64)
        _unwrap_3col(p, V[:, 0] + p["center"][0], V[:, 1] + p["center"][1], V[:, 2] + p["center"][2],
                     tx_max, ty0, ty1, tz_max)
        p["texture"] = "limb_torso.png"

    for side in ("Left", "Right"):
        arm_parts = [parts[side + "UpperArm"], parts[side + "LowerArm"]]
        ays = np.concatenate([np.array(p["verts"])[:, 1] + p["center"][1] for p in arm_parts])
        ay0, ay1 = float(ays.min()), float(ays.max())
        for p in arm_parts:
            V = np.array(p["verts"], dtype=np.float64)
            ax_max = max(float(np.abs(V[:, 0]).max()), 1e-4)
            az_max = max(float(np.abs(V[:, 2]).max()), 1e-4)
            _unwrap_3col(p, V[:, 0], V[:, 1] + p["center"][1], V[:, 2], ax_max, ay0, ay1, az_max)
            p["texture"] = "limb_arms.png"

    for side in ("Left", "Right"):
        p = parts[side + "Hand"]
        V = np.array(p["verts"], dtype=np.float64)
        hx_max = max(float(np.abs(V[:, 0]).max()), 1e-4)
        hz_max = max(float(np.abs(V[:, 2]).max()), 1e-4)
        _unwrap_3col(p, V[:, 0], V[:, 1], V[:, 2], hx_max, float(V[:, 1].min()), float(V[:, 1].max()), hz_max)
        p["texture"] = "limb_hands.png"

    for side in ("Left", "Right"):
        leg_parts = [parts[side + "UpperLeg"], parts[side + "LowerLeg"]]
        lys = np.concatenate([np.array(p["verts"])[:, 1] + p["center"][1] for p in leg_parts])
        ly0, ly1 = float(lys.min()), float(lys.max())
        for p in leg_parts:
            V = np.array(p["verts"], dtype=np.float64)
            lx_max = max(float(np.abs(V[:, 0]).max()), 1e-4)
            lz_max = max(float(np.abs(V[:, 2]).max()), 1e-4)
            _unwrap_3col(p, V[:, 0], V[:, 1] + p["center"][1], V[:, 2], lx_max, ly0, ly1, lz_max)
            p["texture"] = "limb_legs.png"


def _draw_floral(draw, x0, y0, x1, y1, bg, colors, seed=1, count=48):
    rng = np.random.default_rng(seed)
    for _ in range(count):
        cx = int(rng.integers(x0 + 8, max(x0 + 9, x1 - 8)))
        cy = int(rng.integers(y0 + 8, max(y0 + 9, y1 - 8)))
        r = int(rng.integers(7, 15))
        col = colors[int(rng.integers(0, len(colors)))]
        for a in range(5):
            ang = a * 2 * math.pi / 5
            px = cx + int(math.cos(ang) * r * 0.65)
            py = cy + int(math.sin(ang) * r * 0.65)
            draw.ellipse((px - r // 2, py - r // 2, px + r // 2, py + r // 2), fill=col)
        draw.ellipse((cx - r // 3, cy - r // 3, cx + r // 3, cy + r // 3), fill=bg)


# ------------------------------------------------------------------
# Manhwa Facial Archetypes & 1024x1024 Korean Webtoon Face Renderer
# ------------------------------------------------------------------

EYE_ARCHETYPES = {
    "gun":        ("ui_black",      (236, 240, 248), (18, 18, 22)),
    "daniel_new": ("sharp_cold",    (48, 56, 78),    (20, 20, 26)),
    "james":      ("sharp_cold",    (78, 54, 72),    (48, 36, 44)),
    "johan":      ("sharp_cold",    (112, 74, 48),   (64, 44, 34)),
    "zack":       ("sharp_cold",    (42, 34, 32),    (18, 18, 22)),
    "goo":        ("sly_narrow",    (168, 122, 46),  (95, 72, 38)),
    "jake":       ("sly_narrow",    (52, 36, 30),    (26, 22, 24)),
    "vasco":      ("intense_heavy", (44, 34, 30),    (20, 18, 20)),
    "logan":      ("intense_heavy", (66, 48, 34),    (102, 78, 40)),
    "beom":       ("soft_warm",     (54, 42, 36),    (26, 24, 28)),
    "daniel":     ("soft_warm",     (60, 42, 32),    (24, 22, 26)),
    "mira":       ("soft_warm",     (110, 66, 42),   (56, 38, 30)),
    "prashna":    ("soft_warm",     (78, 48, 32),    (32, 22, 20)),
    "mrs_park":   ("soft_warm",     (68, 46, 36),    (46, 34, 28)),
    "soojin":     ("stylish_fem",   (72, 52, 46),    (22, 20, 24)),
    "hyeji":      ("stylish_fem",   (86, 56, 52),    (34, 24, 24)),
    "mae":        ("sly_narrow",    (54, 40, 30),    (26, 22, 20)),
}


def _draw_manhwa_eye(head, cx, ey, side, arch, iris_base, skin, expr):
    """Draw a layered high-detail Manhwa iris + sharp lash lines on RGBA image."""
    d = ImageDraw.Draw(head)
    is_fem = arch in ("stylish_fem",) or arch == "soft_warm"
    if expr == "blink":
        pts = [(cx - 66, ey + 6), (cx, ey + 22), (cx + 66, ey + 6)]
        d.line(pts, fill=(22, 18, 22, 255), width=16)
        if arch == "stylish_fem":
            d.line([(cx + side * 78, ey + 6), (cx + side * 102, ey - 8)], fill=(22, 18, 22, 255), width=10)
        return
    if expr == "happy":
        d.arc((cx - 66, ey - 26, cx + 66, ey + 28), start=192, end=348, fill=(22, 18, 22, 255), width=16)
        return

    # Eye box per archetype (narrow manhwa eyes: iris fills the eye height, little white sclera)
    if arch == "ui_black":
        ew, eh = 80, 36
    elif arch == "sharp_cold":
        ew, eh = 78, 34
    elif arch == "sly_narrow":
        ew, eh = 78, 30
    elif arch == "intense_heavy":
        ew, eh = 76, 32
    elif arch == "stylish_fem":
        ew, eh = 84, 40
    else:  # soft_warm
        ew, eh = 86, 42

    if expr == "shocked":
        eh = int(eh * 1.40)
        ew = int(ew * 1.06)

    # Sclera shape (sharpened slanted almond corners rather than generic oval)
    tilt = -8 * side if arch in ("sharp_cold", "sly_narrow", "ui_black", "intense_heavy", "stylish_fem") else 0
    outer_y = ey + tilt
    inner_y = ey - int(tilt * 0.4)
    sclera_poly = [
        (cx - side * ew, inner_y + 4),
        (cx - side * int(ew * 0.45), ey - eh),
        (cx + side * int(ew * 0.42), ey - eh + 2),
        (cx + side * ew, outer_y - 2),
        (cx + side * int(ew * 0.48), ey + eh - 2),
        (cx - side * int(ew * 0.48), ey + eh),
    ]
    sclera_fill = (16, 17, 22, 255) if arch == "ui_black" else (248, 248, 252, 255)
    d.polygon(sclera_poly, fill=sclera_fill)

    # Mask sclera interior cleanly so iris clips perfectly to eye contour
    eye_mask = Image.new("L", (1024, 1024), 0)
    ImageDraw.Draw(eye_mask).polygon(sclera_poly, fill=255)

    # Multi-layered Manhwa iris inside masked layer
    iris_layer = Image.new("RGBA", (1024, 1024), (0, 0, 0, 0))
    idraw = ImageDraw.Draw(iris_layer)
    ir = 30 if expr == "shocked" else (38 if arch in ("soft_warm", "stylish_fem") else 33)
    iy = ey + 2
    if arch == "ui_black":
        # Glowing white ring iris + dark crisp pinpoint core on pitch-black sclera
        idraw.ellipse((cx - ir, iy - ir, cx + ir, iy + ir), fill=(215, 222, 236, 255), outline=(255, 255, 255, 255), width=4)
        idraw.ellipse((cx - ir + 8, iy - ir + 8, cx + ir - 8, iy + ir - 8), fill=(248, 250, 255, 255))
        pr = 12 if expr == "shocked" else 16
        idraw.ellipse((cx - pr, iy - pr, cx + pr, iy + pr), fill=(24, 26, 32, 255))
    else:
        dark_rim = _mix(iris_base, (12, 10, 14), 0.65)
        light_cres = _mix(iris_base, (240, 228, 215), 0.48)
        idraw.ellipse((cx - ir, iy - ir, cx + ir, iy + ir), fill=dark_rim + (255,))
        idraw.ellipse((cx - ir + 5, iy - ir + 10, cx + ir - 5, iy + ir - 2), fill=iris_base + (255,))
        idraw.chord((cx - ir + 7, iy - 4, cx + ir - 7, iy + ir - 4), start=15, end=165, fill=light_cres + (235,))
        pr = 13 if expr == "shocked" else 16
        idraw.ellipse((cx - pr, iy - pr, cx + pr, iy + pr), fill=(16, 15, 20, 255))
    # Dual crisp white specular catchlights
    idraw.ellipse((cx - 22, iy - 22, cx - 4, iy - 4), fill=(255, 255, 255, 255))
    idraw.ellipse((cx + 11, iy + 8, cx + 21, iy + 18), fill=(255, 255, 255, 230))
    head.paste(iris_layer, (0, 0), Image.composite(iris_layer.split()[3], Image.new("L", (1024, 1024), 0), eye_mask))

    # Crisp upper lash line + subtle double-eyelid crease + lower rim
    d = ImageDraw.Draw(head)
    upper_pts = [
        (cx - side * (ew + 4), inner_y + 4),
        (cx - side * int(ew * 0.45), ey - eh - 2),
        (cx + side * int(ew * 0.45), ey - eh),
        (cx + side * (ew + (22 if arch == "stylish_fem" else 8)), outer_y - (10 if arch == "stylish_fem" else 4)),
    ]
    lash_w = 15 if arch in ("stylish_fem", "soft_warm", "ui_black") else 13
    d.line(upper_pts, fill=(18, 15, 20, 255), width=lash_w, joint="curve")
    # Delicate double-eyelid crease just above upper lash (clean under-eye, zero sunken bags)
    crease_col = _mix(skin, (95, 58, 50), 0.40) + (165,)
    d.line([(p[0], p[1] - 15) for p in upper_pts[:3]], fill=crease_col, width=5)
    d.line([(cx - side * int(ew * 0.42), ey + eh), (cx + side * int(ew * 0.55), ey + eh - 2)],
           fill=(36, 28, 30, 120), width=4)


def _draw_r15_face(name, skin, expr="neutral"):
    """Paint a 1024x1024 high-detail Korean Manhwa webtoon face onto limb_head*.png."""
    if expr == "shock":
        expr = "shocked"
    arch, iris_base, brow_col = EYE_ARCHETYPES.get(name, ("sharp_cold", (52, 42, 38), (32, 26, 26)))
    is_fem = name in ("mira", "hyeji", "soojin", "mrs_park", "prashna")

    head = Image.new("RGBA", (1024, 1024), skin + (255,))
    shade = Image.new("RGBA", (1024, 1024), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shade)

    # Light warm Webtoon cheek & under-lip tint (kept subtle so eyes read bright and crisp)
    warm_sh = _mix(skin, (135, 65, 52), 0.32)
    blush = (224, 126, 128, 75) if is_fem else (206, 122, 108, 32)
    sd.ellipse((215, 485, 390, 575), fill=blush)
    sd.ellipse((634, 485, 809, 575), fill=blush)
    sd.ellipse((456, 728, 568, 764), fill=warm_sh + (48,))
    shade = shade.filter(ImageFilter.GaussianBlur(24))
    head.alpha_composite(shade)

    # Eyebrows (clean sharp manhwa polygons)
    d = ImageDraw.Draw(head)
    thick_b = 28 if name == "vasco" else (16 if is_fem else 21)
    fierce = (expr == "angry") or (expr in ("neutral", "smirk", "blink", "talking_a", "talking_o") and name in ("gun", "zack", "vasco", "jake", "logan", "daniel_new", "hyeji", "mae"))
    for side, cx in ((-1, 345), (1, 679)):
        if expr == "shocked":
            pts = [(cx - 72 * side, 255), (cx, 218), (cx + 72 * side, 250)]
        elif expr == "sad":
            pts = [(cx - 70 * side, 268), (cx, 286), (cx + 68 * side, 316)]
        elif expr == "smirk" and side > 0:
            pts = [(cx - 70, 282), (cx + 8, 254), (cx + 74, 274)]
        elif fierce:
            pts = [(cx - 72 * side, 304), (cx + 10 * side, 282), (cx + 74 * side, 266)]
        else:
            pts = [(cx - 72 * side, 294), (cx, 274), (cx + 72 * side, 286)]
        d.line(pts, fill=brow_col + (245,), width=thick_b, joint="curve")

    # Eyes
    for side, cx in ((-1, 345), (1, 679)):
        _draw_manhwa_eye(head, cx, 402, side, arch, iris_base, skin, expr)

    # Crisp Manhwa nose bridge highlight + angled nostril shadow
    nose_sh = _mix(skin, (96, 48, 40), 0.45)
    d = ImageDraw.Draw(head)
    d.line([(506, 435), (506, 515)], fill=_mix(skin, (255, 245, 238), 0.35) + (155,), width=8)
    d.polygon([(505, 515), (528, 534), (502, 542)], fill=nose_sh + (185,))

    # Expressions: mouth
    lip_col = (196, 82, 100, 235) if is_fem else (152, 86, 78, 175)
    line_col = (44, 24, 28, 245)
    if expr == "shocked":
        d.ellipse((474, 646, 550, 730), fill=(96, 32, 42, 245), outline=line_col, width=6)
    elif expr == "talking_a":
        d.polygon([(442, 656), (582, 656), (558, 728), (466, 728)], fill=(104, 34, 44, 245), outline=line_col, width=5)
        d.rectangle((468, 660, 556, 678), fill=(248, 246, 242, 245))
    elif expr == "talking_o":
        d.ellipse((482, 655, 542, 720), fill=(96, 32, 42, 245), outline=line_col, width=6)
    elif expr == "happy":
        d.chord((428, 625, 596, 722), start=10, end=170, fill=(248, 246, 242, 245), outline=line_col, width=7)
    elif expr == "sad":
        d.arc((448, 668, 576, 730), start=195, end=345, fill=line_col, width=8)
    elif expr == "angry":
        d.polygon([(446, 672), (578, 672), (562, 704), (462, 704)], fill=(242, 240, 236, 245), outline=line_col, width=6)
    elif expr == "smirk" or (expr == "neutral" and name in ("goo", "logan", "mae")):
        d.line([(445, 678), (528, 675), (586, 656)], fill=line_col, width=9, joint="curve")
    elif is_fem:
        d.polygon([(444, 676), (492, 660), (512, 667), (532, 660), (580, 676), (546, 708), (478, 708)], fill=lip_col)
        d.line([(444, 676), (512, 682), (580, 676)], fill=(128, 42, 54, 225), width=6)
        d.ellipse((492, 688, 534, 700), fill=(255, 226, 232, 180))
    else:
        # Clean expressive anime line mouth
        d.line([(452, 676), (512, 672), (574, 676)], fill=line_col, width=8, joint="curve")
        d.line([(494, 700), (530, 700)], fill=warm_sh + (140,), width=4)

    # Persistent Lookism Character Details
    if name == "jake":
        # Signature diagonal nose-bridge / cheek scar
        d.line([(442, 466), (582, 514)], fill=(168, 96, 86, 235), width=11)
        d.line([(444, 470), (580, 517)], fill=(238, 198, 182, 140), width=4)
    elif name == "logan":
        # Scar slicing through left eyebrow
        d.line([(292, 236), (344, 326)], fill=(172, 96, 84, 235), width=9)
    elif name == "mae":
        # Shifty asymmetric brow lift (viewer-right brow higher) -- paired with sly_narrow eyes
        d.line([(612, 258), (700, 240), (762, 262)], fill=(26, 22, 20, 240), width=19, joint="curve")
        d.line([(300, 292), (345, 282), (392, 298)], fill=(26, 22, 20, 240), width=19, joint="curve")
    elif name == "daniel":
        # Early-story bruise on the left cheek (viewer-left), wide and soft so it reads as a bruise, not a spot
        d.ellipse((214, 504, 348, 612), fill=(128, 92, 140, 68))
        d.ellipse((238, 524, 322, 592), fill=(150, 104, 138, 52))
    elif name == "gun":
        # Diagonal scar through the left eyebrow (viewer-right)
        d.line([(650, 248), (718, 336)], fill=(172, 96, 84, 235), width=9)
        d.line([(654, 252), (714, 332)], fill=(238, 198, 182, 130), width=4)
    elif name == "zack":
        # Subtle chin nick / bandage mark
        d.line([(492, 755), (528, 766)], fill=(172, 102, 88, 190), width=6)

    return head


def paint_character(name, outdir, skin_hex, shoe_hex, r6dir=None):
    """Paint clean body/inner-garment textures (paired with 3D clothing shells) + Manhwa face sheet."""
    skin = hex2rgb(skin_hex)
    shoe = hex2rgb(shoe_hex)
    W, H = 1024, 512

    torso = Image.new("RGBA", (W, H), skin + (255,))
    arms = Image.new("RGBA", (W, H), skin + (255,))
    hands = Image.new("RGBA", (512, 256), skin + (255,))
    legs = Image.new("RGBA", (W, H), skin + (255,))
    td, ad, hd, ld = ImageDraw.Draw(torso), ImageDraw.Draw(arms), ImageDraw.Draw(hands), ImageDraw.Draw(legs)

    CHARCOAL = (24, 26, 33)
    DARK_SLACKS = (19, 21, 28)
    NAVY = (24, 34, 58)
    CRISP_WHITE = (244, 244, 241)
    OFF_WHITE = (232, 230, 225)
    BEIGE = (212, 188, 152)
    FLORAL_BG = (238, 224, 212)
    GOLD = (198, 152, 64)
    GOLD_DIM = (128, 96, 44)
    WAIST_Y = 368

    # Default trouser legs (uniform slacks + crisp seam + shoes cuff painted at bottom ankle)
    ld.rectangle((0, 0, W, H), fill=DARK_SLACKS)
    # Subtle inner cloth shadow fold down legs
    for fx in (110, 168, 505):
        ld.line([(fx, 20), (fx, 480)], fill=(12, 13, 18), width=4)

    # Torso & Arms per character (3D blazers/jackets/collars/ties/skirts layer on top cleanly!)
    if name == "daniel":
        td.rectangle((0, 0, W, WAIST_Y), fill=CRISP_WHITE)
        td.rectangle((0, WAIST_Y, W, H), fill=CHARCOAL)
        td.rectangle((0, WAIST_Y - 12, W, WAIST_Y + 6), fill=(26, 26, 32))
        ad.rectangle((0, 0, W, 245), fill=CRISP_WHITE)
        # Scraped knuckles on the hand texture (short reddish dashes, knuckle band)
        for kx in (70, 130, 190, 320, 380):
            hd.line([(kx, 108), (kx + 22, 118)], fill=(172, 96, 84), width=5)

    elif name in ("daniel_new", "james", "jake", "beom"):
        # White dress shirt under suit/blazer/hoodie shells (James = current-era black suit, white shirt)
        shirt = CRISP_WHITE
        td.rectangle((0, 0, W, WAIST_Y), fill=shirt)
        td.rectangle((0, WAIST_Y, W, H), fill=DARK_SLACKS)
        td.rectangle((0, WAIST_Y - 10, W, WAIST_Y + 8), fill=(14, 15, 20))
        td.rectangle((158, WAIST_Y - 12, 180, WAIST_Y + 10), fill=(180, 182, 188))  # silver belt buckle
        if name == "jake":
            # Black hoodie jacket over white tee + embroidered chest emblem (centre-front band)
            td.ellipse((150, 82, 190, 132), outline=(198, 152, 64), width=6)
            td.rectangle((158, 100, 182, 114), fill=(198, 152, 64))
            ad.rectangle((0, 0, W, 445), fill=CHARCOAL)
            ad.rectangle((0, 420, W, 445), fill=(32, 34, 42))
        elif name == "beom":
            # J High blazer with rolled sleeves: navy sleeves to forearm, white shirt cuff band
            ad.rectangle((0, 0, W, 330), fill=(27, 32, 52))
            ad.rectangle((0, 318, W, 352), fill=CRISP_WHITE)
        else:
            # Long blazer sleeves cover arms cleanly; hands/wrists stay skin
            ad.rectangle((0, 0, W, 455), fill=CHARCOAL)
            ad.rectangle((0, 430, W, 458), fill=shirt)

    elif name == "logan":
        # Untucked white shirt, open collar, rolled sleeves (white upper arm + skin forearm) + belt chain
        td.rectangle((0, 0, W, WAIST_Y + 28), fill=OFF_WHITE)
        td.rectangle((0, WAIST_Y + 28, W, H), fill=CHARCOAL)
        td.line([(168, 25), (168, WAIST_Y + 26)], fill=(208, 205, 198), width=4)
        # Belt chain hint on hip
        td.arc((75, WAIST_Y - 25, 195, WAIST_Y + 55), start=0, end=180, fill=(195, 198, 205), width=6)
        ad.rectangle((0, 0, W, 245), fill=OFF_WHITE)
        ad.rectangle((0, 245, W, 272), fill=(214, 210, 200))  # rolled cuff band

    elif name == "zack":
        # White tee + open athletic track/varsity 3D jacket + crisp taped knuckles ONLY on hands!
        td.rectangle((0, 0, W, WAIST_Y), fill=CRISP_WHITE)
        td.rectangle((0, WAIST_Y, W, H), fill=DARK_SLACKS)
        ad.rectangle((0, 0, W, 430), fill=CRISP_WHITE)
        # Trackpants side stripes on the leg texture
        ld.line([(118, 0), (118, H)], fill=(232, 230, 225), width=7)
        ld.line([(514, 0), (514, H)], fill=(232, 230, 225), width=7)
        # Taped boxer knuckles cleanly across palm/knuckles ONLY (no messy wrist cuffs)
        hd.rectangle((0, 88, 512, 178), fill=(242, 240, 234), outline=(196, 192, 184), width=2)

    elif name == "vasco":
        # Open dark jacket over fitted dark tee + forearm tattoo bands on exposed forearm
        td.rectangle((0, 0, W, WAIST_Y + 15), fill=(28, 30, 38))
        td.rectangle((0, WAIST_Y + 15, W, H), fill=DARK_SLACKS)
        td.polygon([(125, 0), (215, 0), (170, 115)], fill=skin)
        td.rectangle((156, WAIST_Y + 4, 182, WAIST_Y + 22), fill=(195, 198, 205))  # belt buckle
        ad.rectangle((0, 0, W, 315), fill=(36, 40, 52))
        for ty in (340, 385, 420):
            ad.rectangle((65, ty, 265, ty + 14), fill=(52, 58, 72))
        hd.line([(65, 118), (205, 138)], fill=(172, 114, 92), width=6)

    elif name == "mrs_park":
        # Beige cardigan over a simple cream blouse, apron panel, long dark skirt
        td.rectangle((0, 0, W, H), fill=BEIGE)
        td.rectangle((108, 20, 230, H), fill=(244, 241, 236))
        td.rectangle((112, 245, 226, H), fill=(238, 234, 226), outline=(205, 198, 186), width=3)
        ad.rectangle((0, 0, W, 460), fill=BEIGE)
        ld.rectangle((0, 0, W, H), fill=(38, 34, 40))

    elif name == "mae":
        # Slim boy: white school shirt (short sleeves) + dark trousers (default legs stay dark slacks)
        td.rectangle((0, 0, W, WAIST_Y), fill=CRISP_WHITE)
        td.rectangle((0, WAIST_Y, W, H), fill=DARK_SLACKS)
        td.rectangle((158, WAIST_Y - 12, 180, WAIST_Y + 10), fill=(180, 182, 188))
        td.line([(169, 45), (169, WAIST_Y)], fill=(208, 205, 198), width=4)
        ad.rectangle((0, 0, W, 245), fill=CRISP_WHITE)

    elif name in ("mira", "hyeji", "soojin"):
        # Clean white J High blouse (+ sweater vest contrast on Hyeji/Soojin for visual variety!)
        if name == "hyeji":
            td.rectangle((0, 0, W, WAIST_Y), fill=(44, 50, 72))  # navy sweater vest over white blouse
            td.polygon([(125, 0), (215, 0), (170, 120)], fill=CRISP_WHITE)
        else:
            td.rectangle((0, 0, W, WAIST_Y), fill=CRISP_WHITE)
        td.rectangle((0, WAIST_Y, W, H), fill=NAVY)
        if name in ("mira", "soojin"):
            ad.rectangle((0, 0, W, 450), fill=CRISP_WHITE)
        else:
            ad.rectangle((0, 0, W, 240), fill=CRISP_WHITE)
        # Bare legs under 3D pleated skirt + crisp white school socks
        ld.rectangle((0, 0, W, H), fill=skin)
        ld.rectangle((0, 0, W, 115), fill=NAVY)  # safety shorts color high on upper leg
        ld.rectangle((0, 395, W, H), fill=CRISP_WHITE)

    elif name == "johan":
        # Pale grey untucked button-up (shirt runs below the waistband) + black trousers
        GREY_SHIRT = (207, 207, 210)
        td.rectangle((0, 0, W, WAIST_Y + 36), fill=GREY_SHIRT)
        td.rectangle((0, WAIST_Y + 36, W, H), fill=DARK_SLACKS)
        td.line([(169, 45), (169, WAIST_Y + 34)], fill=(178, 178, 182), width=3)
        ad.rectangle((0, 0, W, 460), fill=GREY_SHIRT)

    elif name == "gun":
        # Open black jacket showing bare chest: skin centre-front strip with pec/ab lines + faint scars
        td.rectangle((0, 0, W, WAIST_Y), fill=(238, 236, 232))
        td.rectangle((138, 0, 202, WAIST_Y), fill=skin)
        td.line([(170, 118), (170, WAIST_Y)], fill=_mix(skin, (120, 70, 58), 0.45), width=5)  # centre line
        for ay in (150, 212, 274, 330):
            td.line([(146, ay), (194, ay)], fill=_mix(skin, (120, 70, 58), 0.45), width=5)  # ab/pec separations
        td.line([(146, 96), (194, 100)], fill=_mix(skin, (120, 70, 58), 0.40), width=5)  # pec line
        # Faint chest scars (cross on left pec + horizontal)
        td.line([(186, 58), (208, 82)], fill=(172, 96, 84), width=4)
        td.line([(208, 58), (186, 82)], fill=(172, 96, 84), width=4)
        td.line([(150, 104), (196, 112)], fill=(172, 96, 84), width=4)
        td.rectangle((0, WAIST_Y, W, H), fill=(16, 17, 22))
        td.rectangle((158, WAIST_Y - 10, 180, WAIST_Y + 8), fill=(195, 198, 205))
        ad.rectangle((0, 0, W, 445), fill=(34, 38, 50))

    elif name == "goo":
        bg = (26, 22, 22)
        td.rectangle((0, 0, W, WAIST_Y), fill=bg)
        _draw_floral(td, 0, 0, W, WAIST_Y, bg, [GOLD, GOLD_DIM, (228, 188, 96)], seed=42, count=80)
        td.rectangle((0, WAIST_Y, W, H), fill=DARK_SLACKS)
        ad.rectangle((0, 0, W, 450), fill=bg)
        _draw_floral(ad, 0, 0, W, 450, bg, [GOLD, GOLD_DIM, (228, 188, 96)], seed=43, count=85)
        # Tattoo-like cuff bands at the sleeve ends (dark band + gold dashes)
        ad.rectangle((0, 402, W, 450), fill=(18, 16, 16))
        for cx0 in range(24, W, 64):
            ad.rectangle((cx0, 418, cx0 + 26, 434), fill=GOLD)

    torso.save(os.path.join(outdir, "limb_torso.png"))
    arms.save(os.path.join(outdir, "limb_arms.png"))
    hands.save(os.path.join(outdir, "limb_hands.png"))
    legs.save(os.path.join(outdir, "limb_legs.png"))

    sh = Image.new("RGBA", (256, 256), shoe + (255,))
    ImageDraw.Draw(sh).rectangle((0, 195, 256, 256), fill=(242, 240, 235))
    sh.save(os.path.join(outdir, "limb_shoes.png"))
    Image.new("RGBA", (256, 256), skin + (255,)).save(os.path.join(outdir, "limb_skin.png"))

    _draw_r15_face(name, skin, "neutral").save(os.path.join(outdir, "limb_head.png"))
    for expr in ("blink", "happy", "smirk", "angry", "shocked", "sad", "talking_a", "talking_o"):
        _draw_r15_face(name, skin, expr).save(os.path.join(outdir, f"limb_head_{expr}.png"))


def polish_prashna_faces_and_shells():
    """Upgrade prashna_r15's expression pack to crisp Manhwa detail while preserving her exact dress & hair."""
    outdir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "avatars_r15", "prashna_r15")
    if not os.path.isdir(outdir):
        return
    skin = hex2rgb("#D6A47F")
    _draw_r15_face("prashna", skin, "neutral").save(os.path.join(outdir, "limb_head.png"))
    for expr in ("blink", "happy", "smirk", "angry", "shocked", "sad", "talking_a", "talking_o"):
        _draw_r15_face("prashna", skin, expr).save(os.path.join(outdir, f"limb_head_{expr}.png"))
    # Add 3D folded white dress collar + sneaker cuffs onto Prashna's avatar.json if missing
    import json
    import r15_clothes
    ajp = os.path.join(outdir, "avatar.json")
    d = json.load(open(ajp))
    keep_accs = [a for a in d.get("accessories", []) if not any(k in a.get("name", "") for k in ("collar", "shoe_welt"))]
    extra = r15_clothes.build_garments(
        d["parts"],
        {"collar": True, "collar_color": "#F4F2EE", "shoes_3d": True, "sole_color": "#EAE8E2"},
        "prashna",
    )
    d["accessories"] = keep_accs + extra
    # Eliminate chest V-neck skin bleed on UpperLeg by giving UpperLeg a dedicated clean dress texture
    dress_src = os.path.join(outdir, "limb_dress.png")
    if os.path.exists(dress_src):
        darr = np.array(Image.open(dress_src).convert("RGBA"))
        # Mask out warm tan V-neck skin pixels on leg copy while preserving white polka dots (low R-B diff)
        skin_mask = (darr[..., 0] > 120) & ((darr[..., 0].astype(np.int16) - darr[..., 2].astype(np.int16)) > 35)
        darr[skin_mask, :3] = (26, 26, 32)
        Image.fromarray(darr, "RGBA").save(os.path.join(outdir, "limb_dress_legs.png"))
        for lpn in ("LeftUpperLeg", "RightUpperLeg", "LowerTorso"):
            if lpn == "LowerTorso":
                continue
            if lpn in d["parts"]:
                d["parts"][lpn]["texture"] = "limb_dress_legs.png"
    json.dump(d, open(ajp, "w"))
    print("POLISHED prashna_r15 Manhwa faces, clean UpperLeg dress & 3D collar/shoe welt")
