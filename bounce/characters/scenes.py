"""Character scene presets: camera, lighting, backdrop, pose, render quality.

    studio         clean dark-grey sweep, soft key + cool fill + strip rim (default)
    street_day     bright sun, blue sky, asphalt street, brick/concrete buildings
    rooftop_dusk   low golden sun, dusk gradient sky, concrete roof + parapet + skyline

Used from bounce/render/character_render.py inside Blender. Each preset carries
the render quality (samples, view transform, exposure, AO) and camera framing
for the six hero-sheet shots: front, three_quarter, side, back, face, macro.
"""
import math
import os

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TEX = os.path.join(ROOT, "assets", "textures")

# Camera shots. Azimuth deg (0 = in front, + = character's right), elevation deg, lens mm.
# Framing comes from the imported mesh bounds, so R6 and any R15 proportion are centred and fully in frame:
#   fill      fraction of the frame height the full character occupies
#   focus head   face close-up, span studs tall at a 5-stud character (scaled with height)
#   focus chest  cloth macro, span studs tall, tx = target x offset, tz_frac = height fraction from the feet
SHOTS = {
    "front": dict(az=0, el=4, lens=62, fill=0.88),
    "three_quarter": dict(az=35, el=6, lens=62, fill=0.88),
    "side": dict(az=90, el=4, lens=62, fill=0.88),
    "back": dict(az=180, el=5, lens=62, fill=0.88),
    "face": dict(az=14, el=2, lens=85, focus="head", span=1.9),
    "macro": dict(az=22, el=6, lens=100, focus="chest", span=1.05, tx=0.30, tz_frac=0.67),
}
SENSOR_H = 24.0

SCENES = {
    "studio": dict(
        label="Studio",
        world=dict(top="#262A31", bottom="#101216", strength=0.55),
        floor=dict(color="#33373F", rough=0.55, size=60.0, wall=True, wall_color="#2A2E35"),
        lights=[
            dict(type="AREA", loc=(-4.5, 5.5, 6.2), look=(0, 0, 3.0), size=4.5, energy=900, color="#FFF1E0"),
            dict(type="AREA", loc=(5.0, 4.0, 3.2), look=(0, 0, 2.6), size=5.0, energy=260, color="#C9D8FF"),
            dict(type="AREA", loc=(2.8, -5.2, 5.2), look=(0, 0, 3.2), size=3.0, energy=620, color="#FFFFFF"),
            dict(type="AREA", loc=(-3.2, -3.5, 4.6), look=(0, 0, 3.0), size=2.5, energy=300, color="#FFD9B0"),
        ],
        exposure=0.15,
        samples=48,
    ),
    "street_day": dict(
        label="Street day",
        world=dict(top="#4F8FD6", bottom="#CFE3F5", strength=1.05),
        sun=dict(elev=48, az=38, energy=3.4, color="#FFF4E2", angle=1.2),
        floor=dict(kind="street", color="#55585C", rough=0.88, size=80.0),
        backdrop="street",
        exposure=0.0,
        samples=40,
    ),
    "rooftop_dusk": dict(
        label="Rooftop dusk",
        world=dict(top="#2B3A66", bottom="#F2A15C", strength=0.9, mid="#D86F5A"),
        sun=dict(elev=9, az=-52, energy=3.0, color="#FFB36B", angle=2.0),
        floor=dict(kind="roof", color="#8A8580", rough=0.82, size=26.0),
        backdrop="rooftop",
        exposure=0.1,
        samples=44,
    ),
}

VIEW_TRANSFORM = "AgX"


def _mat(bpy, name, color, rough=0.6, metallic=0.0, alpha=1.0, emission=None):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    c = color
    if isinstance(color, str):
        h = color.lstrip("#")
        c = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
        c = [((v + 0.055) / 1.055) ** 2.4 if v > 0.04045 else v / 12.92 for v in c] + [1.0]
    elif len(c) == 3:
        c = list(c) + [1.0]
    b.inputs["Base Color"].default_value = c
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metallic
    if alpha < 1.0:
        b.inputs["Alpha"].default_value = alpha
        for attr, val in (("blend_method", "BLEND"), ("surface_render_method", "BLENDED")):
            try:
                setattr(m, attr, val)
            except Exception:
                pass
    if emission:
        b.inputs["Emission Color"].default_value = (emission[0], emission[1], emission[2], 1.0)
        b.inputs["Emission Strength"].default_value = emission[3] if len(emission) > 3 else 1.0
    return m


def _tex_mat(bpy, name, img_path, rough=0.85, tile_studs=4.0, tint=(1, 1, 1, 1)):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Roughness"].default_value = rough
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1.0 / tile_studs, 1.0 / tile_studs, 1.0)
    nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(img_path, check_existing=True)
    nt.links.new(mp.outputs["Vector"], tex.inputs["Vector"])
    mul = nt.nodes.new("ShaderNodeMix")
    mul.data_type = "RGBA"
    mul.blend_type = "MULTIPLY"
    mul.inputs[0].default_value = 1.0
    mul.inputs[7].default_value = tint
    nt.links.new(tex.outputs["Color"], mul.inputs[6])
    nt.links.new(mul.outputs[2], b.inputs["Base Color"])
    return m


def _link(bpy, ob, col):
    col.objects.link(ob)
    return ob


def _box(bpy, col, name, loc, size, mat, bevel=0.0, rot_z=0.0):
    import bmesh
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= size[0]
        v.co.y *= size[1]
        v.co.z *= size[2]
    if bevel > 0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=2, affect="EDGES")
    uv = bm.loops.layers.uv.new("UVMap")
    for f in bm.faces:
        n = f.normal
        ax = max(range(3), key=lambda i: abs(n[i]))
        for lp in f.loops:
            co = lp.vert.co
            if ax == 0:
                lp[uv].uv = (co.y, co.z)
            elif ax == 1:
                lp[uv].uv = (co.x, co.z)
            else:
                lp[uv].uv = (co.x, co.y)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    ob.location = loc
    ob.rotation_euler = (0, 0, rot_z)
    me.materials.append(mat)
    return _link(bpy, ob, col)


def _plane(bpy, col, name, loc, size, mat):
    me = bpy.data.meshes.new(name)
    s = size * 0.5
    me.from_pydata([(-s, -s, 0), (s, -s, 0), (s, s, 0), (-s, s, 0)], [], [[0, 1, 2, 3]])
    uv = me.uv_layers.new(name="UVMap")
    for i, (u, v) in enumerate(((0, 0), (size, 0), (size, size), (0, size))):
        uv.data[i].uv = (u, v)
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    ob.location = loc
    return _link(bpy, ob, col)


def apply_world(bpy, scene, spec):
    w = bpy.data.worlds.new("world")
    scene.world = w
    w.use_nodes = True
    nt = w.node_tree
    bg = next(n for n in nt.nodes if n.type == "BACKGROUND")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value = -0.25
    mr.inputs["From Max"].default_value = 0.85
    nt.links.new(sep.outputs["Z"], mr.inputs["Value"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.interpolation = "EASE"
    h = lambda c: [((v + 0.055) / 1.055) ** 2.4 if v > 0.04045 else v / 12.92 for v in [int(c.lstrip("#")[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]] + [1.0]
    e = ramp.color_ramp.elements
    e[0].position = 0.0
    e[0].color = h(spec["bottom"])
    e[1].position = 1.0
    e[1].color = h(spec["top"])
    if spec.get("mid"):
        mid = ramp.color_ramp.elements.new(0.42)
        mid.color = h(spec["mid"])
    nt.links.new(mr.outputs["Result"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = spec.get("strength", 1.0)


def apply_scene(name, bpy, scene):
    """Build backdrop + lights + world for a scene preset. Returns the scene dict."""
    S = SCENES[name]
    col = bpy.data.collections.new("scene_" + name)
    scene.collection.children.link(col)
    apply_world(bpy, scene, S["world"])
    fl = S["floor"]
    kind = fl.get("kind", "plain")
    if kind == "street":
        asph = os.path.join(TEX, "asphalt_col.jpg")
        fmat = _tex_mat(bpy, "road", asph, rough=0.9, tile_studs=7.0) if os.path.exists(asph) else _mat(bpy, "road", fl["color"], 0.9)
        _plane(bpy, col, "road", (0, 0, 0), fl["size"], fmat)
        side = _mat(bpy, "sidewalk", "#B9B4AC", 0.8)
        curb = _mat(bpy, "curb", "#8E8A84", 0.75)
        _box(bpy, col, "sidewalk_far", (0, 11.5, 0.11), (80, 9.0, 0.22), side)
        _box(bpy, col, "curb_far", (0, 7.1, 0.13), (80, 0.5, 0.26), curb)
        # road centre dashes in front of the curb line
        dash = _mat(bpy, "dash", "#E8E2D2", 0.7)
        for i in range(-6, 7):
            _box(bpy, col, "dash%d" % i, (i * 5.0, 3.2, 0.01), (2.2, 0.22, 0.02), dash)
        # building row behind the sidewalk
        wall_cols = ("#B5644B", "#C9B79C", "#7F8C99", "#9C6B55", "#D0C2AE")
        rng = _rng(11)
        x = -22.0
        bi = 0
        while x < 22.0:
            wdt = 6.0 + rng.random() * 4.0
            hgt = 11.0 + rng.random() * 9.0
            c = wall_cols[bi % len(wall_cols)]
            bmat = _mat(bpy, "bld%d" % bi, c, 0.85)
            _box(bpy, col, "bld%d" % bi, (x + wdt * 0.5, 16.2 + rng.random() * 0.6, hgt * 0.5), (wdt, 2.2, hgt), bmat, bevel=0.06)
            glass = _mat(bpy, "win%d" % bi, "#2E3A46", 0.25)
            trim = _mat(bpy, "trim%d" % bi, "#EDE6D8", 0.8)
            rows = int(hgt / 2.6)
            cols = max(2, int(wdt / 1.9))
            for r in range(rows):
                for cc in range(cols):
                    wx = x + 0.9 + (wdt - 1.8) * (cc + 0.5) / cols
                    wz = 2.0 + r * 2.6
                    _box(bpy, col, "w_%d_%d_%d" % (bi, r, cc), (wx, 15.08, wz), (1.05, 0.08, 1.45), trim)
                    _box(bpy, col, "g_%d_%d_%d" % (bi, r, cc), (wx, 15.02, wz), (0.82, 0.06, 1.22), glass)
            x += wdt + 0.35
            bi += 1
        lamp = _mat(bpy, "lamp_pole", "#2B2E33", 0.5, metallic=0.6)
        _box(bpy, col, "lamp_post", (4.6, 7.7, 2.4), (0.14, 0.14, 4.8), lamp)
        _box(bpy, col, "lamp_arm", (4.0, 7.7, 4.75), (1.3, 0.12, 0.1), lamp)
        _box(bpy, col, "lamp_head", (3.4, 7.7, 4.66), (0.5, 0.3, 0.12), _mat(bpy, "lamp_lit", "#FFF3D6", 0.4, emission=(1.0, 0.9, 0.72, 0.6)))
    elif kind == "roof":
        cfloor = _mat(bpy, "roof_floor", fl["color"], 0.82)
        _plane(bpy, col, "roof", (0, 0, 0), fl["size"], cfloor)
        # concrete seams (thin darker strips) for scale
        seam = _mat(bpy, "roof_seam", "#6F6B66", 0.9)
        for i in range(-3, 4):
            _box(bpy, col, "seam_x%d" % i, (i * 3.5, 0, 0.004), (0.03, 30, 0.008), seam)
            _box(bpy, col, "seam_y%d" % i, (0, i * 3.5, 0.004), (30, 0.03, 0.008), seam)
        para = _mat(bpy, "parapet", "#A09A92", 0.85)
        _box(bpy, col, "parapet_back", (0, -7.2, 0.55), (34, 0.6, 1.1), para, bevel=0.04)
        _box(bpy, col, "parapet_l", (-8.5, 0, 0.55), (0.6, 22, 1.1), para, bevel=0.04)
        _box(bpy, col, "parapet_r", (8.5, 0, 0.55), (0.6, 22, 1.1), para, bevel=0.04)
        # AC unit + vent pipe
        metal = _mat(bpy, "ac_metal", "#9AA0A6", 0.45, metallic=0.7)
        _box(bpy, col, "ac_unit", (-4.3, -3.4, 0.65), (1.9, 1.2, 1.3), metal, bevel=0.05)
        _box(bpy, col, "ac_grille", (-4.3, -2.79, 0.65), (1.5, 0.04, 0.95), _mat(bpy, "ac_dark", "#3A3E44", 0.6))
        _box(bpy, col, "pipe", (4.9, -5.6, 0.9), (0.28, 0.28, 1.8), _mat(bpy, "pipe", "#7A7F85", 0.55, metallic=0.5))
        # distant skyline silhouettes
        sil = _mat(bpy, "skyline", "#3B3552", 0.9)
        rng = _rng(23)
        x = -30.0
        i = 0
        while x < 30.0:
            wdt = 2.2 + rng.random() * 2.6
            hgt = 3.5 + rng.random() * 7.0
            _box(bpy, col, "sky%d" % i, (x + wdt * 0.5, -24.0 - rng.random() * 7.0, hgt * 0.5 - 4.5), (wdt, 2.0, hgt), sil)
            x += wdt + 0.4
            i += 1
    else:
        fmat = _mat(bpy, "floor", fl["color"], fl.get("rough", 0.6))
        _plane(bpy, col, "floor", (0, 9.0, 0), 70.0, fmat)
        if fl.get("wall"):
            wmat = _mat(bpy, "wall", fl.get("wall_color", fl["color"]), 0.7)
            _box(bpy, col, "backwall", (0, 22.0, 14.0), (70.0, 0.4, 34.0), wmat)
    if S.get("sun"):
        s = S["sun"]
        ld = bpy.data.lights.new("sun", "SUN")
        ld.energy = s["energy"]
        ld.color = _hex_lin(s["color"])
        ld.angle = math.radians(s.get("angle", 1.5))
        ob = bpy.data.objects.new("sun", ld)
        col.objects.link(ob)
        el, az = math.radians(s["elev"]), math.radians(s["az"])
        # light travels along -Z of the lamp; aim from sun position toward origin
        ob.rotation_euler = (0.0, math.radians(90 - s["elev"]), math.radians(s["az"] + 90))
    for L in S.get("lights", []):
        ld = bpy.data.lights.new(L["type"].lower(), L["type"])
        ld.energy = L["energy"]
        ld.color = _hex_lin(L["color"])
        if L["type"] == "AREA":
            ld.size = L.get("size", 2.0)
        try:
            ld.use_shadow = True
        except Exception:
            pass
        ob = bpy.data.objects.new("light_" + L["type"].lower(), ld)
        ob.location = L["loc"]
        _aim(ob, L["look"])
        col.objects.link(ob)
    return S


def _hex_lin(h):
    h = h.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return [((v + 0.055) / 1.055) ** 2.4 if v > 0.04045 else v / 12.92 for v in c]


def _rng(seed):
    import random
    return random.Random(seed)


def _aim(ob, target):
    from mathutils import Vector
    d = Vector(target) - ob.location
    ob.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


def apply_render_settings(bpy, scene, S, res=(540, 640), samples=None, transparent=False):
    r = scene.render
    engines = [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items]
    r.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in engines else "BLENDER_EEVEE"
    r.resolution_x, r.resolution_y = res
    r.resolution_percentage = 100
    r.film_transparent = transparent
    r.image_settings.file_format = "PNG"
    r.image_settings.color_mode = "RGBA" if transparent else "RGB"
    ee = scene.eevee
    ee.taa_render_samples = samples or S.get("samples", 40)
    for attr, val in (("use_shadows", True), ("use_raytracing", False), ("use_fast_gi", False),
                      ("shadow_ray_count", 2), ("shadow_step_count", 6), ("shadow_resolution_scale", 1.0)):
        try:
            setattr(ee, attr, val)
        except Exception:
            pass
    vs = scene.view_settings
    try:
        vs.view_transform = VIEW_TRANSFORM
        vs.look = "None"
    except Exception:
        vs.view_transform = "Standard"
    vs.exposure = S.get("exposure", 0.0)


def camera_pose(shot, bounds, head=None):
    """Pure framing math -> dict(loc, target, lens, dist, visible) in Blender world (z up, character faces +Y)."""
    s = SHOTS[shot] if isinstance(shot, str) else shot
    (x0, y0, z0), (x1, y1, z1) = bounds
    H = max(z1 - z0, 0.5)
    scale = H / 5.0
    cx, cy, cz = (x0 + x1) * 0.5, (y0 + y1) * 0.5, (z0 + z1) * 0.5
    lens = float(s.get("lens", 62))
    focus = s.get("focus", "body")
    if focus == "head" and head is not None:
        (hx0, hy0, hz0), (hx1, hy1, hz1) = head
        target = np.array([(hx0 + hx1) * 0.5, (hy0 + hy1) * 0.5, (hz0 + hz1) * 0.5 + 0.16 * scale])
        visible = float(s.get("span", 1.9)) * scale
    elif focus == "chest":
        target = np.array([cx + float(s.get("tx", 0.0)) * scale, cy, z0 + float(s.get("tz_frac", 0.67)) * H])
        visible = float(s.get("span", 1.1)) * scale
    else:
        target = np.array([cx, cy, cz])
        visible = H / float(s.get("fill", 0.88))
    dist = visible * lens / SENSOR_H
    az, el = math.radians(s["az"]), math.radians(s["el"])
    # azimuth 0 -> camera at +Y in front of the character; +az swings toward +X (character's right)
    loc = target + np.array([math.sin(az) * math.cos(el), math.cos(az) * math.cos(el), math.sin(el)]) * dist
    return dict(loc=tuple(float(v) for v in loc), target=tuple(float(v) for v in target), lens=lens,
                dist=float(dist), visible=float(visible))


def place_camera(cam, shot, bounds, head=None):
    """Position the camera for a named shot from the character's world bounds."""
    p = camera_pose(shot, bounds, head)
    cam.location = p["loc"]
    cam.data.lens = p["lens"]
    cam.data.sensor_fit = "VERTICAL"
    cam.data.sensor_height = SENSOR_H
    _aim(cam, p["target"])
    return p


def _check():
    assert set(SHOTS) == {"front", "three_quarter", "side", "back", "face", "macro"}
    assert set(SCENES) == {"studio", "street_day", "rooftop_dusk"}
    for name, S in SCENES.items():
        assert S["world"]["top"].startswith("#") and S["samples"] >= 24, name
        assert S.get("sun") or S.get("lights"), name
    bounds = ((-1.0, -0.6, 0.0), (1.0, 0.6, 5.1))
    head = ((-0.7, -0.7, 3.9), (0.7, 0.7, 5.3))
    H = 5.1
    for shot in SHOTS:
        p = camera_pose(shot, bounds, head)
        assert p["dist"] > 0 and p["visible"] > 0 and p["loc"][2] > 0, shot
        # vertical FOV from sensor 24mm / lens -> at dist covers exactly `visible`
        assert abs(2 * p["dist"] * math.tan(math.atan(SENSOR_H / 2.0 / p["lens"])) - p["visible"]) < 1e-6, shot
        if SHOTS[shot].get("focus", "body") == "body":
            assert p["visible"] >= H and abs(p["target"][2] - H / 2) < 1e-6, shot
    assert camera_pose("front", bounds, head)["loc"][1] > 0
    assert camera_pose("back", bounds, head)["loc"][1] < 0
    face = camera_pose("face", bounds, head)
    assert face["visible"] < 0.5 * H and face["target"][2] > 4.0, face
    macro = camera_pose("macro", bounds, head)
    assert macro["visible"] < 0.35 * H and macro["target"][0] > 0.2, macro
    print("scenes check OK: 3 scenes, 6 shots (bounds-framed)")


if __name__ == "__main__":
    _check()
