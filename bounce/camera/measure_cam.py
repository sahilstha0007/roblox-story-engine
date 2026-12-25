"""Measure our render's camera the way the reference was measured, and plot it against reference shots.

    python bounce/camera/measure_cam.py <out dir> [segments.json]     -> <out dir>/cam_compare.png + cam_compare.txt

Per frame "zoom %" = frame-to-frame image scale change from a RANSAC similarity fit of LK-tracked corners on
270x480 grey frames (identical to tools/frame_study.py, which made reference/<id>/frames.csv), plus roll and pan.
Also prints the exact subject-scale curve from bake.json (1 / (dist * tan(fov/2))): the 'ideal' line.
Segments: (name, our first frame, our last frame, ref id, ref first frame, [analyst numbers %/fr or None]).
The reference curve is frames.csv zoom (noisy where inliers < 80) unless analyst numbers are given.
"""
import csv
import json
import math
import os
import sys

import cv2
import numpy as np

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REF = os.path.join(B, "reference")
V1, V2, V3 = "0IlYrGYWQTM", "6Bl1NGISmJQ", "wQiOezOSMAM"

SEGMENTS = [
    # name, ours a, ours b, ref, ref a, analyst %/fr (first value = change INTO frame a+1)
    ("A push-in  vs V2 S1 f1-33", 1, 33, V2, 1, None),
    ("B shout    vs V3 S3 f66-102", 34, 70, V3, 66,
     [11.2, 7.7, 2.8, 0, 0, 0, 0, 0, -5.4, -2.6, -3.8, -3.1, 0, 10.0, 9.5, 3.4]),
    ("C ease-in+kick vs V3 S4-5 f103-130", 71, 98, V3, 103,
     [0, 0, 0, 0, 0, 0.1, 0.15, 0.29, 0.5, 1.3, 0.6, 1.6, 2.2, 3.0, 4.0, -12.2, -11.1, 3.0, 1.0, 1.7, 1.5, 1.4,
      1.65, 0.95, 0.34, 0.54, 0.37, 0.18]),
    ("D pull-drift+fly+orbit vs V2 f141-203", 99, 162, V2, 141, None),
    ("D punch    vs V3 S12 f314-323", 140, 152, V3, 313, [0.3, 0.85, 1.73, 2.31, 1.94, 1.61, 1.22, 0.90, 0.47,
                                                         0.14]),
    ("E whip+flat wide vs V2 f304-364", 155, 215, V2, 304, None),
]


def track(files, W=270, H=480):
    rows, prevg = [], None
    for f in files:
        g = cv2.cvtColor(cv2.resize(cv2.imread(f), (W, H), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY)
        z = r = tx = ty = 0.0
        n = 0
        if prevg is not None:
            p0 = cv2.goodFeaturesToTrack(prevg, 300, 0.01, 6)
            if p0 is not None and len(p0) > 12:
                p1, st, _ = cv2.calcOpticalFlowPyrLK(prevg, g, p0, None)
                a, b = p0[st == 1], p1[st == 1]
                if len(a) > 12:
                    M, inl = cv2.estimateAffinePartial2D(a, b, method=cv2.RANSAC, ransacReprojThreshold=2.0)
                    if M is not None:
                        z = (math.hypot(M[0, 0], M[1, 0]) - 1) * 100
                        r = math.degrees(math.atan2(M[1, 0], M[0, 0]))
                        tx, ty = float(M[0, 2]), float(M[1, 2])
                        n = int(inl.sum())
        rows.append(dict(zoom=z, roll=r, tx=tx, ty=ty, n=n))
        prevg = g
    return rows


def bake_scale(bake):
    out, prev = [], None
    for fr in json.load(open(bake))["frames"]:
        c = fr["cam"]
        d = math.dist(c["pos"], c["target"])
        s = 1 / (d * math.tan(math.radians(c["fov"]) / 2))
        out.append(dict(zoom=(s / prev - 1) * 100 if prev else 0.0, roll=c["roll"], fov=c["fov"], dist=d))
        prev = s
    return out


def plot(segs, path, W=900, h=170):
    img = np.full((h * len(segs) + 10, W, 3), 255, np.uint8)
    cols = dict(ref=(40, 40, 220), ours=(200, 120, 0), bake=(60, 170, 60))
    for k, (name, series) in enumerate(segs):
        y0 = k * h + 5
        allv = [v for s in series.values() for v in s if v is not None]
        lim = max(3.0, min(40.0, max(abs(v) for v in allv) if allv else 3))
        n = max(len(s) for s in series.values())
        sx = (W - 60) / max(1, n - 1)
        mid = y0 + h // 2
        cv2.line(img, (40, mid), (W - 10, mid), (180, 180, 180), 1)
        for i in range(n):
            cv2.line(img, (40 + int(i * sx), mid - 3), (40 + int(i * sx), mid + 3), (200, 200, 200), 1)
        cv2.putText(img, "%s  (+-%.0f %%/fr)" % (name, lim), (42, y0 + 14), cv2.FONT_HERSHEY_PLAIN, 1.0, (0, 0, 0), 1)
        for key, s in series.items():
            pts = [(40 + int(i * sx), int(mid - v / lim * (h / 2 - 20))) for i, v in enumerate(s) if v is not None]
            for a, b in zip(pts, pts[1:]):
                cv2.line(img, a, b, cols[key], 2 if key != "bake" else 1)
        cv2.putText(img, "red=ref  blue=ours(render)  green=ours(bake)", (W - 360, y0 + 14), cv2.FONT_HERSHEY_PLAIN,
                    0.9, (90, 90, 90), 1)
    cv2.imwrite(path, img)


def main():
    out = sys.argv[1]
    segs = SEGMENTS
    if len(sys.argv) > 2:
        segs = json.load(open(sys.argv[2]))
    files = sorted(f for f in os.listdir(os.path.join(out, "frames")) if f.endswith(".png"))
    files = [os.path.join(out, "frames", f) for f in files]
    ours = track(files)
    bake = bake_scale(os.path.join(out, "bake.json"))
    lines, plots = [], []
    for name, a, b, ref, ra, nums in segs:
        n = b - a + 1
        rr = list(csv.DictReader(open(os.path.join(REF, ref, "frames.csv"))))
        refz = [float(r["zoom"]) for r in rr[ra - 1:ra - 1 + n]]
        refz[0] = 0.0
        if nums:
            refz = [0.0] + list(nums) + [None] * max(0, n - 1 - len(nums))
            refz = refz[:n]
        oz = [r["zoom"] for r in ours[a - 1:b]]
        oz[0] = 0.0
        bz = [r["zoom"] for r in bake[a - 1:b]]
        bz[0] = 0.0
        plots.append((name, dict(ref=refz, ours=oz, bake=bz)))
        lines.append("## " + name)
        lines.append(" i  ourF   ref%   ours%  bake%  roll(bake) fov  inl")
        for i in range(n):
            rv = refz[i] if i < len(refz) else None
            lines.append("%2d %4d  %6s %6.2f %6.2f  %6.2f %5.1f %3d" % (
                i, a + i, "%.2f" % rv if rv is not None else "-", oz[i], bz[i], bake[a - 1 + i]["roll"],
                bake[a - 1 + i]["fov"], ours[a - 1 + i]["n"]))
    open(os.path.join(out, "cam_compare.txt"), "w").write("\n".join(lines))
    plot(plots, os.path.join(out, "cam_compare.png"))
    print("\n".join(lines))


if __name__ == "__main__":
    main()
