#!/usr/bin/env python3
"""Build the R15 Prashna avatar in assets/avatars_classic/prashna_r15/.

    .venv/bin/python tools/r15_build.py

Steps (all automatic):
  1. r15_face.py  -> enhanced soft-glam face decal (WORK/face_r15.png + asset face.png)
  2. r15_hair.py  -> procedural layered hair mesh (WORK/hair.json) + strand texture (acc_prashna_hair.png)
  3. decode the cached Roblox R15 body-bundle meshes (first run only; needs DracoPy)
  4. write limb_*.png clothing/skin textures, limb_head.png (skin + face), and avatar.json
"""
import sys, os, json, math, glob, runpy, io
import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORK = os.environ.get("R15_WORK", os.path.expanduser("~/r15work"))
OUT = os.path.join(ROOT, "assets", "avatars_r15", "prashna_r15")
os.makedirs(WORK, exist_ok=True)
os.makedirs(OUT, exist_ok=True)
TOOLS = os.path.dirname(os.path.abspath(__file__))

for lib in ("/home/sahil/r15libs", os.path.expanduser("~/r15libs")):
    if os.path.isdir(lib) and lib not in sys.path:
        sys.path.insert(0, lib)

PARTS = ["LowerTorso", "UpperTorso", "Head",
         "LeftUpperArm", "LeftLowerArm", "LeftHand", "RightUpperArm", "RightLowerArm", "RightHand",
         "LeftUpperLeg", "LeftLowerLeg", "LeftFoot", "RightUpperLeg", "RightLowerLeg", "RightFoot"]

PARENTS = {
    "LowerTorso": None,
    "UpperTorso": "LowerTorso",
    "Head": "UpperTorso",
    "LeftUpperArm": "UpperTorso", "LeftLowerArm": "LeftUpperArm", "LeftHand": "LeftLowerArm",
    "RightUpperArm": "UpperTorso", "RightLowerArm": "RightUpperArm", "RightHand": "RightLowerArm",
    "LeftUpperLeg": "LowerTorso", "LeftLowerLeg": "LeftUpperLeg", "LeftFoot": "LeftLowerLeg",
    "RightUpperLeg": "LowerTorso", "RightLowerLeg": "RightUpperLeg", "RightFoot": "RightLowerLeg",
}
JOINT = {
    "UpperTorso": ("LowerTorso", "WaistRigAttachment"),
    "Head": ("UpperTorso", "NeckRigAttachment"),
    "LeftUpperArm": ("UpperTorso", "LeftShoulderRigAttachment"),
    "LeftLowerArm": ("LeftUpperArm", "LeftElbowRigAttachment"),
    "LeftHand": ("LeftLowerArm", "LeftWristRigAttachment"),
    "RightUpperArm": ("UpperTorso", "RightShoulderRigAttachment"),
    "RightLowerArm": ("RightUpperArm", "RightElbowRigAttachment"),
    "RightHand": ("RightLowerArm", "RightWristRigAttachment"),
    "LeftUpperLeg": ("LowerTorso", "LeftHipRigAttachment"),
    "LeftLowerLeg": ("LeftUpperLeg", "LeftKneeRigAttachment"),
    "LeftFoot": ("LeftLowerLeg", "LeftAnkleRigAttachment"),
    "RightUpperLeg": ("LowerTorso", "RightHipRigAttachment"),
    "RightLowerLeg": ("RightUpperLeg", "RightKneeRigAttachment"),
    "RightFoot": ("RightLowerLeg", "RightAnkleRigAttachment"),
}
BUNDLES = {
    "Torso": 108514592331234,
    "LeftArm": 129396088113916,
    "RightArm": 75262856577091,
    "LeftLeg": 98105769614920,
    "RightLeg": 140317411468965,
}
HEAD_BUNDLE = 78909281919272

# Slim leg silhouette: scale local X/Z about each part's centreline (height untouched),
# and pull the leg centres/pivots toward the midline by the matching X factor.
LEG_SCALE = {
    "LeftUpperLeg": (0.78, 0.85), "RightUpperLeg": (0.78, 0.85),
    "LeftLowerLeg": (0.78, 0.85), "RightLowerLeg": (0.78, 0.85),
    "LeftFoot": (0.88, 0.92), "RightFoot": (0.88, 0.92),
}
# Ankle pivots follow the scaled lower-leg centreline so the chain stays aligned.
LEG_PIVOT_X = {
    "LeftUpperLeg": 0.78, "RightUpperLeg": 0.78,
    "LeftLowerLeg": 0.78, "RightLowerLeg": 0.78,
    "LeftFoot": 0.78, "RightFoot": 0.78,
}


# ---------------------------------------------------------------------------
# 1. run face + hair generators if their outputs are missing
# ---------------------------------------------------------------------------
def _run(name):
    runpy.run_path(os.path.join(TOOLS, name), run_name="__main__")

if os.environ.get("R15_REBUILD_ALL") == "1" or not os.path.exists(os.path.join(WORK, "face_r15.png")):
    _run("r15_face.py")
if os.environ.get("R15_REBUILD_ALL") == "1" or not os.path.exists(os.path.join(WORK, "hair.json")) or \
        not os.path.exists(os.path.join(OUT, "acc_prashna_hair.png")):
    _run("r15_hair.py")


# ---------------------------------------------------------------------------
# 2. decode the R15 body-bundle meshes if not already in WORK
# ---------------------------------------------------------------------------
def decode_bundles():
    import DracoPy
    sys.path.insert(0, ROOT)
    from rbx import rbxm, fetch

    def decode_one(name, mesh_id, tex_id, cframe, size, attachments):
        data = fetch.fetch(mesh_id)
        idx = data.find(b"DRACO")
        if idx < 0:
            raise RuntimeError("mesh %s has no DRACO stream" % mesh_id)
        m = DracoPy.decode(data[idx:])
        return dict(mesh_id=mesh_id, tex_id=tex_id, cframe=cframe, size=size,
                    attachments={k: [list(v[0]), v[1]] for k, v in attachments.items()},
                    points=np.array(m.points).tolist(), faces=np.array(m.faces).tolist(),
                    tex_coord=np.array(m.tex_coord).tolist())

    for bname, aid in BUNDLES.items():
        root = rbxm.load(fetch.fetch(aid))[0]
        for c in root.children:
            if c.class_name != "MeshPart":
                continue
            atts = {ch.name: ch.props["CFrame"] for ch in c.children
                    if "Attachment" in ch.class_name and "CFrame" in ch.props}
            d = decode_one(c.name, int(c.props["MeshId"].split("//")[-1]), int(c.props["TextureID"].split("//")[-1]),
                           c.props["CFrame"], list(c.props["size"]), atts)
            json.dump(d, open(os.path.join(WORK, "mesh_%s.json" % c.name), "w"))
    # head (SpecialMesh bundle; we only need its metadata here)
    hr = rbxm.load(fetch.fetch(HEAD_BUNDLE))[0]
    head_meta = dict(mesh_id=int(hr.props["MeshId"].split("//")[-1]), tex_id=int(hr.props["TextureId"].split("//")[-1]),
                     cframe=None, size=[1.2, 1.2, 1.2], attachments={})
    json.dump(head_meta, open(os.path.join(WORK, "mesh_Head.json"), "w"))

if any(not os.path.exists(os.path.join(WORK, "mesh_%s.json" % n)) for n in PARTS):
    print("decoding R15 body bundle meshes ...")
    decode_bundles()

meshes = {n: json.load(open(os.path.join(WORK, "mesh_%s.json" % n))) for n in PARTS}


def find_head_mesh():
    pats = ["/mnt/c/Users/*/AppData/Local/Roblox/Versions/*/content/avatar/heads/head.mesh",
            os.path.expanduser("~/.var/app/com.roblox.RobloxStudio/**/head.mesh")]
    for p in pats:
        hits = sorted(glob.glob(p, recursive=True))
        if hits:
            return hits[0]
    raise FileNotFoundError("Roblox R15 head.mesh not found (install Roblox Studio)")

HEAD_MESH = find_head_mesh()

# --- world positions (Roblox studs, model space) ---
pos = {}
for n in PARTS:
    if n == "Head":
        continue
    pos[n] = np.array(meshes[n]["cframe"][0], dtype=float)
up = pos["UpperTorso"]
neck = np.array(meshes["UpperTorso"]["attachments"]["NeckRigAttachment"][0])
# the bundle's head NeckRigAttachment sits at (0, -0.660, -0.006) from the head centre
pos["Head"] = up + neck + np.array([0.0, 0.6601257, 0.0061354])

# --- textures ---
SKIN = (214, 164, 127)     # #D6A47F warm tan
DRESS = (26, 26, 32)       # #1A1A20
DOTS = (235, 232, 225)
SHOES = (242, 240, 235)    # #F2F0EB

def save_rgba(name, arr):
    Image.fromarray(arr, "RGBA").save(os.path.join(OUT, name))

save_rgba("limb_skin.png", np.dstack([np.full((1024, 1024, 3), SKIN, dtype=np.uint8), np.full((1024, 1024), 255, np.uint8)]))

# dress: black + white polka dots on a staggered UV lattice
H = W = 1024
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32) / 1024.0
spacing, rad = 0.040, 0.0053
row = np.round(yy / (spacing * 0.866)).astype(int)
xshift = (row % 2) * spacing * 0.5
dx = ((xx - xshift + 0.5 * spacing) % spacing) - 0.5 * spacing
dy = ((yy + 0.5 * spacing * 0.866) % (spacing * 0.866)) - 0.5 * spacing * 0.866
mask = (dx * dx + dy * dy) < rad * rad
arr = np.zeros((H, W, 4), dtype=np.uint8)
arr[..., :3] = DRESS
arr[mask, :3] = DOTS
arr[..., 3] = 255
save_rgba("limb_dress.png", arr)

# --- V-neck cutout: reveal skin in a V on the front upper chest / neck of the dress ---
def paint_v_neck(dress_arr):
    m = meshes["UpperTorso"]
    VW = np.array(m["points"], dtype=float) + (pos["UpperTorso"] - pos["LowerTorso"])
    FF = np.array(m["faces"], dtype=int)
    TT = np.array(m["tex_coord"], dtype=float)
    UVT = np.stack([TT[:, 0], 1.0 - TT[:, 1]], axis=1)
    out = dress_arr.astype(np.float32).copy()
    for tri in FF:
        wp, uv = VW[tri], UVT[tri]
        if wp[:, 1].max() < 1.30 or wp[:, 2].min() > 0.12:
            continue
        x0 = max(0, int(math.floor(uv[:, 0].min() * W)) - 1)
        x1 = min(W, int(math.ceil(uv[:, 0].max() * W)) + 1)
        y0 = max(0, int(math.floor(uv[:, 1].min() * H)) - 1)
        y1 = min(H, int(math.ceil(uv[:, 1].max() * H)) + 1)
        if x1 <= x0 or y1 <= y0:
            continue
        gx, gy = np.meshgrid((np.arange(x0, x1) + 0.5) / W, (np.arange(y0, y1) + 0.5) / H)
        # barycentric coordinates in UV space
        d = (uv[1, 1] - uv[2, 1]) * (uv[0, 0] - uv[2, 0]) + (uv[2, 0] - uv[1, 0]) * (uv[0, 1] - uv[2, 1])
        if abs(d) < 1e-12:
            continue
        l0 = ((uv[1, 1] - uv[2, 1]) * (gx - uv[2, 0]) + (uv[2, 0] - uv[1, 0]) * (gy - uv[2, 1])) / d
        l1 = ((uv[2, 1] - uv[0, 1]) * (gx - uv[2, 0]) + (uv[0, 0] - uv[2, 0]) * (gy - uv[2, 1])) / d
        l2 = 1.0 - l0 - l1
        inside = (l0 >= -0.025) & (l1 >= -0.025) & (l2 >= -0.025)
        if not inside.any():
            continue
        px = l0 * wp[0, 0] + l1 * wp[1, 0] + l2 * wp[2, 0]
        py = l0 * wp[0, 1] + l1 * wp[1, 1] + l2 * wp[2, 1]
        pz = l0 * wp[0, 2] + l1 * wp[1, 2] + l2 * wp[2, 2]
        ax = np.abs(px)
        d1 = py - 1.41                      # bottom point of the V
        d2 = 0.23 - ax                      # max opening either side of the neck
        d3 = 1.15 * (py - 1.41) - ax        # the diagonal V edges
        d4 = 0.075 - pz                     # front-facing chest/neck only
        edge = 0.006
        def ss(v):
            t = np.clip(v / edge, 0.0, 1.0)
            return t * t * (3.0 - 2.0 * t)
        a = ss(d1) * ss(d2) * ss(d3) * ss(d4) * inside
        sub = out[y0:y1, x0:x1, :3]
        sub[:] = sub * (1.0 - a[..., None]) + np.array(SKIN, dtype=np.float32) * a[..., None]
    return np.clip(out, 0, 255).astype(np.uint8)

arr = paint_v_neck(arr)
save_rgba("limb_dress.png", arr)

save_rgba("limb_shoes.png", np.dstack([np.full((512, 512, 3), SHOES, dtype=np.uint8), np.full((512, 512), 255, np.uint8)]))

# head: skin + the 1024 enhanced face decal (alpha-cleaned so the flat skin stays clean)
head = Image.new("RGBA", (1024, 1024), SKIN + (255,))
face = Image.open(os.path.join(WORK, "face_r15.png")).convert("RGBA")
fa = np.array(face).astype(np.float32)
t = np.clip((fa[..., 3] - 2.0) / 8.0, 0, 1)
fa[..., 3] *= t
face = Image.fromarray(np.clip(fa, 0, 255).astype(np.uint8), "RGBA")
head.alpha_composite(face, (0, 0))
head.save(os.path.join(OUT, "limb_head.png"))

# --- build the 15 R15 parts ---
sys.path.insert(0, ROOT)
from rbx.mesh import parse_mesh

parts = {}
for name in PARTS:
    m = meshes[name]
    F = np.array(m["faces"], dtype=int)
    if name == "Head":
        hm = parse_mesh(open(HEAD_MESH, "rb").read())
        P0 = np.array(hm["verts"], dtype=float)
        F = np.array(hm["faces"], dtype=int)
        # planar front projection identical to the R6 head face UVs
        u = 0.5 - P0[:, 0] / 1.185
        v = 0.5 - P0[:, 1] / 1.2
        back = P0[:, 2] > 0.02
        u[back] = 0.02
        v[back] = 0.02
        uv = np.stack([u, v], axis=1)
        P = P0 * np.array([1.0, 0.95, 0.99])   # wider, slightly shorter head (less stretched face)
    else:
        P = np.array(m["points"], dtype=float)
        T = np.array(m["tex_coord"], dtype=float)
        uv = np.stack([T[:, 0], 1.0 - T[:, 1]], axis=1)  # draco v bottom-up -> TSE top-down
        if name in LEG_SCALE:
            sx, sz = LEG_SCALE[name]
            P[:, 0] *= sx
            P[:, 2] *= sz

    N = np.zeros_like(P)
    fn = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
    for k in range(3):
        np.add.at(N, F[:, k], fn)
    ln = np.linalg.norm(N, axis=1, keepdims=True); ln[ln == 0] = 1.0
    N = N / ln

    parent = PARENTS[name]
    root_pos = pos["LowerTorso"]
    # TSE R15 avatar.json stores GLOBAL rest positions relative to the root part centre
    center = pos[name] - root_pos
    if name in LEG_SCALE:
        center = center * np.array([LEG_SCALE[name][0], 1.0, 1.0])
    if parent is None:
        pivot = np.zeros(3)
    else:
        pname, att = JOINT[name]
        joint_world = pos[parent] + np.array(meshes[parent]["attachments"][att][0], dtype=float)
        pivot = joint_world - root_pos
        if name in LEG_PIVOT_X:
            pivot = pivot * np.array([LEG_PIVOT_X[name], 1.0, 1.0])

    if name == "Head":
        tex = "limb_head.png"
    elif name in ("UpperTorso", "LowerTorso", "LeftUpperLeg", "LeftLowerLeg", "RightUpperLeg", "RightLowerLeg"):
        tex = "limb_dress.png"
    elif name in ("LeftFoot", "RightFoot"):
        tex = "limb_shoes.png"
    else:
        tex = "limb_skin.png"

    parts[name] = dict(
        center=[round(float(x), 5) for x in center],
        pivot=[round(float(x), 5) for x in pivot],
        parent=parent, texture=tex,
        verts=[[round(float(x), 5) for x in p] for p in P],
        normals=[[round(float(x), 4) for x in n] for n in N],
        uvs=[[round(float(x), 5) for x in t] for t in uv],
        faces=[[int(i) for i in f] for f in F],
    )
    print("%-14s verts=%4d faces=%4d tex=%s" % (name, len(P), len(F), tex))

# --- hair accessory(ies) from r15_hair.py (main clump layers + separate matte inner core) ---
_hd = json.load(open(os.path.join(WORK, "hair.json")))
acc = _hd if isinstance(_hd, list) else [_hd]
old_acc = os.path.join(OUT, "acc_10154313766.png")
if os.path.exists(old_acc):
    os.remove(old_acc)

avatar = dict(name="prashna_r15", rig="R15", root_part="LowerTorso", height=1.08, parts=parts, accessories=acc)
with open(os.path.join(OUT, "avatar.json"), "w") as f:
    json.dump(avatar, f)
print("written", OUT)
