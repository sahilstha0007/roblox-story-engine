"""Universal PBR material presets for the character engine.

12 presets: cotton, denim, leather, satin, fur, canvas, gold (user's list)
plus skin, hair, eye, rubber_sole, glass_lens. No cel / manhwa shading.

Tiles: 1K CC0 texture sets live in assets/characters/materials/<preset>/
(col.jpg, nor.jpg, rough.jpg, source.json) from Poly Haven. Presets without
tiles (gold, skin, hair, eye, rubber_sole, glass_lens) use Principled scalar
values (+ a small procedural bump in Blender).

Roughness / sheen ranges follow the installed blender-pbr-materials skill
(pbr-values.md): cotton 0.8-1.0 + sheen, denim 0.85-0.90 twill, leather
0.4-0.7, satin 0.25-0.40 + sheen, fur 0.65-0.75 + sheen 0.5-1.0, gold
metallic 1.0 linear (1.0, 0.766, 0.336) rough 0.1-0.35.

CLI:  python -m bounce.characters.materials --check   (stats + tile presence)
      python -m bounce.characters.materials --list
"""
import json
import os

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
MATERIALS_DIR = os.path.join(ROOT, "assets", "characters", "materials")

# tile_studs: how many studs one tile repeat covers on a surface (1 stud = 1/3.5 m approx).
PRESETS = {
    "cotton": dict(label="Cotton", tiles=True, kind="fabric", tile_studs=0.34,
                   rough=(0.78, 0.96), rough_base=0.88, sheen=0.35, sheen_rough=0.55,
                   metallic=0.0, normal_strength=0.55, specular=0.35, default="#EFE9DF"),
    "denim": dict(label="Denim", tiles=True, kind="fabric", tile_studs=0.40,
                  rough=(0.78, 0.95), rough_base=0.88, sheen=0.10, sheen_rough=0.6,
                  metallic=0.0, normal_strength=0.85, specular=0.30, default="#3E5B80"),
    "leather": dict(label="Leather", tiles=True, kind="fabric", tile_studs=0.85,
                    rough=(0.40, 0.66), rough_base=0.52, sheen=0.04, sheen_rough=0.5,
                    metallic=0.0, normal_strength=0.50, specular=0.5, default="#6B3E26"),
    "satin": dict(label="Satin", tiles=True, kind="fabric", tile_studs=0.30,
                  rough=(0.24, 0.42), rough_base=0.32, sheen=0.55, sheen_rough=0.35,
                  metallic=0.0, normal_strength=0.30, specular=0.55, default="#B0183C"),
    "fur": dict(label="Fur", tiles=True, kind="fabric", tile_studs=0.55,
                rough=(0.60, 0.84), rough_base=0.72, sheen=0.85, sheen_rough=0.7,
                metallic=0.0, normal_strength=0.90, specular=0.25, default="#B89B7A"),
    "canvas": dict(label="Canvas", tiles=True, kind="fabric", tile_studs=0.50,
                   rough=(0.82, 0.97), rough_base=0.90, sheen=0.08, sheen_rough=0.6,
                   metallic=0.0, normal_strength=0.70, specular=0.30, default="#D8C9A8"),
    "gold": dict(label="Gold", tiles=False, kind="metal", tile_studs=0.5,
                 rough=(0.10, 0.32), rough_base=0.20, sheen=0.0, sheen_rough=0.5,
                 metallic=1.0, normal_strength=0.15, specular=0.5, default="#FFC552",
                 linear=(1.0, 0.766, 0.336)),
    "skin": dict(label="Skin", tiles=False, kind="skin", tile_studs=0.25,
                 rough=(0.42, 0.58), rough_base=0.50, sheen=0.15, sheen_rough=0.6,
                 metallic=0.0, normal_strength=0.10, specular=0.45, default="#E0AC86",
                 subsurface=0.12),
    "hair": dict(label="Hair", tiles=False, kind="hair", tile_studs=0.30,
                 rough=(0.34, 0.56), rough_base=0.45, sheen=0.25, sheen_rough=0.4,
                 metallic=0.0, normal_strength=0.35, specular=0.5, default="#2A1B12"),
    "eye": dict(label="Eye", tiles=False, kind="gloss", tile_studs=0.25,
                rough=(0.04, 0.12), rough_base=0.08, sheen=0.0, sheen_rough=0.3,
                metallic=0.0, normal_strength=0.0, specular=0.6, default="#F4F1EA",
                coat=0.7),
    "rubber_sole": dict(label="Rubber sole", tiles=False, kind="rubber", tile_studs=0.35,
                        rough=(0.66, 0.86), rough_base=0.76, sheen=0.0, sheen_rough=0.5,
                        metallic=0.0, normal_strength=0.40, specular=0.3, default="#1E1E20"),
    "glass_lens": dict(label="Glass lens", tiles=False, kind="glass", tile_studs=0.5,
                       rough=(0.02, 0.06), rough_base=0.03, sheen=0.0, sheen_rough=0.3,
                       metallic=0.0, normal_strength=0.0, specular=0.5, default="#DCE9F2",
                       transmission=0.88, alpha=0.30, ior=1.45),
}

_STATS = None
_TILE_CACHE = {}


def hex_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))


def srgb_to_linear(c):
    return tuple((v / 12.92) if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in c[:3])


def tile_stats():
    global _STATS
    if _STATS is None:
        p = os.path.join(MATERIALS_DIR, "tiles.json")
        _STATS = json.load(open(p)) if os.path.exists(p) else {}
    return _STATS


def tile_dir(preset):
    return os.path.join(MATERIALS_DIR, preset)


def has_tile(preset):
    return bool(PRESETS[preset].get("tiles")) and os.path.exists(os.path.join(tile_dir(preset), "col.jpg"))


def load_tile(preset, kind, size=1024):
    """Float tile (H,W,3) for col/nor, (H,W) for rough. Resampled to size x size."""
    from PIL import Image  # not bundled with Blender's Python; only the tile bake needs it
    key = (preset, kind, size)
    if key in _TILE_CACHE:
        return _TILE_CACHE[key]
    names = {"col": "col.jpg", "nor": "nor.jpg", "rough": "rough.jpg"}
    im = Image.open(os.path.join(tile_dir(preset), names[kind]))
    im = im.convert("L" if kind == "rough" else "RGB").resize((size, size), Image.LANCZOS)
    arr = np.asarray(im, dtype=np.float32) / 255.0
    _TILE_CACHE[key] = arr
    return arr


def tile_repeat_pixels(preset, resolution_px, surface_studs):
    """Tile repeat length in pixels for a baked surface of surface_studs width at resolution_px."""
    return PRESETS[preset]["tile_studs"] / surface_studs * resolution_px


def _sample_wrap(arr, x, y):
    """Bilinear wrap sample arr at pixel coords x (col), y (row); arr is HxW or HxWxC."""
    h, w = arr.shape[:2]
    x = np.mod(x, w)
    y = np.mod(y, h)
    x0 = np.floor(x).astype(int)
    y0 = np.floor(y).astype(int)
    fx = (x - x0).astype(np.float32)
    fy = (y - y0).astype(np.float32)
    x1 = (x0 + 1) % w
    y1 = (y0 + 1) % h
    if arr.ndim == 2:
        a, b, c, d = arr[y0, x0], arr[y0, x1], arr[y1, x0], arr[y1, x1]
        return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy
    fx = fx[..., None]
    fy = fy[..., None]
    a, b, c, d = arr[y0, x0], arr[y0, x1], arr[y1, x0], arr[y1, x1]
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy


def sample_tile_maps(preset, x_px, y_px, size=512):
    """Sample weave detail at surface pixel coords (x, y) for a tiled preset.

    Returns (detail, normal_rgb, rough_z, ao) float32 arrays:
      detail  luminance ratio around 1.0 (multiply a target colour by it)
      normal  tangent-space normal RGB 0..1
      rough_z z-score of tile roughness (0 = preset base)
      ao      micro occlusion 0.75..1.0
    """
    st = tile_stats().get(preset, {})
    col = load_tile(preset, "col", size)
    nor = load_tile(preset, "nor", size)
    rgh = load_tile(preset, "rough", size)
    sx = x_px.astype(np.float32) % size
    sy = y_px.astype(np.float32) % size
    c = _sample_wrap(col, sx, sy)
    luma = c[..., 0] * 0.2126 + c[..., 1] * 0.7152 + c[..., 2] * 0.0722
    detail = luma / max(st.get("luma_mean", 0.5), 1e-4)
    n = _sample_wrap(nor, sx, sy)
    r = _sample_wrap(rgh, sx, sy)
    rough_z = (r - st.get("rough_mean", 0.6)) / max(st.get("rough_std", 0.05), 0.01)
    ao = np.clip(0.80 + 0.25 * (detail - 1.0), 0.72, 1.0)
    return detail.astype(np.float32), n, rough_z.astype(np.float32), ao.astype(np.float32)


# --------------------------------------------------------------------------- Blender
def _set(node, name, value):
    if name in node.inputs:
        node.inputs[name].default_value = value
        return True
    return False


def _principled(nt):
    return next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")


def _linear_tint(preset, tint):
    p = PRESETS[preset]
    if tint is None:
        if "linear" in p:
            return tuple(p["linear"]) + (1.0,)
        tint = p["default"]
    if isinstance(tint, str):
        tint = hex_rgb(tint)
    if len(tint) == 4:
        return tuple(tint)
    return srgb_to_linear(tint) + (1.0,)


def _apply_scalars(bsdf, preset, tint=None, normal_strength=None):
    p = PRESETS[preset]
    ns = p["normal_strength"] if normal_strength is None else normal_strength
    if "metallic" in p:
        _set(bsdf, "Metallic", p["metallic"])
    r = p.get("rough_base", 0.6)
    _set(bsdf, "Roughness", r)
    _set(bsdf, "Base Color", _linear_tint(preset, tint))
    spec = p.get("specular", 0.5)
    _set(bsdf, "Specular IOR Level", spec)
    _set(bsdf, "Specular", spec)
    if p.get("sheen", 0) > 0:
        _set(bsdf, "Sheen Weight", p["sheen"])
        _set(bsdf, "Sheen Roughness", p.get("sheen_rough", 0.5))
    if p.get("subsurface"):
        _set(bsdf, "Subsurface Weight", p["subsurface"])
        _set(bsdf, "Subsurface Radius", (1.0, 0.35, 0.2))
        _set(bsdf, "Subsurface Scale", 0.08)
    if p.get("coat"):
        _set(bsdf, "Coat Weight", p["coat"])
        _set(bsdf, "Coat Roughness", 0.05)
    if p.get("transmission"):
        _set(bsdf, "Transmission Weight", p["transmission"])
        _set(bsdf, "IOR", p.get("ior", 1.45))
    return ns


def _proc_bump(nt, bsdf, preset, ns):
    """Small procedural bump for presets without image tiles."""
    p = PRESETS[preset]
    if ns <= 0 or p.get("kind") not in ("metal", "hair", "rubber", "skin"):
        return
    tc = nt.nodes.new("ShaderNodeTexCoord")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = {"metal": 38.0, "hair": 90.0, "rubber": 26.0, "skin": 160.0}[p["kind"]]
    noise.inputs["Detail"].default_value = 4.0
    nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = min(0.6, ns * 0.55)
    bump.inputs["Distance"].default_value = 0.012
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])


def build_material(name, preset, tint=None, uv_scale=None, normal_strength=None,
                   alpha=None, tiles_scale=None):
    """Blender material for a mesh UV-mapped in STUDS (1 UV unit = 1 stud).

    Tiled presets layer the 1K CC0 set at PRESETS[preset]['tile_studs'] studs per repeat,
    tinted to `tint` (hex or rgb). uv_scale overrides the stud->repeat factor.
    """
    import bpy
    if preset not in PRESETS:
        raise KeyError("unknown material preset %r (have %s)" % (preset, ", ".join(PRESETS)))
    p = PRESETS[preset]
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = _principled(nt)
    ns = _apply_scalars(bsdf, preset, tint, normal_strength)
    lin = _linear_tint(preset, tint)
    st = tile_stats().get(preset, {})

    if has_tile(preset):
        if uv_scale is None:
            uv_scale = 1.0 / (p["tile_studs"] * (tiles_scale or 1.0))
        tc = nt.nodes.new("ShaderNodeTexCoord")
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (uv_scale, uv_scale, uv_scale)
        nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])

        def img(kind, color_space):
            n = nt.nodes.new("ShaderNodeTexImage")
            n.image = bpy.data.images.load(os.path.join(tile_dir(preset), kind + ".jpg"), check_existing=True)
            n.image.colorspace_settings.name = color_space
            nt.links.new(mp.outputs["Vector"], n.inputs["Vector"])
            return n

        n_col = img("col", "sRGB")
        n_nor = img("nor", "Non-Color")
        n_rgh = img("rough", "Non-Color")

        # base colour = tint * (tile luma / mean luma)
        bw = nt.nodes.new("ShaderNodeRGBToBW")
        nt.links.new(n_col.outputs["Color"], bw.inputs["Color"])
        div = nt.nodes.new("ShaderNodeMath")
        div.operation = "DIVIDE"
        div.inputs[1].default_value = max(st.get("luma_mean", 0.5), 1e-4)
        nt.links.new(bw.outputs["Val"], div.inputs[0])
        clampv = nt.nodes.new("ShaderNodeMath")
        clampv.operation = "MULTIPLY"
        clampv.use_clamp = True
        clampv.inputs[1].default_value = 1.25
        nt.links.new(div.outputs[0], clampv.inputs[0])
        tint_rgb = nt.nodes.new("ShaderNodeRGB")
        tint_rgb.outputs[0].default_value = lin
        mul = nt.nodes.new("ShaderNodeMix")
        mul.data_type = "RGBA"
        mul.blend_type = "MULTIPLY"
        mul.inputs[0].default_value = 1.0
        nt.links.new(tint_rgb.outputs[0], mul.inputs[6])
        nt.links.new(clampv.outputs[0], mul.inputs[7])
        nt.links.new(mul.outputs[2], bsdf.inputs["Base Color"])

        # roughness = clamp(rough_base + (tile_rough - mean)/std * spread)
        lo, hi = p["rough"]
        spread = (hi - lo) * 0.30
        mr = nt.nodes.new("ShaderNodeMapRange")
        mr.inputs["From Min"].default_value = 0.0
        mr.inputs["From Max"].default_value = 1.0
        mr.inputs["To Min"].default_value = max(0.0, p["rough_base"] - spread * 2.0)
        mr.inputs["To Max"].default_value = min(1.0, p["rough_base"] + spread * 2.0)
        nt.links.new(n_rgh.outputs["Color"], mr.inputs["Value"])
        nt.links.new(mr.outputs["Result"], bsdf.inputs["Roughness"])

        # normal map (OpenGL tangent-space, Non-Color)
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = ns
        nt.links.new(n_nor.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    else:
        _proc_bump(nt, bsdf, preset, ns)

    if preset == "glass_lens":
        _set(bsdf, "Alpha", p.get("alpha", 0.3) if alpha is None else alpha)
        for attr, val in (("blend_method", "BLEND"), ("surface_render_method", "BLENDED")):
            try:
                setattr(mat, attr, val)
            except Exception:
                pass
        mat.use_backface_culling = False
    if alpha is not None and preset != "glass_lens":
        _set(bsdf, "Alpha", alpha)
        for attr, val in (("blend_method", "BLEND"), ("surface_render_method", "BLENDED")):
            try:
                setattr(mat, attr, val)
            except Exception:
                pass
    mat["pbr_preset"] = preset
    return mat


def build_body_material(name, albedo=None, normal=None, rough=None, ao=None,
                        preset="cotton", tint=None, ao_strength=0.55):
    """Blender material for a baked R6 body atlas (albedo + normal + rough + AO maps)."""
    import bpy
    p = PRESETS.get(preset, PRESETS["cotton"])
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = _principled(nt)
    _set(bsdf, "Roughness", p.get("rough_base", 0.8))
    _set(bsdf, "Metallic", 0.0)
    _set(bsdf, "Specular IOR Level", p.get("specular", 0.35))
    _set(bsdf, "Sheen Weight", min(0.5, p.get("sheen", 0.2)))
    _set(bsdf, "Sheen Roughness", p.get("sheen_rough", 0.5))

    def tex(path, color_space):
        n = nt.nodes.new("ShaderNodeTexImage")
        n.image = bpy.data.images.load(path, check_existing=True)
        n.image.colorspace_settings.name = color_space
        return n

    if albedo:
        t_alb = tex(albedo, "sRGB")
        if ao:
            t_ao = tex(ao, "Non-Color")
            mixp = nt.nodes.new("ShaderNodeMix")
            mixp.data_type = "RGBA"
            mixp.blend_type = "MULTIPLY"
            mixp.inputs[0].default_value = ao_strength
            nt.links.new(t_alb.outputs["Color"], mixp.inputs[6])
            nt.links.new(t_ao.outputs["Color"], mixp.inputs[7])
            nt.links.new(mixp.outputs[2], bsdf.inputs["Base Color"])
        else:
            nt.links.new(t_alb.outputs["Color"], bsdf.inputs["Base Color"])
    else:
        _set(bsdf, "Base Color", _linear_tint(preset, tint))
    if rough:
        t_r = tex(rough, "Non-Color")
        nt.links.new(t_r.outputs["Color"], bsdf.inputs["Roughness"])
    if normal:
        t_n = tex(normal, "Non-Color")
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = 1.0
        nt.links.new(t_n.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    mat["pbr_preset"] = preset
    return mat


# --------------------------------------------------------------------------- CLI check
def _check():
    errs = []
    assert len(PRESETS) == 12, len(PRESETS)
    for name, p in PRESETS.items():
        lo, hi = p["rough"]
        assert 0.0 <= lo <= p["rough_base"] <= hi <= 1.0, name
        if p.get("tiles"):
            for f in ("col.jpg", "nor.jpg", "rough.jpg", "source.json"):
                if not os.path.exists(os.path.join(tile_dir(name), f)):
                    errs.append("missing tile %s/%s" % (name, f))
            st = tile_stats().get(name)
            if not st:
                errs.append("missing stats for %s" % name)
                continue
            col = load_tile(name, "col", 128)
            luma = col[..., 0] * 0.2126 + col[..., 1] * 0.7152 + col[..., 2] * 0.0722
            if abs(float(luma.mean()) - st["luma_mean"]) > 0.02:
                errs.append("stale luma_mean for %s (file %.3f vs stats %.3f)" % (name, luma.mean(), st["luma_mean"]))
            nor = load_tile(name, "nor", 128) * 255.0
            mean = nor.reshape(-1, 3).mean(0)
            if not (abs(mean[0] - 128) < 14 and abs(mean[1] - 128) < 14 and mean[2] > 200):
                errs.append("normal map %s mean %s is not OpenGL-style (128,128,255)" % (name, mean.round(1)))
            if col.std() < 0.004:
                errs.append("tile %s looks flat" % name)
    if errs:
        raise SystemExit("materials check FAILED:\n  " + "\n  ".join(errs))
    print("materials check OK: %d presets, %d tiled" % (len(PRESETS), sum(1 for p in PRESETS.values() if p.get("tiles"))))


if __name__ == "__main__":
    import sys
    if "--check" in sys.argv:
        _check()
    elif "--list" in sys.argv:
        for n, p in PRESETS.items():
            print("%-12s %-5s rough %.2f-%.2f base %.2f sheen %.2f metal %.1f tile_studs %.2f %s" % (
                n, p["kind"], p["rough"][0], p["rough"][1], p["rough_base"], p["sheen"], p["metallic"],
                p["tile_studs"], "tiled" if p.get("tiles") else "procedural"))
    else:
        print(__doc__)
