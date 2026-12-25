"""Blender side of the bounce engine: renders a baked scene (JSON from core/anim.py Scene.bake) to PNG frames.

    blender -b --python bounce/render/blender_render.py -- <bake.json> <outdir> [--res 540x960] [--samples 16]
            [--frames a-b] [--blur 0.5] [--dof 0] [--quality auto|preview|final] [--look day|night|interior]
            [--draft] [--draft-res 360x640] [--draft-fps 15]

Uses the project's R6/R15 avatars through blender/rbx_import.py.
EEVEE for preview/final; BLENDER_WORKBENCH for --draft (flat studio lighting + cavity, zero heavy shaders/DOF/volumetrics).

--draft   Workbench playblast at low res/fps for fast blocking/camera iteration (3-5s per 15-30s scene).
--dof     0 (default) = automatic from the look; >0 fixed f-stop; <0 off.
--quality preview (fast EEVEE) | final (raytraced GI, AO, more shadow rays). auto = final when width >= 1080 or samples >= 32.
--look    override the set's look. bake.json may also carry "look": "<name>" or {key: value} overrides.
"""
import json
import math
import os
import sys
import time

import bpy
from mathutils import Euler, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
BOUNCE = os.path.dirname(HERE)
ROOT = os.path.dirname(BOUNCE)
sys.path.insert(0, os.path.join(ROOT, "blender"))
sys.path.insert(0, HERE)
import rbx_import  # noqa: E402
import sets as bsets  # noqa: E402  (bounce/render/sets.py)
import aura as baura  # noqa: E402  (bounce/render/aura.py)
import props as bprops  # noqa: E402
import vfx as bvfx
import manhwa_look  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:]
bake_path, outdir = os.path.abspath(argv[0]), os.path.abspath(argv[1])


def opt(name, default):
    return argv[argv.index(name) + 1] if name in argv else default


# --- Draft (Workbench playblast) flags ---
DRAFT = "--draft" in argv
DRAFT_RES = [int(v) for v in opt("--draft-res", "360x640").split("x")]
DRAFT_FPS = int(opt("--draft-fps", "15"))

RES = DRAFT_RES if DRAFT else [int(v) for v in opt("--res", "540x960").split("x")]
SAMPLES = int(opt("--samples", 16))
BLUR = float(opt("--shutter", opt("--blur", 0.18)))
DOF = float(opt("--dof", 0))          # 0 = auto from the look, >0 fixed f-stop, <0 off
FR = opt("--frames", None)
QUALITY = opt("--quality", "auto")
if QUALITY == "auto":
    QUALITY = "final" if (RES[0] >= 1080 or SAMPLES >= 32) else "preview"
FACES = os.path.join(ROOT, "assets", "generated", "faces")

data = json.load(open(bake_path))
frames = data["frames"]
# per-joint euler order (limbs "XZY" = Roblox CFrame.Angles(raise, twist, swing)); old bakes: all "XYZ"
JOINT_ORDER = data.get("joint_order", {})
SET_NAME = data.get("set", "baseplate")
TOD = opt("--tod", data.get("tod"))
STYLE = opt("--style", data.get("style", "roblox_clean"))
OUTLINES_ARG = opt("--outlines", "auto")
LOOK = bsets.look_for(SET_NAME, opt("--look", None) or data.get("look"))
LOOK = bsets.apply_tod_style(LOOK, tod=TOD, style=STYLE)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

if DRAFT:
    # ---- DRAFT MODE: Pure BLENDER_WORKBENCH - no EEVEE, no compositor, no DOF, no VFX ----
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.render.resolution_x, scene.render.resolution_y = RES
    scene.render.resolution_percentage = 100
    scene.render.fps = DRAFT_FPS
    scene.frame_start, scene.frame_end = 1, len(frames)
    if FR:
        a, b = FR.split("-")
        scene.frame_start, scene.frame_end = int(a), int(b)
    
    # Pure Workbench: flat studio lighting + cavity, ZERO heavy features
    scene.display.shading.color_type = "MATERIAL"
    scene.display.shading.light = "STUDIO"
    scene.display.shading.show_cavity = True
    scene.display.shading.cavity_type = "WORLD"
    scene.display.shading.cavity_valley_factor = 0.5
    scene.display.shading.cavity_ridge_factor = 0.5
    scene.render.use_motion_blur = False
    scene.render.film_transparent = False
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.0
    scene.render.use_motion_blur = False
    scene.render.film_transparent = False
    # Disable compositor entirely
    scene.render.use_compositing = False
    try:
        scene.compositing_node_group = None
    except Exception:
        pass
else:
    # ---- EEVEE PREVIEW/FINAL MODE ----
    scene.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items] else "BLENDER_EEVEE"
    scene.render.resolution_x, scene.render.resolution_y = RES
    scene.render.resolution_percentage = 100
    scene.render.fps = data["fps"]
    scene.frame_start, scene.frame_end = 1, len(frames)
    if FR:
        a, b = FR.split("-")
        scene.frame_start, scene.frame_end = int(a), int(b)

    ee = scene.eevee
    ee.taa_render_samples = SAMPLES
    final = QUALITY == "final"
    # Disable raytracing entirely - major speedup
    for attr, val in (("use_shadows", True), ("use_raytracing", False), ("shadow_ray_count", 1),
                      ("shadow_step_count", 4), ("use_fast_gi", False),
                      ("shadow_resolution_scale", 0.5),
                      ("bokeh_max_size", 60.0), ("gi_diffuse_bounces", 0)):
        try:
            setattr(ee, attr, val)
        except Exception:
            pass
    try:
        ee.ray_tracing_options.resolution_scale = "0.5"
    except Exception:
        pass
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.0
    scene.render.use_motion_blur = BLUR > 0
    if BLUR > 0:
        scene.render.motion_blur_shutter = BLUR
        try:
            ee.motion_blur_steps = 2
        except Exception:
            pass
    # Cheap depth mist instead of volumetric world scatter
    if scene.world:
        scene.world.mist_settings.use_mist = True
        scene.world.mist_settings.depth = 60.0
        scene.world.mist_settings.start = 20.0
        scene.world.mist_settings.falloff = "QUADRATIC"
        scene.world.mist_settings.intensity = 0.3

scene.render.image_settings.file_format = "PNG"
try:
    bpy.context.preferences.system.anisotropic_filter = "FILTER_16"   # keeps the stud grid crisp to the horizon
except Exception:
    pass

# ------------------------------------------------------------------ camera (first: billboards track it)
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
scene.collection.objects.link(cam)
scene.camera = cam
cam.data.sensor_fit = "VERTICAL"
cam.data.sensor_height = 24.0
cam.data.clip_start = 0.1
cam.data.clip_end = 5000
cam.rotation_mode = "QUATERNION"

# ------------------------------------------------------------------ set
SET = bsets.build(SET_NAME, scene, LOOK)
for p in data.get("props", []):
    bsets.prop(p, data["fps"])
bsets.finish(LOOK)

# ------------------------------------------------------------------ actors
rigs = {}
for name, avatar in data["actors"].items():
    cdir = os.path.join(ROOT, "assets", "avatars_r15", avatar)
    if not os.path.exists(cdir):
        cdir = os.path.join(ROOT, "assets", "avatars_classic", avatar)      # real catalogue shirts/pants
    adir = cdir if os.path.isdir(cdir) and not os.environ.get("PAINTED") else os.path.join(ROOT, "assets", "avatars", avatar)
    rig = rbx_import.import_avatar(adir, name)
    rig["root"].rotation_mode = "XYZ"
    rigs[name] = rig
    for ob in rig["collection"].objects:
        if ob.type == "MESH":
            ob.visible_shadow = True

# character auras (data["aura"]: role -> colour; a no-op when the bake has no aura key)
baura.build(rigs, data)

# hand props (phone / camera) on the right hand, shown in their windows; belly shell for heavy characters
HELD = {}
BELLY = {}


def _hand_item(kind, arm):
    import bmesh  # noqa
    def bx(name, size, loc, color, emit=0.0):
        me = bpy.data.meshes.new(name)
        sx, sy, sz = size[0] / 2, size[1] / 2, size[2] / 2
        v = [(-sx, -sy, -sz), (sx, -sy, -sz), (sx, sy, -sz), (-sx, sy, -sz),
             (-sx, -sy, sz), (sx, -sy, sz), (sx, sy, sz), (-sx, sy, sz)]
        f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
        me.from_pydata(v, [], f)
        me.materials.append(bsets.emit_mat(name, color, emit) if emit else bsets.mat(name, color, 0.35))
        ob = bpy.data.objects.new(name, me)
        scene.collection.objects.link(ob)
        ob.parent = arm
        ob.location = loc
        return ob
    if kind not in ("phone", "camera"):           # prop library item, gripped per core/propinfo.py
        import proplib
        sys.path.insert(0, os.path.join(os.path.dirname(HERE), "core"))
        import propinfo
        loc, rot = propinfo.grip(kind)
        root = proplib.build(kind, parent=arm)
        root.location = loc
        root.rotation_euler = tuple(math.radians(a) for a in rot)
        return [root] + list(root.children_recursive)
    if kind == "phone":       # held at the hand, screen toward the face
        return [bx("phone", (0.55, 0.12, 0.95), (0, 0.18, -1.2), "#15161a"),
                bx("phone_screen", (0.45, 0.03, 0.8), (0, 0.11, -1.2), "#7dd3fc", 1.2),
                bx("phone_case", (0.58, 0.06, 0.98), (0, 0.26, -1.2), "#f472b6")]
    return [bx("camera_body", (1.0, 0.6, 0.65), (-0.3, 0.45, -1.15), "#2b2d33"),
            bx("camera_lens", (0.45, 0.45, 0.45), (-0.3, 0.9, -1.15), "#111111"),
            bx("camera_ring", (0.5, 0.06, 0.5), (-0.3, 1.12, -1.15), "#c0c4cc"),
            bx("camera_flash", (0.3, 0.1, 0.18), (-0.55, 0.78, -0.8), "#f8fafc", 0.6)]


# Apply --tod emissive boost to set lamps/neon signs
_emit_scale = LOOK.get("emit_scale", 1.0)
if abs(_emit_scale - 1.0) > 0.05:
    for _m in bpy.data.materials:
        if _m.use_nodes:
            for _n in _m.node_tree.nodes:
                if _n.type == "BSDF_PRINCIPLED" and "Emission Strength" in _n.inputs:
                    es = _n.inputs["Emission Strength"].default_value
                    if es > 0.05:
                        _n.inputs["Emission Strength"].default_value = es * _emit_scale

# Add subtle Fresnel rim-light on R15 character shaders for dark hair/suit separation
# Clean opaque render method on hair/accessories with unlinked alpha (stops EEVEE dither speckles)
for _rig in rigs.values():
    if _rig.get("type") != "R15":
        continue
    for _ob in _rig["collection"].objects:
        if _ob.type != "MESH":
            continue
        for _sl in _ob.material_slots:
            _m = _sl.material
            if not _m or not _m.use_nodes:
                continue
            _bsdf = next((_n for _n in _m.node_tree.nodes if _n.type == "BSDF_PRINCIPLED"), None)
            if _bsdf and "Alpha" in _bsdf.inputs and not _bsdf.inputs["Alpha"].is_linked:
                for _attr, _val in (("blend_method", "OPAQUE"), ("surface_render_method", "OPAQUE")):
                    try:
                        setattr(_m, _attr, _val)
                    except Exception:
                        pass

_rim_s = float(LOOK.get("rim_strength", 0.08))
if _rim_s > 0.01 and not DRAFT:
    _seen_mats = set()
    for _rig in rigs.values():
        if _rig.get("type") != "R15":
            continue
        for _ob in _rig["collection"].objects:
            if _ob.type != "MESH":
                continue
            _on = _ob.name.lower()
            if any(k in _on for k in ("head", "foot", "hand", "acc")):
                continue
            for _sl in _ob.material_slots:
                _m = _sl.material
                if not _m or not _m.use_nodes or _m.name in _seen_mats:
                    continue
                _mn = _m.name.lower()
                if any(k in _mn for k in ("head", "skin", "acc", "shoe", "hand")):
                    continue
                _seen_mats.add(_m.name)
                _nt = _m.node_tree
                _bsdf = next((_n for _n in _nt.nodes if _n.type == "BSDF_PRINCIPLED"), None)
                if _bsdf and "Emission Color" in _bsdf.inputs:
                    _lw = _nt.nodes.new("ShaderNodeLayerWeight")
                    _lw.inputs["Blend"].default_value = 0.14
                    _pw = _nt.nodes.new("ShaderNodeMath")
                    _pw.operation = "POWER"
                    _pw.inputs[1].default_value = 4.2
                    _mul = _nt.nodes.new("ShaderNodeMath")
                    _mul.operation = "MULTIPLY"
                    _mul.inputs[1].default_value = _rim_s
                    _nt.links.new(_lw.outputs["Facing"], _pw.inputs[0])
                    _nt.links.new(_pw.outputs["Value"], _mul.inputs[0])
                    _bsdf.inputs["Emission Color"].default_value = (0.78, 0.86, 1.0, 1.0)
                    _nt.links.new(_mul.outputs["Value"], _bsdf.inputs["Emission Strength"])

_use_cel = bool(LOOK.get("cel", False))
_use_out = bool(LOOK.get("outlines", False)) if OUTLINES_ARG == "auto" else (OUTLINES_ARG == "on")
if (_use_cel or _use_out) and not DRAFT:
    manhwa_look.apply_manhwa_look(rigs, use_cel=_use_cel, use_outlines=_use_out,
                                  outline_scale=max(0.75, min(2.0, RES[0] / 540.0)))

for _pn, _pitems in bprops.attach_props(rigs, data.get("held_props")).items():
    HELD.setdefault(_pn, []).extend(_pitems)

# Secondary hair-lag targets (Head accessory children excluding glasses)
_HAIR_OBS = {}
for _an, _rig in rigs.items():
    if _rig.get("type") != "R15":
        continue
    _hob = _rig["parts"].get("Head")
    if _hob:
        _HAIR_OBS[_an] = [_c for _c in _hob.children if _c.type == "MESH" and "glasses" not in _c.name.lower()]

for aname, items in (data.get("held") or {}).items():
    arm = rbx_import.resolve_part(rigs[aname], "Right Arm")
    if arm is None:
        continue
    for kind, t0, t1 in items:
        objs = _hand_item(kind, arm)
        if rigs[aname].get("type") == "R15":
            for o in objs:
                o.location.z += 1.05
        HELD.setdefault(aname, []).append((objs, t0, t1))

for aname, rig in rigs.items():
    if any("girth" in fr["actors"].get(aname, {}) for fr in frames[:: max(1, len(frames) // 40)] + frames[-1:]):
        tor = rbx_import.resolve_part(rig, "Torso")
        shell = bpy.data.objects.new(tor.name + "_belly", tor.data)      # same mesh + shirt texture, widened
        scene.collection.objects.link(shell)
        shell.parent = rbx_import.resolve_joint(rig, "Torso")
        shell.location = tor.location
        shell.rotation_euler = tor.rotation_euler
        shell.hide_render = True
        BELLY[aname] = shell
        rig["collection"].objects.link(shell) if shell.name not in rig["collection"].objects else None

# cooties bug kit (baked "bug" 0..3): green spots climb the body (0-1), antennae pop out (2), wings flap (3)
BUGS = {}


def _bug_kit(aname, rig):
    import bmesh
    import random as _r
    from mathutils import Vector as _V
    rng = _r.Random(sum(map(ord, aname)) * 7919)
    spot_m = bsets.mat("cootie_spot", "#5fd13f", 0.45)
    dark_m = bsets.mat("cootie_spot_dk", "#3c9a2a", 0.5)
    me = bpy.data.meshes.new("cootie_spot")                         # one shared flattened-sphere mesh
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=10, v_segments=6, radius=1.0)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    me.materials.append(spot_m)
    spots = []
    plan = [("Left Arm", 0.00, 0.40, 8), ("Torso", 0.25, 0.70, 10), ("Right Arm", 0.40, 0.80, 7),
            ("Left Leg", 0.50, 0.85, 5), ("Right Leg", 0.55, 0.90, 5), ("Head", 0.70, 1.00, 6)]
    for part, u0, u1, n in plan:
        ob = rig["parts"].get(part)
        if ob is None:
            continue
        bb = [_V(c) for c in ob.bound_box]
        lo = _V((min(c.x for c in bb), min(c.y for c in bb), min(c.z for c in bb)))
        hi = _V((max(c.x for c in bb), max(c.y for c in bb), max(c.z for c in bb)))
        for k in range(n):
            fz = (k + rng.uniform(0.1, 0.9)) / n                    # bottom -> top, so they "climb"
            if part == "Head":
                fz = 0.25 + 0.5 * fz
            z = lo.z + (hi.z - lo.z) * (0.06 + 0.88 * fz)
            face = rng.choice(("front", "front", "left", "right", "back")) if part != "Head" else rng.choice(("left", "right", "back", "front_side"))
            fx, fy = rng.uniform(0.15, 0.85), rng.uniform(0.15, 0.85)
            x = lo.x + (hi.x - lo.x) * fx
            y = lo.y + (hi.y - lo.y) * fy
            r = rng.uniform(0.11, 0.2) * (0.8 if part == "Head" else 1.0)
            sc = [r, r, r]
            if face in ("front", "front_side"):
                y, sc[1] = hi.y + 0.01, r * 0.3
                if face == "front_side":
                    x = lo.x + (hi.x - lo.x) * rng.choice((0.12, 0.88))
            elif face == "back":
                y, sc[1] = lo.y - 0.01, r * 0.3
            elif face == "left":
                x, sc[0] = lo.x - 0.01, r * 0.3
            else:
                x, sc[0] = hi.x + 0.01, r * 0.3
            s = bpy.data.objects.new("%s_spot" % aname, me)
            s.data = me
            scene.collection.objects.link(s)
            s.parent = ob
            s.location = (x, y, z)
            s.scale = sc
            if rng.random() < 0.3:                                  # a few darker spots (per-object material)
                s.material_slots[0].link = "OBJECT"
                s.material_slots[0].material = dark_m
            s.hide_render = True
            spots.append((s, u0 + (u1 - u0) * fz))
    head = rig["parts"].get("Head")
    ant = []
    if head is not None:
        bb = [_V(c) for c in head.bound_box]
        top = max(c.z for c in bb)
        cy = (min(c.y for c in bb) + max(c.y for c in bb)) / 2
        stem_m, tip_m = bsets.mat("cootie_ant", "#1f2937", 0.5), bsets.mat("cootie_tip", "#5fd13f", 0.4)
        for sx in (-1, 1):
            piv = bpy.data.objects.new("%s_antpiv" % aname, None)
            scene.collection.objects.link(piv)
            piv.parent = head
            piv.location = (sx * 0.35, cy + 0.1, top - 0.15)
            piv.rotation_euler = (math.radians(-15), math.radians(sx * 22), 0)
            bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.07, depth=1.5, location=(0, 0, 0.75))
            st = bpy.context.active_object
            st.data.materials.append(stem_m)
            st.parent = piv
            st.location = (0, 0, 0.75)
            bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=8, radius=0.2, location=(0, 0, 1.55))
            tp = bpy.context.active_object
            tp.data.materials.append(tip_m)
            tp.parent = piv
            tp.location = (0, 0, 1.55)
            for o in (st, tp):
                o.hide_render = True
            ant.append((piv, [st, tp]))
    tor = rbx_import.resolve_part(rig, "Torso")
    wings = []
    if tor is not None:
        bb = [_V(c) for c in tor.bound_box]
        back = min(c.y for c in bb)
        ztop = max(c.z for c in bb)
        wing_m = bsets.emit_mat("cootie_wing", "#d9f7ff", 0.35)
        vein_m = bsets.mat("cootie_vein", "#7dd3fc", 0.4)
        for sx in (-1, 1):
            piv = bpy.data.objects.new("%s_wingpiv" % aname, None)
            scene.collection.objects.link(piv)
            piv.parent = tor
            piv.location = (sx * 0.25, back - 0.15, ztop - 0.35)
            parts = []
            for j, (L, Wd, dz) in enumerate(((2.6, 1.3, 0.35), (1.9, 0.9, -0.75))):   # big upper + small lower wing
                bpy.ops.mesh.primitive_uv_sphere_add(segments=20, ring_count=10, radius=0.5)   # oval wing
                w = bpy.context.active_object
                bpy.ops.object.shade_smooth()
                w.scale = (L, 0.05, Wd)
                w.location = (sx * (L / 2 + 0.1), 0, dz)
                w.rotation_euler = (0, math.radians(sx * (-18 if j == 0 else 15)), 0)
                w.data.materials.append(wing_m)
                w.parent = piv
                bpy.ops.mesh.primitive_cube_add(size=1.0)
                v = bpy.context.active_object
                v.scale = (L * 0.9, 0.07, 0.07)
                v.location = w.location
                v.rotation_euler = w.rotation_euler
                v.data.materials.append(vein_m)
                v.parent = piv
                parts += [w, v]
            for o in parts:
                o.hide_render = True
            wings.append((piv, parts, sx))
    BUGS[aname] = dict(spots=spots, ant=ant, wings=wings)


for aname, rig in rigs.items():
    if any(fr["actors"].get(aname, {}).get("bug", 0) > 0 for fr in frames):
        _bug_kit(aname, rig)


def _bug_update(name, st, vis, t_now):
    k = BUGS[name]
    g = st.get("bug", 0.0)
    for s, thr in k["spots"]:
        s.hide_render = (not vis) or min(g, 1.0) < thr + 1e-3 or g <= 0.0
    a = max(0.0, min(1.0, (g - 1.4) / 0.5))                          # antennae grow out (with a little overshoot)
    for piv, objs in k["ant"]:
        sc = a * (1.0 + 0.25 * math.sin(math.pi * a)) if a < 1 else 1.0
        piv.scale = (1.0, 1.0, max(0.001, sc))
        for o in objs:
            o.hide_render = (not vis) or a <= 0.02
    w = max(0.0, min(1.0, (g - 2.4) / 0.5))
    for piv, objs, sx in k["wings"]:
        flap = 28.0 * math.sin(t_now * 2 * math.pi * 7.0)              # buzz
        piv.rotation_euler = (0, math.radians(sx * flap), math.radians(sx * 35))
        piv.scale = (max(0.001, w), 1.0, max(0.001, w))
        for o in objs:
            o.hide_render = (not vis) or w <= 0.02


# holes: anyone below the floor stands in a visible pit (dark hole + cracked rim chunks) that follows them
HOLES = {}


def _make_hole(aname):
    import random as _r
    rng = _r.Random(hash(aname) & 0xffff)
    root = bpy.data.objects.new(aname + "_hole", None)
    scene.collection.objects.link(root)
    pit = bpy.data.meshes.new("pit")
    n, R = 20, 1.0
    vs = [(0.0, 0.0, 0.0)] + [(R * math.cos(2 * math.pi * k / n) * rng.uniform(0.9, 1.1),
                                R * math.sin(2 * math.pi * k / n) * rng.uniform(0.9, 1.1), 0.0) for k in range(n)]
    fs = [(0, 1 + k, 1 + (k + 1) % n) for k in range(n)]
    pit.from_pydata(vs, [], fs)
    pit.materials.append(bsets.mat("pit", "#1b1512", 0.95))
    po = bpy.data.objects.new("pit", pit)
    scene.collection.objects.link(po)
    po.parent = root
    po.location = (0, 0, 0.03)
    objs = [po]
    rim = [bsets.mat("rim_a", "#8a7f78", 0.85), bsets.mat("rim_b", "#5c534d", 0.85)]
    for k in range(14):                                   # broken floor chunks tilted around the edge
        a = 2 * math.pi * k / 14 + rng.uniform(-0.15, 0.15)
        me = bpy.data.meshes.new("chunk")
        sx, sy, sz = rng.uniform(0.18, 0.32), rng.uniform(0.12, 0.22), rng.uniform(0.06, 0.12)
        v = [(-sx, -sy, -sz), (sx, -sy, -sz), (sx, sy, -sz), (-sx, sy, -sz),
             (-sx, -sy, sz), (sx, -sy, sz), (sx, sy, sz), (-sx, sy, sz)]
        f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
        me.from_pydata(v, [], f)
        me.materials.append(rng.choice(rim))
        c = bpy.data.objects.new("chunk", me)
        scene.collection.objects.link(c)
        c.parent = root
        r = 1.05 + rng.uniform(-0.05, 0.12)
        c.location = (r * math.cos(a), r * math.sin(a), 0.07)
        c.rotation_euler = (rng.uniform(-0.5, 0.5), rng.uniform(-0.5, 0.5), a)
        objs.append(c)
    HOLES[aname] = (root, objs)


for aname in rigs:
    if any(fr["actors"].get(aname, {}).get("loc", (0, 0, 0))[2] < -0.08 for fr in frames):
        _make_hole(aname)

GROUND = {}      # (round x, round y) -> top of the floor there (sidewalks and paths sit above z = 0)


def _ground_z(x, y):
    """Height of the walkable surface around (x, y): rays straight down at the hole's rim (outside the body),
    ignoring characters; the highest floor hit below 0.6 wins. Cached per 0.25 stud."""
    key = (round(x * 4), round(y * 4))
    if key in GROUND:
        return GROUND[key]
    dg = bpy.context.evaluated_depsgraph_get()
    rig_objs = {o.name for r in rigs.values() for o in r["collection"].objects}
    best = 0.0
    for dx, dy in ((1.9, 0), (-1.9, 0), (0, 1.9), (0, -1.9)):
        ok, loc, _n, _i, ob, _m = scene.ray_cast(dg, (x + dx, y + dy, 0.6), (0, 0, -1), distance=1.2)
        if ok and ob is not None and ob.name not in rig_objs and not ob.name.startswith(("pit", "chunk")):
            best = max(best, loc[2])
    GROUND[key] = best
    return best

# face swaps: one image node per head material, swapped by a frame handler
face_nodes = {}
for name, rig in rigs.items():
    head = rig["parts"]["Head"]
    for slot in head.material_slots:
        for n in slot.material.node_tree.nodes:
            if n.type == "TEX_IMAGE":
                face_nodes[name] = (n, n.image)
face_imgs = {}


def face_image(fname):
    if fname not in face_imgs:
        p = os.path.join(FACES, fname + ".png")
        face_imgs[fname] = bpy.data.images.load(p, check_existing=True) if os.path.exists(p) else None
    return face_imgs[fname]


# ------------------------------------------------------------------ compositor: bloom + grade


def build_compositor(lk):
    """Exposure -> bloom (glare) -> to sRGB -> saturation, contrast, lift -> back to linear.
    Grading in display space matches Roblox ColorCorrection (contrast pivots on mid grey)."""
    if DRAFT:
        return
    # Blender 5+ uses a scene compositing node group; Blender 4.x uses scene.node_tree.
    use_group = bpy.app.version >= (5, 0)
    if use_group:
        ng = bpy.data.node_groups.new("bounce_comp", "CompositorNodeTree")
        try:
            ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
        except Exception:
            pass
        N, L = ng.nodes, ng.links.new
        out_type = "NodeGroupOutput"
    else:
        scene.use_nodes = True
        nt = scene.node_tree
        nt.nodes.clear()
        N, L = nt.nodes, nt.links.new
        out_type = "CompositorNodeComposite"
    rl = N.new("CompositorNodeRLayers")
    cur = rl.outputs["Image"]
    if lk.get("exposure"):
        ex = N.new("CompositorNodeExposure")
        ex.inputs["Exposure"].default_value = lk["exposure"]
        L(cur, ex.inputs["Image"])
        cur = ex.outputs["Image"]
    if lk.get("bloom"):
        g = N.new("CompositorNodeGlare")
        if use_group:
            g.inputs["Type"].default_value = "Bloom"
            try:
                g.inputs["Quality"].default_value = "High" if final else "Medium"
            except Exception:
                pass
            g.inputs["Threshold"].default_value = lk.get("bloom_threshold", 0.9)
            g.inputs["Smoothness"].default_value = 0.25
            g.inputs["Strength"].default_value = lk["bloom"]
            g.inputs["Size"].default_value = lk.get("bloom_size", 0.55)
        else:
            # Blender 4.x: glare settings are node properties, not inputs.
            g.glare_type = "BLOOM"
            g.quality = "HIGH" if final else "MEDIUM"
            g.threshold = lk.get("bloom_threshold", 0.9)
            g.mix = lk["bloom"] * 2.0 - 1.0
            bs = lk.get("bloom_size", 0.55)
            g.size = max(1, min(9, round(9 - bs * 8)))
        L(cur, g.inputs["Image"])
        cur = g.outputs["Image"]
    to = N.new("CompositorNodeConvertColorSpace")
    to.from_color_space, to.to_color_space = "Linear Rec.709", "sRGB"
    L(cur, to.inputs["Image"])
    cur = to.outputs["Image"]
    if abs(lk.get("sat", 1.0) - 1.0) > 1e-3:
        hs = N.new("CompositorNodeHueSat")
        hs.inputs["Saturation"].default_value = lk["sat"]
        L(cur, hs.inputs["Image"])
        cur = hs.outputs["Image"]
    if abs(lk.get("contrast", 0.0)) > 1e-3:
        bc = N.new("CompositorNodeBrightContrast")
        bc.inputs["Contrast"].default_value = 100.0 * lk["contrast"]
        L(cur, bc.inputs["Image"])
        cur = bc.outputs["Image"]
    lift = lk.get("lift") or (0, 0, 0)
    if any(abs(v) > 1e-4 for v in lift):
        mx = N.new("ShaderNodeMix")
        mx.data_type = "RGBA"
        mx.blend_type = "ADD"
        mx.inputs[0].default_value = 1.0
        L(cur, mx.inputs[6])
        mx.inputs[7].default_value = (lift[0], lift[1], lift[2], 1.0)
        cur = mx.outputs[2]
    back = N.new("CompositorNodeConvertColorSpace")
    back.from_color_space, back.to_color_space = "sRGB", "Linear Rec.709"
    L(cur, back.inputs["Image"])
    out = N.new(out_type)
    L(back.outputs["Image"], out.inputs[0])
    if use_group:
        scene.compositing_node_group = ng
    try:
        scene.render.use_compositing = True
    except Exception:
        pass

build_compositor(LOOK)


# ------------------------------------------------------------------ DOF


def cam_quat(pos, target, roll):
    d = Vector(target) - Vector(pos)
    q = d.to_track_quat("-Z", "Y")
    q = q @ Euler((0, 0, math.radians(roll))).to_quaternion()
    return q


def _interp(table, h):
    """table: ((framed_height, px), ...) descending heights."""
    if h >= table[0][0]:
        return table[0][1]
    for (h0, p0), (h1, p1) in zip(table, table[1:]):
        if h >= h1:
            u = (h0 - h) / (h0 - h1)
            return p0 + (p1 - p0) * u
    return table[-1][1]


def auto_fstop(D, fov_deg, px540, behind=12.0):
    """f-stop that blurs a background `behind` studs past the focus plane by px540 px (at 540 wide)."""
    if px540 <= 0.05:
        return 0.0
    f = 12.0 / math.tan(math.radians(fov_deg) / 2)     # mm, 24 mm sensor height
    Dm, Db = D * 1000.0, (D + behind) * 1000.0
    coc_mm = px540 * (RES[0] / 540.0) / RES[1] * 24.0
    N = f * f * (Db - Dm) / (coc_mm * Db * max(Dm - f, 1.0))
    return max(0.02, min(64.0, N))


dof_table = LOOK.get("dof")
use_dof = DOF > 0 or (DOF == 0 and bool(dof_table))
if not DRAFT:
    cam.data.dof.use_dof = use_dof
    if DOF > 0:
        cam.data.dof.aperture_fstop = DOF
else:
    cam.data.dof.use_dof = False


# ------------------------------------------------------------------ keyframes (one per frame for everything)

R15_ACTIONS = {}
_act_blend = os.path.join(ROOT, "assets", "r15_actions.blend")
if os.path.exists(_act_blend):
    with bpy.data.libraries.load(_act_blend, link=False) as (df, dt):
        dt.actions = df.actions
    for act_obj in bpy.data.actions:
        R15_ACTIONS[act_obj.name] = act_obj


def _sample_r15_action(act_name, t_sec):
    act_obj = R15_ACTIONS.get(act_name)
    if act_obj is None:
        return {}
    out = {}
    fr = t_sec * 30.0
    for fc in act_obj.fcurves:
        dp = fc.data_path
        if 'pose.bones["' in dp and dp.endswith('rotation_euler'):
            bname = dp.split('pose.bones["')[1].split('"]')[0]
            out.setdefault(bname, [0.0, 0.0, 0.0])[fc.array_index] = fc.evaluate(fr)
    return out

dof_log = []
_prev_dof_d = None
for i, fr in enumerate(frames):
    f = i + 1
    t_sec = i / float(data["fps"])
    c = fr["cam"]
    cam.location = c["pos"]
    cam.rotation_quaternion = cam_quat(c["pos"], c["target"], c["roll"])
    cam.data.angle = math.radians(c["fov"])
    cam.data.shift_x, cam.data.shift_y = c["sx"], c["sy"]
    cam.keyframe_insert("location", frame=f)
    cam.keyframe_insert("rotation_quaternion", frame=f)
    cam.data.keyframe_insert("lens", frame=f)
    cam.data.keyframe_insert("shift_x", frame=f)
    cam.data.keyframe_insert("shift_y", frame=f)

    for name, st in fr["actors"].items():
        rig = rigs[name]
        r = rig["root"]
        is_r15 = rig.get("type") == "R15"
        joints_map = st["joints"]
        lleg_e = joints_map.get("Left Leg", (0.0, 0.0, 0.0))
        rleg_e = joints_map.get("Right Leg", (0.0, 0.0, 0.0))
        larm_e = joints_map.get("Left Arm", (0.0, 0.0, 0.0))
        rarm_e = joints_map.get("Right Arm", (0.0, 0.0, 0.0))
        stride = abs(lleg_e[0] - rleg_e[0])

        # Alive breathing micro-motion when idle
        idle_w = max(0.0, 1.0 - stride * 2.5)
        breath = 0.024 * math.sin(2.0 * math.pi * 0.36 * t_sec + (hash(name) % 7)) * idle_w

        # Ground-pinning adjustment when R15 knees flex during stance
        z_pin = 0.0
        if is_r15 and st["loc"][2] >= -0.02:
            stance_ang = min(abs(lleg_e[0]), abs(rleg_e[0]))
            z_pin = -0.03 * min(0.6, stance_ang)

        r.location = (st["loc"][0], st["loc"][1], st["loc"][2] + z_pin)
        r.rotation_euler = (0, 0, st["yaw"])
        r.keyframe_insert("location", frame=f)
        r.keyframe_insert("rotation_euler", frame=f)
        r.hide_render = not st.get("vis", True)
        r.keyframe_insert("hide_render", frame=f)

        act_ov = _sample_r15_action(st.get("action"), t_sec) if (is_r15 and st.get("action")) else {}
        r15_ov = st.get("r15_joints", {})

        for part, e in joints_map.items():
            j = rbx_import.resolve_joint(rig, part)
            if j is None:
                continue
            j.rotation_mode = JOINT_ORDER.get(part, "XYZ")
            if is_r15 and part == "Torso":
                # 40/60 LowerTorso/UpperTorso split + counter-twist during stride + breathing
                counter_z = 0.14 * (lleg_e[0] - rleg_e[0])
                sprint_lean = -0.10 * min(1.0, stride * 0.9)
                ut_e = (0.60 * e[0] + sprint_lean * 0.6 + breath, 0.60 * e[1], 0.60 * e[2] - counter_z)
                lt_e = (0.40 * e[0] + sprint_lean * 0.4, 0.40 * e[1], 0.40 * e[2] + 0.7 * counter_z)
                j.rotation_euler = ut_e
                j.keyframe_insert("rotation_euler", frame=f)
                lt = rig["joints"].get("LowerTorso")
                if lt is not None:
                    lt.rotation_mode = JOINT_ORDER.get(part, "XYZ")
                    lt.rotation_euler = lt_e
                    lt.keyframe_insert("rotation_euler", frame=f)
            elif is_r15 and part == "Head":
                # Stabilize head slightly against torso sprint pitch
                tor_x = joints_map.get("Torso", (0.0, 0.0, 0.0))[0]
                j.rotation_euler = (e[0] - 0.25 * tor_x + 0.4 * breath, e[1], e[2])
                j.keyframe_insert("rotation_euler", frame=f)
            elif is_r15 and part in ("Left Arm", "Right Arm"):
                abduct = 0.11 if part == "Left Arm" else -0.11
                j.rotation_euler = (e[0], e[1] + abduct + 0.5 * breath, e[2])
                j.keyframe_insert("rotation_euler", frame=f)
            else:
                j.rotation_euler = e
                j.keyframe_insert("rotation_euler", frame=f)

        if is_r15:
            lag1 = frames[max(0, i - 1)]["actors"].get(name, st)["joints"]
            lag2 = frames[max(0, i - 2)]["actors"].get(name, st)["joints"]
            rj = rig["joints"]
            dz = max(0.0, -st["loc"][2]) * 2.2
            for side, r6_arm, r6_leg in (("Left", "Left Arm", "Left Leg"), ("Right", "Right Arm", "Right Leg")):
                arm_e = lag1.get(r6_arm, (0.0, 0.0, 0.0))
                arm_e2 = lag2.get(r6_arm, arm_e)
                la = rj.get(f"{side}LowerArm")
                if la is not None:
                    # 16 deg idle bend up to ~86 deg during sprint pump
                    elbow = min(1.52, 0.28 + max(0.0, arm_e[0]) * 1.05 + max(0.0, -arm_e[0]) * 0.45 + 0.4 * breath)
                    la.rotation_mode = "XYZ"
                    la.rotation_euler = (elbow, 0.0, 0.0)
                    la.keyframe_insert("rotation_euler", frame=f)
                hd = rj.get(f"{side}Hand")
                if hd is not None:
                    wrist = 0.16 * (arm_e[0] - arm_e2[0])
                    hd.rotation_mode = "XYZ"
                    hd.rotation_euler = (wrist, 0.0, 0.0)
                    hd.keyframe_insert("rotation_euler", frame=f)
                leg_e = joints_map.get(r6_leg, (0.0, 0.0, 0.0))
                ll = rj.get(f"{side}LowerLeg")
                if ll is not None:
                    # Bend knee backward strongly on recovery/lift, gentle cushion on stance
                    knee = -min(1.60, 0.14 + max(0.0, leg_e[0]) * 0.85 + max(0.0, -leg_e[0]) * 1.25 + dz)
                    ll.rotation_mode = "XYZ"
                    ll.rotation_euler = (knee, 0.0, 0.0)
                    ll.keyframe_insert("rotation_euler", frame=f)
                    ft = rj.get(f"{side}Foot")
                    if ft is not None:
                        ankle = -0.32 * knee if stride > 0.1 else 0.04
                        ft.rotation_mode = "XYZ"
                        ft.rotation_euler = (ankle, 0.0, 0.0)
                        ft.keyframe_insert("rotation_euler", frame=f)
            # Apply explicit action / per-bone overrides if present
            for bname, bv in {**act_ov, **r15_ov}.items():
                jb = rj.get(bname)
                if jb is not None:
                    jb.rotation_mode = "XYZ"
                    jb.rotation_euler = tuple(bv)
                    jb.keyframe_insert("rotation_euler", frame=f)

    if use_dof and not DRAFT:
        # Target focus distance onto first visible actor's Head if available
        focus_pt = Vector(c["target"])
        fa = fr.get("focus_actor")
        cand_names = ([fa] if fa and fa in fr["actors"] else []) + [n for n in fr["actors"] if n != fa]
        for name in cand_names:
            st = fr["actors"][name]
            if st.get("vis", True) and "Head" in rigs[name]["joints"]:
                bpy.context.view_layer.update()
                focus_pt = rigs[name]["joints"]["Head"].matrix_world.translation.copy()
                break
        D_raw = (Vector(c["pos"]) - focus_pt).length
        D = D_raw if _prev_dof_d is None else (0.7 * _prev_dof_d + 0.3 * D_raw)
        _prev_dof_d = D
        cam.data.dof.focus_distance = D
        cam.data.dof.keyframe_insert("focus_distance", frame=f)
        if DOF == 0:
            h = 2 * D * math.tan(math.radians(c["fov"]) / 2)
            px = _interp(dof_table, h)
            N = auto_fstop(D, c["fov"], px)
            cam.data.dof.aperture_fstop = N if N > 0 else 64.0
            cam.data.dof.keyframe_insert("aperture_fstop", frame=f)
            dof_log.append((f, round(h, 1), round(px, 1), round(N, 2)))
if dof_log:
    print("DOF (frame, framed h, px, f-stop):", dof_log[:: max(1, len(dof_log) // 8)])


CUT_FRAMES = set()
for _i in range(1, len(frames)):
    if frames[_i].get("cut", 0) != frames[_i - 1].get("cut", 0):
        CUT_FRAMES.add(_i + 1)

# visibility of children follows root via a handler (hide_render does not inherit)
# Per-frame timing accumulators
_frame_timings = {"pose_update": 0.0, "vfx_update": 0.0, "render_write": 0.0, "frame_count": 0}

def _apply_frame(scn, *_):
    t_frame_start = time.perf_counter()
    if BLUR > 0 and not DRAFT:
        scn.render.use_motion_blur = (scn.frame_current not in CUT_FRAMES)
    i = max(0, min(len(frames) - 1, scn.frame_current - 1))
    fr = frames[i]
    for name, st in fr["actors"].items():
        vis = st.get("vis", True)
        for ob in rigs[name]["collection"].objects:
            ob.hide_render = not vis
        t_now = (scn.frame_current - 1) / data["fps"]
        for objs, t0, t1 in HELD.get(name, []):
            show = vis and t0 <= t_now <= t1
            for o in objs:
                o.hide_render = not show
        if name in HOLES:
            root, objs = HOLES[name]
            depth = -st["loc"][2]
            show = vis and depth > 0.08
            for o in objs:
                o.hide_render = not show
            if show:
                rad = 1.35 + 0.25 * min(1.0, depth / 2.0) + 0.25 * st.get("girth", 0.0)
                root.location = (st["loc"][0], st["loc"][1], HOLE_Z.get((name, scn.frame_current), 0.0))
                root.scale = (rad, rad, 1.0)
        if name in BUGS:
            _bug_update(name, st, vis, t_now)
        baura.update(name, st, vis, t_now, fr["cam"]["pos"])
        if name in BELLY:
            g = st.get("girth", 0.0)
            BELLY[name].hide_render = (not vis) or g < 0.03
            BELLY[name].scale = (1.0 + 0.22 * g, 1.0 + 1.25 * g, 0.92 - 0.05 * g)   # x wide, y = belly out
        fn = st.get("face")
        if name in face_nodes:
            node, orig = face_nodes[name]
            img = None
            if rigs[name].get("type") == "R15" and orig is not None and orig.filepath:
                orig_dir = os.path.dirname(bpy.path.abspath(orig.filepath))
                exp_name = fn
                if exp_name is None:
                    # Deterministic per-actor blink every ~2.8-3.8s, suppressed if shocked/blink
                    period = 84 + (abs(hash(name)) % 36)
                    phase = (scn.frame_current + (abs(hash(name + "_b")) % period)) % period
                    if phase in (0, 1, 2):
                        exp_name = "blink"
                    elif st.get("talking"):
                        exp_name = ("talking_a", "talking_o", "neutral")[(scn.frame_current // 3) % 3]
                if exp_name:
                    cand = exp_name
                    if cand == "shock":
                        cand = "shocked"
                    exp_p = os.path.join(orig_dir, f"limb_head_{cand}.png")
                    if not os.path.exists(exp_p) and "_" in cand:
                        tail = cand.split("_")[-1]
                        tail = "shocked" if tail == "shock" else tail
                        exp_p = os.path.join(orig_dir, f"limb_head_{tail}.png")
                    if os.path.exists(exp_p):
                        img = bpy.data.images.load(exp_p, check_existing=True)
                    # R15 "neutral" has no limb_head_neutral.png: orig limb_head.png IS the neutral face.
                    # Never fall back to generated R6 faces for R15 rigs (black bg + giant white eyes).
            if img is None and fn and rigs[name].get("type") != "R15":
                img = face_image(fn)
            node.image = img or orig
    t_pose_done = time.perf_counter()
    bsets.update_effects(scn.frame_current, data, fr)
    if not DRAFT:
        _vfx_update(scn.frame_current, fr["cam"]["pos"])
    t_vfx_done = time.perf_counter()
    bsets.update_cutaways(fr["cam"]["pos"], fr["cam"].get("target"))
    bsets.apply_shot_hides(fr.get("cut", 0), (scn.frame_current - 1) / data["fps"])   # per shot, never mid-shot
    t_frame_end = time.perf_counter()
    
    _frame_timings["pose_update"] += (t_pose_done - t_frame_start)
    _frame_timings["vfx_update"] += (t_vfx_done - t_pose_done)
    _frame_timings["frame_count"] += 1


if not DRAFT:
    bsets.build_effects(data)
    _vfx_update = bvfx.build_anime_vfx(scene, data, rigs)
else:
    _vfx_update = lambda *args, **kwargs: None
bsets.precompute_shot_hides(frames, data["fps"])
HOLE_Z = {}                         # (actor, frame) -> floor height under that actor's hole
for _fi, _fr in enumerate(frames):
    for _n in HOLES:
        _st = _fr["actors"].get(_n)
        if _st and _st["loc"][2] < -0.08:
            HOLE_Z[(_n, _fi + 1)] = _ground_z(_st["loc"][0], _st["loc"][1])
bpy.app.handlers.frame_change_pre.append(_apply_frame)

# linear interpolation between the per-frame keys (motion blur samples between frames)
for ob in list(bpy.data.objects) + [cam.data]:
    ad = getattr(ob, "animation_data", None)
    if ad and ad.action:
        try:
            for fc in ad.action.fcurves:
                if fc.data_path == "hide_render":
                    continue
                for kp in fc.keyframe_points:
                    kp.interpolation = "LINEAR"
        except AttributeError:  # Blender 5 layered actions
            for layer in ad.action.layers:
                for strip in layer.strips:
                    for bag in strip.channelbags:
                        for fc in bag.fcurves:
                            if fc.data_path == "hide_render":
                                for kp in fc.keyframe_points:
                                    kp.interpolation = "CONSTANT"
                                continue
                            for kp in fc.keyframe_points:
                                kp.interpolation = "LINEAR"

os.makedirs(outdir, exist_ok=True)
scene.render.filepath = os.path.join(outdir, "")
scene.render.use_file_extension = True
# Export 2D Head screen-space telemetry for face-aware captions & QA
try:
    from bpy_extras.object_utils import world_to_camera_view
    scene_meta = {"fps": data["fps"], "res": RES, "frames": []}
    for _i, _fr in enumerate(frames):
        scene.frame_set(_i + 1)
        bpy.context.view_layer.update()
        hbox = {}
        for _name, _st in _fr["actors"].items():
            if not _st.get("vis", True):
                continue
            _hob = rigs[_name]["parts"].get("Head")
            if _hob is None:
                continue
            _mw = _hob.matrix_world
            _xs, _ys = [], []
            for _co in _hob.bound_box:
                _ndc = world_to_camera_view(scene, cam, _mw @ Vector(_co))
                if _ndc.z > 0.0:
                    _xs.append(_ndc.x)
                    _ys.append(1.0 - _ndc.y)  # y=0 top, y=1 bottom
            if _xs and _ys:
                hbox[_name] = [round(min(_xs), 4), round(min(_ys), 4), round(max(_xs), 4), round(max(_ys), 4)]
        scene_meta["frames"].append({"frame": _i + 1, "t": _fr["t"], "cut": _fr.get("cut", 0), "heads": hbox})
    _meta_path = os.path.join(os.path.dirname(outdir), "scene_meta.json")
    with open(_meta_path, "w") as _mf:
        json.dump(scene_meta, _mf)
    print("WROTE_META", _meta_path)
except Exception as _me:
    print("WARN scene_meta skipped:", _me)
scene.frame_set(scene.frame_start)

print("LOOK", LOOK["name"], "quality", QUALITY, "dof", "auto" if DOF == 0 else DOF, "draft", DRAFT)
t_render_start = time.perf_counter()
bpy.ops.render.render(animation=True)
t_render_end = time.perf_counter()
_frame_timings["render_write"] = t_render_end - t_render_start
print("RENDERED", scene.frame_start, scene.frame_end, "->", outdir)

# Print per-step timing breakdown
if _frame_timings["frame_count"] > 0:
    n = _frame_timings["frame_count"]
    print("PER_FRAME_TIMING (ms): pose_update={:.1f} vfx_update={:.1f} render_write={:.1f} total/frame={:.1f}".format(
        _frame_timings["pose_update"] * 1000 / n,
        _frame_timings["vfx_update"] * 1000 / n,
        _frame_timings["render_write"] * 1000 / n,
        (_frame_timings["pose_update"] + _frame_timings["vfx_update"] + _frame_timings["render_write"]) * 1000 / n
    ))

