#!/usr/bin/env python3
"""Manhwa-grade R15 rig shaping, anatomical silhouettes, Z=0 grounding, and accessory assembly."""
import copy
import json
import os
import shutil
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUILT = os.path.join(ROOT, "assets", "avatars_classic")
BUILT_R15 = os.path.join(ROOT, "assets", "avatars_r15")
TEMPLATE = "prashna_r15"
BASE_H = 4.922


def _smoothstep(e0, e1, x):
    t = np.clip((x - e0) / max(e1 - e0, 1e-9), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _recompute_normals(verts, faces):
    """Compute crisp area-weighted smooth vertex normals after mesh reshaping."""
    V = np.asarray(verts, dtype=np.float64)
    F = np.asarray(faces, dtype=np.int64)
    N = np.zeros_like(V)
    if len(F):
        v0, v1, v2 = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
        fn = np.cross(v1 - v0, v2 - v0)
        for k in range(3):
            np.add.at(N, F[:, k], fn)
    ln = np.linalg.norm(N, axis=1, keepdims=True)
    ln[ln < 1e-9] = 1.0
    return (N / ln).astype(np.float64)


def _slice_envelope(V, axis_val, comp_vals, bins=16, floor=0.12):
    """Measure per-height envelope half-width smoothly without harsh steps."""
    lo, hi = float(axis_val.min()), float(axis_val.max())
    edges = np.linspace(lo, hi, bins)
    env = np.zeros(bins, dtype=np.float64)
    span = (hi - lo) / max(bins - 1, 1)
    for i, c in enumerate(edges):
        sel = comp_vals[np.abs(axis_val - c) <= span * 1.15]
        env[i] = max(float(np.abs(sel).max()) if len(sel) else floor, floor)
    return np.interp(axis_val, edges, env)


def _reshape_male_torso(V, is_upper, width, depth, shoulder, waist, hip_scale, belly, sy):
    """Eliminate female hourglass waist & flared hips; build true masculine V-taper or heavy bulk."""
    y = V[:, 1]
    t = (y - y.min()) / max(y.max() - y.min(), 1e-9)
    cur_wx = _slice_envelope(V, y, V[:, 0], bins=14, floor=0.12)
    cur_wz = _slice_envelope(V, y, V[:, 2], bins=14, floor=0.10)

    if is_upper:
        # Seamless match to LowerTorso waist at bottom -> broad deltoids/chest at t=0.72..0.82 -> solid neck
        w_waist = 0.45 * width * waist
        w_chest = 0.56 * width * shoulder
        torso_w = w_waist + (w_chest - w_waist) * _smoothstep(0.05, 0.78, t)
        # Neck/trapezius blend near top (t > 0.84): thicker masculine traps than woman template
        neck_blend = _smoothstep(0.84, 0.98, t)
        scale_x = (1.0 - neck_blend) * (torso_w / cur_wx) + neck_blend * (width * (1.05 + 0.15 * (shoulder - 1.0)))
        V[:, 0] *= scale_x

        # Masculine chest depth: broad upper pecs, flat midsection (unless belly > 0)
        pec = 0.055 * np.exp(-((t - 0.62) / 0.18) ** 2)
        gut = 0.20 * belly * np.exp(-((t - 0.18) / 0.26) ** 2)
        target_wz = depth * (0.37 + pec + gut)
        scale_z = (1.0 - neck_blend) * (target_wz / cur_wz) + neck_blend * (depth * 1.02)
        V[:, 2] *= scale_z

        # Gentle natural shoulder trap slope at outer top edge (never boxy shelf)
        edge = np.clip(np.abs(V[:, 0]) / max(w_chest, 1e-5), 0.0, 1.0)
        top = _smoothstep(0.76, 1.0, t)
        V[:, 1] -= 0.055 * sy * top * (edge ** 2)
    else:
        # Straight masculine pelvis/hips (eliminates woman template 0.620 wide hip flare!)
        w_top = 0.45 * width * waist
        w_bot = 0.43 * width * hip_scale + 0.06 * belly
        target_wx = w_bot + (w_top - w_bot) * _smoothstep(0.15, 0.95, t)
        V[:, 0] *= (target_wx / cur_wx)

        # Flat rear / controlled pelvis depth (eliminates 0.526 glute flare)
        target_wz = depth * (0.355 + 0.15 * belly * _smoothstep(0.1, 0.9, t))
        V[:, 2] *= (target_wz / cur_wz)


def _reshape_male_limb(V, pname, width, depth, arm_bulk, leg_bulk, thigh_scale):
    """Straighten curved woman legs/arms into crisp athletic/muscular masculine limbs."""
    y = V[:, 1]
    t = (y - y.min()) / max(y.max() - y.min(), 1e-9)
    cur_wx = _slice_envelope(V, y, V[:, 0], bins=10, floor=0.10)
    cur_wz = _slice_envelope(V, y, V[:, 2], bins=10, floor=0.10)

    if "UpperLeg" in pname:
        # Straight tailored trouser thigh with gentle natural taper, eliminating 0.502 Z bulge
        tw_x = 0.315 * width * thigh_scale * leg_bulk * (0.94 + 0.08 * t)
        tw_z = 0.345 * depth * leg_bulk * (0.92 + 0.10 * t)
        V[:, 0] *= (tw_x / cur_wx)
        V[:, 2] *= (tw_z / cur_wz)
    elif "LowerLeg" in pname:
        tw_x = 0.285 * width * leg_bulk * (0.90 + 0.12 * t)
        tw_z = 0.305 * depth * leg_bulk * (0.90 + 0.12 * t)
        V[:, 0] *= (tw_x / cur_wx)
        V[:, 2] *= (tw_z / cur_wz)
    elif "UpperArm" in pname:
        # Muscular deltoid-to-biceps silhouette instead of slim tapered noodle
        bicep = 1.0 + 0.08 * np.exp(-((t - 0.55) / 0.28) ** 2)
        tw = 0.235 * (0.65 + 0.35 * width) * arm_bulk * bicep
        V[:, 0] *= (tw / cur_wx)
        V[:, 2] *= ((tw * (depth / max(width, 0.5))) / cur_wz)
    elif "LowerArm" in pname:
        tw = 0.215 * (0.65 + 0.35 * width) * arm_bulk * (0.86 + 0.18 * t)
        V[:, 0] *= (tw / cur_wx)
        V[:, 2] *= ((tw * (depth / max(width, 0.5))) / cur_wz)
    elif "Hand" in pname:
        V[:, 0] *= (0.7 + 0.3 * width) * (0.92 + 0.10 * arm_bulk)
        V[:, 2] *= depth * (0.92 + 0.10 * arm_bulk)


def _sculpt_head_jaw(V, jaw_style, head_scale):
    """Sculpt Korean webtoon jawline onto R15 head (-Z is front in Roblox local coords)."""
    V = V * head_scale
    hs = max(head_scale, 0.5)
    y = V[:, 1] / hs
    x = V[:, 0] / hs
    z = V[:, 2] / hs
    low = _smoothstep(-0.08, -0.58, y)
    front = _smoothstep(0.05, -0.45, z)
    chin_band = np.exp(-((x / 0.26) ** 2))
    side_jaw = np.clip((np.abs(x) - 0.18) / 0.42, 0.0, 1.0)

    if jaw_style == "v_jaw":
        V[:, 0] *= (1.0 - 0.15 * low * (0.4 + 0.6 * front) * side_jaw)
        V[:, 1] -= 0.035 * hs * low * chin_band * front
        V[:, 2] -= 0.035 * hs * low * chin_band * front
    elif jaw_style == "square":
        jaw_corner = np.exp(-((y + 0.28) / 0.16) ** 2)
        V[:, 0] *= (1.0 + 0.05 * jaw_corner * side_jaw - 0.07 * _smoothstep(-0.36, -0.58, y) * side_jaw)
        V[:, 2] -= 0.032 * hs * low * chin_band * front
    elif jaw_style == "chubby":
        cheek = np.exp(-((y + 0.22) / 0.20) ** 2)
        V[:, 0] *= (1.0 + 0.07 * cheek * side_jaw)
        V[:, 2] += -0.025 * hs * cheek * front
    elif jaw_style == "soft_fem":
        V[:, 0] *= (1.0 - 0.10 * low * (0.3 + 0.7 * front) * side_jaw)
        V[:, 1] -= 0.020 * hs * low * chin_band * front
        V[:, 2] -= 0.022 * hs * low * chin_band * front
    return V


def build_r15_avatar(
    name,
    height=1.0,
    width=1.0,
    depth=1.0,
    head_scale=1.08,
    shoulder=1.08,
    waist=0.92,
    hip_scale=0.90,
    thigh_scale=0.90,
    arm_bulk=1.0,
    leg_bulk=1.0,
    belly=0.0,
    is_female=False,
    preset="custom",
    skin="#EBC19C",
    shoes="#F2F0EB",
    source_r6=None,
    paint_fn=None,
    jaw_style=None,
    hair_style=None,
    hair_color=None,
    outfit_spec=None,
    extra_arm_offset=0.0,
):
    """Build or tune a Manhwa-grade R15 avatar under assets/avatars_r15/<name>_r15 with Z=0 grounding."""
    out_name = name if name.endswith("_r15") else f"{name}_r15"
    base_id = name[:-4] if name.endswith("_r15") else name
    r6_name = source_r6 or base_id
    r6dir = os.path.join(BUILT, r6_name)
    outdir = os.path.join(BUILT_R15, out_name)
    os.makedirs(outdir, exist_ok=True)

    d = copy.deepcopy(json.load(open(os.path.join(BUILT_R15, TEMPLATE, "avatar.json"))))
    d["name"] = out_name
    d["rig"] = "R15"
    d["rig_type"] = "R15"
    d["height"] = height

    sy = (BASE_H * height - 1.23113 * head_scale) / 3.6913
    if jaw_style is None:
        jaw_style = "soft_fem" if is_female else ("chubby" if belly >= 0.18 else "v_jaw")
    parts = d["parts"]

    for pname, part in parts.items():
        V = np.array(part["verts"], dtype=np.float64)
        F = np.array(part["faces"], dtype=np.int64)
        if pname == "Head":
            V = _sculpt_head_jaw(V, jaw_style, head_scale)
            neck_y = 1.64332 * sy
            part["pivot"] = [0.0, round(neck_y, 5), round(-0.0127 * depth, 5)]
            part["center"] = [0.0, round(neck_y + (2.30345 - 1.64332) * head_scale, 5), round(-0.00656 * depth, 5)]
            part["verts"] = np.round(V, 5).tolist()
            part["normals"] = np.round(_recompute_normals(V, F), 5).tolist()
            continue

        V[:, 1] *= sy
        part["center"][1] = round(part["center"][1] * sy, 5)
        part["pivot"][1] = round(part["pivot"][1] * sy, 5)

        if pname in ("LowerTorso", "UpperTorso"):
            if not is_female:
                _reshape_male_torso(V, pname == "UpperTorso", width, depth, shoulder, waist, hip_scale, belly, sy)
                if pname == "UpperTorso":
                    part["center"][2] = round(part["center"][2] * depth, 5)
                    part["pivot"][2] = round(part["pivot"][2] * depth, 5)
            else:
                if pname == "LowerTorso":
                    V[:, 0] *= width * hip_scale
                    V[:, 2] *= depth * (0.94 + 0.15 * belly)
                else:
                    t = (V[:, 1] - V[:, 1].min()) / max(V[:, 1].max() - V[:, 1].min(), 1e-9)
                    fx = waist + (shoulder - waist) * t
                    V[:, 0] *= width * fx
                    V[:, 2] *= depth * (1.0 + 0.36 * (fx - 1.0) + belly * np.exp(-((t - 0.25) / 0.30) ** 2))
                    part["center"][2] = round(part["center"][2] * depth, 5)
                    part["pivot"][2] = round(part["pivot"][2] * depth, 5)
                    edge = np.clip(np.abs(V[:, 0]) / max(width * shoulder, 1e-5), 0.0, 1.0)
                    top = _smoothstep(0.78, 1.0, t)
                    V[:, 1] -= 0.06 * sy * top * (edge ** 2)
        elif "UpperArm" in pname or "LowerArm" in pname or "Hand" in pname:
            if not is_female:
                _reshape_male_limb(V, pname, width, depth, arm_bulk, leg_bulk, thigh_scale)
                arm_x = width * (0.90 + 0.24 * shoulder) + extra_arm_offset
            else:
                wa = 0.55 + 0.45 * width
                V[:, 0] *= wa * arm_bulk
                V[:, 2] *= depth * arm_bulk
                arm_x = width + extra_arm_offset
            sgn = -1.0 if pname.startswith("Left") else 1.0
            part["center"][0] = round(part["center"][0] * width * (0.92 + 0.16 * (shoulder - 1.0)) + sgn * extra_arm_offset, 5) if not is_female else round(part["center"][0] * arm_x, 5)
            part["center"][2] = round(part["center"][2] * depth, 5)
            part["pivot"][0] = round(part["pivot"][0] * width * (0.92 + 0.16 * (shoulder - 1.0)) + sgn * extra_arm_offset, 5) if not is_female else round(part["pivot"][0] * arm_x, 5)
            part["pivot"][2] = round(part["pivot"][2] * depth, 5)
        elif "UpperLeg" in pname or "LowerLeg" in pname or "Foot" in pname:
            if not is_female and "Foot" not in pname:
                _reshape_male_limb(V, pname, width, depth, arm_bulk, leg_bulk, thigh_scale)
                leg_x = width * 0.78
            else:
                lscale = thigh_scale if "UpperLeg" in pname else (0.95 if is_female else 0.90)
                leg_x = width * (0.96 if is_female else 0.78)
                V[:, 0] *= width * lscale * leg_bulk
                V[:, 2] *= depth * (1.0 if is_female else 0.92) * leg_bulk
            if "UpperLeg" in pname:
                # Tuck top socket verts cleanly into LowerTorso so deep strides never gap
                t = (V[:, 1] - V[:, 1].min()) / max(V[:, 1].max() - V[:, 1].min(), 1e-9)
                V[:, 1] += 0.055 * sy * np.clip((t - 0.78) / 0.22, 0.0, 1.0)
            part["center"][0] = round(part["center"][0] * leg_x, 5)
            part["center"][2] = round(part["center"][2] * depth, 5)
            part["pivot"][0] = round(part["pivot"][0] * leg_x, 5)
            part["pivot"][2] = round(part["pivot"][2] * depth, 5)

        part["verts"] = np.round(V, 5).tolist()
        part["normals"] = np.round(_recompute_normals(V, F), 5).tolist()

    # Keep arm X centers flush against masculine shoulder width without clipping UpperTorso
    if not is_female:
        ut = parts["UpperTorso"]
        ut_vx = np.array(ut["verts"])[:, 0]
        ut_vy = np.array(ut["verts"])[:, 1]
        sh_x = float(np.abs(ut_vx[ut_vy > np.percentile(ut_vy, 68)]).max())
        for side, sgn in (("Left", -1.0), ("Right", 1.0)):
            ua = parts[side + "UpperArm"]
            la = parts[side + "LowerArm"]
            ha = parts[side + "Hand"]
            ua_vx = np.array(ua["verts"])[:, 0]
            desired_piv_x = sgn * (sh_x + 0.015)
            dx = desired_piv_x - ua["pivot"][0]
            for prt in (ua, la, ha):
                prt["center"][0] = round(prt["center"][0] + dx, 5)
                prt["pivot"][0] = round(prt["pivot"][0] + dx, 5)

    if paint_fn is not None:
        paint_fn(base_id, d, outdir, skin, shoes, r6dir)

    accs = []
    # 1. Custom sculpted procedural hair (replaces blocky R6 wigs)
    if hair_style:
        import r15_hair_styles
        accs.extend(r15_hair_styles.build_hair(hair_style, hair_color or "#1A181B", head_scale, outdir, name_prefix=base_id))
    elif os.path.exists(os.path.join(r6dir, "avatar.json")):
        r6 = json.load(open(os.path.join(r6dir, "avatar.json")))
        for idx, src_acc in enumerate(r6.get("accessories", [])):
            acc = copy.deepcopy(src_acc)
            acc["part"] = "Head"
            acc["name"] = f"{base_id}_acc{idx}_r15"
            texname = acc.get("texture", "")
            if texname:
                src_tex = os.path.join(r6dir, texname)
                if os.path.exists(src_tex):
                    shutil.copyfile(src_tex, os.path.join(outdir, texname))
            scale = head_scale * (0.95 if idx == 0 else 0.97)
            acc["verts"] = np.round(np.array(acc["verts"], dtype=np.float64) * scale, 5).tolist()
            accs.append(acc)

    # 2. 3D Clothing shells & glasses parented to their respective R15 joints
    if outfit_spec:
        import r15_clothes
        accs.extend(r15_clothes.build_garments(parts, outfit_spec, base_id, head_scale=head_scale))

    d["accessories"] = accs

    # Compute exact foot bottom & rig metadata for Z=0 grounding
    foot_ys = [parts[fn]["center"][1] + min(v[1] for v in parts[fn]["verts"]) for fn in ("LeftFoot", "RightFoot")]
    fmin = min(foot_ys)
    head_c = parts["Head"]["center"]
    head_top = head_c[1] + max(v[1] for v in parts["Head"]["verts"])
    d["foot_min_y"] = round(fmin, 5)

    with open(os.path.join(outdir, "avatar.json"), "w") as f:
        json.dump(d, f)

    meta = {
        "name": out_name,
        "rig_type": "R15",
        "gender": "female" if is_female else "male",
        "preset": preset,
        "jaw_style": jaw_style,
        "hair_style": hair_style,
        "total_height": round(head_top - fmin, 4),
        "eye_height": round(head_c[1] - fmin, 4),
        "hip_height": round(-fmin, 4),
        "foot_min_z": 0.0,
        "root_offset_z": round(-fmin, 5),
        "expressions": ["neutral", "blink", "happy", "smirk", "angry", "shocked", "sad", "talking_a", "talking_o"],
        "joints": list(parts.keys()),
    }
    with open(os.path.join(outdir, "rig_meta.json"), "w") as f:
        json.dump(meta, f, indent=2)
    return outdir
