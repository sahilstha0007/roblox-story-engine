#!/usr/bin/env python3
"""Convert the Lookism R6 cast into R15 avatars (assets/avatars_classic/<name>_r15)."""
import json, os, sys, copy, shutil
import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
from lookism_r15_paint import assign_planar_uvs, paint_character
os.environ.setdefault("LOCALAPPDATA", "/mnt/c/Users/gauta/AppData/Local")

BUILT = os.path.join(ROOT, "assets", "avatars_classic")
BUILT_R15 = os.path.join(ROOT, "assets", "avatars_r15")
TEMPLATE = "prashna_r15"

CONF = {
    "daniel":     dict(h=0.93, w=1.06, d=1.10, k=1.08, sh=(1.10,0.90,1.08,0.86,0.90,0.81)),
    "daniel_new": dict(h=1.06, w=1.04, d=1.00, k=1.08, sh=(1.10,0.90,1.08,0.86,0.90,0.81)),
    "logan":      dict(h=1.05, w=1.14, d=1.12, k=1.07, sh=(1.12,0.88,1.08,0.85,0.88,0.79)),
    "mrs_park":   dict(h=0.88, w=1.18, d=1.22, k=1.07, sh=(1.02,1.06,1.00,0.90,1.06,0.95)),
    "zack":       dict(h=1.05, w=1.08, d=1.06, k=1.08, sh=(1.10,0.90,1.08,0.86,0.90,0.81)),
    "mira":       dict(h=0.92, w=0.95, d=0.95, k=1.10, sh=(0.98,1.04,1.02,0.88,1.04,0.90)),
    "vasco":      dict(h=1.09, w=1.24, d=1.18, k=1.07, sh=(1.12,0.88,1.08,0.85,0.88,0.79)),
    "hyeji":      dict(h=0.93, w=0.95, d=0.95, k=1.10, sh=(0.98,1.04,1.02,0.88,1.04,0.90)),
    "mae":        dict(h=0.94, w=0.95, d=0.95, k=1.10, sh=(0.98,1.04,1.02,0.88,1.04,0.90)),
    "beom":       dict(h=0.97, w=0.99, d=0.99, k=1.09, sh=(1.08,0.92,1.06,0.87,0.92,0.83)),
    "soojin":     dict(h=0.93, w=0.95, d=0.95, k=1.10, sh=(0.98,1.04,1.02,0.88,1.04,0.90)),
    "gun":        dict(h=1.08, w=1.24, d=1.14, k=1.08, sh=(1.12,0.88,1.08,0.85,0.88,0.79)),
    "james":      dict(h=1.05, w=1.02, d=0.99, k=1.08, sh=(1.08,0.92,1.06,0.87,0.92,0.83)),
    "johan":      dict(h=1.00, w=0.97, d=0.97, k=1.09, sh=(1.08,0.92,1.06,0.87,0.92,0.83)),
    "jake":       dict(h=1.04, w=1.14, d=1.10, k=1.08, sh=(1.12,0.88,1.08,0.85,0.88,0.79)),
    "goo":        dict(h=1.02, w=1.00, d=1.00, k=1.08, sh=(1.08,0.92,1.06,0.87,0.92,0.83)),
}
SKINS = {
    "daniel": "#E8B58C", "daniel_new": "#EBC19C", "logan": "#E3AE84", "mrs_park": "#E7B58E",
    "zack": "#E5B089", "mira": "#F3C6A5", "vasco": "#D9A074", "hyeji": "#F5CBA9", "mae": "#F0C8A8",
    "beom": "#F0C29F", "soojin": "#F4C8A8", "gun": "#E9B98F", "james": "#EBC19C", "johan": "#F2C4A2",
    "jake": "#E3AE85", "goo": "#EBC09A",
}
OUTFIT = {
    "daniel": "#F2F0EB", "daniel_new": "#17181E", "logan": "#1A1B21", "mrs_park": "#D8C4A2",
    "zack": "#F2F0EB", "mira": "#F4F2EE", "vasco": "#1A1B20", "hyeji": "#F4F2EE", "mae": "#F4F2EE",
    "beom": "#F4F2EE", "soojin": "#F4F2EE", "gun": "#16171C", "james": "#15161C", "johan": "#F2F0EB",
    "jake": "#15161C", "goo": "#1E1A18",
}
SHOES = {
    "daniel": "#F2F0EB", "daniel_new": "#F2F0EB", "logan": "#F2F0EB", "mrs_park": "#F2F0EB",
    "zack": "#F2F0EB", "mira": "#1C1C22", "vasco": "#F2F0EB", "hyeji": "#1C1C22", "mae": "#1C1C22",
    "beom": "#F2F0EB", "soojin": "#1C1C22", "gun": "#F2F0EB", "james": "#F2F0EB", "johan": "#F2F0EB",
    "jake": "#F2F0EB", "goo": "#F2F0EB",
}

def hex2rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i+2], 16) for i in (0, 2, 4))

BASE_H = 4.922
FEMALE = {"mira", "mrs_park", "hyeji", "mae", "soojin"}

def apply_proportions(name, d):
    c = CONF[name]
    h, w, dep, k = c["h"], c["w"], c["d"], c["k"]
    ft, fb, at, ab, lt, lb = c["sh"]
    is_female = name in FEMALE
    wa = 0.55 + 0.45 * w
    sy = (BASE_H * h - 1.23113 * k) / 3.6913
    parts = d["parts"]
    for pname, part in parts.items():
        V = np.array(part["verts"], dtype=np.float64)
        if pname == "Head":
            V *= k
            neck_y = 1.64332 * sy
            part["pivot"] = [0.0, round(neck_y, 5), round(-0.0127 * dep, 5)]
            part["center"] = [0.0, round(neck_y + (2.30345 - 1.64332) * k, 5), round(-0.00656 * dep, 5)]
            part["verts"] = np.round(V, 5).tolist()
            continue

        V[:, 1] *= sy
        part["center"][1] = round(part["center"][1] * sy, 5)
        part["pivot"][1] = round(part["pivot"][1] * sy, 5)

        if pname == "LowerTorso":
            hip_w = w * ((fb + ft) / 2.0) if is_female else w * 0.78
            hip_d = dep * (1.0 + 0.3 * (w - 1.0)) if is_female else dep * 0.94
            V[:, 0] *= hip_w
            V[:, 2] *= hip_d
        elif pname == "UpperTorso":
            t = (V[:, 1] - V[:, 1].min()) / max(V[:, 1].max() - V[:, 1].min(), 1e-9)
            if is_female:
                fx = fb + (ft - fb) * t
            else:
                # Straighten pinched female waist and broaden shoulders into a masculine V-taper
                waist_fill = 0.32 * np.exp(-((t - 0.36) / 0.22) ** 2)
                fx = (0.82 * fb + 0.18 * ft) + (ft - (0.82 * fb + 0.18 * ft)) * t + waist_fill
            V[:, 0] *= w * fx
            V[:, 2] *= dep * (1.0 + 0.45 * (fx - 1.0))
            part["center"][2] = round(part["center"][2] * dep, 5)
            part["pivot"][2] = round(part["pivot"][2] * dep, 5)
            edge = np.clip(np.abs(V[:, 0]) / (w * ft + 1e-9), 0.0, 1.0)
            top = np.clip((t - 0.78) / 0.22, 0.0, 1.0)
            V[:, 1] -= 0.07 * sy * top * edge ** 2
        elif "UpperArm" in pname or "LowerArm" in pname or "Hand" in pname:
            arm_x = w * (1.06 if not is_female else 1.0)
            V[:, 0] *= wa
            V[:, 2] *= dep
            t = (V[:, 1] - V[:, 1].min()) / max(V[:, 1].max() - V[:, 1].min(), 1e-9)
            aw = ab + (at - ab) * t
            V[:, 0] *= aw
            V[:, 2] *= 1.0 + 0.45 * (aw - 1.0)
            part["center"][0] = round(part["center"][0] * arm_x, 5)
            part["center"][2] = round(part["center"][2] * dep, 5)
            part["pivot"][0] = round(part["pivot"][0] * arm_x, 5)
            part["pivot"][2] = round(part["pivot"][2] * dep, 5)
        elif "UpperLeg" in pname or "LowerLeg" in pname or "Foot" in pname:
            leg_scale = 1.0 if is_female else (0.80 if "UpperLeg" in pname else 0.88)
            leg_x = w * (0.86 if not is_female else 1.0)
            V[:, 0] *= w * leg_scale
            V[:, 2] *= dep * (0.94 if not is_female else 1.0)
            t = (V[:, 1] - V[:, 1].min()) / max(V[:, 1].max() - V[:, 1].min(), 1e-9)
            lw = lb + (lt - lb) * t
            V[:, 0] *= lw
            V[:, 2] *= 1.0 + 0.45 * (lw - 1.0)
            part["center"][0] = round(part["center"][0] * leg_x, 5)
            part["center"][2] = round(part["center"][2] * dep, 5)
            part["pivot"][0] = round(part["pivot"][0] * leg_x, 5)
            part["pivot"][2] = round(part["pivot"][2] * dep, 5)
        part["verts"] = np.round(V, 5).tolist()
    d["height"] = h
    return d

def recolor_textures(outdir, skin_hex, outfit_hex, shoe_hex, r6dir):
    skin = hex2rgb(skin_hex)
    outfit = hex2rgb(outfit_hex)
    shoe = hex2rgb(shoe_hex)
    Image.new("RGBA", (1024, 1024), skin + (255,)).save(os.path.join(outdir, "limb_skin.png"))
    Image.new("RGBA", (1024, 1024), outfit + (255,)).save(os.path.join(outdir, "limb_dress.png"))
    Image.new("RGBA", (512, 512), shoe + (255,)).save(os.path.join(outdir, "limb_shoes.png"))
    head = Image.new("RGBA", (1024, 1024), skin + (255,))
    face_path = os.path.join(r6dir, "face.png")
    if os.path.exists(face_path):
        face = Image.open(face_path).convert("RGBA")
        target = 760
        face_r = face.resize((target, target), Image.LANCZOS)
        # Feather outer margin smoothly to avoid a visible square seam on limb_head.png
        arr = np.array(face_r, dtype=np.float32)
        yy, xx = np.mgrid[0:target, 0:target]
        nx = np.abs((xx - target * 0.5) / (target * 0.5))
        ny = np.abs((yy - target * 0.5) / (target * 0.5))
        r = np.maximum(nx, ny)
        mask = np.clip((0.88 - r) / 0.22, 0.0, 1.0)
        mask = mask * mask * (3.0 - 2.0 * mask)
        arr[:, :, 3] *= mask
        face_clean = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")
        x = (1024 - target) // 2
        y = (1024 - target) // 2 - 20
        head.paste(face_clean, (x, y), face_clean)
    head.save(os.path.join(outdir, "limb_head.png"))

def convert(name):
    r6dir = os.path.join(BUILT, name)
    outdir = os.path.join(BUILT_R15, name + "_r15")
    os.makedirs(outdir, exist_ok=True)
    tmpl = json.load(open(os.path.join(BUILT_R15, TEMPLATE, "avatar.json")))
    d = copy.deepcopy(tmpl)
    d["name"] = name + "_r15"
    apply_proportions(name, d)
    assign_planar_uvs(d)
    paint_character(name, outdir, SKINS[name], SHOES[name], r6dir)
    r6 = json.load(open(os.path.join(r6dir, "avatar.json")))
    k = CONF[name]["k"]
    accs = []
    for idx, src_acc in enumerate(r6.get("accessories", [])):
        acc = copy.deepcopy(src_acc)
        acc["part"] = "Head"
        acc["name"] = f"{name}_acc{idx}_r15"
        texname = acc.get("texture", "")
        if texname:
            src_tex = os.path.join(r6dir, texname)
            if os.path.exists(src_tex):
                shutil.copyfile(src_tex, os.path.join(outdir, texname))
        # Scale accessory down slightly on hair to reduce head intersections
        scale = k * (0.9 if idx == 0 else 0.96)
        acc["verts"] = np.round(np.array(acc["verts"], dtype=np.float64) * scale, 5).tolist()
        accs.append(acc)
    d["accessories"] = accs
    with open(os.path.join(outdir, "avatar.json"), "w") as f:
        json.dump(d, f)
    print("converted %s -> %s_r15" % (name, name))

if __name__ == "__main__":
    names = sys.argv[1:] or list(CONF)
    for n in names:
        convert(n)
    print("CONVERT_DONE")
