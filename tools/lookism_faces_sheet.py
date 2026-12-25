#!/usr/bin/env python3
"""Labeled 4x4 contact sheet of the Lookism cast faces, composited on each skin tone.

    .venv/bin/python tools/lookism_faces_sheet.py [out.png]
"""
import os
import sys

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import pretty_faces as pf  # noqa: E402
import lookism_cast_faces as lcf  # noqa: E402

for _n, _st in lcf.build_styles().items():
    pf.STYLES[_n] = _st

ORDER = [
    ("daniel", "Daniel (old body)"), ("daniel_new", "Daniel (new body)"),
    ("logan", "Logan"), ("mrs_park", "Mrs. Park"),
    ("zack", "Zack"), ("mira", "Mira"),
    ("vasco", "Vasco"), ("hyeji", "Hyeji"),
    ("mae", "Mae"), ("beom", "Beom"),
    ("soojin", "Soojin"), ("gun", "Gun"),
    ("james", "James"), ("johan", "Johan"),
    ("jake", "Jake"), ("goo", "Goo"),
]
CELL = 384
LABEL = 30
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"


def main(out=None):
    out = out or os.path.join(ROOT, "out", "lookism_faces_v2.png")
    font = ImageFont.truetype(FONT, 20)
    sheet = Image.new("RGB", (CELL * 4, (CELL + LABEL) * 4), (24, 22, 26))
    d = ImageDraw.Draw(sheet)
    for i, (nm, label) in enumerate(ORDER):
        r, c = divmod(i, 4)
        x, y = c * CELL, r * (CELL + LABEL)
        p = os.path.join(pf.FACES_DIR, nm + ".png")
        if not os.path.exists(p):
            continue
        skin = tuple(int(v) for v in pf.STYLES[nm]["skin"])
        bg = Image.new("RGBA", (1024, 1024), skin + (255,))
        bg.alpha_composite(Image.open(p).convert("RGBA"))
        tile = bg.convert("RGB").resize((CELL, CELL), Image.LANCZOS)
        sheet.paste(tile, (x, y))
        d.rectangle((x, y, x + CELL - 1, y + CELL + LABEL - 1), outline=(70, 66, 72))
        tw = d.textlength(label, font=font)
        d.text((x + (CELL - tw) / 2, y + CELL + 4), label, fill=(238, 236, 232), font=font)
    sheet.save(out)
    print("wrote", out)


if __name__ == "__main__":
    main(*(sys.argv[1:2]))
