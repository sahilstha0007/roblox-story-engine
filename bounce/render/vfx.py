#!/usr/bin/env python3
"""Anime 3D emotes, strike smear arcs, mastery trails, eye tracking, ground decals, intro cards, and impact flash VFX."""
import math
import os
import tempfile
import bpy
from mathutils import Vector

# Feature detection for Blender version compatibility
HAS_UV_WARP = hasattr(bpy.types, "ShaderNodeUVWarp")
HAS_UV_MAP = hasattr(bpy.types, "ShaderNodeMapping")

def _hex(h):
    h = h.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
    return tuple(((v + 0.055) / 1.055) ** 2.4 if v > 0.04045 else v / 12.92 for v in (r, g, b)) + (1.0,)

def _emit_mat(name, color, strength=3.5):
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    c = _hex(color)
    bsdf.inputs["Base Color"].default_value = c
    if "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = c
        bsdf.inputs["Emission Strength"].default_value = strength
    return m

def _box(name, size, loc, parent, mat, rot=(0.0, 0.0, 0.0)):
    bpy.ops.mesh.primitive_cube_add(size=1.0)
    ob = bpy.context.object
    ob.name = name
    ob.scale = size
    bpy.ops.object.transform_apply(scale=True)
    ob.data.materials.append(mat)
    ob.visible_shadow = False
    if parent is not None:
        ob.parent = parent
    ob.location = loc
    ob.rotation_euler = rot
    return ob

# ────────────────────────────────────────────────────────────────────
# Eye UV offset tracking (moving pupils)
# ────────────────────────────────────────────────────────────────────

# Only these characters get pupil tracking (others keep static faces)

# ────────────────────────────────────────────────────────────────────
# Mastery trails (colored ribbons on striking limbs)
# ────────────────────────────────────────────────────────────────────

# ────────────────────────────────────────────────────────────────────
# UI Eye Glow (gun_r15 black sclera + white iris, heat-mode daniel_new)
# ────────────────────────────────────────────────────────────────────

def _update_ui_eye_glow(rigs, frame_data, intensity=1.0):
    """Pulse the UI eye glow on impact frames - only affects pupil mask area."""
    for name, rig in rigs.items():
        if name not in _UI_GLOW_CHARS:
            continue
        head = rig["parts"].get("Head")
        if not head:
            continue
        for slot in head.material_slots:
            mat = slot.material
            if not mat or not mat.use_nodes:
                continue
            for node in mat.node_tree.nodes:
                if "_ui_glow_em" in node:
                    em = node["_ui_glow_em"]
                    # Pulse on impact
                    st = frame_data["actors"].get(name)
                    pulse = 0.0
                    if st:
                        for e in frame_data.get("effects", []):
                            if e.get("kind") == "impact_frame" and e.get("target") == name:
                                pulse = 3.0
                                break
                    em.inputs["Strength"].default_value = pulse * intensity
                    break

# ────────────────────────────────────────────────────────────────────
# Ground impact decals (cracked asphalt/brick at Z=0.002)
# ────────────────────────────────────────────────────────────────────

def _spawn_ground_crack(pos, surface_type="asphalt", idx=0, f0=1, dur_fr=120, total_frames=240):
    """Create a persistent cracked decal on the ground at impact point.
    Persists from impact through end of shot (total_frames)."""
    crack_img = "crack_asphalt" if surface_type == "asphalt" else "crack_brick"
    m = bpy.data.materials.get(crack_img)
    if m is None:
        m = bpy.data.materials.new(crack_img)
        m.use_nodes = True
        nt = m.node_tree
        bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
        bsdf.inputs["Base Color"].default_value = (0.12, 0.10, 0.09, 1.0) if surface_type == "asphalt" else (0.35, 0.30, 0.28, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.95
        # Add alpha from a procedural crack texture
        tex = nt.nodes.new("ShaderNodeTexNoise")
        tex.inputs["Scale"].default_value = 45.0
        tex.inputs["Detail"].default_value = 8.0
        bsdf.inputs["Alpha"].default_value = 0.0
        mix = nt.nodes.new("ShaderNodeMixShader")
        trans = nt.nodes.new("ShaderNodeBsdfTransparent")
        nt.links.new(tex.outputs["Fac"], mix.inputs[0])
        nt.links.new(bsdf.outputs[0], mix.inputs[1])
        nt.links.new(trans.outputs[0], mix.inputs[2])
        out = next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"), None)
        if out:
            nt.links.new(mix.outputs[0], out.inputs[0])
        # Blender 5.0+ attributes
        if hasattr(m, "blend_method"):
            m.blend_method = "CLIP"
        if hasattr(m, "shadow_method"):
            m.shadow_method = "CLIP"

    # Create a flat decal plane slightly above ground
    bpy.ops.mesh.primitive_plane_add(size=2.5, location=(pos[0], pos[1], 0.002))
    decal = bpy.context.object
    decal.name = f"ground_crack_{idx}"
    decal.rotation_euler = (math.radians(90), 0.0, math.radians(hash(idx) % 360))
    decal.data.materials.append(m)
    decal.hide_render = True
    # Fade in on impact, PERSIST through end of shot
    end_frame = total_frames if total_frames > 0 else (f0 + dur_fr)
    for f in range(f0 - 1, end_frame + 1):
        vis = (f >= f0)
        decal.hide_render = not vis
        decal.keyframe_insert("hide_render", frame=f)
        if vis:
            alpha = 1.0 if f == f0 else 1.0
            # Animate material alpha if using nodes
    return decal

# ────────────────────────────────────────────────────────────────────
# Manhwa Freeze-Frame Intro Card (2D overlay via compositor)
# ────────────────────────────────────────────────────────────────────

_INTRO_CARD_CACHE = {}  # title -> image path

def _build_intro_card_image(title, width=540, height=960):
    """Delegate to the pure-PIL builder in intro_card_image.py (no bpy needed)."""
    try:
        from intro_card_image import build_intro_card_image
        return build_intro_card_image(title, width=width, height=height)
    except Exception:
        import sys as _sys
        _sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        from intro_card_image import build_intro_card_image
        return build_intro_card_image(title, width=width, height=height)

def _build_intro_card(actor_name, title, idx, f0, dur_fr, rig):
    """Create a freeze-frame intro card using 2D overlay image."""
    img_path = _build_intro_card_image(title)
    return {"actor": actor_name, "title": title, "img_path": img_path, "f0": f0, "f1": f0 + dur_fr, "rig": rig}

# ────────────────────────────────────────────────────────────────────
# Split-Screen Standoff
# ────────────────────────────────────────────────────────────────────

# ────────────────────────────────────────────────────────────────────
# Main build_anime_vfx integration
# ────────────────────────────────────────────────────────────────────

def build_anime_vfx(scene, data, rigs):
    """Build all VFX: emotes, smears, mastery trails, eye tracking, UI glow, ground cracks, intro cards."""
    fps = float(data["fps"])
    emotes = []
    impact_frames = set()
    intro_cards = []

    # DISABLED: eye UV tracking and UI glow corrupt the Head shader's skin texture.
    # The limb_head*.png textures already have proper eyes painted in - keep them untouched.

    for idx, e in enumerate(data.get("effects", [])):
        kind = e.get("kind")
        f0 = int(round(e["t"] * fps)) + 1
        if kind == "emote_3d":
            aname = e.get("actor")
            rig = rigs.get(aname)
            if not rig:
                continue
            dur_fr = max(6, int(round(e.get("dur", 0.8) * fps)))
            root = bpy.data.objects.new(f"emote_root_{idx}", None)
            scene.collection.objects.link(root)
            head_j = rig["joints"].get("Head") or rig["root"]
            root.parent = head_j
            root.location = (0.0, 0.0, 1.35)
            _build_emote_mesh(e.get("emote", "excl"), root, idx)
            emotes.append((root, f0, f0 + dur_fr))
        elif kind == "punch_arc":
            dur_fr = max(2, int(round(e.get("dur", 0.14) * fps)))
            _build_smear_arc(e["pos"], e.get("yaw", 0.0), e.get("heavy", False), idx, f0, dur_fr)
            # Spawn ground crack on heavy impact
            if e.get("heavy") and e.get("ground_crack", True):
                surface = e.get("surface", "asphalt")
                total_fr = len(data.get("frames", []))
                _spawn_ground_crack(e["pos"], surface, idx, f0, 240, total_fr)
        elif kind == "impact_frame":
            n_fr = int(e.get("frames", 2))
            for k in range(n_fr):
                impact_frames.add(f0 + k)
        elif kind == "intro_card":
            dur_fr = int(round(e.get("dur", 0.75) * fps))
            aname = e.get("actor")
            rig = rigs.get(aname)
            intro_cards.append(_build_intro_card(aname, e.get("title", ""), idx, f0, dur_fr, rig))

    # Wire compositor impact flash (Blender 4.x: scene.node_tree, 5.x: scene.compositing_node_group)
    impact_mix = None
    use_group = bpy.app.version >= (5, 0)
    nt = None
    if impact_frames:
        if use_group:
            ng = bpy.data.node_groups.new("bounce_impact_flash", "CompositorNodeTree")
            try:
                ng.interface.new_socket("Image", in_out="INPUT", socket_type="NodeSocketColor")
                ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
            except Exception:
                pass
            nt = ng
            comp_type = "NodeGroupOutput"
        else:
            scene.use_nodes = True
            nt = scene.node_tree
            comp_type = "COMPOSITE"
        
        comp = next((n for n in nt.nodes if (use_group and n.type == "GROUP_OUTPUT") or (not use_group and n.type == "COMPOSITE")), None)
        if comp:
            # Find the incoming image socket
            if use_group:
                # For node group, find the output node's input
                src_sock = None
                for n in nt.nodes:
                    if n.type == "GROUP_OUTPUT" and n.inputs["Image"].is_linked:
                        src_sock = n.inputs["Image"].links[0].from_socket
                        break
            else:
                src_sock = comp.inputs["Image"].links[0].from_socket if comp.inputs["Image"].is_linked else None
            
            if src_sock:
                bw = nt.nodes.new("CompositorNodeRGBToBW")
                ramp = nt.nodes.new("CompositorNodeValToRGB")
                ramp.color_ramp.elements[0].position = 0.36
                ramp.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
                ramp.color_ramp.elements[1].position = 0.42
                ramp.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
                mix = nt.nodes.new("CompositorNodeMixRGB")
                mix.blend_type = "MIX"
                mix.inputs["Fac"].default_value = 0.0
                nt.links.new(src_sock, bw.inputs["Image"])
                nt.links.new(bw.outputs["Val"], ramp.inputs["Fac"])
                nt.links.new(src_sock, mix.inputs[1])
                nt.links.new(ramp.outputs["Image"], mix.inputs[2])
                if use_group:
                    out_node = next(n for n in nt.nodes if n.type == "GROUP_OUTPUT")
                    nt.links.new(mix.outputs["Image"], out_node.inputs["Image"])
                else:
                    nt.links.new(mix.outputs["Image"], comp.inputs["Image"])
                impact_mix = mix
        
        if use_group:
            scene.compositing_node_group = ng
            scene.render.use_compositing = True

    def update(frame_num, cam_pos):
        # Get current frame's actor states
        frame_idx = frame_num - 1
        if frame_idx < 0 or frame_idx >= len(data["frames"]):
            frame_data = {"actors": {}, "effects": data.get("effects", [])}
        else:
            frame_data = {"actors": data["frames"][frame_idx].get("actors", {}), "effects": data.get("effects", [])}
        # Eye UV tracking
        # UI eye glow
        _update_ui_eye_glow(rigs, frame_data)
        # Emotes
        for root, f0, f1 in emotes:
            vis = (f0 <= frame_num <= f1)
            for c in root.children:
                c.hide_render = not vis
            if vis:
                u = (frame_num - f0) / max(1, f1 - f0)
                sc = min(1.18, 0.4 + u * 4.5) if u < 0.2 else (1.0 if u < 0.8 else max(0.05, (1.0 - u) * 5.0))
                root.scale = (sc, sc, sc)
                wp = root.matrix_world.translation
                dx, dy = cam_pos[0] - wp.x, cam_pos[1] - wp.y
                root.rotation_mode = "XYZ"
                root.rotation_euler = (0.0, 0.0, math.atan2(-dx, dy))
        # Impact flash
        if impact_mix is not None:
            impact_mix.inputs["Fac"].default_value = 1.0 if frame_num in impact_frames else 0.0

    return update

def _build_emote_mesh(kind, parent, idx):
    objs = []
    if kind == "excl":
        m = _emit_mat("vfx_excl", "#ef4444", 4.0)
        objs.append(_box(f"em_{idx}_bar", (0.14, 0.08, 0.52), (0, 0, 0.25), parent, m))
        objs.append(_box(f"em_{idx}_dot", (0.15, 0.08, 0.15), (0, 0, -0.14), parent, m))
    elif kind == "quest":
        m = _emit_mat("vfx_quest", "#fbbf24", 4.0)
        objs.append(_box(f"em_{idx}_qtop", (0.34, 0.08, 0.12), (0, 0, 0.42), parent, m))
        objs.append(_box(f"em_{idx}_qr", (0.12, 0.08, 0.24), (0.11, 0, 0.30), parent, m))
        objs.append(_box(f"em_{idx}_qm", (0.20, 0.08, 0.12), (0.04, 0, 0.16), parent, m))
        objs.append(_box(f"em_{idx}_qd", (0.13, 0.08, 0.13), (0, 0, -0.04), parent, m))
    elif kind == "sweat":
        m = _emit_mat("vfx_sweat", "#38bdf8", 3.2)
        bpy.ops.mesh.primitive_cone_add(vertices=10, radius1=0.14, radius2=0.02, depth=0.38)
        ob = bpy.context.object
        ob.name = f"em_{idx}_sweat"
        ob.data.materials.append(m)
        ob.visible_shadow = False
        ob.parent = parent
        ob.location = (0.48, -0.35, -0.25)
        objs.append(ob)
    elif kind == "anger":
        m = _emit_mat("vfx_anger", "#ef4444", 4.5)
        for ang in (0.35, -0.35, 1.92, -1.92):
            objs.append(_box(f"em_{idx}_ang_{ang:.2f}", (0.22, 0.06, 0.07),
                             (0.28 + 0.10 * math.cos(ang), -0.38, -0.15 + 0.10 * math.sin(ang)),
                             parent, m, rot=(0, ang, 0)))
    elif kind == "sparkle":
        m = _emit_mat("vfx_sparkle", "#fef08a", 5.0)
        objs.append(_box(f"em_{idx}_sp1", (0.48, 0.06, 0.10), (0, 0, 0.15), parent, m))
        objs.append(_box(f"em_{idx}_sp2", (0.10, 0.06, 0.48), (0, 0, 0.15), parent, m))
    elif kind == "heart_break":
        m = _emit_mat("vfx_hb", "#f472b6", 3.8)
        objs.append(_box(f"em_{idx}_hb1", (0.20, 0.08, 0.24), (-0.13, 0, 0.15), parent, m, rot=(0, 0.25, 0)))
        objs.append(_box(f"em_{idx}_hb2", (0.20, 0.08, 0.24), (0.13, 0, 0.15), parent, m, rot=(0, -0.25, 0)))
    return objs

def _build_smear_arc(pos, yaw_deg, heavy, idx, f0, dur_fr):
    """Sleek curved crescent slash mesh along strike trajectory (thin tapered arc, white-gold core with soft fade)."""
    col = "#fff8e7" if heavy else "#ffe0a0"  # white-gold core
    m = _emit_mat(f"vfx_slash_{'h' if heavy else 'l'}", col, 6.5 if heavy else 5.0)
    objs = []
    segs = 12  # more segments for smooth curve
    rad = 1.3 if heavy else 1.0
    yw = math.radians(yaw_deg)
    fwd = Vector((-math.sin(yw), math.cos(yw), 0.0))
    right = Vector((math.cos(yw), math.sin(yw), 0.0))
    center = Vector(pos) - fwd * 0.3
    # Crescent arc from -90° to +90° relative to strike direction
    for k in range(segs):
        # Parameterize along crescent: -pi/2 to +pi/2
        t = k / (segs - 1)
        ang = -math.pi/2 + math.pi * t
        # Crescent shape: offset along forward and up
        p = center + fwd * (rad * math.sin(ang)) + Vector((0, 0, rad * 0.6 * math.cos(ang))) + right * (0.08 * math.sin(2*ang))
        # Tapered boxes: thinner at ends, thicker in middle
        taper = 1.0 - 0.7 * abs(math.cos(ang))
        thickness = 0.06 if not heavy else 0.09
        length = 0.35 * (1.0 + 0.3 * abs(math.sin(ang)))
        ob = _box(f"slash_{idx}_{k}", (thickness, length, thickness), p, None, m, rot=(ang, 0, yw))
        for f in range(f0 - 1, f0 + dur_fr + 2):
            vis = (f0 <= f <= f0 + dur_fr)
            ob.hide_render = not vis
            ob.keyframe_insert("hide_render", frame=f)
            if vis:
                u = (f - f0) / max(1, dur_fr)
                # Fade out with soft falloff, scale down length
                sc = 1.0 - 0.6 * u
                alpha_mult = 1.0 - u * 0.8
                ob.scale = (sc * taper, sc, sc * taper)
                ob.keyframe_insert("scale", frame=f)
                # Animate emission strength for fade
                # (handled by material emission strength keyframe if needed)
        objs.append(ob)
    return objs
