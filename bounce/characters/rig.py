"""Reusable R6 / R15 rigs + attachment points, and the R6 avatar builder.

Base geometry is committed under assets/characters/rigs/ (extracted once from
the engine's built avatars), so building characters never needs Roblox, r15libs
or any old work folder.

Attachment coordinates are Roblox studs, local to their part's centre
(-z is forward, +y up), same convention as build_avatar.ATTACH.

CLI:  python -m bounce.characters.rig --check         (attachment self-checks)
      python -m bounce.characters.rig --sheet info
"""
import copy
import json
import os

import numpy as np

from . import clothing

ROOT = clothing.ROOT
RIGS_DIR = os.path.join(ROOT, "assets", "characters", "rigs")

# R6 joint layout (part centres and pivots relative to the torso centre, studs)
R6_LAYOUT = {
    "Torso":     dict(mesh="torso",    center=(0, 0, 0),     pivot=(0, 0, 0),     parent=None),
    "Head":      dict(mesh=None,       center=(0, 1.5, 0),   pivot=(0, 1, 0),     parent="Torso"),
    "Left Arm":  dict(mesh="leftarm",  center=(-1.5, 0, 0),  pivot=(-1, 0.5, 0),  parent="Torso"),
    "Right Arm": dict(mesh="rightarm", center=(1.5, 0, 0),   pivot=(1, 0.5, 0),   parent="Torso"),
    "Left Leg":  dict(mesh="leftleg",  center=(-0.5, -2, 0), pivot=(-0.5, -1, 0), parent="Torso"),
    "Right Leg": dict(mesh="rightleg", center=(0.5, -2, 0),  pivot=(0.5, -1, 0),  parent="Torso"),
}
R6_PARTS = tuple(R6_LAYOUT)

# R6 attachment points: name -> (part, local position in studs)
R6_ATTACHMENTS = {
    "HatAttachment": ("Head", (0, 0.6, 0)),
    "HairAttachment": ("Head", (0, 0.6, 0)),
    "FaceFrontAttachment": ("Head", (0, 0, -0.6)),
    "FaceCenterAttachment": ("Head", (0, 0, 0)),
    "NeckAttachment": ("Torso", (0, 1, 0)),
    "BodyFrontAttachment": ("Torso", (0, 0, -0.5)),
    "BodyBackAttachment": ("Torso", (0, 0, 0.5)),
    "LeftCollarAttachment": ("Torso", (-1, 1, 0)),
    "RightCollarAttachment": ("Torso", (1, 1, 0)),
    "WaistFrontAttachment": ("Torso", (0, -1, -0.5)),
    "WaistCenterAttachment": ("Torso", (0, -1, 0)),
    "WaistBackAttachment": ("Torso", (0, -1, 0.5)),
    "LeftShoulderAttachment": ("Left Arm", (0, 1, 0)),
    "RightShoulderAttachment": ("Right Arm", (0, 1, 0)),
    "LeftWristAttachment": ("Left Arm", (0, -0.55, 0)),
    "RightWristAttachment": ("Right Arm", (0, -0.55, 0)),
    "LeftGripAttachment": ("Left Arm", (0, -1, 0)),
    "RightGripAttachment": ("Right Arm", (0, -1, 0)),
    "LeftFootAttachment": ("Left Leg", (0, -1, 0)),
    "RightFootAttachment": ("Right Leg", (0, -1, 0)),
}

R15_PARTS = (
    "LowerTorso", "UpperTorso", "Head",
    "LeftUpperArm", "LeftLowerArm", "LeftHand",
    "RightUpperArm", "RightLowerArm", "RightHand",
    "LeftUpperLeg", "LeftLowerLeg", "LeftFoot",
    "RightUpperLeg", "RightLowerLeg", "RightFoot",
)

_BASES = {}


def load_base(rig="R6"):
    """Committed base rig JSON (parts with verts/normals/uvs/faces/center/pivot/parent)."""
    rig = rig.upper()
    if rig not in _BASES:
        path = os.path.join(RIGS_DIR, rig.lower() + "_base.json")
        _BASES[rig] = json.load(open(path))
    return copy.deepcopy(_BASES[rig])


def _part_bbox(rig_data, pname):
    p = rig_data["parts"][pname]
    V = np.asarray(p["verts"], dtype=np.float64) + np.asarray(p["center"], dtype=np.float64)
    return V.min(0), V.max(0)


def r15_attachments(rig_data=None):
    """Attachment table for an R15 rig, derived from its geometry (studs, world space).

    Returns {name: {"part": part, "position": [x,y,z] world, "local": [x,y,z] part-local}}.
    R15 part-local coordinates are relative to the part centre here, like R6.
    """
    rig_data = rig_data or load_base("R15")
    P = rig_data["parts"]

    def bb(n):
        return _part_bbox(rig_data, n)

    def top(n):
        lo, hi = bb(n)
        return [float((lo[0] + hi[0]) * 0.5), float(hi[1]), float((lo[2] + hi[2]) * 0.5)]

    def bot(n):
        lo, hi = bb(n)
        return [float((lo[0] + hi[0]) * 0.5), float(lo[1]), float((lo[2] + hi[2]) * 0.5)]

    def front(n, y=None):
        lo, hi = bb(n)
        return [float((lo[0] + hi[0]) * 0.5), float((lo[1] + hi[1]) * 0.5 if y is None else y), float(lo[2])]

    def back(n, y=None):
        lo, hi = bb(n)
        return [float((lo[0] + hi[0]) * 0.5), float((lo[1] + hi[1]) * 0.5 if y is None else y), float(hi[2])]

    def side(n, sign, y_frac, z=0.0):
        lo, hi = bb(n)
        x = (hi[0] if sign > 0 else lo[0]) * 0.85
        return [float(x), float(lo[1] + (hi[1] - lo[1]) * y_frac), float(z)]

    raw = {
        "HatAttachment": ("Head", top("Head")),
        "HairAttachment": ("Head", top("Head")),
        "FaceFrontAttachment": ("Head", front("Head")),
        "FaceCenterAttachment": ("Head", [0.0, float(P["Head"]["center"][1]), float(P["Head"]["center"][2])]),
        "NeckAttachment": ("UpperTorso", top("UpperTorso")),
        "BodyFrontAttachment": ("UpperTorso", front("UpperTorso")),
        "BodyBackAttachment": ("UpperTorso", back("UpperTorso")),
        "LeftCollarAttachment": ("UpperTorso", side("UpperTorso", -1, 1.0, 0.0)),
        "RightCollarAttachment": ("UpperTorso", side("UpperTorso", 1, 1.0, 0.0)),
        "WaistFrontAttachment": ("LowerTorso", front("LowerTorso")),
        "WaistCenterAttachment": ("LowerTorso", [0.0, float(P["LowerTorso"]["center"][1]), float(P["LowerTorso"]["center"][2])]),
        "WaistBackAttachment": ("LowerTorso", back("LowerTorso")),
        "LeftShoulderAttachment": ("LeftUpperArm", top("LeftUpperArm")),
        "RightShoulderAttachment": ("RightUpperArm", top("RightUpperArm")),
        "LeftWristAttachment": ("LeftHand", [float(P["LeftHand"]["center"][0]), float(P["LeftHand"]["pivot"][1]), float(P["LeftHand"]["center"][2])]),
        "RightWristAttachment": ("RightHand", [float(P["RightHand"]["center"][0]), float(P["RightHand"]["pivot"][1]), float(P["RightHand"]["center"][2])]),
        "LeftGripAttachment": ("LeftHand", bot("LeftHand")),
        "RightGripAttachment": ("RightHand", bot("RightHand")),
        "LeftFootAttachment": ("LeftFoot", bot("LeftFoot")),
        "RightFootAttachment": ("RightFoot", bot("RightFoot")),
    }
    out = {}
    for name, (part, world) in raw.items():
        c = np.asarray(P[part]["center"], dtype=np.float64)
        world = [round(float(v), 5) for v in world]
        out[name] = dict(part=part, position=world, local=[round(float(w - cc), 5) for w, cc in zip(world, c)])
    return out


def attachments_for(rig="R6", rig_data=None):
    if rig.upper() == "R6":
        return {n: dict(part=p, local=[float(v) for v in pos]) for n, (p, pos) in R6_ATTACHMENTS.items()}
    return r15_attachments(rig_data)


# --------------------------------------------------------------------------- R6 builder
def r6_avatar_dict(spec, body_pbr=False, accessories=None):
    """Build the R6 avatar.json dict from a character spec (no file IO)."""
    base = load_base("R6")
    skin = spec.get("skin", "#E0AC86")
    skin_rgb = list(clothing.M.hex_rgb(skin))
    parts = {}
    for pname, lay in R6_LAYOUT.items():
        src = base["parts"][pname]
        p = dict(verts=src["verts"], normals=src["normals"], uvs=src["uvs"], faces=src["faces"],
                 center=list(lay["center"]), pivot=list(lay["pivot"]), parent=lay["parent"])
        if pname == "Head":
            p["texture"] = spec.get("face", "face.png")
            p["color"] = [round(c, 5) for c in skin_rgb]
        else:
            p["texture"] = "body.png"
        parts[pname] = p
    d = dict(name=spec.get("name", "character"), rig="R6", rig_type="R6",
             height=float(spec.get("height", 1.0)), skin=skin, parts=parts,
             accessories=list(accessories or []),
             attachments=attachments_for("R6"),
             root_part="Torso")
    if body_pbr:
        d["body_pbr"] = dict(albedo="body_albedo.png", normal="body_normal.png",
                             rough="body_rough.png", ao="body_ao.png",
                             preset=spec.get("shirt", {}).get("fabric", "cotton") if isinstance(spec.get("shirt"), dict) else "cotton")
    return d


def build_r6(spec, out_dir, bake=True):
    """Build a complete R6 avatar folder: maps + face.png + avatar.json. Returns avatar dir."""
    os.makedirs(out_dir, exist_ok=True)
    skin = spec.get("skin", "#E0AC86")
    # face decal: keep a supplied face image or draw a simple clean neutral face
    face_src = resolve_face(spec.get("face"))
    face_dst = os.path.join(out_dir, "face.png")
    if face_src and os.path.abspath(face_src) != os.path.abspath(face_dst):
        from PIL import Image
        Image.open(face_src).convert("RGBA").save(face_dst)
    elif not os.path.exists(face_dst):
        _default_face(face_dst, skin)
    body_pbr = False
    if bake:
        paths = clothing.bake_r6_outfit(spec, out_dir, scale=2)
        body_pbr = all(os.path.exists(p) for p in paths.values())
    from . import accessories as ACC
    accs = ACC.build_accessories(spec, out_dir, rig="R6")
    d = r6_avatar_dict(dict(spec, face="face.png"), body_pbr=body_pbr, accessories=accs)
    json.dump(d, open(os.path.join(out_dir, "avatar.json"), "w"), separators=(",", ":"))
    return out_dir


FACES_DIR = os.path.join(ROOT, "assets", "generated", "faces")
DEFAULT_FACE = os.path.join(FACES_DIR, "neutral.png")


def resolve_face(face):
    """Spec 'face' -> existing image path: absolute/relative path, a name in assets/generated/faces, or None."""
    if not face or not isinstance(face, str):
        return None
    for cand in (face, face if face.lower().endswith(".png") else face + ".png",
                 os.path.join(FACES_DIR, os.path.basename(face)),
                 os.path.join(FACES_DIR, os.path.splitext(os.path.basename(face))[0] + ".png")):
        if os.path.exists(cand):
            return os.path.abspath(cand)
    return None


def _default_face(path, skin_hex):
    """Default R6 face decal: the proven neutral face (1024px alpha PNG); hand-drawn fallback if missing."""
    if os.path.exists(DEFAULT_FACE):
        from PIL import Image
        Image.open(DEFAULT_FACE).convert("RGBA").save(path)
        return
    from PIL import Image, ImageDraw
    S = 256
    ss = 4
    W = S * ss
    im = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    ink = (30, 24, 22, 255)
    # eyes: two tall rounded ovals, wide-set in the middle of the head front
    for cx in (80 * ss, 176 * ss):
        d.ellipse([cx - 13 * ss, 104 * ss, cx + 13 * ss, 132 * ss], fill=ink)
        d.ellipse([cx - 6 * ss, 108 * ss, cx + 1 * ss, 115 * ss], fill=(255, 255, 255, 255))
    # brows
    for cx, s in ((80 * ss, 1), (176 * ss, -1)):
        d.line([cx - 18 * ss, 90 * ss, cx + 18 * ss, 88 * ss - s * 2 * ss], fill=ink, width=4 * ss)
    # mouth: gentle smile
    d.arc([96 * ss, 150 * ss, 160 * ss, 182 * ss], 20, 160, fill=ink, width=4 * ss)
    im = im.resize((S, S), Image.LANCZOS)
    im.save(path)


# --------------------------------------------------------------------------- checks
def _check():
    r6 = attachments_for("R6")
    need = ("HatAttachment", "HairAttachment", "FaceFrontAttachment", "NeckAttachment", "WaistFrontAttachment",
            "WaistCenterAttachment", "WaistBackAttachment", "LeftWristAttachment", "RightWristAttachment",
            "LeftGripAttachment", "RightGripAttachment", "LeftFootAttachment", "RightFootAttachment",
            "LeftCollarAttachment", "RightCollarAttachment", "BodyFrontAttachment", "BodyBackAttachment")
    for n in need:
        assert n in r6 and r6[n]["part"] in R6_PARTS, n
    assert r6["HatAttachment"]["local"] == [0, 0.6, 0] and r6["LeftGripAttachment"]["local"][1] == -1.0
    r15 = attachments_for("R15")
    for n in need:
        assert n in r15 and r15[n]["part"] in R15_PARTS, n
    # every R15 attachment lies inside its part's bbox (in world space)
    base = load_base("R15")
    for n, a in r15.items():
        lo, hi = _part_bbox(base, a["part"])
        pos = np.asarray(a["position"])
        assert (pos >= lo - 0.02).all() and (pos <= hi + 0.02).all(), (n, pos, lo, hi)
    # R6 base geometry sanity
    b = load_base("R6")["parts"]
    assert len(b) == 6 and len(b["Head"]["faces"]) == 846 and len(b["Torso"]["verts"]) == 42
    # R15 base geometry sanity
    b15 = load_base("R15")["parts"]
    assert len(b15) == 15 and len(b15["Head"]["verts"]) == 517
    print("rig check OK: R6 6 parts / %d attachments, R15 15 parts / %d attachments" % (len(r6), len(r15)))


if __name__ == "__main__":
    import sys
    if "--check" in sys.argv:
        _check()
    elif "--sheet" in sys.argv:
        for n, a in attachments_for("R6").items():
            print("R6  %-26s %-10s %s" % (n, a["part"], a["local"]))
        for n, a in attachments_for("R15").items():
            print("R15 %-26s %-12s %s" % (n, a["part"], a["position"]))
    else:
        print(__doc__)
