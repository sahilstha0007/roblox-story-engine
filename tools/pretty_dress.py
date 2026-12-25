#!/usr/bin/env python3
"""pretty_dress.py - add fabric shading, folds, highlights and trims to painted R6 outfits.

Works on assets/avatars_classic/<name>/body.png + avatar.json: rasterises every mesh triangle into the atlas
to recover part-local coordinates (x, y, z) and face orientation per texel. NOTE: in this atlas the UVs are
rotated (pixel x ~ local Y), so all geometry is written in body-local coordinates and works regardless.
The untouched original is kept in ~/archive-dress-2026-12-16/ and restored before every run.

Usage: python tools/pretty_dress.py prashna|mona|all
"""
import json
import os
import shutil
import sys

import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PARTS = ["Torso", "Left Arm", "Right Arm", "Left Leg", "Right Leg"]
BACKUP = os.path.expanduser("~/archive-dress-2026-12-16")


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def rasterize(av, W, H):
    part = np.full((H, W), -1, np.int8)
    X = np.zeros((H, W), np.float32); Y = np.zeros((H, W), np.float32); Z = np.zeros((H, W), np.float32)
    ORI = np.full((H, W), -1, np.int8)          # 0 front, 1 back, 2 side, 3 top/bottom
    for pi, pn in enumerate(PARTS):
        p = av["parts"].get(pn)
        if not p:
            continue
        V = np.array(p["verts"], float); UV = np.array(p["uvs"], float); F = p["faces"]
        P = UV * np.array([W, H])
        for f in F:
            v = V[f]; q = P[f]
            x0, y0 = q[0]; x1, y1 = q[1]; x2, y2 = q[2]
            area = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
            if abs(area) < 1e-9:
                continue
            xa, xb = max(int(np.floor(min(x0, x1, x2))) - 1, 0), min(int(np.ceil(max(x0, x1, x2))) + 1, W)
            ya, yb = max(int(np.floor(min(y0, y1, y2))) - 1, 0), min(int(np.ceil(max(y0, y1, y2))) + 1, H)
            if xb <= xa or yb <= ya:
                continue
            gx, gy = np.meshgrid(np.arange(xa, xb) + 0.5, np.arange(ya, yb) + 0.5)
            w1 = ((gx - x0) * (y2 - y0) - (x2 - x0) * (gy - y0)) / area
            w2 = ((x1 - x0) * (gy - y0) - (gx - x0) * (y1 - y0)) / area
            w0 = 1 - w1 - w2
            m = (w0 >= -0.02) & (w1 >= -0.02) & (w2 >= -0.02)
            if not m.any():
                continue
            pos = w0[m][:, None] * v[0] + w1[m][:, None] * v[1] + w2[m][:, None] * v[2]
            nrm = np.cross(v[1] - v[0], v[2] - v[0])
            ln = np.linalg.norm(nrm)
            if ln < 1e-9:
                continue
            nrm = nrm / ln
            if np.dot(nrm, v.mean(0)) < 0:
                nrm = -nrm
            if nrm[2] < -0.45: o = 0
            elif nrm[2] > 0.45: o = 1
            elif abs(nrm[0]) > 0.45: o = 2
            else: o = 3
            yy, xx = np.nonzero(m)
            part[yy + ya, xx + xa] = pi
            X[yy + ya, xx + xa] = pos[:, 0]; Y[yy + ya, xx + xa] = pos[:, 1]; Z[yy + ya, xx + xa] = pos[:, 2]
            ORI[yy + ya, xx + xa] = o
    return part, X, Y, Z, ORI


def blend(img, mask, col, alpha):
    a = (np.asarray(alpha, np.float32) * mask.astype(np.float32))[..., None]
    c = np.array(col, np.float32).reshape(1, 1, 3)
    img[:] = img * (1 - a) + c * a


def multiply(img, mask, factor):
    f = (1.0 + (factor - 1.0) * mask.astype(np.float32))[..., None]
    img[:] = np.clip(img * f, 0, 1)


def paint(name):
    d = os.path.join(ROOT, "assets", "avatars_classic", name)
    body_path = os.path.join(d, "body.png")
    os.makedirs(BACKUP, exist_ok=True)
    bk = os.path.join(BACKUP, f"{name}_body.png")
    if os.path.exists(bk):
        shutil.copy(bk, body_path)          # always start from the untouched original
    else:
        shutil.copy(body_path, bk)
    av = json.load(open(os.path.join(d, "avatar.json"), encoding="utf-8"))
    im = Image.open(body_path).convert("RGB")
    W, H = im.size
    img = np.asarray(im, np.float32) / 255.0
    orig = img.copy()
    part, X, Y, Z, ORI = rasterize(av, W, H)

    T = part == 0; A = (part == 1) | (part == 2); L = (part == 3) | (part == 4)
    front = ORI == 0; back = ORI == 1; side = ORI == 2

    # ---------------- geometry-based cloth regions (no colour guessing -> no speckles) ----------------
    vclip = np.clip((Y - 0.45) * 0.38, 0.0, 0.28)
    neck_skin = T & front & (Y > 0.45) & (np.abs(X) < vclip)
    T_cloth = T & (ORI != 3) & (~neck_skin)
    A_cloth = A & (ORI != 3) & (Y > 0.30)          # sleeve: top ~third of the arm (both outfits)
    L_cloth = L & (ORI != 3) & (Y > -0.90)         # long skirt, above the shoes
    tfront = T & front & T_cloth
    tback = T & back & T_cloth

    if name == "prashna":
        hl = np.array((104, 108, 134), np.float32) / 255.0
        spec = np.array((165, 171, 204), np.float32) / 255.0
        ivory = (0.95, 0.93, 0.88)
        ivory_sh = (0.66, 0.64, 0.60)

        # ---- torso: satin bodice ----
        for reg, xx in ((tfront, X), (tfront, X)):
            pass
        for reg, xx in ((tfront, X), (tback, -X)):
            sheen = np.exp(-((xx + 0.24) / 0.42) ** 2) * (0.50 + 0.50 * smoothstep(-0.8, 0.9, Y))
            edge = smoothstep(0.55, 1.0, np.abs(xx))
            bod = reg & (Y > -0.78)
            blend(img, bod, hl, 0.44 * sheen * (1 - 0.55 * edge))
            blend(img, bod, spec, 0.20 * np.exp(-((xx + 0.18) / 0.11) ** 2) * smoothstep(-0.1, 0.75, Y))
            multiply(img, bod, 1.0 - 0.34 * edge)
            fold = np.sin(11.0 * xx + 1.3 * np.sin(2.2 * Y))
            multiply(img, reg & (Y < -0.42) & (Y > -0.72), 1.0 + 0.15 * fold)
        # torso sides: soft vertical gradient shading
        multiply(img, T & side & T_cloth, 0.86)
        # ---- waist ribbon + bow (front) ----
        band = tfront & (Y > -0.872) & (Y < -0.728)
        blend(img, band, hl, 0.26)
        pipe = tfront & ((np.abs(Y + 0.872) < 0.020) | (np.abs(Y + 0.728) < 0.020))
        blend(img, pipe, ivory, 0.90)

        def blob(cx, cy, rx, ry, col=ivory, a=0.95):
            m = tfront & ((((X - cx) / rx) ** 2 + ((Y - cy) / ry) ** 2) <= 1.0)
            blend(img, m, col, a)
            return m

        for sx in (-1, 1):
            blob(sx * 0.22, -0.800, 0.15, 0.085, (0.92, 0.90, 0.85))
            blob(sx * 0.25, -0.800, 0.065, 0.040, (0.72, 0.70, 0.67), 0.55)
        blob(0.0, -0.800, 0.060, 0.070, (0.97, 0.955, 0.92))
        for sx in (-1, 1):
            tail = tfront & (Y < -0.855) & (Y > -0.99) & (np.abs(X - sx * (0.075 + 0.10 * (-0.855 - Y) / 0.135)) < 0.050)
            blend(img, tail, (0.91, 0.89, 0.84), 0.92)
        # ---- lace along the V neckline ----
        d_neck = np.abs(X) - vclip
        lace = tfront & (Y > 0.45) & (d_neck > 0.0) & (d_neck < 0.105)
        holes = np.abs(np.sin((X + 0.5) * 52.0) * np.sin(Y * 46.0)) < 0.16
        blend(img, lace & ~holes, ivory, 0.92)
        blend(img, lace & holes, ivory_sh, 0.55)
        blend(img, tfront & (Y > 0.45) & (np.abs(d_neck - 0.108) < 0.012), ivory_sh, 0.5)
        # back collar line
        blend(img, tback & (Y > 0.84) & (Y < 0.90) & (np.abs(X) < 0.5), ivory, 0.9)

        # ---- arms: puff sleeve shading + lace cuff ----
        for reg_arm in (part == 1, part == 2):
            cloth = reg_arm & A_cloth
            sel = cloth & front
            if not sel.any():
                continue
            ymin = 0.30; ymax = 1.0
            sheen = np.exp(-((X + 0.02) / 0.28) ** 2) * smoothstep(ymin, ymax, Y)
            blend(img, cloth & front, hl, 0.42 * sheen)
            multiply(img, cloth, 0.84 + 0.20 * smoothstep(ymin, ymax, Y))
            multiply(img, cloth & side, 0.86)
            cuff = cloth & (Y < ymin + 0.115)
            holes2 = np.abs(np.sin((Z + 0.5) * 56.0) * np.sin(Y * 60.0)) < 0.16
            blend(img, cuff & ~holes2, ivory, 0.93)
            blend(img, cuff & holes2, ivory_sh, 0.55)
            blend(img, cloth & (np.abs(Y - (ymin + 0.122)) < 0.012), ivory_sh, 0.6)

        # ---- legs: long skirt with vertical pleats + lace hem ----
        for leg in (part == 3, part == 4):
            regl = leg & L_cloth
            if not regl.any():
                continue
            ymin = -0.90; ymax = 1.0
            tt = np.clip((Y - ymin) / (ymax - ymin), 0, 1)        # 0 hem, 1 waist
            fold = np.cos((X + 0.5) * 3.0 * np.pi * 1.45 + 0.35 * np.sin(Y * 3.0))
            # pleats strongest in the lower half (tt small), softer at the hip
            w = 0.40 + 0.60 * (1 - tt)
            blend(img, regl, hl, 0.40 * np.clip(fold, 0, 1) * w)
            multiply(img, regl, 1.0 - 0.34 * np.clip(-fold, 0, 1) * w)
            # satin sheen streak down the front
            sh = np.exp(-((X + 0.06) / 0.15) ** 2) * (0.35 + 0.65 * (1 - tt))
            blend(img, regl & front, spec, 0.18 * sh)
            # box side shading
            multiply(img, regl, 1.0 - 0.30 * smoothstep(0.28, 0.5, np.abs(X)))
            # lace hem above the white flats
            hem = regl & (Y < ymin + 0.105)
            holes3 = np.abs(np.sin((X + 0.5) * 54.0) * np.sin(Y * 50.0)) < 0.16
            blend(img, hem & ~holes3, ivory, 0.93)
            blend(img, hem & holes3, ivory_sh, 0.55)
            blend(img, regl & (np.abs(Y - (ymin + 0.112)) < 0.012), ivory_sh, 0.6)

    elif name == "mona":
        hl = np.array((236, 106, 116), np.float32) / 255.0
        spec = np.array((255, 186, 180), np.float32) / 255.0
        gold_d = np.array((126, 90, 32), np.float32) / 255.0
        gold_l = np.array((255, 224, 132), np.float32) / 255.0
        gold_m = np.array((208, 168, 86), np.float32) / 255.0

        # ---- torso: satin bodice ----
        for reg, xx in ((tfront, X), (tback, -X)):
            sheen = np.exp(-((xx + 0.28) / 0.40) ** 2) * (0.50 + 0.50 * smoothstep(-0.8, 0.9, Y))
            edge = smoothstep(0.55, 1.0, np.abs(xx))
            bod = reg & (Y > -0.76)
            blend(img, bod, hl, 0.48 * sheen * (1 - 0.5 * edge))
            blend(img, bod, spec, 0.22 * np.exp(-((xx + 0.20) / 0.10) ** 2) * smoothstep(-0.1, 0.8, Y))
            multiply(img, bod, 1.0 - 0.30 * edge)
            fold = np.sin(11.0 * xx + 1.3 * np.sin(2.2 * Y))
            multiply(img, reg & (Y < -0.42) & (Y > -0.72), 1.0 + 0.12 * fold)
            multiply(img, bod, 1.0 - 0.16 * np.exp(-((Y + 0.20) / 0.09) ** 2) * (1 - edge))
        multiply(img, T & side & T_cloth, 0.84)
        # gold neck trim along the V + back collar
        d_neck = np.abs(X) - vclip
        gtrim = tfront & (Y > 0.45) & (d_neck > 0.0) & (d_neck < 0.085)
        blend(img, gtrim, gold_m, 0.95)
        blend(img, gtrim & (d_neck < 0.035), gold_l, 0.65)
        blend(img, gtrim & (d_neck > 0.060), gold_d, 0.6)
        blend(img, tback & (Y > 0.82) & (Y < 0.90) & (np.abs(X) < 0.5), gold_m, 0.9)
        # gold belt (all around) + metallic shading + centre buckle
        belt_f = tfront & (Y > -0.872) & (Y < -0.728)
        shiny = 0.50 + 0.50 * np.cos((X + 0.12) * 3.0) ** 2
        blend(img, belt_f, gold_m, 1.0)
        blend(img, belt_f, gold_l, 0.55 * shiny)
        blend(img, belt_f & ((np.abs(Y + 0.872) < 0.018) | (np.abs(Y + 0.728) < 0.018)), gold_d, 0.65)
        belt_other = T_cloth & (T & (back | side)) & (Y > -0.872) & (Y < -0.728)
        blend(img, belt_other, gold_m, 0.92)
        multiply(img, belt_other, 0.80)
        buck = belt_f & (np.abs(X) < 0.14) & (np.abs(Y + 0.800) < 0.088)
        b_in = (np.abs(X) < 0.105) & (np.abs(Y + 0.800) < 0.056)
        blend(img, buck, gold_d, 0.96)
        blend(img, buck & b_in, gold_l, 0.80)
        blend(img, buck & b_in & (np.abs(Y + 0.80) < 0.02), gold_d, 0.5)

        # ---- arms: satin sleeve + gold cuff lines ----
        for reg_arm in (part == 1, part == 2):
            cloth = reg_arm & A_cloth
            if not (cloth & front).any():
                continue
            ymin = 0.30; ymax = 1.0
            sheen = np.exp(-((X + 0.02) / 0.26) ** 2) * smoothstep(ymin, ymax, Y)
            blend(img, cloth & front, hl, 0.44 * sheen)
            multiply(img, cloth, 0.82 + 0.22 * smoothstep(ymin, ymax, Y))
            multiply(img, cloth & side, 0.84)
            cuff = cloth & (Y > ymin + 0.012) & (Y < ymin + 0.062)
            blend(img, cuff, gold_m, 0.92)
            blend(img, cuff & (Y < ymin + 0.034), gold_l, 0.55)
            blend(img, cloth & (Y > ymin + 0.078) & (Y < ymin + 0.094), gold_d, 0.5)

        # ---- legs: satin skirt + gold hem ----
        for leg in (part == 3, part == 4):
            regl = leg & L_cloth
            if not regl.any():
                continue
            ymin = -0.90; ymax = 1.0
            tt = np.clip((Y - ymin) / (ymax - ymin), 0, 1)
            fold = np.cos((X + 0.5) * 3.0 * np.pi * 1.45 + 0.35 * np.sin(Y * 3.0))
            w = 0.40 + 0.60 * (1 - tt)
            blend(img, regl, hl, 0.42 * np.clip(fold, 0, 1) * w)
            multiply(img, regl, 1.0 - 0.36 * np.clip(-fold, 0, 1) * w)
            sh = np.exp(-((X + 0.06) / 0.15) ** 2) * (0.35 + 0.65 * (1 - tt))
            blend(img, regl & front, spec, 0.20 * sh)
            multiply(img, regl, 1.0 - 0.32 * smoothstep(0.28, 0.5, np.abs(X)))
            hem = regl & (Y < ymin + 0.075) & (Y > ymin + 0.010)
            blend(img, hem, gold_m, 0.96)
            blend(img, hem & (Y < ymin + 0.040), gold_l, 0.55)
            blend(img, regl & (np.abs(Y - (ymin + 0.086)) < 0.012), gold_d, 0.55)

    else:
        raise SystemExit("unknown dress preset " + name)

    res = Image.fromarray((np.clip(img, 0, 1) * 255 + 0.5).astype(np.uint8), "RGB").convert("RGBA")
    res.save(body_path)
    changed = (np.abs(img - orig).max(-1) > 0.01).sum()
    skin_px = ((part == 0) & (ORI == 0) & (Y > 0.5)) | ((part >= 1) & (part <= 2) & (Y < 0.25))
    print(f"{name}: painted, changed texels = {changed}; atlas {W}x{H}")


if __name__ == "__main__":
    who = sys.argv[1] if len(sys.argv) > 1 else "all"
    names = ["prashna", "mona"] if who == "all" else [who]
    for nm in names:
        paint(nm)
