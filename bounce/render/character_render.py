"""Blender side of the character engine: import one avatar, apply a scene preset, render shots.

    blender -b --python bounce/render/character_render.py -- \
        --avatar <dir> --out <dir> --scene studio \
        --shots front,three_quarter,side,back,face,macro --res 540x640 \
        [--samples 48] [--pose neutral|relaxed] [--name X]

Writes <out>/<shot>.png. Camera framing lives in bounce/characters/scenes.py.
"""
import argparse
import math
import os
import sys

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
if os.path.join(ROOT, "blender") not in sys.path:
    sys.path.insert(0, os.path.join(ROOT, "blender"))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import rbx_import  # noqa: E402
from bounce.characters import scenes as cscenes  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument("--avatar", required=True)
ap.add_argument("--out", required=True)
ap.add_argument("--scene", default="studio")
ap.add_argument("--shots", default="front,three_quarter,side,back,face,macro")
ap.add_argument("--res", default="540x640")
ap.add_argument("--samples", type=int, default=0)
ap.add_argument("--pose", default="neutral")
ap.add_argument("--name", default=None)
ap.add_argument("--transparent", action="store_true")
a = ap.parse_args(argv)

os.makedirs(a.out, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
name = a.name or os.path.basename(os.path.normpath(a.avatar))
rig = rbx_import.import_avatar(os.path.abspath(a.avatar), name)

# optional small pose tweak (default rest pose = Roblox idle)
if a.pose == "relaxed":
    for jn, rot in (("Left Arm", (0, 0, 0.10)), ("Right Arm", (0, 0, -0.10)), ("Head", (0.03, 0, 0))):
        if jn in rig["joints"]:
            rig["joints"][jn].rotation_euler = rot
    for jn, rot in (("LeftUpperArm", (0, 0, -0.10)), ("RightUpperArm", (0, 0, 0.10))):
        if jn in rig["joints"]:
            rig["joints"][jn].rotation_euler = rot

res = tuple(int(v) for v in a.res.lower().split("x"))
S = cscenes.apply_scene(a.scene, bpy, scene)
cscenes.apply_render_settings(bpy, scene, S, res=res, samples=a.samples or None, transparent=a.transparent)

cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
scene.collection.objects.link(cam)
scene.camera = cam
cam.data.clip_start = 0.05
cam.data.clip_end = 2000.0
cam.data.dof.use_dof = False

def _bounds(objs):
    xs, ys, zs = [], [], []
    for ob in objs:
        if ob.type != "MESH":
            continue
        for c in ob.bound_box:
            w = ob.matrix_world @ Vector(c)
            xs.append(w.x); ys.append(w.y); zs.append(w.z)
    if not xs:
        return ((0.0, 0.0, 0.0), (1.0, 1.0, 5.0))
    return ((min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs)))


bpy.context.view_layer.update()
meshes = [o for o in rig["collection"].objects if o.type == "MESH"]
bounds = _bounds(meshes)
head = _bounds([rig["parts"]["Head"]]) if "Head" in rig["parts"] else None
print("BOUNDS", bounds, "HEAD", head)

for shot in [s.strip() for s in a.shots.split(",") if s.strip()]:
    if shot not in cscenes.SHOTS:
        raise SystemExit("unknown shot %r (have %s)" % (shot, ", ".join(cscenes.SHOTS)))
    cscenes.place_camera(cam, shot, bounds, head)
    scene.render.filepath = os.path.join(a.out, shot + ".png")
    bpy.ops.render.render(write_still=True)
    print("RENDERED", shot, scene.render.filepath)
