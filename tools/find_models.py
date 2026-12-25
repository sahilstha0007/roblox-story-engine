"""Search Roblox's free model library, convert the usable hits, and make one preview sheet.

    python tools/find_models.py "small house" "mailbox" "car"      -> out/models/search_sheet.jpg + printed table

For each keyword it takes the top results, converts each with rbx.model, and keeps the ones that are mostly real
geometry (few boxed unions). The sheet shows every kept model next to a character for scale, labelled with its id.
"""
import glob
import json
import os
import subprocess
import sys
import urllib.parse
import urllib.request


def _settings():
    """The project's settings.py (finds Blender on Windows, Mac and Linux)."""
    import importlib.util
    p = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "settings.py"))
    spec = importlib.util.spec_from_file_location("settings", p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from rbx import model  # noqa: E402



def get(url):
    try:
        return json.loads(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=30).read())
    except Exception:
        return {}


def main():
    per = 6
    kept = []
    for kw in sys.argv[1:]:
        d = get("https://apis.roblox.com/toolbox-service/v1/marketplace/10?limit=%d&keyword=%s" % (per + 4, urllib.parse.quote(kw)))
        n = 0
        for it in d.get("data", []):
            if n >= per:
                break
            try:
                out, meta = model.convert(it["id"])
            except Exception:
                continue
            s = meta["stats"]
            real = s["parts"] + s["wedges"] + s["meshes"]
            w, dd, h = meta["size_studs"]
            if real < 4 or s["unions"] > real * 0.25 or max(w, dd) > 220 or h > 90:
                continue
            kept.append((kw, meta))
            n += 1
    for kw, m in kept:
        s = m["stats"]
        print("%-16s %-16s %-26s %4.0f x %4.0f x %3.0f  parts %5d meshes %3d unions %3d" % (
            kw[:16], m["id"], str(m["name"])[:26].encode("ascii", "replace").decode(), *m["size_studs"],
            s["parts"] + s["wedges"], s["meshes"], s["unions"]))
    if not kept:
        return
    out = os.path.join(ROOT, "out", "models")
    blender = _settings().blender_exe()
    subprocess.run([blender, "-b", "--python", os.path.join(ROOT, "blender", "preview_models.py"), "--", out] +
                   [str(m["id"]) for _, m in kept], capture_output=True)
    from PIL import Image, ImageDraw
    cols = 6
    rows = (len(kept) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * 400, rows * 300), (20, 20, 20))
    d = ImageDraw.Draw(sheet)
    for i, (kw, m) in enumerate(kept):
        p = os.path.join(out, "model_%s.jpg" % m["id"])
        if os.path.exists(p):
            sheet.paste(Image.open(p).resize((400, 300)), ((i % cols) * 400, (i // cols) * 300))
        d.rectangle([(i % cols) * 400, (i // cols) * 300, (i % cols) * 400 + 200, (i // cols) * 300 + 14], fill=(0, 0, 0))
        d.text(((i % cols) * 400 + 4, (i // cols) * 300 + 2), "%s  %s" % (m["id"], kw), fill=(255, 255, 0))
    sheet.save(os.path.join(out, "search_sheet.jpg"), quality=85)
    print("wrote", os.path.join(out, "search_sheet.jpg"))


if __name__ == "__main__":
    main()
