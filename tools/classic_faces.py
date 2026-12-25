"""Download classic Roblox face images for the opt-in "classic" look and make a preview sheet.

    python tools/classic_faces.py            -> assets/generated/faces_classic/<expression>.png + out/classic_faces.jpg

Each expression the engine uses maps to a real classic face: Roblox's own catalog faces where one fits, and a
matching free "Classic Roblox ... Face" decal for the moods Roblox never sold as a classic face (sad, crying, angry).
"""
import io
import os
import sys

from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from rbx import fetch, rbxm  # noqa: E402

OUT = os.path.join(ROOT, "assets", "generated", "faces_classic")
# expression -> asset id (a Face, a Decal, or an Image) and where it comes from
FACES = {
    "neutral": (144075659, "Smile (Roblox)"),
    "happy": (101435325614321, "Super Super Happy style (free decal)"),
    "grin": (26424652, "Know-It-All Grin (Roblox)"),
    "talk": (7074786, "Check It (Roblox)"),
    "shock": (7317773, ":-o (Roblox)"),
    "worried": (96864824107406, "uneasy face (free decal)"),
    "sad": (13951417621, "Default face but sad (free decal)"),
    "smug": (7074764, "Chill (Roblox)"),
    "sus": (21635489, "Hmmm Face (Roblox)"),
    "angry": (7131857, "Not Amused (Roblox)"),
    "blank": (16342123746, "Default face, eyes only (free decal)"),
    "cry": (82389533714051, "Classic Roblox Crying Face (free decal)"),
}


def image_of(aid, depth=0):
    """Follow a Face/Decal asset to its texture image; return PIL image."""
    data = fetch.fetch(aid)
    try:
        return Image.open(io.BytesIO(data)).convert("RGBA")
    except Exception:
        pass
    if depth > 2:
        raise ValueError("no image in asset %s" % aid)
    for root in rbxm.load(data):
        for d in [root] + list(root.descendants()):
            if d.class_name in ("Decal", "Texture") and d.props.get("Texture"):
                return image_of(fetch.asset_id(d.props["Texture"]), depth + 1)
    raise ValueError("no decal in asset %s" % aid)


def main():
    os.makedirs(OUT, exist_ok=True)
    tiles = []
    for name, (aid, src) in FACES.items():
        try:
            im = image_of(aid)
        except Exception as e:
            print("%-8s %s FAILED: %s" % (name, aid, e))
            continue
        im = im.resize((256, 256), Image.LANCZOS)
        im.save(os.path.join(OUT, name + ".png"))
        print("%-8s %-16s %s" % (name, aid, src))
        tiles.append((name, src, im))
    sheet = Image.new("RGB", (220 * 6, 250 * ((len(tiles) + 5) // 6)), (245, 205, 176))
    d = ImageDraw.Draw(sheet)
    for i, (name, src, im) in enumerate(tiles):
        x, y = (i % 6) * 220, (i // 6) * 250
        sheet.paste(im.resize((200, 200)), (x + 10, y + 30), im.resize((200, 200)))
        d.text((x + 10, y + 6), name + ": " + src[:28], fill="black")
    sheet.save(os.path.join(ROOT, "out", "classic_faces.jpg"))
    print("wrote out/classic_faces.jpg")


if __name__ == "__main__":
    main()
