#!/usr/bin/env python3
"""Contact sheet of every custom character face on its own skin tone, for visual review.

    python tools/face_sheet.py            -> out/faces_preview.png
"""
import os
import sys

from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import pretty_faces as pf  # noqa: E402

SKIN = {k: st["skin"] for k, st in pf.STYLES.items()}
TILE = 256


def main(chars=None, exprs=None, out=None):
    chars = chars or list(pf.STYLES)
    exprs = exprs or pf.EXPRESSIONS
    out = out or os.path.join(ROOT, "out", "faces_preview.png")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    sheet = Image.new("RGB", (TILE * len(exprs), TILE * len(chars) + 28), (245, 245, 245))
    d = ImageDraw.Draw(sheet)
    for i, ex in enumerate(exprs):
        d.text((i * TILE + 8, 8), ex, fill=(20, 20, 20))
    for r, nm in enumerate(chars):
        for i, ex in enumerate(exprs):
            fn = nm if ex == "neutral" else f"{nm}_{ex}"
            p = os.path.join(pf.FACES_DIR, fn + ".png")
            if not os.path.exists(p):
                continue
            im = Image.open(p).convert("RGBA")
            bg = Image.new("RGBA", im.size, SKIN[nm])
            bg.alpha_composite(im)
            tile = bg.convert("RGB").resize((TILE, TILE), Image.LANCZOS)
            sheet.paste(tile, (i * TILE, 28 + r * TILE))
            d.rectangle((i * TILE, 28 + r * TILE, (i + 1) * TILE - 1, 28 + (r + 1) * TILE - 1),
                        outline=(210, 210, 210))
    sheet.save(out)
    print("wrote", out)


if __name__ == "__main__":
    main(*(sys.argv[1:4]))
