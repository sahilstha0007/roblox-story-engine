"""Scary town monsters, built procedurally from Blender primitives (no assets).

Four variants, each inspired by a reference image the user supplied:
  demogorgon  flower-petal head, tooth ring, muscular pale humanoid, lunge pose
  ghost       translucent glowing skeleton girl (Nepali ghost style), sari, ankle bells, wisps
  tall        extremely tall thin shadow figure, long claw arms, pale grinning face
  hunch       hunched side-profile silhouette monster, fringe teeth, moon backlight

Common API:
    objs = scarymonster.build("demogorgon")            # at origin, facing +Y (hunch faces +X)
    objs = scarymonster.build("ghost", loc=(x, y, 0))  # offset position
Returns the list of created objects (for framing points / hide_render).
Heights: demogorgon ~6.1, ghost ~5.6 (floating), tall ~7.2, hunch ~4.6 long.
"""
import math
import random

import bpy
from mathutils import Vector


def _lin(c):
    return tuple(((v + 0.055) / 1.055) ** 2.4 if v > 0.04045 else v / 12.92 for v in c[:3])


def _mat(name, rgb, rough=0.85, metal=0.0, alpha=1.0, emit=None, emit_strength=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (*_lin(rgb), 1.0)
    b.inputs["Roughness"].default_value = rough
    if "Metallic" in b.inputs:
        b.inputs["Metallic"].default_value = metal
    if alpha < 1.0:
        b.inputs["Alpha"].default_value = alpha
        try:
            m.surface_render_method = "DITHERED"
        except Exception:
            pass
    if emit is not None:
        try:
            b.inputs["Emission Color"].default_value = (*_lin(emit), 1.0)
            b.inputs["Emission Strength"].default_value = emit_strength
        except Exception:
            pass
    return m


class B:
    """Tiny primitive builder collecting objects, with a loc offset."""

    def __init__(self, name, loc=(0, 0, 0)):
        self.name = name
        self.L = Vector(loc)
        self.objs = []

    def ball(self, nm, c, r, mat, scale=(1, 1, 1), rot=(0, 0, 0)):
        bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=self.L + Vector(c), rotation=rot)
        o = bpy.context.active_object; o.name = nm; o.scale = scale
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        o.data.materials.append(mat); self.objs.append(o); return o

    def cone(self, nm, c, r1, r2, depth, mat, rot=(0, 0, 0), scale=(1, 1, 1), verts=20):
        bpy.ops.mesh.primitive_cone_add(radius1=r1, radius2=r2, depth=depth, vertices=verts,
                                        location=self.L + Vector(c), rotation=rot)
        o = bpy.context.active_object; o.name = nm; o.scale = scale
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        o.data.materials.append(mat); self.objs.append(o); return o

    def cyl_between(self, nm, p1, p2, r, mat, r2=None):
        a, b = self.L + Vector(p1), self.L + Vector(p2)
        mid = (a + b) / 2; d = b - a
        if r2 is None:
            bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=d.length, location=mid, vertices=16)
        else:
            bpy.ops.mesh.primitive_cone_add(radius1=r, radius2=r2, depth=d.length, location=mid, vertices=16)
        o = bpy.context.active_object; o.name = nm
        o.rotation_mode = "QUATERNION"
        o.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(d.normalized())
        o.data.materials.append(mat); self.objs.append(o); return o

    def cube(self, nm, c, dims, mat, rot=(0, 0, 0), bevel=0.0):
        bpy.ops.mesh.primitive_cube_add(size=2, location=self.L + Vector(c), rotation=rot)
        o = bpy.context.active_object; o.name = nm; o.scale = (dims[0] / 2, dims[1] / 2, dims[2] / 2)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        if bevel > 0:
            mod = o.modifiers.new("bev", "BEVEL"); mod.width = bevel; mod.segments = 3
        o.data.materials.append(mat); self.objs.append(o); return o

    def torus(self, nm, c, major, minor, mat, rot=(0, 0, 0), scale=(1, 1, 1)):
        bpy.ops.mesh.primitive_torus_add(major_radius=major, minor_radius=minor,
                                         location=self.L + Vector(c), rotation=rot)
        o = bpy.context.active_object; o.name = nm; o.scale = scale
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        o.data.materials.append(mat); self.objs.append(o); return o

    def curve(self, nm, points, bevel, mat):
        cu = bpy.data.curves.new(nm, "CURVE")
        cu.dimensions = "3D"; cu.bevel_depth = bevel; cu.bevel_resolution = 3
        sp = cu.splines.new("BEZIER"); sp.bezier_points.add(len(points) - 1)
        for bp, co in zip(sp.bezier_points, points):
            bp.co = self.L + Vector(co); bp.handle_left_type = "AUTO"; bp.handle_right_type = "AUTO"
        cu.materials.append(mat)
        o = bpy.data.objects.new(nm, cu)
        bpy.context.scene.collection.objects.link(o)
        self.objs.append(o); return o


def _demogorgon(b: B):
    skin = _mat(b.name + "_skin", (0.62, 0.58, 0.54), 0.92)
    skin_d = _mat(b.name + "_skin_dark", (0.45, 0.40, 0.37), 0.95)
    petal = _mat(b.name + "_petal", (0.46, 0.18, 0.14), 0.9)
    petal_in = _mat(b.name + "_petal_in", (0.58, 0.27, 0.21), 0.9)
    bone = _mat(b.name + "_bone", (0.85, 0.80, 0.68), 0.55)
    black = _mat(b.name + "_mouth", (0.015, 0.01, 0.01), 0.7)
    # torso segments (leaning forward, lunge)
    b.ball(b.name + "_pelvis", (0, 0, 2.50), 1.0, skin, scale=(0.85, 0.62, 0.75))
    b.ball(b.name + "_waist", (0, 0.25, 3.15), 1.0, skin_d, scale=(0.70, 0.54, 0.68))
    b.ball(b.name + "_chest", (0, 0.55, 3.95), 1.0, skin, scale=(1.05, 0.72, 0.95))
    b.cyl_between(b.name + "_neck", (0, 0.65, 4.35), (0, 0.80, 4.80), 0.34, skin)
    # head base + mouth disc + flower petals + teeth ring
    b.ball(b.name + "_headbase", (0, 0.85, 4.85), 0.55, skin)
    b.ball(b.name + "_mouth", (0, 1.30, 4.82), 1.0, black, scale=(0.52, 0.20, 0.52))
    # face: eyes + pupils + angry brows on/above the mouth disc (petals sit behind as a mane)
    _eye_w = _mat(b.name + "_eyewhite", (0.94, 0.93, 0.90), 0.35)
    for sgn in (-1, 1):
        b.ball(b.name + "_eye", (sgn * 0.24, 1.42, 5.20), 0.13, _eye_w)
        b.ball(b.name + "_pupil", (sgn * 0.24, 1.52, 5.22), 0.065, black)
        b.cube(b.name + "_brow", (sgn * 0.24, 1.40, 5.48), (0.30, 0.06, 0.09), skin_d,
               rot=(0, -sgn * 0.35, 0), bevel=0.02)
    for i in range(6):
        a = math.radians(30 + i * 60)
        dx, dz = math.cos(a), math.sin(a)
        cen = (dx * 0.58, 1.02, 4.82 + dz * 0.58)
        rot = (0, math.atan2(dx, dz), 0)
        b.cone(b.name + "_petal", cen, 0.34, 0.02, 1.15, petal, rot=rot, scale=(1.15, 0.42, 1.0))
        b.cone(b.name + "_petal_in", (cen[0] * 0.92, cen[1] + 0.07, cen[2]), 0.20, 0.015, 0.85,
               petal_in, rot=rot, scale=(1.1, 0.30, 1.0))
    for i in range(14):
        a = math.radians(i * 360 / 14)
        dx, dz = math.cos(a), math.sin(a)
        p = Vector((dx * 0.48, 1.42, 4.95 + dz * 0.48))
        d = Vector((dx * 0.45, 0.85, dz * 0.45)).normalized()
        o = b.cone(b.name + "_tooth", p, 0.045, 0.005, 0.24, bone)
        o.rotation_mode = "QUATERNION"
        o.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(d)
    # arms: front arm reaching forward-down, back arm trailing
    def arm(side, sh, el, wr):
        b.ball(b.name + "_shoulder", sh, 0.42, skin)
        b.cyl_between(b.name + "_uarm", sh, el, 0.30, skin, r2=0.24)
        b.ball(b.name + "_elbow", el, 0.26, skin_d)
        b.cyl_between(b.name + "_farm", el, wr, 0.23, skin, r2=0.17)
        b.ball(b.name + "_hand", wr, 0.30, skin_d, scale=(1.0, 1.15, 0.85))
        for k, dx in enumerate((-0.20, -0.07, 0.07, 0.20)):
            tip = Vector(wr) + Vector((dx * 1.4, 0.42, -0.42))
            b.cyl_between(b.name + "_claw", wr, tip, 0.055, bone, r2=0.008)
    arm(-1, (-1.0, 0.55, 4.10), (-1.55, 1.15, 3.10), (-1.35, 1.75, 2.50))
    arm(1, (1.0, 0.50, 4.05), (1.70, 0.10, 3.20), (1.90, -0.20, 2.45))
    # legs: front leg bent forward, back leg trailing (digitigrade)
    def leg(hip, knee, ankle, foot):
        b.ball(b.name + "_thigh", tuple((Vector(hip) + Vector(knee)) / 2), 0.48, skin,
               scale=(1.0, 1.0, 1.35))
        b.cyl_between(b.name + "_shin", knee, ankle, 0.24, skin_d, r2=0.17)
        b.ball(b.name + "_foot", (foot[0], foot[1], 0.24), 1.0, skin_d, scale=(0.40, 0.55, 0.28))
        for dx in (-0.26, -0.09, 0.09, 0.26):
            b.cyl_between(b.name + "_toeclaw",
                          Vector(foot) + Vector((dx, 0.30, 0.02)),
                          Vector(foot) + Vector((dx * 1.25, 0.62, -0.10)), 0.055, bone, r2=0.008)
    leg((-0.45, 0.15, 2.35), (-0.65, 0.95, 1.55), (-0.55, 0.55, 0.55), (-0.55, 1.02, 0.18))
    leg((0.45, -0.10, 2.35), (0.75, -0.55, 1.50), (0.95, -1.05, 0.65), (0.95, -0.82, 0.18))
    return b.objs


def _ghost(b: B):
    ghost = _mat(b.name + "_ghost", (0.55, 0.85, 0.85), 0.4, alpha=0.42,
                 emit=(0.20, 0.75, 0.75), emit_strength=0.35)
    bone = _mat(b.name + "_bone", (0.90, 0.92, 0.90), 0.6,
                emit=(0.30, 0.75, 0.72), emit_strength=0.4)
    sari = _mat(b.name + "_sari", (0.62, 0.54, 0.52), 0.9, alpha=0.85)
    sari_red = _mat(b.name + "_sari_red", (0.50, 0.16, 0.16), 0.9, alpha=0.88)
    hair_m = _mat(b.name + "_hair", (0.05, 0.04, 0.05), 0.95)
    black = _mat(b.name + "_socket", (0.01, 0.02, 0.02), 0.9)
    gold = _mat(b.name + "_gold", (0.72, 0.53, 0.25), 0.35, metal=0.9)
    flame_m = _mat(b.name + "_flame", (0.30, 0.95, 0.90), 0.5, alpha=0.85,
                   emit=(0.25, 0.95, 0.90), emit_strength=2.6)
    # floating legs (feet pointed, above ground) + skeleton bones inside
    for sx in (-0.32, 0.32):
        b.cyl_between(b.name + "_leg", (sx, 0, 2.05), (sx, 0, 0.95), 0.26, ghost)
        b.cyl_between(b.name + "_legbone", (sx, 0, 2.0), (sx, 0, 1.0), 0.11, bone)
        b.ball(b.name + "_knee", (sx, 0, 1.50), 0.17, bone)
        b.ball(b.name + "_foot", (sx, 0.22, 0.72), 1.0, ghost, scale=(0.30, 0.55, 0.18))
        for tx in (-0.14, 0.0, 0.14):
            b.ball(b.name + "_toe", (sx + tx, 0.52, 0.68), 0.075, ghost)
        b.torus(b.name + "_anklet", (sx, 0, 1.02), 0.30, 0.045, gold, rot=(1.5708, 0, 0))
        for k in range(7):
            a = k / 7 * 6.283
            b.ball(b.name + "_bell", (sx + 0.30 * math.cos(a), 0.30 * math.sin(a), 0.92), 0.055, gold)
    # sari skirt (cone) + jagged hem triangles
    b.cone(b.name + "_skirt", (0, 0, 2.05), 1.05, 0.62, 1.90, sari)
    for i in range(10):
        a = i / 10 * 6.283
        b.cone(b.name + "_hem", (1.02 * math.cos(a), 1.02 * math.sin(a), 0.98), 0.16, 0.01, 0.65,
               sari, rot=(math.sin(a) * 0.5, -math.cos(a) * 0.5, 0))
    # torso ghost + ribcage hoops + sari sash diagonal
    b.ball(b.name + "_chest", (0, 0, 3.45), 1.0, ghost, scale=(0.78, 0.58, 0.95))
    for zz, rr in ((3.05, 0.58), (3.35, 0.64), (3.65, 0.62), (3.92, 0.55)):
        b.torus(b.name + "_rib", (0, 0, zz), rr, 0.065, bone, scale=(1.0, 0.78, 1.0))
# (spine vertebrae removed: read as buttons through the translucent chest)
    b.torus(b.name + "_sash", (0, 0.10, 3.45), 0.78, 0.10, sari_red, rot=(0.45, 0, 0.65),
            scale=(1.0, 0.78, 1.0))
    # arms: left reaching forward, right bent down; bones inside
    def arm(side, sh, el, wr):
        b.cyl_between(b.name + "_arm", sh, el, 0.20, ghost)
        b.cyl_between(b.name + "_armbone", sh, el, 0.085, bone)
        b.cyl_between(b.name + "_farm", el, wr, 0.16, ghost)
        b.cyl_between(b.name + "_farmbone", el, wr, 0.07, bone)
        b.ball(b.name + "_hand", wr, 0.24, ghost, scale=(1.15, 1.25, 0.55))
        for dx in (-0.16, -0.05, 0.05, 0.16):
            b.cyl_between(b.name + "_finger", wr, Vector(wr) + Vector((dx * 1.7, 0.55, -0.55)),
                          0.045, ghost, r2=0.012)
    arm(-1, (-0.80, 0, 3.95), (-1.45, 0.55, 2.95), (-1.60, 1.05, 2.05))
    arm(1, (0.80, 0, 3.95), (1.30, 0.05, 3.15), (1.05, 0.30, 2.45))
    # skull head: bone sphere + jaw + sockets + glowing eyes + forehead diamond + teeth
    b.ball(b.name + "_skull", (0, 0, 4.85), 1.0, bone, scale=(0.62, 0.58, 0.68))
    b.cube(b.name + "_jaw", (0.06, 0.26, 4.28), (0.62, 0.55, 0.30), bone, rot=(0, 0, 0.12), bevel=0.08)
    for sgn in (-1, 1):
        _ssz = (0.13, 0.07, 0.18) if sgn < 0 else (0.16, 0.08, 0.22)
        _sdz = -0.07 if sgn < 0 else 0.07
        b.ball(b.name + "_socket", (sgn * 0.24, 0.48, 4.95 + _sdz), 1.0, black, scale=_ssz)
        b.ball(b.name + "_gloweye", (sgn * 0.24, 0.52, 4.93 + _sdz), 0.058, flame_m)
    b.cone(b.name + "_tilak", (0, 0.56, 5.28), 0.13, 0.01, 0.30, flame_m, rot=(1.5708, 0, 0), verts=4)
    b.ball(b.name + "_mouthdark", (0.03, 0.50, 4.62), 1.0, black, scale=(0.30, 0.10, 0.20))
    for (tx, tl) in ((-0.25, 0.16), (-0.16, 0.10), (-0.07, 0.20), (0.02, 0.12),
                     (0.11, 0.17), (0.20, 0.11), (0.27, 0.19)):
        b.cone(b.name + "_tooth", (tx, 0.62, 4.66 + tx * 0.25 - tl / 2), 0.032, 0.004, tl, bone,
               rot=(3.1416, 0, 0))
    for tx in (-0.18, 0.0, 0.18):
        b.cone(b.name + "_lowtooth", (tx, 0.60, 4.52), 0.028, 0.004, 0.10, bone)
    # wild black hair: scalp cap + strands out/back/down the sides
    b.ball(b.name + "_scalp", (0, -0.16, 5.05), 1.0, hair_m, scale=(0.68, 0.62, 0.62))
    rng = random.Random(11)
    for i in range(14):
        a = rng.uniform(0, 6.283); up = rng.uniform(-0.4, 1.0)
        dx, dy, dz = math.cos(a), math.sin(a) * 0.7 - 0.85, up
        L = math.hypot(dx, dy, dz); dx, dy, dz = dx / L, dy / L, dz / L
        start = Vector((dx * 0.42, -0.10 + dy * 0.30, 5.05 + dz * 0.42))
        if start.y > 0.35 and abs(start.x) < 0.45:  # keep face clear
            continue
        tip = start + Vector((dx, dy, dz)) * rng.uniform(0.9, 1.6)
        b.cyl_between(b.name + "_strand", start, tip, rng.uniform(0.035, 0.065), hair_m, r2=0.012)
    # ghost flames floating around
    for (fx, fy, fz, fs) in ((-1.9, 0.6, 2.6, 0.30), (1.8, 0.4, 3.6, 0.24), (-0.9, 0.75, 5.5, 0.20),
                             (1.15, 0.65, 1.5, 0.26), (-1.5, 0.3, 1.1, 0.22)):
        b.ball(b.name + "_flame", (fx, fy, fz), fs, flame_m, scale=(0.62, 0.62, 1.55))
        b.ball(b.name + "_flame_core", (fx, fy + 0.03, fz - fs * 0.55), fs * 0.42, flame_m,
               scale=(0.62, 0.62, 1.35))
    return b.objs


def _tall(b: B):
    # Research-based redesign (2026-12-15): humanoid-but-wrong proportions,
    # angular silhouette, asymmetry, irregular teeth, void sockets, hunched
    # thrust-forward pose. See MONSTER.md research notes.
    black = _mat(b.name + "_shadow", (0.015, 0.015, 0.018), 0.96)
    black2 = _mat(b.name + "_shadow2", (0.07, 0.07, 0.075), 0.95)
    face_m = _mat(b.name + "_face", (0.58, 0.55, 0.48), 0.92)
    bone = _mat(b.name + "_bone", (0.82, 0.79, 0.70), 0.7)
    socket_m = _mat(b.name + "_socket", (0.0, 0.0, 0.0), 1.0)
    # legs: uneven stance (left stepped forward, right trailing)
    b.cyl_between(b.name + "_thigh_l", (-0.34, 0.05, 3.80), (-0.42, 0.35, 1.90), 0.17, black, r2=0.13)
    b.cyl_between(b.name + "_shin_l", (-0.42, 0.35, 1.90), (-0.38, 0.15, 0.45), 0.13, black, r2=0.10)
    b.ball(b.name + "_foot_l", (-0.36, 0.42, 0.16), 1.0, black, scale=(0.30, 0.52, 0.16))
    b.cyl_between(b.name + "_thigh_r", (0.34, -0.05, 3.70), (0.48, -0.10, 1.80), 0.17, black, r2=0.13)
    b.cyl_between(b.name + "_shin_r", (0.48, -0.10, 1.80), (0.55, -0.25, 0.50), 0.13, black, r2=0.10)
    b.ball(b.name + "_foot_r", (0.56, 0.02, 0.16), 1.0, black, scale=(0.30, 0.52, 0.16))
    # pelvis + hunched torso stack (centres drift forward as they rise)
    b.ball(b.name + "_pelvis", (0, 0.05, 3.85), 1.0, black, scale=(0.58, 0.40, 0.55))
    b.ball(b.name + "_waist", (0, 0.22, 4.55), 1.0, black, scale=(0.50, 0.37, 0.80))
    b.ball(b.name + "_chest", (0, 0.42, 5.45), 1.0, black, scale=(0.60, 0.40, 0.95))
    # protruding rib hoops (silhouette bands, slightly lighter)
    for (rz, ry, rr) in ((4.85, 0.28, 0.52), (5.30, 0.36, 0.57), (5.75, 0.44, 0.55)):
        b.torus(b.name + "_rib", (0, ry, rz), rr, 0.040, black2, scale=(1.0, 0.72, 1.0))
    # long neck thrust forward
    b.cyl_between(b.name + "_neck", (0, 0.52, 6.05), (0, 0.72, 6.65), 0.16, black)
    # spine spikes down the back (silhouette spikes peeking over shoulders)
    for sz in (6.10, 5.60, 5.10, 4.60):
        b.cone(b.name + "_spike", (0, -0.45, sz), 0.14, 0.01, 0.50, black2, rot=(-0.7, 0, 0))
    # arms: left much longer (claws to floor), right shorter; two-segment hooked fingers
    def arm(sgn, sh, el, wr):
        b.ball(b.name + "_shoulder", sh, 0.30, black)
        b.cyl_between(b.name + "_uarm", sh, el, 0.115, black, r2=0.095)
        b.cyl_between(b.name + "_farm", el, wr, 0.095, black, r2=0.075)
        b.ball(b.name + "_hand", wr, 0.20, black, scale=(1.1, 1.2, 0.6))
        for dx in (-0.16, -0.08, 0.0, 0.08, 0.16):
            kn = Vector(wr) + Vector((dx * 1.5, 0.12, -0.38))
            tip = kn + Vector((dx * 1.1, -0.20, -0.42))
            b.cyl_between(b.name + "_finger", wr, kn, 0.032, black, r2=0.026)
            b.cyl_between(b.name + "_finger2", kn, tip, 0.026, black, r2=0.005)
    arm(-1, (-0.58, 0.42, 5.95), (-0.85, 0.55, 3.40), (-0.80, 0.62, 0.85))
    arm(1, (0.58, 0.42, 6.20), (0.85, 0.30, 3.90), (0.75, 0.45, 2.00))
    # head thrust forward/down: black elongated skull + pale face front
    b.ball(b.name + "_head", (0, 0.78, 7.05), 1.0, black, scale=(0.40, 0.38, 0.62))
    b.ball(b.name + "_face", (0, 0.98, 7.02), 1.0, face_m, scale=(0.34, 0.28, 0.54))
    # asymmetric void eye sockets (left lower/smaller, right higher/bigger)
    b.ball(b.name + "_socket_l", (-0.16, 1.22, 6.92), 1.0, socket_m, scale=(0.09, 0.05, 0.14))
    b.ball(b.name + "_socket_r", (0.17, 1.24, 7.10), 1.0, socket_m, scale=(0.115, 0.05, 0.19))
    for sgn in (-1, 1):
        b.ball(b.name + "_nosehole", (sgn * 0.06, 1.26, 6.78), 0.04, socket_m, scale=(1.0, 0.5, 1.4))
    # slanted grin: dark mouth + irregular tooth lengths, one missing tooth (gap at 0.11)
    b.cube(b.name + "_mouthdark", (0, 1.22, 6.62), (0.52, 0.08, 0.30), socket_m)
    for (tx, tl) in ((-0.24, 0.20), (-0.17, 0.13), (-0.10, 0.22), (-0.03, 0.12),
                     (0.04, 0.19), (0.19, 0.24), (0.26, 0.14)):
        b.cone(b.name + "_tooth", (tx, 1.28, 6.68 + tx * 0.30 - tl / 2), 0.030, 0.004, tl, bone,
               rot=(3.1416, 0, 0))
    # wild hair: strands beside the face + one strand drooping over the right eye
    for (hx1, hy1, hz1, hx2, hy2, hz2) in [
            (-0.32, 0.85, 7.45, -0.44, 1.05, 6.55), (0.30, 0.85, 7.50, 0.42, 1.02, 6.60),
            (-0.38, 0.70, 7.20, -0.50, 0.95, 6.30), (0.38, 0.70, 7.25, 0.52, 0.92, 6.35),
            (0.24, 1.05, 7.35, 0.27, 1.30, 6.95), (-0.28, 1.00, 7.40, -0.36, 1.22, 6.70)]:
        b.cyl_between(b.name + "_hairstrand", (hx1, hy1, hz1), (hx2, hy2, hz2), 0.045, black, r2=0.010)
    return b.objs


def _hunch(b: B):
    # Faces +X (side profile to a +Y camera). Silhouette material, moon-lit.
    skin = _mat(b.name + "_skin", (0.020, 0.025, 0.030), 1.0)
    edge = _mat(b.name + "_edge", (0.10, 0.11, 0.12), 0.9)
    bone = _mat(b.name + "_bone", (0.55, 0.55, 0.50), 0.8)
    # pelvis + hunched torso (tilted forward)
    b.ball(b.name + "_pelvis", (-0.30, 0, 2.20), 1.0, skin, scale=(0.95, 0.62, 0.80))
    b.ball(b.name + "_torso", (0.70, 0, 3.10), 1.0, skin, scale=(1.25, 0.72, 1.05),
           rot=(0, -0.45, 0))
    # huge drooping head, long in +X, tilted down; fringe teeth under front edge
    b.ball(b.name + "_head", (1.95, 0, 3.55), 1.0, skin, scale=(1.25, 0.62, 0.72),
           rot=(0, -0.35, 0))
    for i in range(9):
        fx = 1.05 + i * 0.20
        b.cone(b.name + "_fringe", (fx, 0, 3.02 - abs(i - 4) * 0.03), 0.055, 0.008, 0.42, bone,
               rot=(3.1416, 0, 0))
    # neck/shoulder hump
    b.ball(b.name + "_hump", (1.05, 0, 3.75), 1.0, skin, scale=(0.85, 0.62, 0.75))
    # long reaching arm (camera side, +Y) with long claws
    sh = (1.05, 0.42, 3.30); el = (1.70, 0.52, 1.95); wr = (2.30, 0.55, 1.05)
    b.cyl_between(b.name + "_uarm", sh, el, 0.20, skin, r2=0.15)
    b.cyl_between(b.name + "_farm", el, wr, 0.14, skin, r2=0.10)
    b.ball(b.name + "_hand", wr, 0.26, skin, scale=(1.25, 0.7, 0.8))
    for k, dx in enumerate((-0.30, -0.10, 0.10, 0.30)):
        b.cyl_between(b.name + "_claw", wr, Vector(wr) + Vector((0.55, dx * 0.4, -0.62)),
                      0.045, edge, r2=0.006)
    # far arm trailing back-down
    b.cyl_between(b.name + "_uarm_far", (0.55, -0.42, 3.05), (0.10, -0.55, 2.05), 0.17, skin, r2=0.12)
    b.cyl_between(b.name + "_farm_far", (0.10, -0.55, 2.05), (-0.35, -0.58, 1.20), 0.12, skin, r2=0.08)
    # digitigrade legs
    for sy in (-0.34, 0.34):
        hip = (-0.30, sy, 2.10); knee = (-0.95, sy, 1.30); ank = (-0.35, sy, 0.55); foot = (0.10, sy, 0.16)
        b.cyl_between(b.name + "_thigh", hip, knee, 0.30, skin, r2=0.20)
        b.cyl_between(b.name + "_shin", knee, ank, 0.17, skin, r2=0.12)
        b.ball(b.name + "_foot", foot, 1.0, skin, scale=(0.55, 0.34, 0.18))
        for dz in (-0.16, 0.0, 0.16):
            b.cyl_between(b.name + "_toeclaw", Vector(foot) + Vector((0.35, dz, 0.02)),
                          Vector(foot) + Vector((0.72, dz * 1.2, -0.08)), 0.045, edge, r2=0.007)
    # spine spikes along the hunch
    for (sx, sz) in [(1.45, 4.25), (0.95, 4.05), (0.35, 3.70), (-0.25, 3.25), (-0.80, 2.75)]:
        b.cone(b.name + "_spike", (sx, 0, sz), 0.17, 0.01, 0.55, edge, rot=(0, -0.7, 0))
    # tail to the back
    b.curve(b.name + "_tail",
            [Vector((-0.95, 0, 2.0)), Vector((-1.75, 0.15, 1.35)), Vector((-2.25, 0.35, 0.80))],
            0.13, skin)
    return b.objs



def _brute(b: B):
    # Heavy brute formula (Blair): small head sunk between shoulders, huge jaw,
    # barrel chest, tiny hips, short legs, long heavy arms, big fists.
    hide = _mat(b.name + "_hide", (0.38, 0.33, 0.28), 0.92)
    hide_d = _mat(b.name + "_hide_dark", (0.26, 0.22, 0.19), 0.95)
    belly_m = _mat(b.name + "_belly", (0.55, 0.46, 0.36), 0.9)
    bone = _mat(b.name + "_bone", (0.85, 0.80, 0.68), 0.55)
    black = _mat(b.name + "_mouth", (0.02, 0.015, 0.015), 0.7)
    socket_m = _mat(b.name + "_socket", (0.0, 0.0, 0.0), 1.0)
    eye_m = _mat(b.name + "_eye", (0.55, 0.08, 0.06), 0.4, emit=(0.85, 0.12, 0.08), emit_strength=2.2)
    # short thick pillar legs, wide planted stance, big feet + toe claws
    for sx in (-0.80, 0.80):
        b.cyl_between(b.name + "_thigh", (sx * 0.7, 0, 2.30), (sx, 0.15, 1.25), 0.52, hide, r2=0.42)
        b.cyl_between(b.name + "_shin", (sx, 0.15, 1.25), (sx, 0.05, 0.55), 0.40, hide_d, r2=0.34)
        b.ball(b.name + "_foot", (sx, 0.38, 0.24), 1.0, hide_d, scale=(0.55, 0.75, 0.28))
        for tx in (-0.30, 0.0, 0.30):
            b.cyl_between(b.name + "_toeclaw", (sx + tx, 0.85, 0.22), (sx + tx * 1.25, 1.18, 0.06),
                          0.10, bone, r2=0.015)
    # tiny hips vs barrel chest (weight sits high)
    b.ball(b.name + "_pelvis", (0, 0, 2.45), 1.0, hide_d, scale=(0.95, 0.68, 0.62))
    b.ball(b.name + "_belly", (0, 0.55, 3.15), 1.0, belly_m, scale=(1.05, 0.62, 0.95))
    b.ball(b.name + "_chest", (0, 0.10, 3.85), 1.0, hide, scale=(1.50, 1.02, 1.30))
    b.ball(b.name + "_pec_l", (-0.62, 0.88, 4.35), 1.0, hide, scale=(0.68, 0.38, 0.62))
    b.ball(b.name + "_pec_r", (0.62, 0.88, 4.35), 1.0, hide, scale=(0.68, 0.38, 0.62))
    b.ball(b.name + "_hump", (0, -0.35, 4.95), 1.0, hide_d, scale=(1.35, 0.85, 0.85))
    # massive shoulders + long heavy arms + big fists with thick knuckle claws
    def arm(sgn, sh, el, wr):
        b.ball(b.name + "_shoulder", sh, 0.78, hide_d)
        b.cyl_between(b.name + "_uarm", sh, el, 0.48, hide, r2=0.40)
        b.ball(b.name + "_elbow", el, 0.42, hide_d)
        b.cyl_between(b.name + "_farm", el, wr, 0.40, hide, r2=0.34)
        b.ball(b.name + "_fist", wr, 0.58, hide_d, scale=(1.15, 1.0, 1.1))
        for dx in (-0.30, -0.10, 0.10, 0.30):
            b.cyl_between(b.name + "_knuckleclaw", Vector(wr) + Vector((dx * 1.3, 0.30, -0.38)),
                          Vector(wr) + Vector((dx * 1.7, 0.52, -0.85)), 0.10, bone, r2=0.015)
    arm(-1, (-1.45, 0.05, 4.75), (-2.05, 0.20, 3.15), (-1.95, 0.40, 1.75))
    arm(1, (1.45, 0.05, 4.75), (2.05, 0.20, 3.15), (1.95, 0.40, 1.75))
    # short thick neck mostly hidden
    b.cyl_between(b.name + "_neck", (0, 0.35, 4.90), (0, 0.55, 5.35), 0.45, hide_d)
    # small head sunk between shoulders, thrust forward
    b.ball(b.name + "_head", (0, 0.62, 5.45), 1.0, hide, scale=(0.68, 0.62, 0.62))
    b.ball(b.name + "_muzzle", (0, 1.05, 5.65), 1.0, hide_d, scale=(0.45, 0.35, 0.40))
    # heavy brow ridge overhanging deep-set tiny red eyes
    b.cube(b.name + "_browridge", (0, 1.12, 5.78), (0.95, 0.18, 0.28), hide_d, bevel=0.05)
    for sgn in (-1, 1):
        b.ball(b.name + "_socket", (sgn * 0.26, 1.18, 5.82), 1.0, socket_m, scale=(0.16, 0.07, 0.12))
        b.ball(b.name + "_eye", (sgn * 0.26, 1.24, 5.90), 0.045, eye_m)
        b.ball(b.name + "_nostril", (sgn * 0.14, 1.28, 5.95), 1.0, socket_m, scale=(0.09, 0.05, 0.07))
    # HUGE jaw: lower jaw ellipsoid forward, wide dark mouth, big teeth + corner tusks
    b.ball(b.name + "_jaw", (0, 0.98, 5.05), 1.0, hide_d, scale=(0.58, 0.42, 0.45))
    b.cube(b.name + "_mouth", (0, 1.38, 5.42), (0.95, 0.12, 0.42), black)
    for (tx, tl) in ((-0.36, 0.42), (-0.22, 0.30), (-0.08, 0.38), (0.06, 0.28), (0.20, 0.36), (0.34, 0.44)):
        b.cone(b.name + "_tooth", (tx, 1.40, 5.52 - tl / 2 + 0.10), 0.07, 0.008, tl, bone,
               rot=(3.1416, 0, 0))
    for sgn in (-1, 1):
        b.cone(b.name + "_tusk", (sgn * 0.38, 1.35, 5.18), 0.09, 0.01, 0.42, bone, rot=(0.5, 0, 0))
    # spine spikes down the humped back (silhouette over shoulders)
    for (sz, sy) in ((5.55, -0.85), (5.05, -1.0), (4.50, -1.05), (3.95, -0.95), (3.40, -0.80)):
        b.cone(b.name + "_spike", (0, sy, sz), 0.20, 0.02, 0.68, hide_d, rot=(-0.7, 0, 0))
    # warts/bumps on shoulders and arms
    for (wx, wy, wz, wr) in [(-1.70, 0.55, 4.90, 0.14), (1.62, 0.60, 4.70, 0.11), (-0.95, 0.95, 4.45, 0.10),
                             (0.95, 0.98, 4.30, 0.09), (-2.05, 0.35, 3.30, 0.12), (2.10, 0.38, 3.25, 0.10)]:
        b.ball(b.name + "_wart", (wx, wy, wz), wr, hide_d)
    # short thick tail sweeping out the side
    b.curve(b.name + "_tail",
            [Vector((0, -0.75, 2.40)), Vector((1.15, -1.25, 1.75)), Vector((1.95, -0.85, 1.15)),
             Vector((2.25, -0.15, 0.85))], 0.20, hide_d)
    b.cone(b.name + "_tailtip", (2.28, 0.02, 0.82), 0.20, 0.02, 0.42, hide_d, rot=(1.2, 0, 0))
    return b.objs



def _ghostdread(b: B):
    # Bulky-danger ghost (2026-12-15): hunched thrust-forward ghost girl,
    # void eyes, screaming irregular teeth, raised claw arm, torn dark sari.
    ghost = _mat(b.name + "_ghost", (0.55, 0.85, 0.85), 0.4, alpha=0.38,
                 emit=(0.20, 0.75, 0.75), emit_strength=0.75)
    bone = _mat(b.name + "_bone", (0.90, 0.92, 0.90), 0.6,
                emit=(0.30, 0.75, 0.72), emit_strength=0.4)
    sari = _mat(b.name + "_sari", (0.30, 0.26, 0.26), 0.9, alpha=0.88)
    sari_red = _mat(b.name + "_sari_red", (0.35, 0.08, 0.08), 0.9, alpha=0.9)
    hair_m = _mat(b.name + "_hair", (0.04, 0.035, 0.04), 0.95)
    black = _mat(b.name + "_socket", (0.0, 0.0, 0.0), 1.0)
    gold = _mat(b.name + "_gold", (0.72, 0.53, 0.25), 0.35, metal=0.9)
    flame_m = _mat(b.name + "_flame", (0.30, 0.95, 0.90), 0.5, alpha=0.85,
                   emit=(0.25, 0.95, 0.90), emit_strength=2.8)
    tongue_m = _mat(b.name + "_tongue", (0.45, 0.12, 0.12), 0.7)
    # legs: left stepping forward/down, right trailing (floating, pointed feet)
    b.cyl_between(b.name + "_thigh_l", (-0.32, 0.10, 2.00), (-0.45, 0.65, 1.35), 0.26, ghost)
    b.cyl_between(b.name + "_shin_l", (-0.45, 0.65, 1.35), (-0.40, 0.95, 0.75), 0.20, ghost)
    b.cyl_between(b.name + "_legbone_l", (-0.32, 0.10, 1.95), (-0.40, 0.95, 0.80), 0.09, bone)
    b.ball(b.name + "_foot_l", (-0.40, 1.25, 0.62), 1.0, ghost, scale=(0.30, 0.55, 0.18))
    b.cyl_between(b.name + "_thigh_r", (0.32, -0.10, 2.00), (0.55, -0.50, 1.40), 0.26, ghost)
    b.cyl_between(b.name + "_shin_r", (0.55, -0.50, 1.40), (0.70, -0.75, 0.90), 0.20, ghost)
    b.cyl_between(b.name + "_legbone_r", (0.38, -0.12, 1.95), (0.68, -0.72, 0.95), 0.09, bone)
    b.ball(b.name + "_foot_r", (0.72, -0.45, 0.75), 1.0, ghost, scale=(0.30, 0.55, 0.18))
    for (ax, ay) in ((-0.40, 1.25), (0.72, -0.45)):
        b.torus(b.name + "_anklet", (ax, ay - 0.25, 0.92), 0.30, 0.045, gold, rot=(1.5708, 0, 0))
        for k in range(7):
            a = k / 7 * 6.283
            b.ball(b.name + "_bell", (ax + 0.30 * math.cos(a), ay - 0.25 + 0.30 * math.sin(a), 0.82), 0.055, gold)
    # torn sari skirt (tilted forward) + jagged hem
    b.cone(b.name + "_skirt", (0, 0.25, 2.00), 1.05, 0.62, 1.90, sari, rot=(0.18, 0, 0))
    for i in range(10):
        a = i / 10 * 6.283
        b.cone(b.name + "_hem", (1.02 * math.cos(a), 0.25 + 1.02 * math.sin(a) * 0.9, 0.95),
               0.16, 0.01, 0.65, sari, rot=(math.sin(a) * 0.5, -math.cos(a) * 0.5, 0))
    # hunched torso stack drifting forward + rib hoops + spine vertebrae inside
    b.ball(b.name + "_chest", (0, 0.30, 3.45), 1.0, ghost, scale=(0.80, 0.60, 0.98), rot=(-0.30, 0, 0))
    b.ball(b.name + "_waist", (0, 0.15, 2.55), 1.0, ghost, scale=(0.62, 0.48, 0.75))
    for (rz, ry, rr) in ((3.05, 0.22, 0.58), (3.45, 0.32, 0.64), (3.85, 0.42, 0.60), (4.20, 0.50, 0.52)):
        b.torus(b.name + "_rib", (0, ry, rz), rr, 0.065, bone, scale=(1.0, 0.78, 1.0))
    for vz in (3.00, 3.35, 3.70, 4.05, 4.40):
        b.ball(b.name + "_vertebra", (0, 0.18, vz), 0.085, bone)
    b.torus(b.name + "_sash", (0, 0.35, 3.45), 0.78, 0.10, sari_red, rot=(0.45, 0, 0.65), scale=(1.0, 0.78, 1.0))
    # arms: left raised reaching toward camera, right trailing down
    def arm(sgn, sh, el, wr, reach):
        b.cyl_between(b.name + "_uarm", sh, el, 0.20, ghost)
        b.cyl_between(b.name + "_uarmbone", sh, el, 0.085, bone)
        b.cyl_between(b.name + "_farm", el, wr, 0.16, ghost)
        b.cyl_between(b.name + "_farmbone", el, wr, 0.07, bone)
        b.ball(b.name + "_hand", wr, 0.24, ghost, scale=(1.15, 1.25, 0.55))
        for dx in (-0.16, -0.05, 0.05, 0.16):
            kn = Vector(wr) + Vector((dx * 1.5, 0.38, -0.30))
            tip = kn + Vector((dx * 1.1, -0.20, -0.42)) if reach else kn + Vector((dx * 1.4, 0.10, -0.55))
            b.cyl_between(b.name + "_finger", wr, kn, 0.045, ghost, r2=0.030)
            b.cyl_between(b.name + "_finger2", kn, tip, 0.030, ghost, r2=0.006)
    arm(-1, (-0.80, 0.25, 3.95), (-1.45, 0.85, 3.60), (-1.55, 1.45, 4.15), True)
    arm(1, (0.80, 0.10, 3.90), (1.35, -0.10, 2.80), (1.25, 0.20, 1.90), False)
    # neck thrust forward + skull head tilted down/side
    b.cyl_between(b.name + "_neck", (0, 0.45, 4.20), (0, 0.72, 4.70), 0.20, ghost)
    b.cyl_between(b.name + "_neckbone", (0, 0.45, 4.25), (0, 0.70, 4.65), 0.09, bone)
    b.ball(b.name + "_skull", (0, 0.85, 4.90), 1.0, bone, scale=(0.60, 0.56, 0.66), rot=(-0.35, 0, 0.12))
    b.cube(b.name + "_jaw", (0.06, 0.98, 4.42), (0.60, 0.52, 0.28), bone, rot=(0, 0, 0.12), bevel=0.08)
    # asymmetric void sockets + pinpoint glowing pupils low-in (staring down)
    b.ball(b.name + "_socket_l", (-0.24, 1.38, 5.00), 1.0, black, scale=(0.20, 0.09, 0.26))
    b.ball(b.name + "_socket_r", (0.25, 1.40, 5.24), 1.0, black, scale=(0.24, 0.09, 0.30))
    b.ball(b.name + "_pupil_l", (-0.22, 1.50, 4.98), 0.045, flame_m)
    b.ball(b.name + "_pupil_r", (0.27, 1.52, 5.20), 0.045, flame_m)
    b.cone(b.name + "_tilak", (0, 1.42, 5.42), 0.13, 0.01, 0.30, flame_m, rot=(1.5708, 0, 0), verts=4)
    for sgn in (-1, 1):
        b.ball(b.name + "_nostril", (sgn * 0.07, 1.40, 4.82), 1.0, black, scale=(0.07, 0.04, 0.10))
    # screaming mouth: black maw + tongue + irregular teeth (one gap) + lower teeth
    b.ball(b.name + "_mouth", (0.03, 1.42, 4.78), 1.0, black, scale=(0.42, 0.19, 0.32))
    b.ball(b.name + "_tongue", (0.02, 1.42, 4.78), 1.0, tongue_m, scale=(0.20, 0.09, 0.14))
    for (tx, tl) in ((-0.26, 0.40), (-0.17, 0.28), (-0.08, 0.48), (0.02, 0.32),
                     (0.11, 0.42), (0.20, 0.26), (0.28, 0.46)):
        b.cone(b.name + "_tooth", (tx, 1.48, 4.92 + tx * 0.20 - tl / 2), 0.034, 0.004, tl, bone,
               rot=(3.1416, 0, 0))
    for tx in (-0.18, 0.0, 0.18):
        b.cone(b.name + "_lowtooth", (tx, 1.46, 4.58), 0.028, 0.004, 0.14, bone)
    # wild hair: scalp + thick strands (one drooping over the right eye)
    b.ball(b.name + "_scalp", (0, 0.55, 5.15), 1.0, hair_m, scale=(0.66, 0.60, 0.60))
    strand_pts = [
        (-0.42, 0.65, 5.30, -0.62, 0.95, 4.35), (0.42, 0.65, 5.30, 0.62, 0.90, 4.40),
        (-0.52, 0.45, 5.05, -0.78, 0.55, 4.05), (0.52, 0.45, 5.05, 0.80, 0.50, 4.10),
        (-0.20, 0.45, 5.55, -0.30, 0.75, 4.55), (0.15, 0.40, 5.60, 0.30, 0.80, 4.70),
        (0.28, 1.30, 5.55, 0.30, 1.48, 5.02), (-0.26, 1.10, 7.30, -0.28, 1.45, 5.05), (-0.55, 0.30, 4.85, -0.95, 0.10, 4.30),
        (0.58, 0.70, 5.15, 0.95, 0.85, 4.45), (0.0, 0.35, 5.60, -0.10, 0.55, 4.85),
    ]
    for (x1, y1, z1, x2, y2, z2) in strand_pts:
        b.cyl_between(b.name + "_strand", (x1, y1, z1), (x2, y2, z2), 0.055, hair_m, r2=0.010)
    # flame wisps around hands/head/feet
    for (fx, fy, fz, fs) in ((-1.9, 1.6, 4.3, 0.30), (1.7, 0.7, 3.3, 0.24), (-0.8, 1.15, 5.9, 0.20),
                             (1.1, 1.0, 1.6, 0.28), (-1.35, 0.4, 1.2, 0.24), (0.7, 1.3, 5.6, 0.18)):
        b.ball(b.name + "_flame", (fx, fy, fz), fs, flame_m, scale=(0.58, 0.58, 1.65))
        b.ball(b.name + "_flame_core", (fx, fy + 0.03, fz - fs * 0.5), fs * 0.45, flame_m,
               scale=(0.62, 0.62, 1.35))
    return b.objs



def _englishghost(b: B):
    # English-horror white-lady ghost: pale corpse skin, hair veil over the
    # forehead, void eye sockets peeking under the fringe, small screaming
    # mouth, long white Victorian nightgown, bare pointed feet, claw hands.
    skin = _mat(b.name + "_skin", (0.72, 0.70, 0.66), 0.9)
    skin_d = _mat(b.name + "_skin_dark", (0.55, 0.52, 0.47), 0.95)
    dress = _mat(b.name + "_dress", (0.78, 0.76, 0.70), 1.0)
    dress_d = _mat(b.name + "_dress_dark", (0.55, 0.53, 0.48), 1.0)
    hair_m = _mat(b.name + "_hair", (0.03, 0.03, 0.035), 0.95)
    black = _mat(b.name + "_socket", (0.0, 0.0, 0.0), 1.0)
    bone = _mat(b.name + "_bone", (0.82, 0.80, 0.72), 0.7)
    # bare shins + pointed floating feet below the gown hem
    for sx in (-0.28, 0.28):
        b.cyl_between(b.name + "_shin", (sx, 0.20, 0.95), (sx, 0.45, 0.55), 0.13, skin, r2=0.10)
        b.ball(b.name + "_foot", (sx, 0.58, 0.38), 1.0, skin, scale=(0.19, 0.48, 0.14))
    # long white nightgown: bodice + flowing cone skirt + jagged hem triangles
    b.cyl_between(b.name + "_torso", (0, 0.08, 3.30), (0, 0.22, 4.30), 0.55, dress, r2=0.48)
    b.ball(b.name + "_bodice", (0, 0.14, 4.05), 1.0, dress, scale=(0.58, 0.40, 0.75))
    b.cone(b.name + "_skirt", (0, 0.15, 2.00), 1.05, 0.52, 2.30, dress)
    for i in range(9):
        a = i / 9 * 6.283
        b.cone(b.name + "_hem", (1.02 * math.cos(a), 0.15 + 1.02 * math.sin(a), 0.82),
               0.12, 0.01, 0.32, dress_d, rot=(math.sin(a) * 0.5, -math.cos(a) * 0.5, 0))
    # lace collar torus at the neck
    b.torus(b.name + "_collar", (0, 0.28, 4.45), 0.34, 0.07, dress, rot=(0.40, 0, 0), scale=(1.0, 0.85, 0.7))
    # long thin neck + elongated pale head thrust slightly forward/down
    b.cyl_between(b.name + "_neck", (0, 0.15, 4.35), (0, 0.30, 4.75), 0.14, skin)
    b.ball(b.name + "_head", (0, 0.30, 5.15), 1.0, skin, scale=(0.52, 0.50, 0.62))
    # hair mass + front veil hanging over the forehead to just above the eyes
    b.ball(b.name + "_scalp", (0, 0.12, 5.35), 1.0, hair_m, scale=(0.58, 0.52, 0.55))
    b.ball(b.name + "_veil", (0, 0.45, 5.55), 1.0, hair_m, scale=(0.52, 0.16, 0.38))
    for fx in (-0.32, -0.16, 0.0, 0.16, 0.32):
        b.cyl_between(b.name + "_fringe", (fx, 0.60, 5.20), (fx * 1.08, 0.68, 4.92), 0.040, hair_m, r2=0.010)
    # void eye sockets peeking under the fringe (asymmetric heights) + pinpoint glints
    b.ball(b.name + "_socket_l", (-0.20, 0.72, 5.02), 1.0, black, scale=(0.10, 0.06, 0.15))
    b.ball(b.name + "_socket_r", (0.20, 0.74, 5.14), 1.0, black, scale=(0.13, 0.06, 0.19))
    b.ball(b.name + "_glint_l", (-0.20, 0.79, 5.00), 0.030, bone)
    b.ball(b.name + "_glint_r", (0.20, 0.81, 5.12), 0.030, bone)
    for sgn in (-1, 1):
        b.ball(b.name + "_nostril", (sgn * 0.06, 0.80, 4.88), 1.0, black, scale=(0.035, 0.025, 0.055))
    # small dark screaming mouth (restrained O, not a grin)
    b.ball(b.name + "_mouth", (0.02, 0.78, 4.62), 1.0, black, scale=(0.085, 0.055, 0.11))
    # long hair strands: beside the face to the chest, sides to the waist
    strand_pts = [
        (-0.48, 0.45, 5.45, -0.60, 0.70, 4.30), (0.48, 0.45, 5.45, 0.62, 0.65, 4.35),
        (-0.55, 0.20, 5.20, -0.80, 0.30, 3.70), (0.55, 0.20, 5.20, 0.82, 0.25, 3.75),
        (-0.35, 0.55, 5.60, -0.42, 0.85, 4.60), (0.35, 0.55, 5.60, 0.45, 0.80, 4.65),
        (-0.15, 0.30, 5.70, -0.22, 0.45, 4.90), (0.18, 0.28, 5.70, 0.26, 0.42, 4.95),
        (-0.62, -0.05, 5.00, -0.95, -0.20, 3.60), (0.62, -0.05, 5.00, 0.98, -0.15, 3.65),
    ]
    for (x1, y1, z1, x2, y2, z2) in strand_pts:
        _mx, _my, _mz = (x1 + x2) / 2, (y1 + y2) / 2, (z1 + z2) / 2
        _sgn = 1 if x1 >= 0 else -1
        b.cyl_between(b.name + "_strand", (x1, y1, z1), (_mx + _sgn * 0.10, _my + 0.06, _mz), 0.050, hair_m, r2=0.038)
        b.cyl_between(b.name + "_strand2", (_mx + _sgn * 0.10, _my + 0.06, _mz), (x2, y2, z2), 0.038, hair_m, r2=0.010)
    # arms: white sleeves to the elbow, bare pale forearms, long black claw fingers
    def arm(sgn, sh, el, wr, reach):
        b.ball(b.name + "_shoulder", sh, 0.24, dress)
        b.cyl_between(b.name + "_sleeve", sh, el, 0.20, dress, r2=0.16)
        b.ball(b.name + "_elbow", el, 0.15, skin)
        b.cyl_between(b.name + "_farm", el, wr, 0.13, skin, r2=0.10)
        b.ball(b.name + "_hand", wr, 0.22, skin, scale=(1.1, 1.25, 0.55))
        for dx in (-0.16, -0.08, 0.0, 0.08, 0.16):
            kn = Vector(wr) + Vector((dx * 1.4, 0.30, -0.38))
            tip = kn + Vector((dx * 1.1, 0.30 if reach else -0.05, -0.45))
            b.cyl_between(b.name + "_finger", wr, kn, 0.040, skin, r2=0.030)
            b.cyl_between(b.name + "_nail", kn, tip, 0.030, black, r2=0.004)
    arm(-1, (-0.60, 0.15, 4.30), (-0.95, 0.55, 3.40), (-1.05, 0.95, 2.60), True)
    arm(1, (0.60, 0.05, 4.35), (0.85, -0.10, 3.20), (0.80, 0.10, 2.20), False)
    return b.objs



def _clown(b: B):
    # Horror clown (Joker-inspired original): white face paint, huge red grin,
    # dark eye makeup, green slicked hair, purple suit, oversized red shoes,
    # white gloves, balloon in the lowered hand, other hand raised waving.
    face_m = _mat(b.name + "_facepaint", (0.92, 0.90, 0.86), 0.6)
    hair_m = _mat(b.name + "_hair", (0.10, 0.38, 0.22), 0.85)
    suit = _mat(b.name + "_suit", (0.32, 0.14, 0.42), 0.85)
    suit_d = _mat(b.name + "_suit_dark", (0.22, 0.09, 0.30), 0.9)
    vest_m = _mat(b.name + "_vest", (0.12, 0.30, 0.18), 0.85)
    shirt = _mat(b.name + "_shirt", (0.92, 0.90, 0.85), 0.8)
    red_m = _mat(b.name + "_red", (0.62, 0.10, 0.12), 0.5)
    shoe_m = _mat(b.name + "_shoe", (0.55, 0.08, 0.10), 0.35)
    glove = _mat(b.name + "_glove", (0.94, 0.93, 0.90), 0.7)
    black = _mat(b.name + "_black", (0.01, 0.01, 0.01), 0.9)
    bone = _mat(b.name + "_bone", (0.88, 0.85, 0.78), 0.6)
    balloon_m = _mat(b.name + "_balloon", (0.62, 0.10, 0.12), 0.25)
    # suit legs (dark purple) + oversized red clown shoes
    for sx in (-0.38, 0.38):
        b.cyl_between(b.name + "_leg", (sx, 0, 2.90), (sx * 1.15, 0.10, 0.65), 0.24, suit_d, r2=0.19)
        b.ball(b.name + "_shoe", (sx * 1.15, 0.42, 0.28), 1.0, shoe_m, scale=(0.42, 0.82, 0.30))
        b.ball(b.name + "_shoetoe", (sx * 1.15, 0.95, 0.22), 0.26, shoe_m)
    # pelvis + suit torso jacket + green waistcoat front + white shirt front
    b.ball(b.name + "_pelvis", (0, 0, 3.00), 1.0, suit_d, scale=(0.72, 0.50, 0.62))
    b.ball(b.name + "_torso", (0, 0.05, 3.85), 1.0, suit, scale=(0.78, 0.52, 1.05))
    b.cube(b.name + "_vest", (0, 0.48, 3.85), (0.62, 0.18, 1.35), vest_m, rot=(0.10, 0, 0), bevel=0.06)
    b.cube(b.name + "_shirtfront", (0, 0.54, 4.25), (0.34, 0.14, 0.85), shirt, rot=(0.15, 0, 0), bevel=0.04)
    # bowtie at the neck (centre knot + two tapered wings)
    b.ball(b.name + "_bowtie_knot", (0, 0.62, 4.72), 0.09, red_m)
    b.cyl_between(b.name + "_bowtie_l", (0, 0.62, 4.72), (-0.28, 0.60, 4.70), 0.09, red_m, r2=0.02)
    b.cyl_between(b.name + "_bowtie_r", (0, 0.62, 4.72), (0.28, 0.60, 4.70), 0.09, red_m, r2=0.02)
    b.torus(b.name + "_collar", (0, 0.35, 4.85), 0.34, 0.07, shirt, rot=(0.40, 0, 0), scale=(1.0, 0.85, 0.7))
    # neck + head thrust slightly forward, tilted
    b.cyl_between(b.name + "_neck", (0, 0.25, 4.75), (0, 0.38, 5.15), 0.20, face_m)
    b.ball(b.name + "_head", (0.06, 0.35, 5.65), 1.0, face_m, scale=(0.58, 0.54, 0.62), rot=(0.18, 0, 0.10))
    b.ball(b.name + "_chin", (0.04, 0.62, 5.25), 1.0, face_m, scale=(0.48, 0.42, 0.42))
    # green hair: top-back scalp + slicked sides + back mass (bald white forehead)
    b.ball(b.name + "_scalp", (0, 0.02, 5.95), 1.0, hair_m, scale=(0.62, 0.55, 0.38))
    b.ball(b.name + "_hair_l", (-0.55, 0.30, 5.60), 1.0, hair_m, scale=(0.22, 0.40, 0.45))
    b.ball(b.name + "_hair_r", (0.55, 0.30, 5.60), 1.0, hair_m, scale=(0.22, 0.40, 0.45))
    b.ball(b.name + "_hair_back", (0, -0.35, 5.45), 1.0, hair_m, scale=(0.60, 0.35, 0.65))
    # dark eye makeup sockets + white pinpoint pupils low-in (manic stare) + angled brows
    for (sx, sz, ss) in ((-0.22, 5.78, (0.14, 0.06, 0.17)), (0.22, 5.90, (0.16, 0.06, 0.20))):
        b.ball(b.name + "_eyemakeup", (sx, 0.82, sz), 1.0, black, scale=ss)
        b.ball(b.name + "_pupil", (sx * 0.9, 0.90, sz - 0.04), 0.045, bone)
        b.cube(b.name + "_brow", (sx, 0.85, sz + 0.22), (0.34, 0.06, 0.09), hair_m,
               rot=(0, 0, -0.35 if sx < 0 else 0.35), bevel=0.02)
    # red round nose
    b.ball(b.name + "_nose", (0.02, 0.92, 5.72), 0.16, red_m)
    # HUGE red grin: dark red mouth wide + painted smile extensions + teeth rows + tusks
    b.ball(b.name + "_mouth", (0.02, 0.88, 5.38), 1.0, red_m, scale=(0.42, 0.16, 0.20))
    b.cube(b.name + "_smile_l", (-0.48, 0.88, 5.48), (0.30, 0.06, 0.09), red_m, rot=(0, 0, 0.5), bevel=0.02)
    b.cube(b.name + "_smile_r", (0.50, 0.88, 5.44), (0.30, 0.06, 0.09), red_m, rot=(0, 0, -0.5), bevel=0.02)
    for (tx, tl) in ((-0.30, 0.20), (-0.20, 0.13), (-0.10, 0.24), (0.0, 0.16), (0.10, 0.22), (0.20, 0.14), (0.30, 0.26)):
        b.cone(b.name + "_tooth", (tx + 0.02, 0.94, 5.56 - tl / 2), 0.045, 0.006, tl, bone, rot=(3.1416, 0, 0))
    for sgn in (-1, 1):
        b.cone(b.name + "_tusk", (sgn * 0.34, 0.92, 5.34), 0.055, 0.005, 0.30, bone)
    # arms: left raised waving (viewer right), right down holding balloon string
    def arm(sgn, sh, el, wr, raised):
        b.ball(b.name + "_shoulder", sh, 0.34, suit)
        b.cyl_between(b.name + "_uarm", sh, el, 0.21, suit, r2=0.17)
        b.cyl_between(b.name + "_farm", el, wr, 0.17, suit, r2=0.14)
        b.ball(b.name + "_hand", wr, 0.24, glove, scale=(1.15, 1.25, 0.60))
        for dx in (-0.16, -0.08, 0.0, 0.08, 0.16):
            kn = Vector(wr) + Vector((dx * 1.2, 0.22, 0.30 if raised else -0.30))
            tip = kn + Vector((dx * 1.5, 0.30 if raised else 0.05, 0.42 if raised else -0.42))
            b.cyl_between(b.name + "_finger", wr, kn, 0.045, glove, r2=0.034)
            b.cyl_between(b.name + "_finger2", kn, tip, 0.034, glove, r2=0.008)
    arm(1, (0.72, 0.10, 4.55), (1.15, 0.45, 3.90), (1.35, 0.75, 4.60), True)
    arm(-1, (-0.72, 0.05, 4.50), (-1.05, 0.35, 3.45), (-0.95, 0.65, 2.55), False)
    # red balloon on a string from the lowered (left) hand
    b.ball(b.name + "_balloon", (-1.55, 0.85, 4.30), 0.55, balloon_m, scale=(1.0, 0.9, 1.15))
    b.cone(b.name + "_balloon_knot", (-1.55, 0.85, 3.68), 0.07, 0.01, 0.16, balloon_m, rot=(3.1416, 0, 0))
    b.curve(b.name + "_balloon_string",
            [Vector((-1.55, 0.85, 3.62)), Vector((-1.35, 0.80, 3.15)), Vector((-1.05, 0.70, 2.70))],
            0.015, black)
    return b.objs



def _horrorclown(b: B):
    # Hollywood-horror clown (original design, Joker-inspired colours only):
    # white face paint, huge red grin, dark manic eyes, green slicked hair,
    # purple suit + green waistcoat, bowtie, white gloves, oversized red shoes,
    # red balloon in the lowered hand, other hand raised with splayed fingers.
    face_m = _mat(b.name + "_facepaint", (0.92, 0.90, 0.86), 0.6)
    hair_m = _mat(b.name + "_hair", (0.10, 0.38, 0.22), 0.85)
    suit = _mat(b.name + "_suit", (0.32, 0.14, 0.42), 0.85)
    suit_d = _mat(b.name + "_suit_dark", (0.22, 0.09, 0.30), 0.9)
    vest_m = _mat(b.name + "_vest", (0.12, 0.30, 0.18), 0.85)
    shirt = _mat(b.name + "_shirt", (0.92, 0.90, 0.85), 0.8)
    red_m = _mat(b.name + "_red", (0.62, 0.10, 0.12), 0.5)
    shoe_m = _mat(b.name + "_shoe", (0.55, 0.08, 0.10), 0.35)
    glove = _mat(b.name + "_glove", (0.94, 0.93, 0.90), 0.7)
    black = _mat(b.name + "_black", (0.01, 0.01, 0.01), 0.9)
    bone = _mat(b.name + "_bone", (0.88, 0.85, 0.78), 0.6)
    balloon_m = _mat(b.name + "_balloon", (0.45, 0.07, 0.09), 0.3)
    # baggy suit legs + oversized shaped clown shoes (toe box + sole + heel)
    for sx in (-0.44, 0.44):
        b.cyl_between(b.name + "_thigh", (sx, 0, 2.90), (sx * 1.15, 0.10, 1.65), 0.34, suit_d, r2=0.27)
        b.cyl_between(b.name + "_shin", (sx * 1.15, 0.10, 1.65), (sx * 1.25, 0.18, 0.70), 0.26, suit_d, r2=0.21)
        b.ball(b.name + "_shoe", (sx * 1.25, 0.42, 0.28), 1.0, shoe_m, scale=(0.36, 0.78, 0.22))
        b.ball(b.name + "_shoetoe", (sx * 1.25, 1.02, 0.30), 0.26, shoe_m, scale=(1.0, 1.15, 0.85))
        b.cube(b.name + "_sole", (sx * 1.25, 0.48, 0.07), (0.66, 1.45, 0.14), black, bevel=0.04)
        b.cube(b.name + "_heel", (sx * 1.25, -0.08, 0.20), (0.58, 0.35, 0.36), shoe_m, bevel=0.04)
    # pelvis + tapered suit torso + green waistcoat front + white shirt triangle
    b.ball(b.name + "_pelvis", (0, 0, 3.05), 1.0, suit_d, scale=(0.78, 0.52, 0.62))
    b.cone(b.name + "_coatskirt", (0, 0.10, 3.05), 0.95, 0.78, 0.90, suit_d)
    b.cyl_between(b.name + "_torso", (0, 0.05, 3.35), (0, 0.22, 4.95), 0.72, suit, r2=0.60)
    b.ball(b.name + "_chest", (0, 0.22, 4.85), 1.0, suit, scale=(0.82, 0.52, 0.95))
    b.cube(b.name + "_vest", (0, 0.74, 4.05), (0.62, 0.16, 1.35), vest_m, rot=(0.10, 0, 0), bevel=0.06)
    b.cone(b.name + "_shirtfront", (0, 0.80, 4.55), 0.38, 0.05, 1.0, shirt, rot=(0, 0, 3.1416), scale=(1.0, 0.28, 1.0), verts=4)
    b.cube(b.name + "_lapel_l", (-0.38, 0.68, 4.55), (0.30, 0.10, 0.85), suit_d, rot=(0.15, 0.35, 0.20), bevel=0.03)
    b.cube(b.name + "_lapel_r", (0.38, 0.68, 4.55), (0.30, 0.10, 0.85), suit_d, rot=(0.15, -0.35, -0.20), bevel=0.03)
    b.cube(b.name + "_pocketsquare", (0.30, 0.68, 4.45), (0.22, 0.06, 0.18), shirt, rot=(0.10, 0, 0.30), bevel=0.02)
    gold_m = _mat(b.name + "_gold", (0.72, 0.53, 0.25), 0.35, metal=0.9)
    for bz in (4.30, 4.00, 3.70):
        b.ball(b.name + "_vestbutton", (0, 0.84, bz), 0.055, gold_m)
    b.curve(b.name + "_watchchain",
            [Vector((0.02, 0.84, 4.02)), Vector((0.24, 0.88, 3.78)), Vector((0.42, 0.80, 3.55))], 0.02, gold_m)
    b.ball(b.name + "_pocketwatch", (0.44, 0.82, 3.50), 0.11, gold_m)
    for sx in (-0.34, 0.34):
        b.cube(b.name + "_suspender", (sx, 0.80, 4.05), (0.16, 0.06, 1.50), suit_d, rot=(0.12, 0, 0))
    b.torus(b.name + "_belt", (0, 0.12, 3.05), 0.78, 0.09, suit_d, scale=(1.0, 0.72, 1.0))
    b.cube(b.name + "_buckle", (0, 0.82, 3.05), (0.30, 0.08, 0.20), gold_m, bevel=0.02)
    # jacket tails behind the legs
    for sx in (-0.34, 0.34):
        b.cube(b.name + "_tail", (sx, -0.52, 2.85), (0.42, 0.12, 1.25), suit_d, rot=(-0.18, 0, 0), bevel=0.04)
    # bowtie (knot + tapered wings) + shirt collar
    b.ball(b.name + "_bowtie_knot", (0, 0.78, 4.95), 0.09, red_m)
    b.cyl_between(b.name + "_bowtie_l", (0, 0.78, 4.95), (-0.28, 0.76, 4.93), 0.09, red_m, r2=0.02)
    b.cyl_between(b.name + "_bowtie_r", (0, 0.78, 4.95), (0.28, 0.76, 4.93), 0.09, red_m, r2=0.02)
    b.torus(b.name + "_collar", (0, 0.35, 5.05), 0.34, 0.07, shirt, rot=(0.40, 0, 0), scale=(1.0, 0.85, 0.7))
    b.cyl_between(b.name + "_neck", (0, 0.30, 4.95), (0, 0.42, 5.35), 0.20, face_m)
    # arms: suit sleeves, white cuffs, glove hands; raised hand waves, lowered hand holds balloon string
    def arm(sgn, sh, el, wr, raised):
        b.ball(b.name + "_shoulder", sh, 0.34, suit)
        b.cyl_between(b.name + "_uarm", sh, el, 0.23, suit, r2=0.18)
        b.cyl_between(b.name + "_farm", el, wr, 0.18, suit, r2=0.15)
        _dirv = (Vector(wr) - Vector(el)).normalized()
        b.cyl_between(b.name + "_cuff", Vector(wr) - _dirv * 0.18, Vector(wr) + _dirv * 0.06, 0.19, glove)
        b.ball(b.name + "_hand", wr, 0.24, glove, scale=(1.15, 1.25, 0.60))
        for dx in (-0.16, -0.08, 0.0, 0.08, 0.16):
            kn = Vector(wr) + Vector((dx * 1.3, 0.30 if raised else 0.12, 0.38 if raised else -0.32))
            tip = kn + Vector((dx * 1.3, 0.38 if raised else 0.08, 0.28 if raised else -0.30))
            b.cyl_between(b.name + "_finger", wr, kn, 0.045, glove, r2=0.034)
            b.cyl_between(b.name + "_finger2", kn, tip, 0.034, glove, r2=0.008)
    arm(1, (0.72, 0.10, 4.55), (1.25, 0.45, 4.05), (1.45, 0.85, 4.75), True)
    for _ang in (-0.45, 0, 0.45):
        _cx = 1.45 + math.sin(_ang) * 0.55
        _cz = 4.75 + math.cos(_ang) * 0.30
        b.cube(b.name + "_card", (_cx, 1.10, _cz), (0.30, 0.04, 0.44), glove, rot=(0, _ang, 0), bevel=0.01)
        b.cube(b.name + "_cardpip", (_cx, 1.13, _cz), (0.12, 0.02, 0.12), red_m, rot=(0, _ang + 0.785, 0))
    arm(-1, (-0.72, 0.05, 4.50), (-1.05, 0.35, 3.45), (-0.95, 0.70, 2.55), False)
    # red balloon (dull, slightly deflated) on a string to the lowered hand
    b.ball(b.name + "_balloon", (-1.55, 0.95, 4.35), 0.58, balloon_m, scale=(1.0, 0.9, 1.12))
    b.cone(b.name + "_balloon_knot", (-1.55, 0.95, 3.72), 0.07, 0.01, 0.16, balloon_m, rot=(3.1416, 0, 0))
    b.curve(b.name + "_balloon_string",
            [Vector((-1.55, 0.95, 3.65)), Vector((-1.30, 0.85, 3.15)), Vector((-1.00, 0.72, 2.62))],
            0.015, black)
    # head: white face paint, tilted slightly; green slicked hair (bald pale forehead)
    b.ball(b.name + "_head", (0.06, 0.35, 5.65), 1.0, face_m, scale=(0.58, 0.54, 0.62), rot=(0.18, 0, 0.10))
    b.ball(b.name + "_chin", (0.04, 0.62, 5.25), 1.0, face_m, scale=(0.48, 0.42, 0.42))
    b.ball(b.name + "_scalp", (0, 0.02, 5.95), 1.0, hair_m, scale=(0.62, 0.55, 0.52))
    b.ball(b.name + "_hair_l", (-0.55, 0.30, 5.60), 1.0, hair_m, scale=(0.22, 0.40, 0.45))
    b.ball(b.name + "_hair_r", (0.55, 0.30, 5.60), 1.0, hair_m, scale=(0.22, 0.40, 0.45))
    b.ball(b.name + "_hair_back", (0, -0.35, 5.45), 1.0, hair_m, scale=(0.60, 0.35, 0.65))
    b.cyl_between(b.name + "_hat_crown", (0.10, 0.28, 6.05), (0.02, 0.22, 6.42), 0.52, suit_d, r2=0.44)
    b.cyl_between(b.name + "_hat_brim", (0.10, 0.28, 6.02), (0.05, 0.26, 6.08), 0.92, suit_d, r2=0.92)
    b.torus(b.name + "_hat_band", (0.08, 0.27, 6.14), 0.50, 0.055, black, rot=(0.12, 0, 0.08))
    for (hx, hz) in ((-0.30, 6.15), (0.05, 6.32), (0.35, 6.10)):
        b.cone(b.name + "_hairspike", (hx, 0.10, hz), 0.09, 0.01, 0.42, hair_m,
               rot=(-0.5, 0, hx * 1.2))
    # dark eye makeup + white pinpoint pupils + heavy angled brows
    for (sx, sz, ss) in ((-0.22, 5.78, (0.14, 0.06, 0.17)), (0.22, 5.90, (0.16, 0.06, 0.20))):
        b.ball(b.name + "_eyemakeup", (sx, 0.82, sz), 1.0, black, scale=(ss[0] * 1.35, 0.05, ss[2] * 1.35))
        b.ball(b.name + "_eyewhite", (sx, 0.88, sz), 1.0, bone, scale=ss)
        b.ball(b.name + "_pupil", (sx * 0.92, 0.97, sz - 0.05), 0.045, black)
        b.cube(b.name + "_brow", (sx, 0.85, sz + 0.22), (0.34, 0.06, 0.09), hair_m,
               rot=(0, 0, -0.35 if sx < 0 else 0.35), bevel=0.02)
    # round red nose
    for sx in (-0.22, 0.22):
        b.cube(b.name + "_teartear", (sx, 0.84, 5.55), (0.06, 0.04, 0.35), black, rot=(0.20, 0, 0))
    b.cube(b.name + "_wrinkle1", (0, 0.82, 6.05), (0.55, 0.05, 0.05), hair_m)
    b.cube(b.name + "_wrinkle2", (0, 0.80, 5.92), (0.48, 0.05, 0.05), hair_m)
    b.ball(b.name + "_nose", (0.02, 0.92, 5.72), 0.16, red_m)
    # huge grin: dark red mouth + painted smile extensions to the cheeks + teeth + corner tusks
    b.ball(b.name + "_mouth", (0.02, 0.88, 5.36), 1.0, red_m, scale=(0.52, 0.15, 0.20))
    b.cube(b.name + "_smile_l", (-0.50, 0.88, 5.50), (0.30, 0.06, 0.09), red_m, rot=(0, 0.85, 0), bevel=0.02)
    b.cube(b.name + "_smile_r", (0.52, 0.88, 5.46), (0.30, 0.06, 0.09), red_m, rot=(0, -0.85, 0), bevel=0.02)
    for (tx, tl) in ((-0.30, 0.20), (-0.20, 0.13), (-0.10, 0.24), (0.0, 0.16), (0.10, 0.22), (0.20, 0.14), (0.30, 0.26)):
        b.cone(b.name + "_tooth", (tx + 0.02, 0.94, 5.56 - tl / 2), 0.045, 0.006, tl, bone, rot=(3.1416, 0, 0))
    for sgn in (-1, 1):
        b.cone(b.name + "_tusk", (sgn * 0.34, 0.92, 5.34), 0.055, 0.005, 0.30, bone)
    return b.objs


BUILDERS = {
    "demogorgon": _demogorgon,
    "ghost": _ghost,
    "tall": _tall,
    "hunch": _hunch,
    "ghostdread": _ghostdread,
    "brute": _brute,
    "englishghost": _englishghost,
    "horrorclown": _horrorclown,
    "clown": _clown,
}


def build(variant="demogorgon", name=None, loc=(0.0, 0.0, 0.0), scale=1.0):
    """Build one scary monster variant. Returns list of created objects."""
    if variant not in BUILDERS:
        raise ValueError("unknown monster variant %r (have: %s)" % (variant, ", ".join(BUILDERS)))
    b = B(name or variant, loc)
    BUILDERS[variant](b)
    if scale != 1.0:
        L = Vector(loc)
        for o in b.objs:
            o.location = L + (o.location - L) * scale
            o.scale = o.scale * scale
    return b.objs
