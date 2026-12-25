"""Side-by-side strip: a reference clip (top) against our render (bottom), time-aligned.

    python bounce/tools/compare.py <ref id> <ref start frame> <ref end frame> <our frames dir> <our start frame>
           <out.jpg> [--our-fps 30] [--step 1]

Reference frames are 30 fps (bounce/reference/<id>/f30). Our frames are sampled at the same times (nearest frame),
so a move that takes 6 reference frames should take the same span below. Up to 30 columns per row block.
"""
import argparse
import os

import cv2
import numpy as np

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def tile(path, w, label):
    im = cv2.imread(path) if path and os.path.exists(path) else None
    if im is None:
        im = np.zeros((int(w * 16 / 9), w, 3), np.uint8)
    im = cv2.resize(im, (w, int(w * im.shape[0] / im.shape[1])), interpolation=cv2.INTER_AREA)
    bar = np.zeros((13, w, 3), np.uint8)
    cv2.putText(bar, label, (2, 10), cv2.FONT_HERSHEY_PLAIN, 0.75, (80, 255, 255), 1)
    return np.vstack([bar, im])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ref")
    ap.add_argument("a", type=int)
    ap.add_argument("b", type=int)
    ap.add_argument("ours")
    ap.add_argument("start", type=int)
    ap.add_argument("out")
    ap.add_argument("--our-fps", type=float, default=30)
    ap.add_argument("--step", type=int, default=1)
    ap.add_argument("--w", type=int, default=120)
    ap.add_argument("--cols", type=int, default=12)
    a = ap.parse_args()
    refd = os.path.join(B, "reference", a.ref, "f30")
    pairs = []
    for i, f in enumerate(range(a.a, a.b + 1, a.step)):
        t = (f - a.a) / 30.0
        of = a.start + int(round(t * a.our_fps))
        top = tile(os.path.join(refd, "%04d.jpg" % f), a.w, "ref %d" % f)
        bot = tile(os.path.join(a.ours, "%04d.png" % of), a.w, "ours %d" % of)
        h = max(top.shape[0], bot.shape[0])
        pairs.append(np.vstack([top, np.zeros((2, a.w, 3), np.uint8), cv2.resize(bot, (a.w, top.shape[0]))]))
    rows = []
    for i in range(0, len(pairs), a.cols):
        r = pairs[i:i + a.cols]
        while len(r) < a.cols:
            r.append(np.zeros_like(pairs[0]))
        rows.append(np.hstack(r))
        rows.append(np.full((6, rows[-1].shape[1], 3), 255, np.uint8))
    cv2.imwrite(a.out, np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 88])
    print("wrote", a.out)


if __name__ == "__main__":
    main()
