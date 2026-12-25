"""Lookism-style character aura: a colored energy field that reads on the actor while a beat is serious.

plan.json (beat level, optional; absent = render unchanged):

    "aura": {"daniel_new": "#8fd3ff", "zack": "rage"}

role -> colour name or hex. Presets: rage (red), calm (blue), gold, dark (violet), toxic (green), ice (pale cyan).
It lasts the whole beat (each beat is its own bake). One aura per actor:
    - a fan of tall energy shards on the far/side arc around the body (never in front of the face)
    - a glowing ring + core on the floor under the feet
    - twelve rising sparks orbiting the body
    - one colored point light at the chest (tints the character and the floor around it)
All of it is parented to the actor's root, so it follows position/yaw; the shards, sparks, ring and light breathe
per frame in update() (called from blender_render._apply_frame).
"""
import math

import bpy

import sets as bsets

PRESETS = {
    "rage": "#ff3b2f",
    "calm": "#58b8ff",
    "gold": "#ffc94a",
    "dark": "#8b5cf6",
    "toxic": "#7dff5a",
    "ice": "#a8ecff",
}

SHARD_N = 12
EMBER_N = 12
LIGHT_W = 7.0


def resolve(value):
    """Preset name or '#rrggbb' -> '#rrggbb' (unknown names fall back to dark)."""
    v = str(value or "").strip()
    return PRESETS.get(v.lower()) or (v if v.startswith("#") else PRESETS["dark"])


def _tag(color):
    return color.lstrip("#").lower()


# ------------------------------------------------------------------ meshes (shared per colour)


def _disc_mesh(n=40):
    vs = [(0.0, 0.0, 0.0)] + [(math.cos(2 * math.pi * k / n), math.sin(2 * math.pi * k / n), 0.0)
                              for k in range(n)]
    fs = [(0, 1 + k, 1 + (k + 1) % n) for k in range(n)]
    me = bpy.data.meshes.new("aura_disc")
    me.from_pydata(vs, [], fs)
    return me


def _ring_mesh(n=40, inner=0.55):
    vs = []
    for k in range(n):
        a = 2 * math.pi * k / n
        vs += [(inner * math.cos(a), inner * math.sin(a), 0.0), (math.cos(a), math.sin(a), 0.0)]
    fs = [(2 * k, (2 * k + 2) % (2 * n), (2 * k + 3) % (2 * n), 2 * k + 1) for k in range(n)]
    me = bpy.data.meshes.new("aura_ring")
    me.from_pydata(vs, [], fs)
    return me


def _spike_mesh():
    """Elongated octahedron (a rising spark, readable from any angle)."""
    vs = [(0, 0, 1), (1, 0, 0), (0, 1, 0), (-1, 0, 0), (0, -1, 0), (0, 0, -1)]
    fs = [(0, 1, 2), (0, 2, 3), (0, 3, 4), (0, 4, 1), (5, 2, 1), (5, 3, 2), (5, 4, 3), (5, 1, 4)]
    me = bpy.data.meshes.new("aura_spike")
    me.from_pydata(vs, [], fs)
    return me


def _flame_mesh():
    """Flat diamond spike in XY, points at +-Y, facing +Z (billboarded, so it reads as a drawn flame)."""
    vs = [(0, -1, 0), (0.3, -0.2, 0), (0, 1, 0), (-0.3, -0.2, 0)]
    me = bpy.data.meshes.new("aura_flame")
    me.from_pydata(vs, [], [(0, 1, 2, 3)])
    return me


_KITS = {}


def _halo_mat(name, color):
    """Soft round glow: emission fading to fully transparent at the rim (the aura backdrop)."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = bsets.hexcol(color)
    em.inputs["Strength"].default_value = 3.4
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sub = nt.nodes.new("ShaderNodeVectorMath")
    sub.operation = "SUBTRACT"
    sub.inputs[1].default_value = (0.5, 0.5, 0.0)
    ln = nt.nodes.new("ShaderNodeVectorMath")
    ln.operation = "LENGTH"
    ramp = nt.nodes.new("ShaderNodeMapRange")
    ramp.inputs["From Min"].default_value = 0.06
    ramp.inputs["From Max"].default_value = 0.5
    ramp.inputs["To Min"].default_value = 1.0
    ramp.inputs["To Max"].default_value = 0.0
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(tc.outputs["Generated"], sub.inputs[0])
    nt.links.new(sub.outputs[0], ln.inputs[0])
    nt.links.new(ln.outputs["Value"], ramp.inputs["Value"])
    nt.links.new(ramp.outputs[0], mix.inputs[0])
    nt.links.new(tr.outputs[0], mix.inputs[1])
    nt.links.new(em.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    try:
        m.surface_render_method = "BLENDED"
    except Exception:
        pass
    return m


def _kit(color):
    """Per-colour shared meshes + materials (two actors with the same aura colour cost no extra data)."""
    tag = _tag(color)
    if tag in _KITS:
        return _KITS[tag]
    shard_m = bsets.emit_mat("aura_shard_%s" % tag, color, 3.2, alpha=0.85)
    ring_m = bsets.emit_mat("aura_ring_%s" % tag, color, 3.0, alpha=0.7)
    core_m = bsets.emit_mat("aura_core_%s" % tag, color, 2.6, alpha=0.45)
    ember_m = bsets.emit_mat("aura_ember_%s" % tag, color, 4.2)
    halo_me = _disc_mesh()
    halo_me.materials.append(_halo_mat("aura_halo_%s" % tag, color))
    meshes = []
    for me, m in ((_flame_mesh(), shard_m), (_ring_mesh(), ring_m), (_disc_mesh(), core_m), (_spike_mesh(), ember_m)):
        me.materials.append(m)
        meshes.append(me)
    _KITS[tag] = (meshes, halo_me, bsets.hexcol(color)[:3])
    return _KITS[tag]


# ------------------------------------------------------------------ build / update

STATES = {}


def _new(scene, mesh, parent, name, loc=(0, 0, 0), scale=(1, 1, 1)):
    ob = bpy.data.objects.new(name, mesh)
    scene.collection.objects.link(ob)
    ob.parent = parent
    ob.location = loc
    ob.scale = scale
    ob.visible_shadow = False
    return ob


def _billboard(ob):
    cam = bpy.context.scene.camera
    if cam is None:
        return
    c = ob.constraints.new("TRACK_TO")
    c.target = cam
    c.track_axis = "TRACK_Z"
    c.up_axis = "UP_Y"


def build(rigs, data):
    """Create the aura objects for every actor named in data['aura']. No key = nothing is built."""
    scene = bpy.context.scene
    spec = data.get("aura") or {}
    if not isinstance(spec, dict):
        return
    for name, value in spec.items():
        rig = rigs.get(name)
        if rig is None or name in STATES:
            continue
        color = resolve(value)
        (shard_me, ring_me, disc_me, ember_me), halo_me, rgb = _kit(color)
        root = rig["root"]
        shards = []
        for i in range(SHARD_N):
            ob = _new(scene, shard_me, root, "%s_aura_shard%d" % (name, i))
            _billboard(ob)
            shards.append(dict(ob=ob, ph=i / SHARD_N,
                               h=1.35 + 0.6 * ((i * 7) % 5) / 4.0))
        ring = _new(scene, ring_me, root, name + "_aura_ring", loc=(0, 0, 0.045), scale=(1.35, 1.35, 1))
        core = _new(scene, disc_me, root, name + "_aura_core", loc=(0, 0, 0.055), scale=(0.95, 0.95, 1))
        halo = _new(scene, halo_me, root, name + "_aura_halo", loc=(0, 0, 2.4), scale=(4.5, 4.5, 1))
        _billboard(halo)
        embers = []
        for i in range(EMBER_N):
            ob = _new(scene, ember_me, root, "%s_aura_ember%d" % (name, i))
            embers.append(dict(ob=ob, a=2 * math.pi * i / EMBER_N + 0.13 * i,
                               r=0.95 + 0.35 * (i % 3) / 2.0, rise=0.24 + 0.06 * (i % 4),
                               ph=i / EMBER_N, sz=0.10 + 0.03 * (i % 3)))
        light = bpy.data.lights.new(name + "_aura_light", "POINT")
        light.color = rgb
        light.energy = LIGHT_W
        light.shadow_soft_size = 1.1
        light.use_shadow = False
        lob = bpy.data.objects.new(name + "_aura_light", light)
        scene.collection.objects.link(lob)
        lob.parent = root
        lob.location = (0, 0, 3.1)
        STATES[name] = dict(shards=shards, ring=ring, core=core, halo=halo, embers=embers, light=light,
                            phase=sum(map(ord, name)) * 0.37)
    for n in STATES:
        update(n, {}, True, 0.0)          # initial pose before the first frame handler runs


def update(name, st, vis, t, cam_pos=None):
    """Per-frame pulse: shard breathing, rising sparks, ring/light flicker. Called from _apply_frame.

    cam_pos (the baked camera position) puts the flame shards on the far/side arc around the actor, so they frame
    the silhouette instead of standing between the lens and the face."""
    a = STATES.get(name)
    if a is None:
        return
    g = st.get("girth", 0.0) or 0.0
    pulse = 0.5 + 0.5 * math.sin(2 * math.pi * 1.9 * t + a["phase"])
    loc = st.get("loc", (0, 0, 0))
    base = math.atan2(loc[1] - cam_pos[1], loc[0] - cam_pos[0]) if cam_pos else 0.0
    for i, s in enumerate(a["shards"]):
        ang = base + math.radians(-118.0 + 236.0 * i / max(1, len(a["shards"]) - 1))
        ang += 0.12 * math.sin(2 * math.pi * 0.6 * t + s["ph"] * 6.28)
        k = 0.8 + 0.3 * (0.5 + 0.5 * math.sin(2 * math.pi * 2.3 * t + s["ph"] * 6.28))
        h = s["h"] * k
        rad = 1.70 + 0.12 * g + 0.05 * math.sin(t * 3.1 + s["ph"] * 6.28)
        ob = s["ob"]
        ob.location = (math.cos(ang) * rad, math.sin(ang) * rad, 0.12 + h)
        ob.scale = (0.32 + 0.06 * g, h, 1.0)
        ob.hide_render = not vis
    a["ring"].scale = (1.35 * (1.0 + 0.05 * pulse),) * 2 + (1.0,)
    a["ring"].hide_render = not vis
    a["core"].scale = (1.2 * (1.0 + 0.1 * pulse),) * 2 + (1.0,)
    a["core"].hide_render = not vis
    halo = a["halo"]
    halo.location = (math.cos(base) * 1.1, math.sin(base) * 1.1, 2.5)
    hs = 4.6 * (1.0 + 0.07 * pulse)
    halo.scale = (hs, hs, 1.0)
    halo.hide_render = not vis
    a["light"].energy = LIGHT_W * (0.7 + 0.45 * pulse)
    for e in a["embers"]:
        u = (t * e["rise"] + e["ph"]) % 1.0
        ang = e["a"] + t * 1.3
        rad = e["r"] * (1.0 - 0.4 * u)
        tw = 0.35 + 0.65 * math.sin(math.pi * u)          # fade in/out over the climb
        sc = e["sz"] * tw * (0.75 + 0.25 * pulse)
        ob = e["ob"]
        ob.location = (math.cos(ang) * rad, math.sin(ang) * rad, 0.25 + 5.4 * u)
        ob.scale = (sc * 0.55, sc * 0.55, sc * 2.2)
        ob.hide_render = not vis or sc < 0.012
