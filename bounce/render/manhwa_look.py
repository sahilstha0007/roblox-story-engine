#!/usr/bin/env python3
"""Manhwa Webtoon Cel-Shader, Hair Sheen & Inverted-Hull Ink Outlines for R15 rigs in EEVEE."""
import bpy


def _get_outline_mat():
    m = bpy.data.materials.get("manhwa_ink_outline")
    if m is not None:
        return m
    m = bpy.data.materials.new("manhwa_ink_outline")
    m.use_nodes = True
    m.use_backface_culling = True
    if hasattr(m, "use_backface_culling_shadow"):
        m.use_backface_culling_shadow = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (0.032, 0.024, 0.034, 1.0)
    em.inputs["Strength"].default_value = 1.0
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    return m


def _celify_material(m, is_hair=False, is_skin=False):
    """Wrap material in crisp EEVEE ShaderToRGB 3-band Webtoon cel shading + hair gloss band."""
    if not m or not m.use_nodes or m.get("_manhwa_cel"):
        return
    m["_manhwa_cel"] = True
    nt = m.node_tree
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    out = next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"), None)
    if not bsdf or not out:
        return

    # Capture existing Base Color source (image tex, mix node, or solid RGBA)
    bc_inp = bsdf.inputs["Base Color"]
    src_socket = bc_inp.links[0].from_socket if bc_inp.is_linked else None
    flat_col = tuple(bc_inp.default_value)

    # White Diffuse BSDF -> ShaderToRGB -> 3-band Webtoon ColorRamp (warm shadows, crisp lit edge)
    diff = nt.nodes.new("ShaderNodeBsdfDiffuse")
    diff.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
    diff.inputs["Roughness"].default_value = 0.0
    s2rgb = nt.nodes.new("ShaderNodeShaderToRGB")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    cr = ramp.color_ramp
    cr.interpolation = "LINEAR"
    # Shadow tint: warmer rosy-umber for skin, cool navy-plum for clothes/hair
    if is_skin:
        cr.elements[0].position = 0.30
        cr.elements[0].color = (0.70, 0.56, 0.58, 1.0)
        e_mid = cr.elements.new(0.36)
        e_mid.color = (0.94, 0.90, 0.90, 1.0)
        cr.elements[-1].position = 0.72
        cr.elements[-1].color = (1.04, 1.01, 0.99, 1.0)
    else:
        cr.elements[0].position = 0.28
        cr.elements[0].color = (0.56, 0.55, 0.62, 1.0)
        e_mid = cr.elements.new(0.35)
        e_mid.color = (0.92, 0.92, 0.94, 1.0)
        cr.elements[-1].position = 0.74
        cr.elements[-1].color = (1.05, 1.04, 1.02, 1.0)

    nt.links.new(diff.outputs["BSDF"], s2rgb.inputs["Shader"])
    nt.links.new(s2rgb.outputs["Color"], ramp.inputs["Fac"])

    # Multiply Base Color * Cel Ramp cleanly (preserves 100% crisp face eyes/scars/cloth detail!)
    mul = nt.nodes.new("ShaderNodeMix")
    mul.data_type = "RGBA"
    mul.blend_type = "MULTIPLY"
    mul.inputs[0].default_value = 1.0
    if src_socket is not None:
        nt.links.new(src_socket, mul.inputs[6])
    else:
        mul.inputs[6].default_value = flat_col
    nt.links.new(ramp.outputs["Color"], mul.inputs[7])

    # Optional anime/manhwa specular hair highlight band (subtle view-angle crown shine)
    final_col = mul.outputs[2]
    if is_hair:
        lw = nt.nodes.new("ShaderNodeLayerWeight")
        lw.inputs["Blend"].default_value = 0.28
        hramp = nt.nodes.new("ShaderNodeValToRGB")
        hc = hramp.color_ramp
        hc.elements[0].position = 0.42
        hc.elements[0].color = (0.0, 0.0, 0.0, 1.0)
        e_hi = hc.elements.new(0.50)
        e_hi.color = (0.28, 0.29, 0.34, 1.0)
        hc.elements[-1].position = 0.62
        hc.elements[-1].color = (0.0, 0.0, 0.0, 1.0)
        nt.links.new(lw.outputs["Facing"], hramp.inputs["Fac"])

        hadd = nt.nodes.new("ShaderNodeMix")
        hadd.data_type = "RGBA"
        hadd.blend_type = "ADD"
        hadd.inputs[0].default_value = 1.0
        nt.links.new(final_col, hadd.inputs[6])
        nt.links.new(hramp.outputs["Color"], hadd.inputs[7])
        final_col = hadd.outputs[2]

    # Blend 75% crisp cel-shaded emission + 25% Principled PBR so cast shadows & rim still read subtly
    bsdf.inputs["Roughness"].default_value = 0.78 if not is_hair else 0.48
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.18 if is_skin else 0.35

    em = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(final_col, em.inputs["Color"])
    em.inputs["Strength"].default_value = 0.92

    mixsh = nt.nodes.new("ShaderNodeMixShader")
    # Head/skin: lower emission share (0.40) so the 3-band cheek/jaw cel shading reads
    # warm in close-ups instead of flattening to a bright mask. Body/hair keep 0.78.
    mixsh.inputs["Fac"].default_value = 0.40 if is_skin else 0.78
    nt.links.new(bsdf.outputs["BSDF"], mixsh.inputs[1])
    nt.links.new(em.outputs["Emission"], mixsh.inputs[2])
    nt.links.new(mixsh.outputs["Shader"], out.inputs["Surface"])


def apply_manhwa_look(rigs, use_cel=True, use_outlines=True, outline_scale=1.0):
    """Apply Manhwa cel-shader and crisp thin inverted-hull outlines to R15 hero rigs."""
    outline_mat = _get_outline_mat() if use_outlines else None

    for name, rig in rigs.items():
        if rig.get("type") != "R15":
            continue
        is_crowd = name.startswith("bg_")

        for ob in rig["collection"].objects:
            if ob.type != "MESH" or ob.hide_render:
                continue
            on = ob.name.lower()
            is_lens = "tinted_lens" in on
            if is_lens:
                continue
            is_hair = ("hair" in on) and ("scalp_core" not in on)
            is_skin = ("head" in on) and ("glasses" not in on) and ("hair" not in on)

            if use_cel:
                for sl in ob.material_slots:
                    if sl.material:
                        _celify_material(sl.material, is_hair=is_hair, is_skin=is_skin)

            if use_outlines and not is_crowd:
                # Skip tiny fingers/feet/glasses/scalp core/ties/collars so lines never speckle thin edges
                if any(k in on for k in ("hand", "foot", "shoe_welt", "glasses", "scalp_core", "tie3d", "bow3d", "collar", "cuff")):
                    continue
                if "ManhwaOutline" not in ob.modifiers:
                    if outline_mat.name not in [m.name for m in ob.data.materials if m]:
                        ob.data.materials.append(outline_mat)
                    mat_idx = len(ob.data.materials) - 1
                    mod = ob.modifiers.new("ManhwaOutline", "SOLIDIFY")
                    # Scale with render width so screen-space ink weight stays constant
                    # (540px -> x1.0, 1080px -> x2.0) instead of aliasing/speckling at 1080p.
                    _os = max(0.75, min(2.0, outline_scale))
                    mod.thickness = (0.008 if ("head" in on or "lowerarm" in on) else 0.0105) * _os
                    mod.offset = 1.0
                    mod.use_flip_normals = True
                    mod.use_rim = False
                    mod.material_offset = mat_idx
                    ob.visible_shadow = True
