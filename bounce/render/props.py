#!/usr/bin/env python3
"""Standardized lightweight Roblox-style 3D props with calibrated R15/R6 grip transforms."""
import math
import bpy


def _hex(h):
    h = h.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
    return tuple(((v + 0.055) / 1.055) ** 2.4 if v > 0.04045 else v / 12.92 for v in (r, g, b)) + (1.0,)


def _mat(name, color, rough=0.45, emit=0.0):
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    c = _hex(color)
    bsdf.inputs["Base Color"].default_value = c
    bsdf.inputs["Roughness"].default_value = rough
    if emit > 0 and "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = c
        bsdf.inputs["Emission Strength"].default_value = emit
    return m


def _box(name, size, loc, parent, mat, rot=(0.0, 0.0, 0.0), col=None):
    bpy.ops.mesh.primitive_cube_add(size=1.0)
    ob = bpy.context.object
    ob.name = name
    ob.scale = size
    bpy.ops.object.transform_apply(scale=True)
    ob.data.materials.append(mat)
    ob.parent = parent
    ob.location = loc
    ob.rotation_euler = rot
    if col is not None and ob.name not in col.objects:
        col.objects.link(ob)
    return ob


def _cyl(name, r, depth, loc, parent, mat, rot=(0.0, 0.0, 0.0), col=None):
    bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=r, depth=depth)
    ob = bpy.context.object
    ob.name = name
    ob.data.materials.append(mat)
    ob.parent = parent
    ob.location = loc
    ob.rotation_euler = rot
    if col is not None and ob.name not in col.objects:
        col.objects.link(ob)
    return ob


def build_prop(kind, parent, rig_type="R15", hand="right", col=None, prefix="prop"):
    """Build a standardized prop parented cleanly in local bone/part space."""
    # R15 Hand centers sit right at palm; R6 Arm centers sit 1.05 studs above hand
    z_off = -0.10 if rig_type == "R15" else -1.15
    y_off = 0.14
    objs = []

    if kind == "smartphone":
        body = _mat("prop_phone_body", "#1a1c24", 0.3)
        scr = _mat("prop_phone_scr", "#7dd3fc", 0.15, emit=1.4)
        objs.append(_box(f"{prefix}_phone", (0.14, 0.42, 0.72), (0, y_off, z_off + 0.18), parent, body,
                         rot=(math.radians(22), 0, 0), col=col))
        objs.append(_box(f"{prefix}_phone_scr", (0.04, 0.36, 0.64), (-0.06, y_off, z_off + 0.18), parent, scr,
                         rot=(math.radians(22), 0, 0), col=col))

    elif kind == "backpack":
        bag = _mat("prop_bag", "#2b3344", 0.75)
        pocket = _mat("prop_bag_pock", "#1c222e", 0.78)
        strap = _mat("prop_bag_strap", "#161922", 0.8)
        # Parent is UpperTorso; back of torso is -Y in Blender
        objs.append(_box(f"{prefix}_pack", (1.05, 0.52, 1.25), (0.0, -0.58, -0.05), parent, bag, col=col))
        objs.append(_box(f"{prefix}_pack_pock", (0.82, 0.22, 0.62), (0.0, -0.84, -0.25), parent, pocket, col=col))
        for sx in (-0.36, 0.36):
            objs.append(_box(f"{prefix}_strap_{sx:.1f}", (0.14, 0.55, 1.15), (sx, -0.15, -0.02), parent, strap, col=col))

    elif kind == "boba_cup":
        cup = _mat("prop_boba_cup", "#f3e8d2", 0.35)
        lid = _mat("prop_boba_lid", "#f472b6", 0.3)
        straw = _mat("prop_boba_straw", "#18181b", 0.4)
        objs.append(_cyl(f"{prefix}_boba", 0.20, 0.62, (0, y_off, z_off + 0.08), parent, cup, col=col))
        objs.append(_cyl(f"{prefix}_boba_lid", 0.22, 0.08, (0, y_off, z_off + 0.40), parent, lid, col=col))
        objs.append(_cyl(f"{prefix}_boba_straw", 0.03, 0.42, (0.04, y_off, z_off + 0.55), parent, straw,
                         rot=(0.15, 0, 0), col=col))

    elif kind == "wooden_stick":
        wood = _mat("prop_wood", "#6b4423", 0.72)
        tip = _mat("prop_metal_tip", "#cbd5e1", 0.25)
        objs.append(_cyl(f"{prefix}_stick", 0.07, 2.8, (0, y_off + 0.75, z_off - 0.15), parent, wood,
                         rot=(math.radians(78), 0, 0), col=col))
        objs.append(_cyl(f"{prefix}_stick_tip", 0.08, 0.22, (0, y_off + 2.05, z_off + 0.12), parent, tip,
                         rot=(math.radians(78), 0, 0), col=col))

    elif kind == "cane":
        # Thin metal cane (Goo Kim): slim shaft + horizontal grip handle at the top end
        metal = _mat("prop_cane_metal", "#9aa3ad", 0.3)
        dark = _mat("prop_cane_grip", "#2a2c33", 0.45)
        objs.append(_cyl(f"{prefix}_cane", 0.045, 2.6, (0, y_off + 0.70, z_off - 0.15), parent, metal,
                         rot=(math.radians(78), 0, 0), col=col))
        objs.append(_cyl(f"{prefix}_cane_grip", 0.055, 0.52, (0, y_off + 1.98, z_off + 0.14), parent, dark,
                         rot=(0, math.radians(90), 0), col=col))

    elif kind == "cash_stack":
        bill = _mat("prop_cash", "#22c55e", 0.65)
        band = _mat("prop_cash_band", "#f8fafc", 0.55)
        objs.append(_box(f"{prefix}_cash", (0.28, 0.62, 0.16), (0, y_off + 0.12, z_off), parent, bill, col=col))
        objs.append(_box(f"{prefix}_cash_band", (0.30, 0.16, 0.18), (0, y_off + 0.12, z_off), parent, band, col=col))

    elif kind == "umbrella":
        cloth = _mat("prop_umb", "#1e293b", 0.65)
        handle = _mat("prop_umb_h", "#78350f", 0.6)
        objs.append(_cyl(f"{prefix}_umb_h", 0.04, 0.45, (0, y_off, z_off), parent, handle,
                         rot=(math.radians(85), 0, 0), col=col))
        objs.append(_cyl(f"{prefix}_umb_body", 0.11, 2.2, (0, y_off + 1.15, z_off + 0.1), parent, cloth,
                         rot=(math.radians(85), 0, 0), col=col))

    return objs


def attach_props(rigs, held_props_dict):
    """Attach standardized props from bake.json['held_props'] onto rigs; return {actor: [(objs, t0, t1)]}."""
    out = {}
    for aname, items in (held_props_dict or {}).items():
        rig = rigs.get(aname)
        if not rig:
            continue
        rtype = rig.get("type", "R6")
        col = rig["collection"]
        for idx, (kind, hand, t0, t1) in enumerate(items):
            if kind == "backpack":
                parent = rig["parts"].get("UpperTorso") or rig["parts"].get("Torso")
            elif hand == "left":
                parent = rig["parts"].get("LeftHand") or rig["parts"].get("Left Arm")
            else:
                parent = rig["parts"].get("RightHand") or rig["parts"].get("Right Arm")
            if parent is None:
                continue
            objs = build_prop(kind, parent, rig_type=rtype, hand=hand, col=col, prefix=f"{aname}_{idx}")
            out.setdefault(aname, []).append((objs, t0, t1))
    return out
