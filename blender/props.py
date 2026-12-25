"""Place real Roblox models (converted by rbx/model.py) in a Blender scene.

place(model_id, loc=(x, y, z), yaw=0, scale=1) -> root object.   Models are in studs, base on z = 0, centred on x/y.
"""
import json
import math
import os

import bpy
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODELS = os.path.join(ROOT, "assets", "models")
_cache = {}
_mats = {}


def _vcol_material(kind):
    if kind in _mats:
        return _mats[kind]
    m = bpy.data.materials.new("rbx_" + kind)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    col = nt.nodes.new("ShaderNodeVertexColor")
    col.layer_name = "Col"
    info = nt.nodes.new("ShaderNodeObjectInfo")           # per-copy tint: place(..., tint=(r, g, b))
    mul = nt.nodes.new("ShaderNodeMix")
    mul.data_type = "RGBA"
    mul.blend_type = "MULTIPLY"
    mul.inputs[0].default_value = 1.0
    nt.links.new(col.outputs["Color"], mul.inputs[6])
    nt.links.new(info.outputs["Color"], mul.inputs[7])
    nt.links.new(mul.outputs[2], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.65
    if kind == "neon":
        nt.links.new(col.outputs["Color"], b.inputs["Emission Color"])
        b.inputs["Emission Strength"].default_value = 3.0
    if kind == "glass":
        b.inputs["Roughness"].default_value = 0.08
        b.inputs["Alpha"].default_value = 0.35
        try:
            m.surface_render_method = "BLENDED"
        except Exception:
            pass
    _mats[kind] = m
    return m


def _tex_material(path, tint):
    key = (path, tuple(round(t, 3) for t in tint))
    if key in _mats:
        return _mats[key]
    m = bpy.data.materials.new("rbx_tex")
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(path, check_existing=True)
    nt.links.new(tex.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.7
    _mats[key] = m
    return m


def _mesh(name, v, f, colors=None, uv=None):
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(v))
    me.vertices.foreach_set("co", v.astype(np.float32).ravel())
    me.loops.add(len(f) * 3)
    me.loops.foreach_set("vertex_index", f.astype(np.int32).ravel())
    me.polygons.add(len(f))
    me.polygons.foreach_set("loop_start", np.arange(0, len(f) * 3, 3, dtype=np.int32))
    me.polygons.foreach_set("loop_total", np.full(len(f), 3, dtype=np.int32))
    if colors is not None:
        attr = me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
        # sRGB part colours -> linear, one colour per face spread over its three corners
        c = np.where(colors > 0.04045, ((colors + 0.055) / 1.055) ** 2.4, colors / 12.92)
        rgba = np.concatenate([np.repeat(c, 3, axis=0), np.ones((len(f) * 3, 1), dtype=np.float32)], axis=1)
        attr.data.foreach_set("color", rgba.astype(np.float32).ravel())
    if uv is not None:
        layer = me.uv_layers.new(name="UVMap")
        per_loop = uv[f.ravel()].copy()
        per_loop[:, 1] = 1.0 - per_loop[:, 1]
        layer.data.foreach_set("uv", per_loop.astype(np.float32).ravel())
    me.update()
    me.validate()
    return me


def load(model_id):
    """Mesh datablocks for a converted model: list of (mesh, material)."""
    model_id = str(model_id)
    if model_id in _cache:
        return _cache[model_id]
    folder = os.path.join(MODELS, model_id)
    meta = json.load(open(os.path.join(folder, "model.json")))
    d = np.load(os.path.join(folder, "model.npz"))
    parts = []
    for kind in ("solid", "neon", "glass"):
        if kind + "_v" in d:
            parts.append((_mesh("%s_%s" % (model_id, kind), d[kind + "_v"], d[kind + "_f"], colors=d[kind + "_c"]), _vcol_material(kind)))
    for t in meta["textured"]:
        i = t["index"]
        me = _mesh("%s_t%d" % (model_id, i), d["t%d_v" % i], d["t%d_f" % i], uv=d["t%d_uv" % i])
        for p in me.polygons:
            p.use_smooth = True
        parts.append((me, _tex_material(os.path.join(folder, t["tex"]), t["color"])))
    _cache[model_id] = (parts, meta)
    return _cache[model_id]


def place(model_id, loc=(0, 0, 0), yaw=0, scale=1.0, shadows=True, tint=(1, 1, 1)):
    parts, meta = load(model_id)
    root = bpy.data.objects.new("model_%s" % model_id, None)
    bpy.context.scene.collection.objects.link(root)
    root.location = loc
    root.rotation_euler = (0, 0, math.radians(yaw))
    root.scale = (scale, scale, scale)
    for me, mat in parts:
        if not me.materials:
            me.materials.append(mat)
        ob = bpy.data.objects.new(me.name, me)
        bpy.context.scene.collection.objects.link(ob)
        ob.parent = root
        ob.color = (tint[0], tint[1], tint[2], 1.0)
        if not shadows:
            try:
                ob.visible_shadow = False
            except Exception:
                pass
    return root


def size(model_id):
    return load(model_id)[1]["size_studs"]
