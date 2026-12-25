"""Gumbo the town monster: a big friendly-scary creature built from Blender
primitives (no external assets). Faces +Y (toward a camera at az=0), feet at z=0,
about 6.3 studs tall. Use:

    import townmonster
    objs = townmonster.build("gumbo")            # at origin
    objs = townmonster.build("gumbo", loc=(x, y, 0))

Returns the list of created objects (for framing points / hide_render).
In engine scenes, add via a patched render script like bag/watch props in
thumb renders (see SAHIL.md §7 method), or parent the returned objects to a
rig root empty if animating.
"""
import math

import bpy
from mathutils import Vector


def _lin(c):
    return tuple(((v + 0.055) / 1.055) ** 2.4 if v > 0.04045 else v / 12.92 for v in c[:3])


def _mat(name, rgb, rough=0.75, metal=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (*_lin(rgb), 1.0)
    b.inputs["Roughness"].default_value = rough
    if "Metallic" in b.inputs:
        b.inputs["Metallic"].default_value = metal
    return m


def build(name="gumbo", loc=(0.0, 0.0, 0.0)):
    L = Vector(loc)
    skin = _mat(name + "_skin", (0.20, 0.55, 0.42), 0.8)
    skin_dark = _mat(name + "_skin_dark", (0.12, 0.38, 0.30), 0.85)
    belly_m = _mat(name + "_belly", (0.85, 0.80, 0.62), 0.85)
    bone = _mat(name + "_bone", (0.88, 0.83, 0.68), 0.6)
    dark = _mat(name + "_dark", (0.16, 0.10, 0.09), 0.55)
    white = _mat(name + "_white", (0.97, 0.96, 0.93), 0.35)
    black = _mat(name + "_black", (0.03, 0.03, 0.04), 0.3)
    mouth_m = _mat(name + "_mouth", (0.24, 0.08, 0.10), 0.6)
    objs = []

    def ball(nm, c, r, mat, scale=(1, 1, 1)):
        bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=L + Vector(c))
        o = bpy.context.active_object; o.name = nm; o.scale = scale
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        o.data.materials.append(mat); objs.append(o); return o

    def cone(nm, c, r1, r2, depth, mat, rot=(0, 0, 0)):
        bpy.ops.mesh.primitive_cone_add(radius1=r1, radius2=r2, depth=depth,
                                        location=L + Vector(c), rotation=rot, vertices=20)
        o = bpy.context.active_object; o.name = nm; o.data.materials.append(mat); objs.append(o); return o

    def cyl_between(nm, p1, p2, r, mat):
        a, b = L + Vector(p1), L + Vector(p2)
        mid = (a + b) / 2; d = b - a; ln = d.length
        bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=ln, location=mid, vertices=16)
        o = bpy.context.active_object; o.name = nm
        o.rotation_mode = "QUATERNION"
        o.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(d.normalized())
        o.data.materials.append(mat); objs.append(o); return o

    def cube(nm, c, dims, mat, rot=(0, 0, 0), bevel=0.0):
        bpy.ops.mesh.primitive_cube_add(size=2, location=L + Vector(c), rotation=rot)
        o = bpy.context.active_object; o.name = nm; o.scale = (dims[0] / 2, dims[1] / 2, dims[2] / 2)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        if bevel > 0:
            mod = o.modifiers.new("bev", "BEVEL"); mod.width = bevel; mod.segments = 3
        o.data.materials.append(mat); objs.append(o); return o

    # legs + feet
    for sx in (-0.55, 0.55):
        cyl_between(name + "_leg", (sx, 0, 0.25), (sx, 0, 1.45), 0.42, skin)
        ball(name + "_foot", (sx, 0.28, 0.20), 1.0, skin_dark, scale=(0.48, 0.62, 0.22))
        for tx in (-0.28, 0.0, 0.28):
            cone(name + "_toeclaw", (sx + tx, 0.78, 0.20), 0.09, 0.01, 0.34, bone,
                 rot=(1.5708, 0, 0))
    # body + belly
    ball(name + "_body", (0, 0, 2.90), 1.0, skin, scale=(1.35, 1.05, 1.65))
    ball(name + "_belly", (0, 0.72, 2.55), 1.0, belly_m, scale=(0.85, 0.38, 1.05))
    # arms (shoulder -> elbow -> hand) + claws
    for sgn in (-1, 1):
        sh = (sgn * 1.25, 0, 3.60); el = (sgn * 1.85, 0.10, 2.60); ha = (sgn * 1.65, 0.25, 1.55)
        cyl_between(name + "_uarm", sh, el, 0.34, skin)
        cyl_between(name + "_farm", el, ha, 0.29, skin)
        ball(name + "_hand", ha, 0.33, skin)
        for dx in (-0.16, 0.0, 0.16):
            cone(name + "_claw", (ha[0] + dx, ha[1] + 0.22, ha[2] - 0.28), 0.07, 0.01, 0.30, bone,
                 rot=(2.6, 0, 0))
    # head
    ball(name + "_head", (0, 0, 5.35), 1.0, skin, scale=(1.05, 0.95, 0.95))
    ball(name + "_muzzle", (0, 0.72, 5.05), 1.0, belly_m, scale=(0.55, 0.40, 0.38))
    # horns (tilted outward) + crown tufts
    cone(name + "_horn_l", (-0.78, 0, 6.10), 0.27, 0.02, 0.90, bone, rot=(0, -0.55, 0))
    cone(name + "_horn_r", (0.78, 0, 6.10), 0.27, 0.02, 0.90, bone, rot=(0, 0.55, 0))
    for dx, tilt in ((-0.22, -0.4), (0.0, 0.0), (0.22, 0.4)):
        cone(name + "_tuft", (dx, -0.05, 6.28), 0.11, 0.01, 0.42, skin_dark, rot=(0, tilt, 0))
    # ear fins
    for sgn in (-1, 1):
        ball(name + "_earfin", (sgn * 1.02, 0, 5.30), 1.0, skin_dark, scale=(0.16, 0.48, 0.36))
    # eyes (big, close together) + pupils + highlights + brow ridges
    for sgn in (-1, 1):
        ball(name + "_eye", (sgn * 0.38, 0.78, 5.55), 0.30, white)
        ball(name + "_pupil", (sgn * 0.38, 1.02, 5.60), 0.15, black)
        ball(name + "_highlight", (sgn * 0.38 + 0.06, 1.14, 5.70), 0.05, white)
        cube(name + "_brow", (sgn * 0.38, 0.84, 5.98), (0.42, 0.10, 0.12), skin_dark,
             rot=(0, 0, -sgn * 0.35), bevel=0.03)
    # nostrils
    for sgn in (-1, 1):
        ball(name + "_nostril", (sgn * 0.18, 1.06, 5.18), 1.0, dark, scale=(0.09, 0.05, 0.07))
    # mouth + teeth + fangs
    ball(name + "_mouth", (0, 0.88, 4.95), 1.0, mouth_m, scale=(0.55, 0.18, 0.30))
    for i, tx in enumerate((-0.36, -0.18, 0.0, 0.18, 0.36)):
        cube(name + "_tooth", (tx, 0.97, 5.10), (0.15, 0.06, 0.20), white, bevel=0.02)
    for sgn in (-1, 1):
        cone(name + "_fang", (sgn * 0.38, 0.94, 4.82), 0.07, 0.01, 0.24, white)
    # back spikes (silhouette from front)
    for i, zz in enumerate((5.9, 5.2, 4.5, 3.8, 3.1)):
        cone(name + "_spike", (0, -0.98, zz), 0.22, 0.02, 0.60, skin_dark, rot=(-0.65, 0, 0))
    # tail sweeping around the right side
    cu = bpy.data.curves.new(name + "_tail", "CURVE")
    cu.dimensions = "3D"; cu.bevel_depth = 0.16; cu.bevel_resolution = 3
    sp = cu.splines.new("BEZIER"); sp.bezier_points.add(3)
    for bp, co in zip(sp.bezier_points,
                      [Vector((0, -1.0, 1.6)), Vector((1.2, -1.15, 1.0)),
                       Vector((1.9, -0.55, 0.55)), Vector((1.75, 0.25, 0.45))]):
        bp.co = L + co; bp.handle_left_type = "AUTO"; bp.handle_right_type = "AUTO"
    cu.materials.append(skin)
    tail = bpy.data.objects.new(name + "_tail", cu)
    scene_link = bpy.context.scene.collection.objects.link(tail)
    objs.append(tail)
    cone(name + "_tailtip", (1.75, 0.38, 0.45), 0.20, 0.02, 0.42, skin_dark, rot=(1.2, 0, 0))
    return objs
