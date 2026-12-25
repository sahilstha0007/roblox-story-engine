"""Contact sheet of converted Roblox models (to pick set dressing).

    python bounce/tools/model_preview.py out.png <model_id> [<model_id> ...]

Runs Blender in the background: each model alone, framed 3/4 from the front, EEVEE, 320x320 tiles with the
name and size (studs) under it.
"""
import glob, json, os, subprocess, sys


def _settings():
    """The project's settings.py (finds Blender on Windows, Mac and Linux)."""
    import importlib.util
    p = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "settings.py"))
    spec = importlib.util.spec_from_file_location("settings", p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))

try:
    import bpy  # noqa
    IN_BLENDER = True
except ImportError:
    IN_BLENDER = False

if not IN_BLENDER:
    out, ids = sys.argv[1], sys.argv[2:]
    exe = _settings().blender_exe()
    tmp = os.path.splitext(out)[0] + "_tiles"
    os.makedirs(tmp, exist_ok=True)
    subprocess.run([exe, "-b", "--factory-startup", "-P", os.path.abspath(__file__), "--", tmp] + ids, check=True,
                   capture_output=True)
    from PIL import Image, ImageDraw
    tiles = [os.path.join(tmp, i + ".png") for i in ids]
    cols = min(5, len(ids)); rows = (len(ids) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * 320, rows * 350), (30, 30, 34))
    d = ImageDraw.Draw(sheet)
    for k, (i, t) in enumerate(zip(ids, tiles)):
        x, y = (k % cols) * 320, (k // cols) * 350
        if os.path.exists(t):
            sheet.paste(Image.open(t).convert("RGB"), (x, y))
        m = json.load(open(os.path.join(ROOT, "assets", "models", i, "model.json"), encoding="utf8"))
        s = m["size_studs"]
        d.text((x + 6, y + 324), "%s %s  %s" % (i, m["name"][:22], "x".join("%.0f" % v for v in s)), fill=(255, 255, 255))
    sheet.save(out)
    print(out)
    sys.exit(0)

import math  # noqa: E402
from mathutils import Vector  # noqa: E402
argv = sys.argv[sys.argv.index("--") + 1:]
tmp, ids = argv[0], argv[1:]
sys.path.insert(0, os.path.join(ROOT, "blender"))
import props as P  # noqa: E402


sc = bpy.context.scene
sc.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items] else "BLENDER_EEVEE"
sc.render.resolution_x = sc.render.resolution_y = 320
sc.world = bpy.data.worlds.new("w"); sc.world.use_nodes = True
sc.world.node_tree.nodes["Background"].inputs[0].default_value = (0.55, 0.6, 0.7, 1)
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN")); sun.data.energy = 3.0
sun.rotation_euler = (math.radians(50), 0, math.radians(-35)); sc.collection.objects.link(sun)
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam
for mid in ids:
    for o in [o for o in sc.objects if o.name not in ("sun", "cam")]:
        bpy.data.objects.remove(o, do_unlink=True)
    try:
        P.place(mid)
        s = P.size(mid)
        s = [v if v == v else 20.0 for v in s]
    except Exception as e:
        print("fail", mid, e); continue
    r = max(s) * 1.25 + 2
    c = Vector((0, 0, s[2] * 0.45))
    cam.location = c + Vector((r * 0.7, -r * 0.75, r * 0.45))
    cam.rotation_euler = (c - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = 35
    sc.render.filepath = os.path.join(tmp, mid + ".png")
    bpy.ops.render.render(write_still=True)
