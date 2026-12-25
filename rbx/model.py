"""Convert a real Roblox model (a free Creator Store asset, .rbxm) into render-ready geometry.

    python -m rbx.model <asset id> [more ids...]        -> assets/models/<id>/model.npz (+ textures), prints a summary

Handles Parts (block, ball, cylinder), WedgeParts, CornerWedgeParts, MeshParts, SpecialMeshes, neon and glass.
UnionOperations (Roblox's boolean-carved parts) are approximated by their bounding box unless skip_unions is set;
decals and surface textures are ignored. Output is already in Blender space (x, -z, y), in studs, with the
model's base centred on the origin and resting on z = 0.
"""
import io
import json
import math
import os
import sys

import numpy as np
from PIL import Image

from . import fetch, rbxm
from .mesh import parse_mesh

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "assets", "models")
NEON, GLASS = 288, 1568
BRICK = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "brickcolors.json")))

_BOX_V = np.array([[x, y, z] for x in (-0.5, 0.5) for y in (-0.5, 0.5) for z in (-0.5, 0.5)])
_BOX_F = np.array([[0, 1, 3], [0, 3, 2], [4, 6, 7], [4, 7, 5], [0, 4, 5], [0, 5, 1], [2, 3, 7], [2, 7, 6], [0, 2, 6], [0, 6, 4], [1, 5, 7], [1, 7, 3]])
# wedge: full base, vertical back face at +Z, slope facing -Z
_WEDGE_V = np.array([[-0.5, -0.5, -0.5], [0.5, -0.5, -0.5], [-0.5, -0.5, 0.5], [0.5, -0.5, 0.5], [-0.5, 0.5, 0.5], [0.5, 0.5, 0.5]])
_WEDGE_F = np.array([[0, 1, 3], [0, 3, 2], [2, 3, 5], [2, 5, 4], [0, 4, 5], [0, 5, 1], [0, 2, 4], [1, 5, 3]])
_CORNER_V = np.array([[-0.5, -0.5, -0.5], [0.5, -0.5, -0.5], [-0.5, -0.5, 0.5], [0.5, -0.5, 0.5], [0.5, 0.5, -0.5]])
_CORNER_F = np.array([[0, 1, 3], [0, 3, 2], [0, 4, 1], [1, 4, 3], [3, 4, 2], [2, 4, 0]])


def _cyl(n=20):
    v, f = [], []
    for i in range(n):
        a = 2 * math.pi * i / n
        v += [[-0.5, 0.5 * math.cos(a), 0.5 * math.sin(a)], [0.5, 0.5 * math.cos(a), 0.5 * math.sin(a)]]
    v += [[-0.5, 0, 0], [0.5, 0, 0]]
    for i in range(n):
        a, b, c, d = 2 * i, 2 * i + 1, 2 * ((i + 1) % n), 2 * ((i + 1) % n) + 1
        f += [[a, c, d], [a, d, b], [2 * n, c, a], [2 * n + 1, b, d]]
    return np.array(v), np.array(f)


def _ball(n=12):
    v, f = [], []
    for i in range(n + 1):
        th = math.pi * i / n
        for j in range(2 * n):
            ph = math.pi * j / n
            v.append([0.5 * math.sin(th) * math.cos(ph), 0.5 * math.cos(th), 0.5 * math.sin(th) * math.sin(ph)])
    for i in range(n):
        for j in range(2 * n):
            a, b = i * 2 * n + j, i * 2 * n + (j + 1) % (2 * n)
            c, d = a + 2 * n, b + 2 * n
            f += [[a, b, d], [a, d, c]]
    return np.array(v), np.array(f)


_CYL, _BALL = _cyl(), _ball()


class Builder:
    def __init__(self):
        self.groups = {k: dict(v=[], f=[], c=[], n=0) for k in ("solid", "glass", "neon")}
        self.textured = []                 # dict(v, f, uv, tex_id, color)
        self.stats = dict(parts=0, wedges=0, meshes=0, unions=0, skipped=0, mesh_fail=0)

    def add(self, verts, faces, color, group="solid"):
        faces = np.asarray(faces).reshape(-1, 3)
        if len(faces) == 0 or len(verts) == 0:
            return
        g = self.groups[group]
        g["v"].append(verts)
        g["f"].append(faces + g["n"])
        g["c"].append(np.tile(np.array(color, dtype=np.float32), (len(faces), 1)))
        g["n"] += len(verts)


def _xf(v, size, cf, scale=(1, 1, 1), offset=(0, 0, 0)):
    pos, rot = cf
    local = v * np.array(size) * np.array(scale) + np.array(offset)
    return local @ np.array(rot).reshape(3, 3).T + np.array(pos)


def _mesh_geo(ref):
    m = parse_mesh(fetch.fetch(ref))
    return np.array(m["verts"], dtype=np.float64), np.array(m["faces"], dtype=np.int64), np.array(m["uvs"], dtype=np.float64)


def _walk(inst, B, skip_unions):
    for x in inst.children:
        cls, p = x.class_name, x.props
        size = p.get("size") or p.get("Size")
        cf = p.get("CFrame")
        if cls in ("Part", "WedgePart", "CornerWedgePart", "TrussPart", "MeshPart", "UnionOperation", "Seat", "SpawnLocation", "VehicleSeat") and size and cf:
            tr = p.get("Transparency", 0.0) or 0.0
            color = p.get("Color3uint8") or p.get("Color")
            if color is None:                       # older models only store a BrickColor code
                rgb = BRICK.get(str(p.get("BrickColor", 194)), [163, 162, 165])
                color = (rgb[0] / 255.0, rgb[1] / 255.0, rgb[2] / 255.0)
            mat = p.get("Material", 256)
            group = "neon" if mat == NEON else ("glass" if (tr > 0.15 or mat == GLASS) else "solid")
            if tr >= 0.98:
                B.stats["skipped"] += 1
            elif cls == "MeshPart":
                try:
                    v, f, uv = _mesh_geo(p.get("MeshId") or p.get("MeshID"))
                    init = p.get("InitialSize") or size
                    sc = [s / i if i else 1.0 for s, i in zip(size, init)]
                    w = _xf(v, (1, 1, 1), cf, sc)
                    tex = p.get("TextureID") or p.get("TextureId")
                    if tex and fetch.asset_id(tex):
                        if len(f):
                            B.textured.append(dict(v=w, f=f.reshape(-1, 3), uv=uv, tex=fetch.asset_id(tex), color=color))
                    else:
                        B.add(w, f, color, group)
                    B.stats["meshes"] += 1
                except Exception:
                    B.stats["mesh_fail"] += 1
            elif cls == "UnionOperation":
                B.stats["unions"] += 1
                if not skip_unions:
                    B.add(_xf(_BOX_V, size, cf), _BOX_F, color, group)
            else:
                sm = next((c for c in x.children if c.class_name in ("SpecialMesh", "BlockMesh", "CylinderMesh")), None)
                done = False
                if sm is not None:
                    sc, off = sm.props.get("Scale", (1, 1, 1)), sm.props.get("Offset", (0, 0, 0))
                    mt = sm.props.get("MeshType", 6 if sm.class_name == "BlockMesh" else 4)
                    try:
                        if sm.class_name == "SpecialMesh" and mt == 5 and sm.props.get("MeshId"):
                            v, f, uv = _mesh_geo(sm.props["MeshId"])
                            w = _xf(v, (1, 1, 1), cf, sc, off)
                            tex = sm.props.get("TextureId")
                            vc = sm.props.get("VertexColor", (1, 1, 1))
                            if tex and fetch.asset_id(tex):
                                B.textured.append(dict(v=w, f=f, uv=uv, tex=fetch.asset_id(tex), color=vc))
                            else:
                                B.add(w, f, color, group)
                            B.stats["meshes"] += 1
                            done = True
                        elif mt in (3, 4, 6, 2):
                            base = {3: _BALL, 4: _CYL, 6: (_BOX_V, _BOX_F), 2: (_WEDGE_V, _WEDGE_F)}[mt]
                            B.add(_xf(base[0], size, cf, sc, off), base[1], color, group)
                            done = True
                    except Exception:
                        B.stats["mesh_fail"] += 1
                        done = True
                if not done:
                    if cls == "WedgePart":
                        B.add(_xf(_WEDGE_V, size, cf), _WEDGE_F, color, group); B.stats["wedges"] += 1
                    elif cls == "CornerWedgePart":
                        B.add(_xf(_CORNER_V, size, cf), _CORNER_F, color, group); B.stats["wedges"] += 1
                    else:
                        shape = p.get("shape", 1)
                        if shape == 0:
                            d = min(size)
                            B.add(_xf(_BALL[0], (d, d, d), cf), _BALL[1], color, group)
                        elif shape == 2:
                            d = min(size[1], size[2])
                            B.add(_xf(_CYL[0], (size[0], d, d), cf), _CYL[1], color, group)
                        else:
                            B.add(_xf(_BOX_V, size, cf), _BOX_F, color, group)
                        B.stats["parts"] += 1
        _walk(x, B, skip_unions)


def convert(asset, skip_unions=False, drop_big_flat=True):
    """Returns the output folder. drop_big_flat removes a baseplate-like slab (very wide, thin, at the bottom)."""
    aid = fetch.asset_id(asset)
    out = os.path.join(OUT, str(aid))
    os.makedirs(out, exist_ok=True)
    roots = rbxm.load(fetch.fetch(aid))
    B = Builder()
    holder = rbxm.Instance("root")
    holder.children = roots
    _walk(holder, B, skip_unions)
    allv = [v for g in B.groups.values() for v in g["v"]] + [t["v"] for t in B.textured]
    if not allv:
        raise ValueError("model %s has no geometry I can read" % aid)
    cat = np.concatenate(allv)
    lo, hi = cat.min(0), cat.max(0)
    centre = np.array([(lo[0] + hi[0]) / 2, lo[1], (lo[2] + hi[2]) / 2])

    def to_blender(v):
        w = v - centre
        return np.stack([w[:, 0], -w[:, 2], w[:, 1]], axis=1).astype(np.float32)

    data = {}
    for name, g in B.groups.items():
        if g["v"]:
            data[name + "_v"] = to_blender(np.concatenate(g["v"]))
            data[name + "_f"] = np.concatenate(g["f"]).astype(np.int32)
            data[name + "_c"] = np.concatenate(g["c"]).astype(np.float32)
    tex_meta = []
    for i, t in enumerate(B.textured):
        try:
            img = Image.open(io.BytesIO(fetch.fetch(t["tex"]))).convert("RGBA")
            img.save(os.path.join(out, "tex_%d.png" % t["tex"]))
        except Exception:
            B.stats["mesh_fail"] += 1
            continue
        data["t%d_v" % i] = to_blender(t["v"])
        data["t%d_f" % i] = t["f"].astype(np.int32)
        data["t%d_uv" % i] = t["uv"].astype(np.float32)
        tex_meta.append(dict(index=i, tex="tex_%d.png" % t["tex"], color=[float(c) for c in t["color"]]))
    np.savez_compressed(os.path.join(out, "model.npz"), **data)
    size = (hi - lo)
    meta = dict(id=aid, name=getattr(roots[0], "name", str(aid)) if roots else str(aid), size_studs=[float(size[0]), float(size[2]), float(size[1])],
                textured=tex_meta, stats=B.stats)
    json.dump(meta, open(os.path.join(out, "model.json"), "w"), indent=1)
    return out, meta


if __name__ == "__main__":
    for a in sys.argv[1:]:
        out, meta = convert(a)
        s = meta["stats"]
        print("%s  %-28s  %.0f x %.0f x %.0f studs (w,d,h) | parts %d wedges %d meshes %d unions(boxed) %d failed %d" % (
            meta["id"], str(meta["name"])[:28].encode("ascii", "replace").decode(), *meta["size_studs"], s["parts"], s["wedges"], s["meshes"], s["unions"], s["mesh_fail"]))
