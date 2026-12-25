#!/usr/bin/env python3
"""Built-only edits for the Lookism cast: hair texture recolours + Remy fringe lift + per-character hair volume.
Run after build_avatar.build(): .venv/bin/python lookism_cast_paint.py [names...]
Body/outfit painting lives in lookism_cast_detail.py (runs after this).
Order: build -> paint (lift -> shape -> recolour) -> detail -> proportions.
"""
import json, os, sys
import numpy as np
from PIL import Image
from PIL.PngImagePlugin import PngInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUILT = os.path.join(ROOT, "assets", "avatars_classic")

REMY = 139952763739095
BEN = 119537025570923
MESSY = 10376960504
KAI = 78195816190825
DOCTOR = 11111488248
MOM = 14770789212
PAL = 63690008
NORA = 10154313766
SAM = 5645317235

# name -> (accessory id, dark roots rgb, mid rgb, highlight rgb, gamma, specular strength)
# Three stops + a narrow specular band: roots stay dark, the body of the hair carries the hue, the light band
# catches the studio light. Without the mid stop the texture reads as a flat fill in the render.
HAIR = {
    "daniel": (REMY, (8, 8, 12), (36, 34, 44), (116, 110, 130), 1.0, 0.45),
    "daniel_new": (BEN, (8, 8, 12), (40, 42, 54), (118, 124, 146), 0.9, 0.5),
    "logan": (MESSY, (108, 74, 28), (206, 162, 78), (252, 232, 168), 0.85, 0.55),
    "mrs_park": (MOM, (24, 15, 9), (78, 50, 30), (160, 120, 82), 1.0, 0.35),
    "zack": (KAI, (8, 8, 12), (36, 38, 48), (112, 118, 136), 0.95, 0.5),
    "mira": (NORA, (26, 16, 11), (88, 56, 36), (178, 134, 96), 1.0, 0.45),
    "vasco": (KAI, (6, 8, 12), (30, 38, 54), (94, 114, 150), 0.95, 0.5),
    "hyeji": (NORA, (6, 6, 10), (32, 32, 42), (104, 100, 120), 0.95, 0.5),
    "mae": (SAM, (150, 122, 72), (216, 192, 130), (255, 246, 216), 0.85, 0.6),
    "soojin": (NORA, (8, 7, 11), (38, 34, 46), (118, 108, 136), 1.0, 0.45),
    "gun": (KAI, (5, 5, 9), (28, 28, 38), (96, 96, 116), 0.9, 0.5),
    "james": (PAL, (128, 100, 48), (206, 178, 112), (250, 240, 202), 0.85, 0.55),
    "johan": (REMY, (158, 80, 112), (236, 150, 180), (255, 214, 230), 0.85, 0.6),
    "jake": (REMY, (6, 6, 10), (34, 34, 44), (106, 106, 126), 0.9, 0.5),
    "beom": (REMY, (10, 9, 13), (42, 38, 48), (124, 116, 134), 0.95, 0.45),
    "goo": (REMY, (8, 8, 12), (38, 36, 46), (116, 110, 130), 0.95, 0.5),
}
HAIR_LIFT = ("daniel", "johan", "jake", "beom", "goo")   # these five actually wear the Remy mesh

# Per-character volume after the lift, applied to the built head accessory (head-local units, head is +-0.6).
# scale=(x, y, z) around the hair's bottom edge; top lifts the crown; sweep slides the crown sideways;
# back/front push the crown behind/ahead of the head; drop stretches the lower locks down (1.0 = unchanged);
# flare pushes those long locks out past the shoulders.  Non-Remy hair (james) has no lift to reset it, so the
# applied numbers are tagged on the accessory and skipped on a second run - a fresh build clears the tag.
HAIR_SHAPE = {
    "daniel": dict(scale=(1.06, 1.05, 1.03), top=0.06, sweep=0.05),                 # messy black fringe
    "johan": dict(scale=(1.02, 1.00, 1.02), drop=2.0, flare=1.10, back=0.10),       # long pink hair to the shoulders
    "jake": dict(scale=(1.03, 1.04, 1.05), top=0.05, back=0.04),                    # short, swept back
    "beom": dict(scale=(1.04, 1.02, 1.02), top=0.03),                               # soft fringe over the glasses
    "goo": dict(scale=(1.02, 1.03, 1.02), top=0.04, sweep=0.09),                    # asymmetric fringe
    "james": dict(scale=(1.02, 1.04, 1.06), top=0.03, sweep=0.08, back=0.08),       # swept-back pale blonde
}
SHAPE_TAG = "lookism_hair_v1"


def recolor_acc(path, dark, mid, light, gamma=1.0, spec=0.45):
    src = Image.open(path)
    key = "lookism_v2:%s|%s|%s|%s|%s" % (dark, mid, light, gamma, spec)
    if src.info.get("lookism_hair") == key:      # already painted in this build: the ramp is not idempotent
        return
    im = src.convert("RGBA")
    a = np.asarray(im, dtype=np.float32)
    rgb = a[..., :3]
    lum = rgb.mean(axis=2)
    alpha = a[..., 3] > 0
    if alpha.any():
        lo, hi = np.percentile(lum[alpha], [3, 97])
        if hi - lo < 1e-3:
            hi = lo + 1.0
        t = np.clip((lum - lo) / (hi - lo), 0, 1) ** gamma
    else:
        t = np.clip(lum / 255.0, 0, 1)
    d = np.array(dark, np.float32)
    m = np.array(mid, np.float32)
    l = np.array(light, np.float32)
    # dark roots -> mid body -> bright tips (two-stage mix keeps the ramp smooth)
    t1 = np.clip(t / 0.55, 0, 1)[..., None]
    t2 = np.clip((t - 0.55) / 0.45, 0, 1)[..., None]
    out = d + (m - d) * t1
    out = out + (l - out) * t2
    # narrow specular band near the bright end so the hair catches the key light instead of a flat fill
    band = np.exp(-((t - 0.82) ** 2) / (2 * 0.075 ** 2)) * spec
    out = out + (255.0 - out) * band[..., None]
    a[..., :3] = out
    info = PngInfo()
    info.add_text("lookism_hair", key)
    Image.fromarray(np.clip(a + 0.5, 0, 255).astype(np.uint8), "RGBA").save(path, pnginfo=info)


def lift_remy_hair(name):
    """Built-only edit from SAHIL.md: lift the Remy hair fringe so the eyes show (copy Sahil's edited mesh)."""
    src = os.path.join(BUILT, "sahil", "avatar.json")
    dst = os.path.join(BUILT, name, "avatar.json")
    sa = json.load(open(src))
    ha = next(a for a in sa["accessories"] if str(a["id"]) == str(REMY))
    da = json.load(open(dst))
    ok = False
    for i, a in enumerate(da.get("accessories", [])):
        if str(a["id"]) == str(REMY):
            da["accessories"][i] = json.loads(json.dumps(ha))
            ok = True
    if ok:
        json.dump(da, open(dst, "w"))
    print("lifted remy hair mesh:", name, ok)


def shape_hair(name):
    """Built-only volume edit: scale/lift/sweep the hair mesh around its own bottom edge."""
    cfg = HAIR_SHAPE[name]
    aid = HAIR[name][0]
    p = os.path.join(BUILT, name, "avatar.json")
    d = json.load(open(p))
    done = False
    for a in d.get("accessories", []):
        if str(a["id"]) != str(aid) or a.get("_lookism_hairshape") == SHAPE_TAG:
            continue
        V = np.array(a["verts"], dtype=np.float64)
        sx, sy, sz = cfg.get("scale", (1.0, 1.0, 1.0))
        ymin = V[:, 1].min()
        V[:, 0] *= sx
        V[:, 2] *= sz
        V[:, 1] = ymin + (V[:, 1] - ymin) * sy       # grow from the bottom edge, not the crown
        span = max(V[:, 1].max() - ymin, 1e-9)
        top = np.clip((V[:, 1] - ymin) / span, 0, 1) ** 1.5
        V[:, 1] += cfg.get("top", 0.0) * top
        V[:, 0] += cfg.get("sweep", 0.0) * top
        V[:, 2] += (cfg.get("back", 0.0) - cfg.get("front", 0.0)) * top
        drop = cfg.get("drop", 1.0)
        if drop > 1.0:
            # stretch only the side/back locks downward; leave the face-framing fringe alone.
            # The low locks all sit behind the head (z > 0), so pushing them a little further back
            # keeps the lengthened hair behind the shoulder line instead of poking through the chest.
            low = np.clip((0.12 - V[:, 1]) / max(0.12 - ymin, 1e-9), 0, 1)
            side = ((np.abs(V[:, 0]) > 0.30) | (V[:, 2] > 0.05)).astype(np.float64)
            k = low * side * (drop - 1.0)
            V[:, 1] -= k * np.maximum(0.12 - V[:, 1], 0.0)
            V[:, 1] = np.maximum(V[:, 1], ymin - 0.58)
            V[:, 0] *= 1.0 + (cfg.get("flare", 1.0) - 1.0) * low * side
            V[:, 2] += (0.10 + 0.16 * low) * side
        a["verts"] = np.round(V, 5).tolist()
        a["_lookism_hairshape"] = SHAPE_TAG
        done = True
    if done:
        json.dump(d, open(p, "w"))
    print("shaped hair:", name, done)


def run(name):
    if name in HAIR_LIFT:
        lift_remy_hair(name)
    if name in HAIR_SHAPE:
        shape_hair(name)
    if name in HAIR:
        aid, dark, mid, light, gamma, spec = HAIR[name]
        p = os.path.join(BUILT, name, "acc_%d.png" % aid)
        if os.path.exists(p):
            recolor_acc(p, dark, mid, light, gamma, spec)
            print("recoloured hair:", name, aid)
        else:
            print("MISSING hair texture:", name, p)
    print("painted", name)


if __name__ == "__main__":
    names = sys.argv[1:] or list(dict.fromkeys(list(HAIR_LIFT) + list(HAIR)))
    for n in names:
        run(n)
    print("PAINT_DONE")
