"""Plot every animated channel of every actor (cv2, no matplotlib) so critics can see the easing shapes.
One row per channel that moves; x = time (1 px per 1/30 s * scale), labelled ticks every 10 frames.
Also `plot_ease(path)` draws all ease presets."""
import math
import os
import sys

import cv2
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "core"))
import anim  # noqa: E402
import ease as E  # noqa: E402

COLS = [(255, 120, 60), (60, 200, 255), (120, 255, 120), (255, 80, 200), (200, 200, 60), (180, 140, 255)]


def _row(vals, w, h, label, px):
    img = np.full((h, w, 3), 28, np.uint8)
    lo, hi = min(vals), max(vals)
    if hi - lo < 1e-6:
        hi = lo + 1
    pad = 6
    for i in range(0, len(vals), 10):
        x = 70 + i * px
        cv2.line(img, (x, 0), (x, h), (50, 50, 50), 1)
        if i % 30 == 0:
            cv2.putText(img, "%d" % i, (x + 2, h - 3), cv2.FONT_HERSHEY_PLAIN, 0.7, (120, 120, 120), 1)
    pts = [(70 + int(i * px), int(h - pad - (v - lo) / (hi - lo) * (h - 2 * pad))) for i, v in enumerate(vals)]
    for p in pts:
        cv2.circle(img, p, 1, (255, 255, 255), -1)
    cv2.polylines(img, [np.array(pts, np.int32)], False, (60, 200, 255), 1, cv2.LINE_AA)
    cv2.putText(img, label, (2, 14), cv2.FONT_HERSHEY_PLAIN, 0.8, (255, 255, 120), 1)
    cv2.putText(img, "%.1f..%.1f" % (lo, hi), (2, 28), cv2.FONT_HERSHEY_PLAIN, 0.7, (170, 170, 170), 1)
    return img


def plot(scene, path, fps=30, px=3):
    rows = []
    for a in scene.actors:
        ch = scene.channels(a, fps)
        for c, vals in ch.items():
            if max(vals) - min(vals) > 1e-3:
                rows.append(_row(vals, 70 + len(vals) * px + 10, 56, "%s %s" % (a.name, c), px))
    if rows:
        w = max(r.shape[1] for r in rows)
        rows = [np.hstack([r, np.full((r.shape[0], w - r.shape[1], 3), 28, np.uint8)]) for r in rows]
        cv2.imwrite(path, np.vstack(rows))


def plot_ease(path, n=60):
    rows = []
    for name in E.PRESETS:
        f = E.get(name)
        rows.append(_row([f(i / n) for i in range(n + 1)], 70 + (n + 1) * 5 + 10, 80, name, 5))
    cv2.imwrite(path, np.vstack(rows))


if __name__ == "__main__":
    plot_ease(sys.argv[1] if len(sys.argv) > 1 else "ease_presets.png")
