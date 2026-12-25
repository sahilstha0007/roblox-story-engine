"""Blender side: build a posable R6 avatar from assets/avatars/<name>/avatar.json.

Roblox space (x right, y up, -z forward, studs) -> Blender (x, -z, y). 1 stud = 1 unit.
The avatar faces Blender +Y.

Returned rig: dict with 'root' (empty at the feet) and 'joints' {part name: empty}.
Rotate a joint empty to pose that limb (R6 parts are rigid, exactly like in Roblox).
"""
import json
import os

import sys

import bpy
from mathutils import Vector

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)


def conv(p):
    return Vector((p[0], -p[2], p[1]))


def lin(c):
    """sRGB 0..1 -> linear, for colours typed in as hex."""
    return tuple(((v + 0.055) / 1.055) ** 2.4 if v > 0.04045 else v / 12.92 for v in c[:3])


def _image(path):
    img = bpy.data.images.load(path, check_existing=True)
    return img


def _principled(name, roughness=0.6):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Roughness"].default_value = roughness
    return mat, nt, bsdf


def _tex_node(nt, path, interpolation="Linear"):
    node = nt.nodes.new("ShaderNodeTexImage")
    node.image = _image(path)
    node.interpolation = interpolation
    node.extension = "EXTEND"
    return node


def body_material(name, tex_path):
    mat, nt, bsdf = _principled(name, 0.62)
    tex = _tex_node(nt, tex_path)
    if tex.image and "limb_head" in os.path.basename(tex_path):
        tex.image.alpha_mode = "NONE"
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    return mat


def head_material(name, face_path, color):
    """Skin colour with the face decal alpha-blended on top (how Roblox draws faces)."""
    mat, nt, bsdf = _principled(name, 0.62)
    color = lin(color)
    tex = _tex_node(nt, face_path, "Cubic")
    tex.extension = "CLIP"
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    # Mix node (RGBA mode): inputs 0=Factor, 6=A colour, 7=B colour; outputs 2=colour result
    mix.inputs[6].default_value = (color[0], color[1], color[2], 1)
    nt.links.new(tex.outputs["Alpha"], mix.inputs[0])
    nt.links.new(tex.outputs["Color"], mix.inputs[7])
    nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
    return mat


def accessory_material(name, tex_path, tint, roughness=0.7, specular=0.5):
    mat, nt, bsdf = _principled(name, 0.16 if "tinted_lens" in name.lower() else roughness)
    if "tinted_lens" in name.lower():
        bsdf.inputs["Alpha"].default_value = 0.34
        for _attr, _val in (("blend_method", "BLEND"), ("surface_render_method", "BLENDED")):
            try:
                setattr(mat, _attr, _val)
            except Exception:
                pass
    # sculpted ribbon/clump accessories (hair, lashes, capes) expose their undersides -> keep double-sided
    mat.use_backface_culling = False
    if hasattr(mat, "use_backface_culling_shadow"):
        mat.use_backface_culling_shadow = False
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = specular
    elif "Specular" in bsdf.inputs:
        bsdf.inputs["Specular"].default_value = specular
    tint = lin(tint)
    if tex_path:
        tex = _tex_node(nt, tex_path)
        if tuple(round(t, 3) for t in tint) != (1, 1, 1):
            mul = nt.nodes.new("ShaderNodeMix")
            mul.data_type = "RGBA"
            mul.blend_type = "MULTIPLY"
            mul.inputs[0].default_value = 1
            mul.inputs[7].default_value = (tint[0], tint[1], tint[2], 1)
            nt.links.new(tex.outputs["Color"], mul.inputs[6])
            nt.links.new(mul.outputs[2], bsdf.inputs["Base Color"])
        else:
            nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    else:
        bsdf.inputs["Base Color"].default_value = (tint[0], tint[1], tint[2], 1)
    return mat


def make_mesh(name, g, material, collection):
    me = bpy.data.meshes.new(name)
    me.from_pydata([conv(v) for v in g["verts"]], [], g["faces"])
    uv = me.uv_layers.new(name="UVMap")
    uvs = g["uvs"]
    for loop in me.loops:
        u, v = uvs[loop.vertex_index]
        uv.data[loop.index].uv = (u, 1.0 - v)
    me.validate()
    me.update()
    # smooth shading on every face (head/limbs/torso read as rounded, not faceted)
    if len(me.polygons):
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    if len(me.vertices) == len(g["normals"]):
        try:
            me.normals_split_custom_set_from_vertices([conv(n).normalized() for n in g["normals"]])
        except Exception as e:  # keep going with auto normals
            print("custom normals skipped for", name, e)
    me.update()
    me.materials.append(material)
    ob = bpy.data.objects.new(name, me)
    collection.objects.link(ob)
    return ob


def _empty(name, collection, size=0.3):
    e = bpy.data.objects.new(name, None)
    e.empty_display_size = size
    collection.objects.link(e)
    return e


def import_avatar(avatar_dir, name=None):
    data = json.load(open(os.path.join(avatar_dir, "avatar.json")))
    name = name or data["name"]
    col = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(col)

    root = _empty(name + "_root", col, 1.0)          # at the feet
    parts, joints = {}, {}
    body_mats = {}
    pbr = data.get("body_pbr")                       # baked 2K PBR atlas (bounce/characters/clothing.py)
    from bounce.characters import materials as _pbr_mats

    def body_mat_for(tex):
        if tex not in body_mats:          # R6: one atlas (body.png); R15: one texture per limb (limb_*.png)
            if pbr and tex == "body.png":
                body_mats[tex] = _pbr_mats.build_body_material(
                    "%s_body" % name,
                    os.path.join(avatar_dir, pbr["albedo"]), os.path.join(avatar_dir, pbr["normal"]),
                    os.path.join(avatar_dir, pbr["rough"]), os.path.join(avatar_dir, pbr["ao"]),
                    preset=pbr.get("preset", "cotton"))
            else:
                body_mats[tex] = body_material("%s_%s" % (name, tex[:-4]), os.path.join(avatar_dir, tex))
        return body_mats[tex]

    # Topological order: parents before children (works for both R6 and R15)
    def depth(name):
        d = 0
        cur = data["parts"][name]["parent"]
        while cur is not None:
            d += 1
            cur = data["parts"].get(cur, {}).get("parent")
        return d
    order = sorted(data["parts"], key=depth)
    for pname in order:
        p = data["parts"][pname]
        pm = p.get("material")                   # optional PBR preset on a part (UVs in studs)
        if pm:
            mat = _pbr_mats.build_material("%s_%s" % (name, pname), pm["preset"], tint=pm.get("tint"),
                                           uv_scale=pm.get("uv_scale", 1.0))
        elif p["texture"] == "body.png" or p["texture"].startswith("limb_"):
            mat = body_mat_for(p["texture"])
        else:
            mat = head_material(name + "_head", os.path.join(avatar_dir, p["texture"]), p["color"])
        joint = _empty("%s_%s_joint" % (name, pname), col)
        ob = make_mesh("%s_%s" % (name, pname), p, mat, col)
        # Remap collapsed/seam back-of-head UVs on R15 Head into non-degenerate skin corner (eliminates slit & speckles)
        if pname == "Head" and (data.get("rig_type") == "R15" or data.get("rig") == "R15" or "LowerTorso" in data["parts"]):
            _uv_lay = ob.data.uv_layers[0].data
            for _poly in ob.data.polygons:
                _vs = [ob.data.vertices[_vi].co for _vi in _poly.vertices]
                if (sum(_v.y for _v in _vs) / max(1, len(_vs))) < 0.08:
                    for _li, _vi in zip(_poly.loop_indices, _poly.vertices):
                        _co = ob.data.vertices[_vi].co
                        _u = 0.075 + 0.06 * max(-1.0, min(1.0, _co.x / 0.65))
                        _v = 0.915 + 0.06 * max(-1.0, min(1.0, _co.z / 0.65))
                        _uv_lay[_li].uv = (_u, _v)
            ob.data.update()
        if p["parent"] is None:
            joint.parent = root
            is_r15 = data.get("rig_type") == "R15" or data.get("rig") == "R15" or "LowerTorso" in data["parts"]
            if is_r15:
                foot_ys = []
                for fn in ("LeftFoot", "RightFoot"):
                    fp = data["parts"].get(fn)
                    if fp and fp.get("verts"):
                        foot_ys.append(fp["center"][1] + min(v[1] for v in fp["verts"]))
                z_ground = -min(foot_ys) if foot_ys else 2.048
            else:
                z_ground = 3.0
            joint.location = conv(p["center"]) + Vector((0, 0, z_ground))
            ob.parent = joint
        else:
            joint.parent = parts[p["parent"]]
            parent_center = data["parts"][p["parent"]]["center"]
            joint.location = conv(p["pivot"]) - conv(parent_center)   # world-space pivots -> parent-local
            ob.parent = joint
            ob.location = conv(p["center"]) - conv(p["pivot"])
        parts[pname], joints[pname] = ob, joint

    _is_r15 = data.get("rig_type") == "R15" or data.get("rig") == "R15" or "LowerTorso" in data["parts"]
    for a in data["accessories"]:
        tex = os.path.join(avatar_dir, a["texture"]) if a["texture"] else None
        am = a.get("material")                   # PBR accessory: preset + stud-space UVs
        if am:
            mat = _pbr_mats.build_material("%s_acc_%s" % (name, a["id"]), am["preset"],
                                           tint=am.get("tint", a.get("tint")), uv_scale=am.get("uv_scale", 1.0))
        else:
            mat = accessory_material("%s_acc_%s" % (name, a["id"]), tex, a["tint"],
                                     roughness=a.get("roughness", 0.7), specular=a.get("specular", 0.5))
        ob = make_mesh("%s_%s" % (name, a["name"]), a, mat, col)
        p_ob = parts[a["part"]]
        ob.parent = p_ob
        # Push tight R15 hair inner shell verts just clear of Head surface to eliminate Z-fighting noise
        if _is_r15 and a["part"] == "Head" and "glasses" not in a["name"].lower():
            moved = False
            for v in ob.data.vertices:
                ok, loc, nrm, _ = p_ob.closest_point_on_mesh(v.co)
                if ok:
                    d = (v.co - loc).dot(nrm)
                    if -0.08 <= d < 0.020:
                        v.co = loc + nrm * 0.022
                        moved = True
            if moved:
                ob.data.update()

    return dict(root=root, joints=joints, parts=parts, collection=col, height=data.get("height", 1.0),
                type=data.get("rig", "R6"), root_part=data.get("root_part", "Torso"), data=data)


R15_JOINTS = (
    "LowerTorso", "UpperTorso", "Head",
    "LeftUpperArm", "LeftLowerArm", "LeftHand",
    "RightUpperArm", "RightLowerArm", "RightHand",
    "LeftUpperLeg", "LeftLowerLeg", "LeftFoot",
    "RightUpperLeg", "RightLowerLeg", "RightFoot",
)

R6_TO_R15 = {
    "Torso": "UpperTorso",
    "Head": "Head",
    "Left Arm": "LeftUpperArm",
    "Right Arm": "RightUpperArm",
    "Left Leg": "LeftUpperLeg",
    "Right Leg": "RightUpperLeg",
}


def resolve_joint(rig, name):
    """Return Blender joint empty for an R6 or R15 part name."""
    joints = rig["joints"]
    if name in joints:
        return joints[name]
    return joints.get(R6_TO_R15.get(name, name))


def resolve_part(rig, name):
    """Return Blender mesh object for an R6 or R15 part name."""
    parts = rig["parts"]
    if name in parts:
        return parts[name]
    if name == "Right Arm" and "RightHand" in parts:
        return parts["RightHand"]
    return parts.get(R6_TO_R15.get(name, name))
