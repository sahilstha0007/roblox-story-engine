#!/usr/bin/env python3
"""Bake per-character body proportions + sculpted silhouette into avatar.json (built-only edit, MUST run last).

The town-story renderer ignores the spec's `height` field (all R6 avatars come out the same size), so the
height / build / head-size differences are baked into the real mesh coordinates here:
  - taller/shorter: torso mesh shifts up by s, legs stretch from the floor to the new torso bottom, head moves up
  - wider/stockier: torso + legs scale in X, arms scale by a slightly smaller factor and stay flush
    (arm centres/pivots follow the torso edge so joints never gap)
  - deeper/chubbier: torso + arms + legs scale in Z
  - bigger head (shows the face better): head + hair/glasses accessories scale uniformly by k
  - sculpted silhouette: torso tapers (V-shape for the boys, slight A-line for the girls), arms taper from
    shoulder to wrist and lean in to stay flush with the tapered torso, legs taper from thigh to ankle
Feet stay at local y = -3 (floor). Order: build -> paint -> detail -> proportions.
NOTE: not idempotent - always rebuild from specs before running.
"""
import json, os, sys
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUILT = os.path.join(ROOT, "assets", "avatars_classic")
BASE_H = 5.1          # stock R6 total height in studs (floor 0 -> head top 5.1)

# h = actual height factor (0.88 shortest .. 1.16 tallest), w = torso width/build, d = depth,
# k = head scale; wa (arm width) is derived: slimmer than the torso on broad builds so arms read classy, not puffy.
# sh = (torso top x, torso bottom x, arm top x, arm bottom x, leg top x, leg bottom x) taper factors.
# Leg top tracks torso bottom (within ~0.02) so the pants stay flush under the torso instead of stepping out at the hip.
M_V = (1.10, 0.90, 1.08, 0.86, 0.90, 0.81)      # athletic V-shape (Zack): shoulders wide, waist tucked
M_BIG = (1.13, 0.87, 1.09, 0.84, 0.87, 0.78)    # broad V-shape (Logan, Jake): heavy upper body
M_SLIM = (1.07, 0.93, 1.06, 0.88, 0.93, 0.84)   # lean V-shape (James, Daniel new): elegant, not puffy
M_TOWER = (1.12, 0.83, 1.10, 0.84, 0.83, 0.77)  # Gun: widest shoulders, narrowest waist, long legs
M_HULK = (1.09, 0.97, 1.12, 0.90, 0.96, 0.88)   # Vasco: barrel chest, almost no waist tuck, thick legs
M_ROUND = (0.99, 1.07, 1.03, 0.97, 1.04, 0.95)  # Daniel original: pear-shaped, soft arms, thick thighs
F_GIRL = (0.98, 1.04, 1.02, 0.88, 1.04, 0.90)   # slight A-line
F_MOM = (1.00, 1.09, 1.02, 0.93, 1.07, 0.96)    # soft matronly, wide hips, soft arms

# Height story (total = 5.1 * h studs): Vasco 5.92 > Gun 5.86 > James 5.61 > Daniel new 5.56 >
# Jake 5.46 > Logan 5.41 > Zack 5.30 = Goo > Johan 5.25 > Beom 5.05 > Hyeji 4.95 > Soojin 4.84 >
# Mae 4.79 > Mrs Park 4.74 = Mira 4.74 > Daniel original 4.49. Daniel is the shortest AND the roundest (w 1.13,
# bottom-heavy M_ROUND); the tall pair lean out (k down, w ~1.0) so their heads read small on a long body.
CONF = {
    "daniel":     dict(h=0.88, w=1.13, d=1.16, k=1.10, sh=M_ROUND),
    "daniel_new": dict(h=1.09, w=1.02, d=0.99, k=1.07, sh=M_SLIM),
    "logan":      dict(h=1.06, w=1.17, d=1.14, k=1.06, sh=M_BIG),
    "mrs_park":   dict(h=0.93, w=1.17, d=1.21, k=1.07, sh=F_MOM),
    "zack":       dict(h=1.04, w=1.09, d=1.06, k=1.07, sh=M_V),
    "mira":       dict(h=0.93, w=0.97, d=0.98, k=1.10, sh=F_GIRL),
    "vasco":      dict(h=1.16, w=1.31, d=1.20, k=1.04, sh=M_HULK),
    "hyeji":      dict(h=0.97, w=0.93, d=0.94, k=1.10, sh=F_GIRL),
    "mae":        dict(h=0.94, w=0.96, d=0.96, k=1.10, sh=F_GIRL),
    "beom":       dict(h=0.99, w=0.99, d=0.99, k=1.09, sh=M_SLIM),
    "soojin":     dict(h=0.95, w=0.95, d=0.96, k=1.10, sh=F_GIRL),
    "gun":        dict(h=1.15, w=1.27, d=1.14, k=1.05, sh=M_TOWER),
    "james":      dict(h=1.10, w=1.00, d=0.97, k=1.07, sh=M_SLIM),
    "johan":      dict(h=1.03, w=0.96, d=0.96, k=1.09, sh=M_SLIM),
    "jake":       dict(h=1.07, w=1.19, d=1.12, k=1.06, sh=M_BIG),
    "goo":        dict(h=1.04, w=1.01, d=1.00, k=1.07, sh=M_SLIM),
}


def _t(V):
    ymin, ymax = V[:, 1].min(), V[:, 1].max()
    return (V[:, 1] - ymin) / max(ymax - ymin, 1e-9)


def apply(name):
    c = CONF[name]
    h, w, dep, k = c["h"], c["w"], c["d"], c["k"]
    ft, fb, at, ab, lt, lb = c["sh"]
    wa = 0.55 + 0.45 * w                     # arm cross-section: slimmer than the torso on broad builds
    p = os.path.join(BUILT, name, "avatar.json")
    d = json.load(open(p))
    # target total height = BASE_H * h = 4 + s + 1.1k  (legs 3 studs fixed floor->hip line base)
    s = BASE_H * h - 4.0 - 1.1 * k
    L = (2.0 + s) / 2.0                      # leg stretch (keeps feet on the floor at local y = -3)
    for pname, part in d["parts"].items():
        V = np.array(part["verts"], dtype=np.float64)
        if pname == "Torso":
            V[:, 0] *= w; V[:, 1] += s; V[:, 2] *= dep
            t = _t(V)
            fx = fb + (ft - fb) * t
            V[:, 0] *= fx
            V[:, 2] *= 1.0 + 0.55 * (fx - 1.0)          # chest deeper than waist, softer than the x taper
            # sloped shoulders: pull the outer top corners down toward the arm tops
            edge = np.clip(np.abs(V[:, 0]) / (w * ft), 0.0, 1.0)
            top = np.clip((t - 0.78) / 0.22, 0.0, 1.0)
            V[:, 1] -= 0.09 * top * edge ** 2
        elif pname == "Head":
            V *= k
            part["center"] = [0.0, 1.0 + s + 0.5 * k, 0.0]
            part["pivot"] = [0.0, 1.0 + s, 0.0]
        elif "Arm" in pname:
            cx = part["center"][0]
            sgn = 1.0 if cx >= 0 else -1.0
            V[:, 0] *= wa; V[:, 2] *= dep
            t = _t(V)
            aw = ab + (at - ab) * t
            V[:, 0] *= aw
            V[:, 2] *= 1.0 + 0.55 * (aw - 1.0)
            # torso half-width at the same height (torso local y = arm local y)
            ty = np.clip((V[:, 1] + 1.0) / 2.0, 0.0, 1.0)
            hw = w * (fb + (ft - fb) * ty)
            C1 = w * ft + 0.5 * wa * at                 # shoulder centre: inner edge flush with torso top
            Ct = hw + 0.5 * wa * aw                     # centre that keeps the inner edge flush at every height
            V[:, 0] += sgn * (Ct - C1)                  # lean the arm in with the torso taper
            part["center"] = [sgn * C1, part["center"][1] + s, 0.0]
            part["pivot"] = [sgn * w * ft, part["pivot"][1] + s, 0.0]
        elif "Leg" in pname:
            V[:, 0] *= w; V[:, 2] *= dep; V[:, 1] *= L
            t = _t(V)
            lw = lb + (lt - lb) * t
            V[:, 0] *= lw
            V[:, 2] *= 1.0 + 0.55 * (lw - 1.0)
            part["center"] = [part["center"][0] * w * lt, -3.0 + L * (part["center"][1] + 3.0), 0.0]
            part["pivot"] = [part["pivot"][0] * w * lt, -3.0 + L * (part["pivot"][1] + 3.0), 0.0]
        part["verts"] = np.round(V, 5).tolist()
    for a in d.get("accessories", []):
        if a.get("part") == "Head":
            a["verts"] = np.round(np.array(a["verts"], dtype=np.float64) * k, 5).tolist()
    json.dump(d, open(p, "w"))
    print(f"{name:11s} h={h:.2f} w={w:.2f} arm={wa:.2f} d={dep:.2f} k={k:.2f}  torso_shift s={s:+.3f}  leg_stretch L={L:.3f}  -> total {3 + 1 + s + 1.1 * k:.2f} studs")


if __name__ == "__main__":
    for n in (sys.argv[1:] or list(CONF)):
        apply(n)
    print("PROPORTIONS_DONE")
