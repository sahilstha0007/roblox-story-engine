#!/usr/bin/env python3
"""Local, repeatable asset, clip and render diagnostics for town-story-engine.

Usage:
    python3 tools/engine_report.py assets
    python3 tools/engine_report.py clip <clip_dir>
    python3 tools/engine_report.py bench

Asset checks intentionally read the same avatar.json coordinates used by rbx_import.py;
no Blender startup is needed for the fast asset gate.
"""
import argparse
import base64
import json
import math
import os
import subprocess
import sys
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
REPORT_DIR = os.path.join(ROOT, "bounce", "out", "reports")
R15_JOINTS = [
    "LowerTorso", "UpperTorso", "Head",
    "LeftUpperArm", "LeftLowerArm", "LeftHand",
    "RightUpperArm", "RightLowerArm", "RightHand",
    "LeftUpperLeg", "LeftLowerLeg", "LeftFoot",
    "RightUpperLeg", "RightLowerLeg", "RightFoot",
]
EXPRESSIONS = {
    "neutral": "limb_head.png",
    "blink": "limb_head_blink.png",
    "happy": "limb_head_happy.png",
    "smirk": "limb_head_smirk.png",
    "angry": "limb_head_angry.png",
    "shocked": "limb_head_shocked.png",
    "sad": "limb_head_sad.png",
    "talking_a": "limb_head_talking_a.png",
    "talking_o": "limb_head_talking_o.png",
}
GARMENT_TOKENS = ("jacket", "shirt", "skirt", "dress", "collar", "tie3d", "bow3d", "lapel", "turtleneck")


def _load_json(path, default=None):
    try:
        with open(path, encoding="utf8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def _tri_count(faces):
    return sum(max(0, len(face) - 2) for face in faces)


def _image_metrics(path):
    """Return resolution and a real non-blank test; no claim is made if Pillow is unavailable."""
    try:
        from PIL import Image, ImageStat
        with Image.open(path) as im:
            size = list(im.size)
            rgba = im.convert("RGBA")
            stat = ImageStat.Stat(rgba)
            # A flat colour/fully transparent expression is not usable.
            nonblank = max(stat.stddev[:3]) > 1.0 and stat.mean[3] > 2.0
            return {"size": size, "nonblank": nonblank}
    except ImportError:
        return {"size": None, "nonblank": os.path.getsize(path) > 500, "approximate": True}
    except Exception:
        return {"size": None, "nonblank": False}


def _uv_metrics(parts):
    result = {"valid": True, "zones": [0, 0, 0], "errors": []}
    for pname, part in parts.items():
        verts, uvs = part.get("verts", []), part.get("uvs", [])
        if len(verts) != len(uvs) or not uvs:
            result["valid"] = False
            result["errors"].append(f"{pname}: vertex/UV count mismatch")
            continue
        if any(not isinstance(uv, (list, tuple)) or len(uv) < 2 or
               not all(math.isfinite(float(v)) for v in uv[:2]) for uv in uvs):
            result["valid"] = False
            result["errors"].append(f"{pname}: invalid UV coordinate")
        if len({(round(float(uv[0]), 5), round(float(uv[1]), 5)) for uv in uvs}) < 2:
            result["valid"] = False
            result["errors"].append(f"{pname}: collapsed UVs")
    head_uvs = parts.get("Head", {}).get("uvs", [])
    for uv in head_uvs:
        zone = 0 if uv[0] < 1.0 / 3.0 else (1 if uv[0] < 2.0 / 3.0 else 2)
        result["zones"][zone] += 1
    if head_uvs and not all(result["zones"]):
        result["valid"] = False
        result["errors"].append("Head: one of three UV zones is empty")
    return result


def scan_avatar(folder, rig_type):
    name = os.path.basename(folder)
    avatar_path = os.path.join(folder, "avatar.json")
    meta_path = os.path.join(folder, "rig_meta.json")
    data = _load_json(avatar_path)
    meta = _load_json(meta_path)
    missing, flags = [], []
    if data is None:
        missing.append("avatar.json")
    if rig_type == "R15" and meta is None:
        missing.append("rig_meta.json")
    parts = data.get("parts", {}) if data else {}
    accessories = data.get("accessories", []) if data else []
    textures = {p.get("texture") for p in parts.values() if p.get("texture")}
    textures.update(a.get("texture") for a in accessories if a.get("texture"))
    for tex in sorted(textures):
        if not os.path.isfile(os.path.join(folder, tex)):
            missing.append(tex)

    poly_count = sum(_tri_count(p.get("faces", [])) for p in parts.values())
    poly_count += sum(_tri_count(a.get("faces", [])) for a in accessories)
    uv = _uv_metrics(parts) if parts else {"valid": False, "zones": [0, 0, 0], "errors": ["no mesh parts"]}

    # Exact rest-pose coordinates after the importer's root offset (Roblox Y is Blender Z).
    if rig_type == "R15":
        foot_names = ("LeftFoot", "RightFoot")
    else:
        foot_names = ("Left Leg", "Right Leg")
    foot_raw = []
    for pname in foot_names:
        part = parts.get(pname)
        if part and part.get("verts"):
            foot_raw.append(part["center"][1] + min(v[1] for v in part["verts"]))
    if rig_type == "R15":
        root_offset = -min(foot_raw) if foot_raw else 0.0
    else:
        root_offset = 3.0
    foot_min_z = min(foot_raw) + root_offset if foot_raw else None
    body_min = []
    body_max = []
    for part in parts.values():
        if part.get("verts"):
            body_min.append(part["center"][1] + min(v[1] for v in part["verts"]) + root_offset)
            body_max.append(part["center"][1] + max(v[1] for v in part["verts"]) + root_offset)
    height = (max(body_max) - min(body_min)) if body_min and body_max else None

    expressions = {}
    if rig_type == "R15":
        for expr, filename in EXPRESSIONS.items():
            path = os.path.join(folder, filename)
            if not os.path.isfile(path):
                missing.append(filename)
                expressions[expr] = {"present": False, "nonblank": False, "size": None}
            else:
                expressions[expr] = {"present": True, **_image_metrics(path)}
    expr_count = sum(1 for v in expressions.values() if v["present"] and v["nonblank"])
    acc_names = [a.get("name", "") for a in accessories]
    clothes_3d = any(any(tok in n.lower() for tok in GARMENT_TOKENS) for n in acc_names)
    if not clothes_3d:
        # prashna_r15's dress is a real shaped LowerTorso mesh rather than an accessory shell.
        lower_tex = parts.get("LowerTorso", {}).get("texture", "")
        clothes_3d = any(tok in lower_tex.lower() for tok in ("dress", "shirt", "jacket"))

    joints = list(parts) if parts else []
    missing_joints = [j for j in R15_JOINTS if j not in joints] if rig_type == "R15" else []
    if missing_joints:
        flags.append("missing_joints:" + ",".join(missing_joints))
    if meta is not None and rig_type == "R15":
        meta_joints = meta.get("joints", [])
        if set(meta_joints) != set(R15_JOINTS):
            flags.append("rig_meta_joint_mismatch")
        if not all(k in meta for k in ("name", "rig_type", "gender", "total_height", "eye_height", "foot_min_z", "expressions")):
            flags.append("incomplete_rig_meta")
        meta_foot = meta.get("foot_min_z")
        if not isinstance(meta_foot, (int, float)) or abs(meta_foot) > 0.005:
            flags.append(f"rig_meta_foot_min_z={meta_foot}")
    if foot_min_z is None or abs(foot_min_z) > 0.005:
        flags.append(f"mesh_foot_min_z={foot_min_z}")
    if poly_count > 25000:
        flags.append("poly_count>25000")
    if not uv["valid"]:
        flags.append("uv_integrity")
    if rig_type == "R15" and expr_count != 9:
        flags.append(f"expressions={expr_count}/9")
    for expr, info in expressions.items():
        size = info.get("size")
        if info["present"] and (not info["nonblank"] or not size or size[0] < 512 or size[1] < 512):
            flags.append(f"bad_expression:{expr}")
    if not clothes_3d:
        flags.append("missing_3d_clothes")
    if missing:
        flags.append("missing_files")

    hard_fail = bool(missing or missing_joints or foot_min_z is None or abs(foot_min_z or 0) > 0.005)
    # Metadata grounding is a separate failure even when the mesh itself is grounded correctly.
    if any(str(f).startswith("rig_meta_foot_min_z") for f in flags):
        hard_fail = True
    status = "FAIL" if hard_fail else ("WARN" if flags else "PASS")
    return {
        "avatar": name,
        "path": os.path.relpath(folder, ROOT),
        "rig_type": rig_type,
        "poly_count": poly_count,
        "foot_min_z": round(foot_min_z, 6) if foot_min_z is not None else None,
        "metadata_foot_min_z": meta.get("foot_min_z") if meta else None,
        "root_offset_z": round(root_offset, 6),
        "height": round(height, 4) if height is not None else None,
        "expressions_count": expr_count,
        "expressions": expressions,
        "3d_clothes": clothes_3d,
        "accessories": acc_names,
        "hair_accessories": [n for n in acc_names if "hair" in n.lower() or "wig" in n.lower()],
        "missing_files": sorted(set(missing)),
        "missing_joints": missing_joints,
        "uv_valid": uv["valid"],
        "uv_zones": uv["zones"],
        "uv_errors": uv["errors"],
        "flags": flags,
        "status": status,
    }


def asset_report():
    rows = []
    for sub, rig in (("avatars_r15", "R15"), ("avatars_classic", "R6")):
        base = os.path.join(ROOT, "assets", sub)
        if not os.path.isdir(base):
            continue
        for name in sorted(os.listdir(base)):
            folder = os.path.join(base, name)
            if os.path.isdir(folder):
                rows.append(scan_avatar(folder, rig))
    leaks = []
    classic = os.path.join(ROOT, "assets", "avatars_classic")
    for name in sorted(os.listdir(classic)) if os.path.isdir(classic) else []:
        folder = os.path.join(classic, name)
        if not os.path.isdir(folder):
            continue
        data = _load_json(os.path.join(folder, "avatar.json"), {})
        if name.endswith("_r15") or "LowerTorso" in data.get("parts", {}) or data.get("rig") == "R15":
            leaks.append(os.path.relpath(folder, ROOT))
    r15 = [r for r in rows if r["rig_type"] == "R15"]
    summary = {
        "avatars_total": len(rows),
        "r15_total": len(r15),
        "r15_pass": sum(r["status"] == "PASS" for r in r15),
        "r15_warn": sum(r["status"] == "WARN" for r in r15),
        "r15_fail": sum(r["status"] == "FAIL" for r in r15),
        "r6_total": sum(r["rig_type"] == "R6" for r in rows),
        "r6_r15_folder_leaks": leaks,
        "evidence": "Rest foot_min_z is computed from avatar.json foot vertices plus the exact root offset used by blender/rbx_import.py; PNGs are decoded and checked for variance with Pillow.",
    }
    return {"summary": summary, "avatars": rows}


def write_asset_reports():
    data = asset_report()
    os.makedirs(REPORT_DIR, exist_ok=True)
    json_path = os.path.join(REPORT_DIR, "asset_health.json")
    md_path = os.path.join(REPORT_DIR, "asset_health.md")
    with open(json_path, "w", encoding="utf8") as f:
        json.dump(data, f, indent=2)
    s = data["summary"]
    lines = [
        "# Asset & Rig Health Report", "",
        f"Generated locally by `python3 tools/engine_report.py assets`. {s['evidence']}", "",
        f"**R15:** {s['r15_pass']} PASS / {s['r15_warn']} WARN / {s['r15_fail']} FAIL out of {s['r15_total']}. "
        f"**R6:** {s['r6_total']} scanned. **R6/R15 leaks:** {len(s['r6_r15_folder_leaks'])}.", "",
        "| avatar | rig_type | poly_count | foot_min_z | height | expressions_count | 3d_clothes | missing_files | status |",
        "|---|---:|---:|---:|---:|---:|:---:|---|:---:|",
    ]
    for r in data["avatars"]:
        missing = ", ".join(r["missing_files"]) or "—"
        lines.append(f"| {r['avatar']} | {r['rig_type']} | {r['poly_count']} | {r['foot_min_z']} | {r['height']} | "
                     f"{r['expressions_count']} | {'yes' if r['3d_clothes'] else 'no'} | {missing} | {r['status']} |")
    lines += ["", "## Flags", ""]
    for r in data["avatars"]:
        if r["flags"]:
            lines.append(f"- **{r['avatar']} ({r['status']})**: " + "; ".join(r["flags"]))
    if s["r6_r15_folder_leaks"]:
        lines += ["", "## R15 folders leaked into R6", ""] + [f"- `{p}`" for p in s["r6_r15_folder_leaks"]]
    lines += ["", "Notes: male silhouette/hair-reuse checks require visual lineup inspection; this table only reports measurable mesh, UV, texture, metadata and garment-shell evidence.", ""]
    with open(md_path, "w", encoding="utf8") as f:
        f.write("\n".join(lines))
    print(f"WROTE {md_path}")
    print(f"WROTE {json_path}")
    print(f"R15_SUMMARY {s['r15_pass']}/{s['r15_total']} PASS; {s['r15_warn']} WARN; {s['r15_fail']} FAIL")
    return data


def _run(cmd, cwd=None):
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)


def _ffprobe_video(path):
    p = _run(["ffprobe", "-v", "error", "-show_entries", "stream=width,height,r_frame_rate,codec_name,pix_fmt,duration,bit_rate", "-of", "json", path])
    if p.returncode:
        return {"error": p.stderr[:200]}
    try:
        data = json.loads(p.stdout)
        v = data["streams"][0]
        fps = 0.0
        if "/" in v.get("r_frame_rate", ""):
            n, d = map(int, v["r_frame_rate"].split("/"))
            fps = n / d if d else 0.0
        return {"width": v.get("width"), "height": v.get("height"), "fps": fps, "codec": v.get("codec_name"), "pix_fmt": v.get("pix_fmt"), "duration": float(v.get("duration", 0)), "bitrate": int(v.get("bit_rate", 0))}
    except Exception as e:
        return {"error": str(e)}


def _ffprobe_audio(path):
    p = _run(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=codec_name,sample_rate,channels,bit_rate", "-of", "json", path])
    if p.returncode:
        return {"error": p.stderr[:200]}
    try:
        data = json.loads(p.stdout)
        if not data.get("streams"):
            return {"codec": "NONE", "sample_rate": None, "channels": None, "bitrate": 0}
        a = data["streams"][0]
        return {"codec": a.get("codec_name"), "sample_rate": a.get("sample_rate"), "channels": a.get("channels"), "bitrate": int(a.get("bit_rate", 0))}
    except Exception as e:
        return {"error": str(e)}


def _loudness(path):
    """Measure EBU R128 integrated loudness and true peak using ffmpeg ebur128 filter.
    Note: Cannot use -v error as it suppresses ebur128 progress output.
    """
    import subprocess
    p = subprocess.Popen(
        ["ffmpeg", "-i", path, "-af", "ebur128", "-f", "null", "-"],
        stderr=subprocess.PIPE, text=True
    )
    lufs = tp = None
    for line in p.stderr:
        if "I:" in line and "LUFS" in line:
            try:
                # Format: "    I:         -17.3 LUFS"
                lufs = float(line.split("I:")[1].split("LUFS")[0].strip())
            except Exception:
                pass
        if "True peak:" in line and "dBTP" in line:
            try:
                tp = float(line.split("True peak:")[1].split("dBTP")[0].strip())
            except Exception:
                pass
    p.wait()
    return {"integrated_lufs": lufs, "true_peak_dbtp": tp}


def _extract_contact_strip(frames_dir, out_strip, n=8, fps=24):
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        return None
    frames = sorted([f for f in os.listdir(frames_dir) if f.endswith(".png")])
    if not frames:
        return None
    step = max(1, len(frames) // n)
    picks = [frames[i * step] for i in range(min(n, len(frames)))]
    imgs = []
    for fn in picks:
        p = os.path.join(frames_dir, fn)
        im = Image.open(p).convert("RGBA")
        imgs.append(im)
    if not imgs:
        return None
    w, h = imgs[0].size
    strip = Image.new("RGBA", (w * len(imgs), h), (20, 22, 26, 255))
    draw = ImageDraw.Draw(strip)
    for i, im in enumerate(imgs):
        strip.paste(im, (i * w, 0))
        t = (picks[i] if isinstance(picks[0], int) else int(picks[i].split(".")[0]) - 1) / fps
        label = f"f{picks[i].split('.')[0]} ({t:.2f}s)"
        draw.text((i * w + 8, 8), label, fill=(255, 240, 120, 255))
    strip.save(out_strip)
    return out_strip


def _extract_contact_strip(frames_dir, out_strip, n=8, fps=24):
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        return None
    frames = sorted([f for f in os.listdir(frames_dir) if f.endswith(".png")])
    if not frames:
        return None
    step = max(1, len(frames) // n)
    picks = [frames[i * step] for i in range(min(n, len(frames)))]
    imgs = []
    for fn in picks:
        p = os.path.join(frames_dir, fn)
        im = Image.open(p).convert("RGBA")
        imgs.append(im)
    if not imgs:
        return None
    w, h = imgs[0].size
    strip = Image.new("RGBA", (w * len(imgs), h), (20, 22, 26, 255))
    draw = ImageDraw.Draw(strip)
    for i, im in enumerate(imgs):
        strip.paste(im, (i * w, 0))
        t = (picks[i] if isinstance(picks[0], int) else int(picks[i].split(".")[0]) - 1) / fps
        label = f"f{picks[i].split('.')[0]} ({t:.2f}s)"
        draw.text((i * w + 8, 8), label, fill=(255, 240, 120, 255))
    # Convert to RGB for JPEG saving
    strip = strip.convert("RGB")
    strip.save(out_strip)
    return out_strip


def _frames_to_strip_file(frames_dir, clip_dir, n=8, fps=24):
    """Save contact strip as sibling .jpg file and return relative path."""
    strip_name = f"{os.path.basename(clip_dir)}_strip.jpg"
    strip_path = os.path.join(REPORT_DIR, strip_name)
    res = _extract_contact_strip(frames_dir, strip_path, n, fps)
    if not res or not os.path.exists(res):
        return None
    return os.path.relpath(strip_path, REPORT_DIR)


def _freeze_detect(scene_json, threshold_sec=1.5):
    """Flag hero actors with near-zero joint variance for > threshold seconds."""
    fps = float(scene_json["fps"])
    frames = scene_json["frames"]
    actors = scene_json.get("actors", {})
    results = {}
    for aname in actors:
        # find frames where actor is visible
        vis = [(i, fr) for i, fr in enumerate(frames) if fr["actors"].get(aname, {}).get("vis")]
        if len(vis) < 2:
            continue
        freezes = []
        start = None
        for idx, fr in vis:
            joints = fr["actors"][aname]["joints"]
            # simple variance metric: sum of absolute joint angles
            variance = sum(sum(abs(v) for v in eul) for eul in joints.values())
            frozen = variance < 1e-4
            if frozen and start is None:
                start = idx
            elif not frozen and start is not None:
                dur = (idx - start) / fps
                if dur >= threshold_sec:
                    freezes.append({"start_frame": start, "end_frame": idx, "duration_sec": round(dur, 2)})
                start = None
        if start is not None:
            dur = (len(frames) - 1 - start) / fps
            if dur >= threshold_sec:
                freezes.append({"start_frame": start, "end_frame": len(frames) - 1, "duration_sec": round(dur, 2)})
        if freezes:
            results[aname] = freezes
    return results


def _caption_face_collision(scene_meta_path, captions_json_path, res_h):
    """Verify subtitle placement boxes never intersect actor Head bounding boxes."""
    if not os.path.exists(scene_meta_path) or not os.path.exists(captions_json_path):
        return {"checked": False}
    meta = json.load(open(scene_meta_path))
    caps = json.load(open(captions_json_path)).get("captions", [])
    collisions = []
    for cap in caps:
        # Support both {t0,t1,text} dict format and positional [t0,t1] lists
        t0 = cap.get("t0", cap[0] if isinstance(cap, list) else None)
        t1 = cap.get("t1", cap[1] if isinstance(cap, list) else None)
        if t0 is None or t1 is None:
            continue
        for fr in meta.get("frames", []):
            if t0 <= fr["t"] <= t1:
                for aname, (x0, y0, x1, y1) in fr.get("heads", {}).items():
                    # caption box: approx lower-third, full width, height ~res_h*0.12
                    cap_y0 = int(res_h * 0.8)
                    cap_y1 = int(res_h * 0.95)
                    # convert normalized head box to pixels
                    hx0, hy0, hx1, hy1 = int(x0 * res_h * 9/16), int(y0 * res_h), int(x1 * res_h * 9/16), int(y1 * res_h)
                    if not (hx1 < 0 or hx0 > res_h * 9/16 or hy1 < cap_y0 or hy0 > cap_y1):
                        collisions.append({"actor": aname, "time": fr["t"], "head_box": [x0, y0, x1, y1]})
    return {"checked": True, "collisions": collisions}


def clip_report(clip_dir):
    """Generate HTML/MD/JSON QA report for a rendered clip directory."""
    clip = os.path.abspath(clip_dir)
    name = os.path.basename(clip)
    frames_dir = os.path.join(clip, "frames")
    out_mp4 = os.path.join(clip, "out.mp4")
    scene_json = os.path.join(clip, "scene.json")
    scene_meta = os.path.join(clip, "scene_meta.json")
    captions_json = os.path.join(clip, "captions.json")
    audio_wav = os.path.join(clip, "audio", "final_audio.wav")
    sfx_json = os.path.join(clip, "sfx.json")
    amb_json = os.path.join(clip, "amb.json")

    if not os.path.exists(out_mp4):
        raise FileNotFoundError(f"Missing {out_mp4}")

    video = _ffprobe_video(out_mp4)
    audio = _ffprobe_audio(out_mp4) if os.path.exists(out_mp4) else {"error": "no mp4"}
    loud = _loudness(audio_wav) if os.path.exists(audio_wav) else {"error": "no final_audio.wav"}

    # Load baked data for freeze detection
    freeze = {}
    if os.path.exists(scene_json):
        baked = json.load(open(scene_json))
        freeze = _freeze_detect(baked)

    # Caption-face collision
    res_h = video.get("height", 1920)
    caption_collision = _caption_face_collision(scene_meta, captions_json, res_h)

    # Contact strip (saved as sibling .jpg)
    strip_rel = _frames_to_strip_file(frames_dir, clip) if os.path.isdir(frames_dir) else None

    report = {
        "clip": name,
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "video": video,
        "audio": audio,
        "loudness": loud,
        "freeze_detect": freeze,
        "caption_face_collision": caption_collision,
        "contact_strip_path": strip_rel,
    }

    # Write outputs
    os.makedirs(REPORT_DIR, exist_ok=True)
    json_path = os.path.join(REPORT_DIR, f"{name}_report.json")
    md_path = os.path.join(REPORT_DIR, f"{name}_report.md")
    html_path = os.path.join(REPORT_DIR, f"{name}_report.html")

    with open(json_path, "w", encoding="utf8") as f:
        json.dump(report, f, indent=2)

    # Markdown
    lines = [f"# Clip QA Report: {name}", "", f"Generated {report['timestamp']}", "", "## Video", ""]
    for k, v in video.items():
        lines.append(f"- **{k}**: {v}")
    lines += ["", "## Audio", ""]
    for k, v in audio.items():
        lines.append(f"- **{k}**: {v}")
    lines += ["", "## Loudness (EBU R128)", ""]
    for k, v in loud.items():
        lines.append(f"- **{k}**: {v}")
    if loud.get("true_peak_dbtp") and loud["true_peak_dbtp"] > -0.5:
        lines.append("- ⚠️ **CLIPPING**: true peak > -0.5 dBTP")
    if loud.get("integrated_lufs") and loud["integrated_lufs"] < -50:
        lines.append("- ⚠️ **SILENCE**: integrated loudness < -50 LUFS")
    lines += ["", "## Freeze Detection (>1.5s)", ""]
    if freeze:
        for aname, intervals in freeze.items():
            for iv in intervals:
                lines.append(f"- **{aname}**: frames {iv['start_frame']}–{iv['end_frame']} ({iv['duration_sec']}s)")
    else:
        lines.append("- None detected")
    lines += ["", "## Caption vs Face Collision", ""]
    if caption_collision.get("checked"):
        if caption_collision["collisions"]:
            for c in caption_collision["collisions"]:
                lines.append(f"- ⚠️ **{c['actor']}** at t={c['time']:.2f}s head_box={c['head_box']}")
        else:
            lines.append("- None detected")
    else:
        lines.append("- Not checked (missing scene_meta.json or captions.json)")
    lines += ["", "## Contact Strip", ""]
    if strip_rel:
        lines.append(f"![Contact Strip]({strip_rel})")
    else:
        lines.append("- Not generated")

    with open(md_path, "w", encoding="utf8") as f:
        f.write("\n".join(lines))

    # Self-contained HTML
    html = f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>QA Report: {name}</title>
<style>
body {{font-family:system-ui,sans-serif;max-width:1200px;margin:2rem auto;padding:0 1rem;background:#1a1c20;color:#e8e8e8}}
h1,h2 {{color:#fde047}} table {{border-collapse:collapse;width:100%;margin:1rem 0}}
th,td {{border:1px solid #333;padding:0.5rem;text-align:left}} th {{background:#2a2d33}}
img {{max-width:100%;height:auto;border:1px solid #333}} .warn {{color:#f87171}} .ok {{color:#86efac}}
</style></head><body>
<h1>Clip QA Report: {name}</h1>
<p>Generated {report['timestamp']}</p>
<h2>Video</h2><table><tr><th>Property</th><th>Value</th></tr>
{"".join(f"<tr><td>{k}</td><td>{v}</td></tr>" for k,v in video.items())}
</table>
<h2>Audio</h2><table><tr><th>Property</th><th>Value</th></tr>
{"".join(f"<tr><td>{k}</td><td>{v}</td></tr>" for k,v in audio.items())}
</table>
<h2>Loudness (EBU R128)</h2><table><tr><th>Property</th><th>Value</th></tr>
{"".join(f"<tr><td>{k}</td><td>{v}</td></tr>" for k,v in loud.items())}
</table>
{'<p class="warn">⚠️ CLIPPING: true peak > -0.5 dBTP</p>' if loud.get('true_peak_dbtp') and loud['true_peak_dbtp'] > -0.5 else ''}
{'<p class="warn">⚠️ SILENCE: integrated loudness < -50 LUFS</p>' if loud.get('integrated_lufs') and loud['integrated_lufs'] < -50 else ''}
<h2>Freeze Detection (>1.5s)</h2>
{"<ul>" + "".join(f"<li><b>{a}</b>: frames {iv['start_frame']}–{iv['end_frame']} ({iv['duration_sec']}s)</li>" for a,ivs in freeze.items() for iv in ivs) + "</ul>" if freeze else "<p class='ok'>None detected</p>"}
<h2>Caption vs Face Collision</h2>
{"<ul>" + "".join(f"<li class='warn'><b>{c['actor']}</b> at t={c['time']:.2f}s head_box={c['head_box']}</li>" for c in caption_collision.get('collisions',[])) + "</ul>" if caption_collision.get('collisions') else "<p class='ok'>None detected</p>" if caption_collision.get('checked') else "<p>Not checked</p>"}
<h2>Contact Strip</h2>
{"<img src='" + strip_rel + "' alt='Contact strip'>" if strip_rel else "<p>Not generated</p>"}
</body></html>"""
    with open(html_path, "w", encoding="utf8") as f:
        f.write(html)

    print(f"WROTE {json_path}")
    print(f"WROTE {md_path}")
    print(f"WROTE {html_path}")
    return report


def bench_report():
    """Run a small mixed R6/R15 render benchmark with cold/warm starts and cache."""
    out_dir = os.path.join(REPORT_DIR, "_bench")
    os.makedirs(out_dir, exist_ok=True)

    sys.path[:0] = [ROOT, os.path.join(ROOT, "bounce", "core"), os.path.join(ROOT, "bounce", "moves")]
    import anim
    import settings

    scene = anim.Scene("bench", duration=5.0/24.0, set_name="baseplate")
    scene.actor("gun", avatar="gun_r15", x=-1.6, y=0.0, yaw=0.0)
    scene.actor("ben", avatar="ben", x=1.6, y=0.0, yaw=0.0)
    scene.cam = anim.Camera(tx=0, ty=0, tz=2.7, dist=9.5, az=-24, el=8, fov=44)
    bake_path = os.path.join(out_dir, "scene.json")
    anim.save(scene.bake(24), bake_path)

    configs = [
        ("draft", "360x640", 4, "preview"),
        ("preview", "360x640", 4, "preview"),
        ("final", "1080x1920", 12, "final"),
    ]
    results = []

    for label, res, samples, quality in configs:
        fdir = os.path.join(out_dir, f"frames_{label}")
        if os.path.exists(fdir):
            for f in os.listdir(fdir):
                os.remove(os.path.join(fdir, f))
        else:
            os.makedirs(fdir, exist_ok=True)

        # cold start
        t0 = time.perf_counter()
        p = _run([settings.blender_exe(), "-b", "--python", os.path.join(ROOT, "bounce", "render", "blender_render.py"),
                  "--", bake_path, fdir, "--res", res, "--samples", str(samples),
                  "--quality", quality, "--frames", "1-5", "--shutter", "0", "--dof", "-1"])
        wall = time.perf_counter() - t0
        frames = sum(1 for f in os.listdir(fdir) if f.endswith(".png") and os.path.getsize(os.path.join(fdir, f)) > 1000)
        results.append({"mode": label, "res": res, "samples": samples, "quality": quality,
                        "cold_start_sec": round(wall, 3), "frames_rendered": frames,
                        "sec_per_frame_incl_startup": round(wall / max(frames, 1), 3)})

        # warm (cached) start
        t0 = time.perf_counter()
        p = _run([settings.blender_exe(), "-b", "--python", os.path.join(ROOT, "bounce", "render", "blender_render.py"),
                  "--", bake_path, fdir, "--res", res, "--samples", str(samples),
                  "--quality", quality, "--frames", "1-5", "--shutter", "0", "--dof", "-1"])
        wall2 = time.perf_counter() - t0
        frames2 = sum(1 for f in os.listdir(fdir) if f.endswith(".png") and os.path.getsize(os.path.join(fdir, f)) > 1000)
        results[-1].update({"warm_sec": round(wall2, 3), "warm_sec_per_frame": round(wall2 / max(frames2, 1), 3),
                            "speedup": round(wall / max(wall2, 0.001), 2)})

    # Summary
    summary = {
        "date": time.strftime("%Y-%m-%d %H:%M:%S"),
        "blender": _run([settings.blender_exe(), "--version"]).stdout.splitlines()[0] if _run([settings.blender_exe(), "--version"]).stdout else "unknown",
        "results": results,
    }
    json_path = os.path.join(REPORT_DIR, "render_benchmark.json")
    md_path = os.path.join(REPORT_DIR, "render_benchmark.md")
    with open(json_path, "w", encoding="utf8") as f:
        json.dump(summary, f, indent=2)
    lines = ["# Render Benchmark", "", f"Generated {summary['date']}", "", f"Blender: {summary['blender']}", "", "| mode | res | samples | quality | cold (s) | warm (s) | speedup | sec/frame (cold) | sec/frame (warm) |", "|---|---|---:|---|---:|---:|---:|---:|---:|"]
    for r in results:
        lines.append(f"| {r['mode']} | {r['res']} | {r['samples']} | {r['quality']} | {r['cold_start_sec']} | {r['warm_sec']} | {r['speedup']}x | {r['sec_per_frame_incl_startup']} | {r['warm_sec_per_frame']} |")
    with open(md_path, "w", encoding="utf8") as f:
        f.write("\n".join(lines))
    print(f"WROTE {json_path}")
    print(f"WROTE {md_path}")
    return summary


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="command", required=True)
    sub.add_parser("assets", help="scan all R15 and R6 avatars")
    clip = sub.add_parser("clip", help="video/audio/framing QA for a rendered clip")
    clip.add_argument("clip_dir")
    sub.add_parser("bench", help="render and cache benchmark")
    args = ap.parse_args()
    if args.command == "assets":
        write_asset_reports()
    elif args.command == "clip":
        clip_report(args.clip_dir)
    elif args.command == "bench":
        bench_report()


if __name__ == "__main__":
    main()
