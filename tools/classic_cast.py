"""The opt-in "classic" look: the same cast in real catalog shirts and pants, with classic Roblox faces.

    python tools/classic_cast.py search        -> out/classic_clothes_<name>.jpg: the top catalog matches per character
    python tools/classic_cast.py build         -> avatars_classic/<name>.json + assets/avatars_classic/<name>/

Use it in a video with the header line `look: classic`. Without that line nothing changes: the default look
(clean painted outfits, drawn faces) stays exactly as the user chose it.
"""
import io
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from rbx import fetch, rbxm  # noqa: E402

# What to search for, from each character's current painted outfit (same colours, same kind of clothes)
WANT = {
    "red": ("red sweater", "blue jeans"),
    "nora": ("purple hoodie", "dark blue jeans"),
    "jax": ("blue jacket", "black pants"),
    "mia": ("yellow striped shirt", "blue shorts"),
    "theo": ("green hoodie", "blue jeans"),
    "zoe": ("pink sweater", "purple skirt"),
    "ben": ("orange t shirt", "grey shorts"),
    "mom": ("teal sweater", "black pants"),
    "dad": ("grey sweater", "dark jeans"),
    "teacher": ("white shirt tie", "dark grey pants"),
    "principal": ("black suit", "black suit pants"),
    "lunchlady": ("white chef shirt", "grey pants"),
    "mayor": ("purple suit", "purple suit pants"),
    "grandma": ("grandma cardigan", "long purple skirt"),
    "doctor": ("doctor lab coat", "plain black slacks"),
    "fogg": ("mailman uniform", "navy blue pants"),
    "doctor_suit": ("astronaut suit", "astronaut suit pants"),
    "dad_rain": ("yellow raincoat", "blue jeans"),
    "gary": ("old green sweater", "brown pants"),
    "pizza_guy": ("pizza delivery shirt", "black pants"),
    "santa": ("santa suit", "santa pants"),
    "pip": ("elf shirt green", "red pants"),
    "holly": ("elf dress red", "green skirt"),
    "mrsclaus": ("mrs claus dress", "red skirt"),
    "kai": ("yellow hoodie", "blue jeans"),
    "lily": ("light blue t shirt", "pink skirt"),
    "remy": ("orange hoodie", "dark jeans"),
    "tess": ("green sweater", "navy skirt"),
    "skye": ("pink crop top", "white skirt"),
    "rosa": ("blue sweater women", "black pants"),
    "milo": ("purple t shirt", "grey shorts"),
    "ivy": ("teal hoodie", "blue jeans"),
    "dex": ("red jacket", "black pants"),
}
PICKS = os.path.join(ROOT, "avatars_classic", "picks.json")      # {name: [shirt id, pants id]} chosen from the sheets


def search(keyword, sub, n=4):
    import time
    for attempt in range(6):                      # the catalogue rate-limits (HTTP 429): wait and retry
        try:
            return _search(keyword, sub, n)
        except urllib.error.HTTPError as e:
            if e.code != 429:
                raise
            time.sleep(20 * (attempt + 1))
    return []


def _search(keyword, sub, n=4):
    url = "https://catalog.roblox.com/v1/search/items/details?Category=3&Subcategory=%d&Keyword=%s&Limit=10" % (
        sub, urllib.parse.quote(keyword))
    d = json.load(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=30))
    return [(x["id"], x["name"]) for x in d.get("data", [])][:n]


def template(asset, key):
    root = rbxm.load(fetch.fetch(asset))[0]
    return Image.open(io.BytesIO(fetch.fetch(root.props[key]))).convert("RGBA")


def do_search():
    os.makedirs(os.path.join(ROOT, "out"), exist_ok=True)
    for name, (top, bottom) in WANT.items():
        rows = []
        for kind, kw, sub, key in (("shirt", top, 56, "ShirtTemplate"), ("pants", bottom, 57, "PantsTemplate")):
            for aid, title in search(kw, sub):
                try:
                    rows.append((kind, aid, title, template(aid, key)))
                except Exception as e:
                    print("  %s %s failed: %s" % (kind, aid, str(e)[:60]))
        sheet = Image.new("RGB", (300 * 4, 320 * 2), (200, 200, 200))
        d = ImageDraw.Draw(sheet)
        for kind_i, kind in enumerate(("shirt", "pants")):
            for i, (k, aid, title, im) in enumerate([r for r in rows if r[0] == kind]):
                x, y = i * 300, kind_i * 320
                sheet.paste(im.resize((290, 270)), (x + 5, y + 40), im.resize((290, 270)))
                d.text((x + 5, y + 5), "%s %d" % (kind, aid), fill="black")
                d.text((x + 5, y + 20), title[:40], fill="black")
        sheet.save(os.path.join(ROOT, "out", "classic_clothes_%s.jpg" % name))
        print(name, [(r[0], r[1]) for r in rows])


def do_build():
    import build_avatar
    picks = json.load(open(PICKS))
    os.makedirs(os.path.join(ROOT, "avatars_classic"), exist_ok=True)
    for name, (shirt, pants) in picks.items():
        spec = json.load(open(os.path.join(ROOT, "avatars", name + ".json")))
        spec.pop("outfit", None)
        spec["shirt"], spec["pants"] = shirt, pants
        spec["face"] = "assets/generated/faces_classic/neutral.png"
        path = os.path.join(ROOT, "avatars_classic", name + ".json")
        json.dump(spec, open(path, "w"), indent=2)
        build_avatar.build(path, out_root=os.path.join(ROOT, "assets", "avatars_classic"))


def do_auto():
    """python tools/classic_cast.py auto [names...]: pick the first catalogue shirt + pants that download for every
    WANT entry not yet in picks.json (or the names given), save the picks and build those avatars. No manual step."""
    import build_avatar
    picks = json.load(open(PICKS)) if os.path.exists(PICKS) else {}
    names = sys.argv[2:] or [n for n in WANT if n not in picks]
    for name in names:
        top, bottom = WANT[name]
        got = []
        for kw, sub_, key in ((top, 56, "ShirtTemplate"), (bottom, 57, "PantsTemplate")):
            for aid, title in search(kw, sub_, n=6):
                try:
                    template(aid, key)
                    got.append(aid)
                    break
                except Exception:
                    continue
        if len(got) == 2:
            picks[name] = got
            print(name, got, flush=True)
            json.dump(picks, open(PICKS, "w"), indent=2)
        else:
            print(name, "no usable clothing found", flush=True)
    json.dump(picks, open(PICKS, "w"), indent=2)
    os.makedirs(os.path.join(ROOT, "avatars_classic"), exist_ok=True)
    for name in names:
        if name not in picks:
            continue
        spec = json.load(open(os.path.join(ROOT, "avatars", name + ".json")))
        spec.pop("outfit", None)
        spec["shirt"], spec["pants"] = picks[name]
        spec["face"] = "assets/generated/faces_classic/neutral.png"
        path = os.path.join(ROOT, "avatars_classic", name + ".json")
        json.dump(spec, open(path, "w"), indent=2)
        build_avatar.build(path, out_root=os.path.join(ROOT, "assets", "avatars_classic"))


if __name__ == "__main__":
    {"search": do_search, "build": do_build, "auto": do_auto}[sys.argv[1]]()
