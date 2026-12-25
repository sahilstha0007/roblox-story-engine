"""Rendered-frame QC (runs after `make_video.py preview`): finds frames where the camera shows nothing, e.g. it sits
inside a wall, counter or body (sp #40 was a solid teal frame) or a shot is aimed at empty floor. Set geometry is
invisible to the plan checks, so this looks at the pixels. usage: python frame_qc.py <clip dir>"""
import os
import sys

from PIL import Image, ImageStat


def scan(clip, step=6, fps=24):
    fd = os.path.join(clip, "frames")
    files = sorted(os.listdir(fd))
    bad = []
    for i in range(0, len(files), step):
        im = Image.open(os.path.join(fd, files[i])).convert("L").resize((54, 96))
        top = im.crop((0, 0, 54, 70))                  # above the caption band
        sd = ImageStat.Stat(top).stddev[0]
        if sd < 9.0:
            bad.append((i / fps, sd))
    runs = []
    for t, sd in bad:
        if runs and t - runs[-1][1] <= step / fps + 0.01:
            runs[-1][1] = t
        else:
            runs.append([t, t])
    return runs


if __name__ == "__main__":
    runs = scan(sys.argv[1])
    for a, b in runs:
        print("FRAME %.1f-%.1fs: almost a single flat colour (camera inside something, or aimed at nothing)" % (a, b))
    print(len(runs), "empty-frame problem(s)")
