"""Standalone solo render of the horror clown (bounce/render/scarymonster.py).

Run with Blender directly (not the engine run.py):
    blender -b --python bounce/tools/horrorclown_render.py -- <output.png>

Dark circus stage (burgundy tent backdrop, string lights, moonlit-purple
ambient), clown at scale 1.5. Default output:
bounce/out/thumbs/monster_horrorclown.png
"""
import math
import os
import sys

import bpy
from mathutils import Vector

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "bounce", "render"))
import scarymonster  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = argv[0] if argv else os.path.join(ROOT, "bounce", "out", "thumbs", "monster_horrorclown.png")

bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)

scene = bpy.context.scene
world = bpy.data.worlds.new("w")
scene.world = world
world.use_nodes = True
bg = world.node_tree.nodes["Background"]
bg.inputs[0].default_value = (0.012, 0.010, 0.030, 1.0)
bg.inputs[1].default_value = 1.6


def mat(name, rgb, rough=0.85, emit=None, es=0.0):
    return scarymonster._mat(name, rgb, rough, emit=emit, emit_strength=es)


def box(name, loc, dims, material, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=2, location=loc, rotation=rot)
    o = bpy.context.active_object
    o.name = name
    o.scale = (dims[0] / 2, dims[1] / 2, dims[2] / 2)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    o.data.materials.append(material)
    return o


def point(loc, color, energy):
    bpy.ops.object.light_add(type="POINT", location=loc)
    o = bpy.context.active_object
    o.data.energy = energy
    o.data.color = color
    try:
        o.data.shadow_soft_size = 0.4
    except Exception:
        pass
    return o


# --- circus stage: floor disc, burgundy back wall + stripes, side drapes, string lights ---
floor_m = mat("hc_floor", (0.16, 0.10, 0.12), 0.85)
bpy.ops.mesh.primitive_cylinder_add(radius=8.0, depth=0.25, location=(0, 0, -0.125), vertices=48)
floor = bpy.context.active_object
floor.name = "hc_floor"
floor.data.materials.append(floor_m)

wall_m = mat("hc_wall", (0.16, 0.05, 0.09), 1.0)
box("hc_backwall", (0, -5.2, 4.5), (20, 0.4, 9), wall_m)
for i, sx in enumerate(range(-8, 9, 2)):
    sm = mat(f"hc_stripe{i}", (0.22, 0.07, 0.12) if i % 2 else (0.10, 0.08, 0.16), 1.0)
    box(f"hc_stripe{i}", (sx, -4.9, 4.5), (0.8, 0.15, 9), sm)
drape_m = mat("hc_drape", (0.20, 0.06, 0.10), 1.0)
box("hc_drape_l", (-6.2, -3.5, 4.5), (2.5, 0.3, 9), drape_m, rot=(0, 0, 0.35))
box("hc_drape_r", (6.2, -3.5, 4.5), (2.5, 0.3, 9), drape_m, rot=(0, 0, -0.35))

bulb_m = mat("hc_bulb", (1.0, 0.78, 0.42), 0.4, emit=(1.0, 0.72, 0.35), es=2.2)
wire_m = mat("hc_wire", (0.02, 0.02, 0.02), 0.9)
for arc_i, (ay, az0) in enumerate(((-4.6, 6.8), (-5.0, 7.6))):
    pts = []
    for i in range(17):
        bx = -7.0 + 14.0 * i / 16
        bz = az0 - 1.1 * math.sin(i / 16 * math.pi)
        pts.append(Vector((bx, ay, bz)))
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.09, location=(bx, ay, bz))
        bo = bpy.context.active_object
        bo.name = f"hc_bulb{arc_i}_{i}"
        bo.data.materials.append(bulb_m)
    cu = bpy.data.curves.new(f"hc_wire{arc_i}", "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = 0.015
    cu.bevel_resolution = 2
    sp = cu.splines.new("BEZIER")
    sp.bezier_points.add(len(pts) - 1)
    for bp, co in zip(sp.bezier_points, pts):
        bp.co = co
        bp.handle_left_type = "AUTO"
        bp.handle_right_type = "AUTO"
    cu.materials.append(wire_m)
    wo = bpy.data.objects.new(f"hc_wire{arc_i}", cu)
    scene.collection.objects.link(wo)

# --- lights: warm key front-right, cool fill front-left, red rim behind, top spot ---
point((3.0, 6.0, 5.0), (1.0, 0.92, 0.82), 220)
point((-3.5, 5.0, 3.0), (0.70, 0.85, 1.0), 70)
point((0.0, -4.0, 6.5), (1.0, 0.35, 0.45), 180)
point((0.0, 1.5, 8.5), (1.0, 0.95, 0.88), 120)

# --- the horror clown ---
objs = scarymonster.build("horrorclown", loc=(0, 0, 0), scale=1.5)
print("HORRORCLOWN built objs", len(objs))

# --- camera: low, looking up (looming) ---
cam_data = bpy.data.cameras.new("cam")
cam = bpy.data.objects.new("cam", cam_data)
scene.collection.objects.link(cam)
scene.camera = cam
cam.location = (0, 17.0, 3.4)
target = Vector((0, 0, 4.6))
cam.rotation_mode = "QUATERNION"
cam.rotation_quaternion = (target - Vector(cam.location)).normalized().to_track_quat("-Z", "Y")
cam.data.lens = 52
cam.data.clip_end = 100

engines = [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items]
scene.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in engines else "BLENDER_EEVEE"
try:
    scene.eevee.taa_render_samples = 32
except Exception:
    pass
scene.render.resolution_x = 900
scene.render.resolution_y = 1200
scene.render.resolution_percentage = 100
scene.render.film_transparent = False
os.makedirs(os.path.dirname(os.path.abspath(OUT)), exist_ok=True)
scene.render.filepath = OUT
bpy.ops.render.render(write_still=True)
print("WROTE", OUT)
