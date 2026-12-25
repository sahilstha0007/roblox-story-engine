#!/usr/bin/env python3
"""Pixel-level verification for rendered episodes.

Usage:
    python3 tools/verify_ep_pixels.py [clip_dir]

Checks (all must pass, exit 0 on success, 1 on any failure):
  1. out.mp4 exists, non-empty, streams probed (codec/size/duration)
  2. Head boxes at t=1.6s (gun) and t=4.4s (daniel) from scene_meta.json
     contain >= 25% skin-toned pixels (R>140, G>95, B>70, R>B)
  3. captions.ass parses; every consecutive Dialogue line pair is
     non-overlapping: a.end <= b.start
  4. captions.json exists; frame-level caption-vs-head collision count == 0
  5. intro_card.png exists; has non-zero alpha in the horizontal center band
     and visible near-white title pixels
  6. Rendered frame at t=0.3s contains the visible banner (near-white pixels
     present in the middle band)
"""
import json
import os
import re
import subprocess
import sys
import tempfile

import numpy as np
from PIL import Image

CLIP = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "bounce/clips/test_manhwa_ep")
OUT_MP4 = os.path.join(CLIP, "out.mp4")
SCENE_META = os.path.join(CLIP, "scene_meta.json")
CAPTIONS_ASS = os.path.join(CLIP, "captions.ass")
CAPTIONS_JSON = os.path.join(CLIP, "captions.json")
INTRO_CARD = os.path.join(CLIP, "intro_card.png")

results = []

def check(name, ok, detail=""):
    results.append((name, bool(ok), detail))
    tag = "PASS" if ok else "FAIL"
    print(f"[{tag}] {name}" + ((" -- " + detail) if detail else ""))

def fail_fast_note():
    return all(ok for _, ok, _ in results)

# ---------- 1. out.mp4 exists + ffprobe ----------
size = os.path.getsize(OUT_MP4) if os.path.exists(OUT_MP4) else 0
check("out.mp4 exists and non-empty", size > 0, f"{OUT_MP4} ({size} bytes)")

video_stream = None
audio_stream = None
duration = None
W = H = None
if size > 0:
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-print_format", "json", "-show_streams", "-show_format", OUT_MP4],
        capture_output=True, text=True)
    try:
        pj = json.loads(probe.stdout)
        for s in pj.get("streams", []):
            if s.get("codec_type") == "video":
                video_stream = s
                W, H = int(s["width"]), int(s["height"])
            elif s.get("codec_type") == "audio":
                audio_stream = s
        duration = float(pj.get("format", {}).get("duration", 0.0))
    except Exception as e:
        print("ffprobe parse error:", e)
    print("  video:", (video_stream or {}).get("codec_name"), f"{W}x{H}", "duration:", duration)
    print("  audio:", (audio_stream or {}).get("codec_name"), (audio_stream or {}).get("sample_rate"), "Hz")
    check("ffprobe: video stream present", video_stream is not None)
    check("ffprobe: audio stream present", audio_stream is not None)
    check("ffprobe: duration ~10s", duration is not None and abs(duration - 10.0) < 1.0, f"duration={duration}")

# ---------- extract frames ----------
tmpdir = tempfile.mkdtemp(prefix="verify_ep_")
def grab_frame(t, name):
    p = os.path.join(tmpdir, name)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(t), "-i", OUT_MP4,
                    "-frames:v", "1", p], check=True)
    return p

frames = {}
if size > 0:
    for t, nm in ((0.3, "f03.png"), (1.6, "f16.png"), (4.4, "f44.png")):
        try:
            frames[t] = grab_frame(t, nm)
        except Exception as e:
            print(f"WARN: could not extract frame @ {t}s: {e}")

# ---------- 2. head-box skin-tone assertions ----------
scene_meta = json.load(open(SCENE_META)) if os.path.exists(SCENE_META) else {"frames": []}
meta_frames = scene_meta.get("frames", [])

def nearest_meta(t):
    best, bd = None, 1e9
    for fr in meta_frames:
        d = abs(fr.get("t", 1e9) - t)
        if d < bd:
            bd, best = d, fr
    return best

def skin_fraction(png_path, box_xyxy):
    im = np.asarray(Image.open(png_path).convert("RGB")).astype(np.int32)
    h, w = im.shape[:2]
    x0, y0, x1, y1 = box_xyxy
    X0, X1 = max(0, int(x0 * w)), min(w, int(x1 * w))
    Y0, Y1 = max(0, int(y0 * h)), min(h, int(y1 * h))
    if X1 - X0 < 4 or Y1 - Y0 < 4:
        return 0.0, (X0, Y0, X1, Y1), im.shape
    crop = im[Y0:Y1, X0:X1]
    skin = ((crop[:, :, 0] > 140) & (crop[:, :, 1] > 95) & (crop[:, :, 2] > 70) &
            (crop[:, :, 0] > crop[:, :, 2]))
    return float(skin.mean()), (X0, Y0, X1, Y1), im.shape

head_checks = [(1.6, "gun"), (4.4, "daniel")]
for t, actor in head_checks:
    if t not in frames:
        check(f"head skin @ {t}s ({actor})", False, "frame extraction failed")
        continue
    fr = nearest_meta(t)
    box = (fr or {}).get("heads", {}).get(actor)
    if not box:
        check(f"head skin @ {t}s ({actor})", False, "no head box in scene_meta.json")
        continue
    frac, pxbox, shape = skin_fraction(frames[t], box)
    check(f"head skin @ {t}s ({actor})", frac >= 0.25,
          f"skin={frac*100:.1f}% box_px={pxbox} frame={shape[1]}x{shape[0]} (need >= 25%)")

# ---------- 3. .ass non-overlap ----------
def ass_time(s):
    h, m, rest = s.split(":")
    return int(h) * 3600 + int(m) * 60 + float(rest)

if os.path.exists(CAPTIONS_ASS):
    raw_lines = []
    for line in open(CAPTIONS_ASS, encoding="utf8"):
        line = line.rstrip("\n")
        if line.startswith("Dialogue:"):
            parts = line.split(",", 9)
            try:
                raw_lines.append((ass_time(parts[1]), ass_time(parts[2]), parts[9] if len(parts) > 9 else ""))
            except Exception as e:
                print("  unparseable Dialogue line:", line, "->", e)
    raw_lines.sort(key=lambda r: (r[0], r[1]))
    print("  parsed", len(raw_lines), "Dialogue lines:")
    for st, en, txt in raw_lines:
        plain = re.sub(r"\{[^}]*\}", "", txt)
        print(f"    {st:6.2f} -> {en:6.2f}  {plain}")
    ok = all(raw_lines[i][1] <= raw_lines[i + 1][0] for i in range(len(raw_lines) - 1))
    worst = min((raw_lines[i + 1][0] - raw_lines[i][1] for i in range(len(raw_lines) - 1)), default=0.0)
    check("captions.ass non-overlap", ok and len(raw_lines) > 0,
          f"min gap between consecutive lines = {worst:.3f}s")
else:
    check("captions.ass exists", False, CAPTIONS_ASS)

# ---------- 4. captions.json + head-collision ----------
if os.path.exists(CAPTIONS_JSON):
    caps = json.load(open(CAPTIONS_JSON)).get("captions", [])
    fw = float(W) if W else 540.0
    fh = float(H) if H else 960.0
    collisions = []
    for cap in caps:
        t0, t1 = cap.get("t0"), cap.get("t1")
        if t0 is None:
            continue
        for fr in meta_frames:
            if t0 <= fr.get("t", -1) <= t1:
                for aname, (x0, y0, x1, y1) in fr.get("heads", {}).items():
                    hx0, hx1 = x0 * fw, x1 * fw
                    hy0, hy1 = y0 * fh, y1 * fh
                    cap_y0, cap_y1 = int(fh * 0.80), int(fh * 0.95)
                    if not (hx1 < 0 or hx0 > fw or hy1 < cap_y0 or hy0 > cap_y1):
                        collisions.append({"actor": aname, "t": fr.get("t")})
    check("caption<->head collisions == 0", len(collisions) == 0,
          f"{len(collisions)} collision(s)" + (f" e.g. {collisions[:3]}" if collisions else ""))
    print(f"  captions.json: {len(caps)} caption entries")
else:
    check("captions.json exists", False, CAPTIONS_JSON)

# ---------- 5. intro_card.png checks ----------
if os.path.exists(INTRO_CARD):
    im = Image.open(INTRO_CARD).convert("RGBA")
    arr = np.asarray(im)
    h, w = arr.shape[:2]
    alpha = arr[:, :, 3]
    band = alpha[:, int(w * 0.10): int(w * 0.90)]
    opaque_frac = float((band > 10).mean())
    white = ((arr[:, :, 0] > 200) & (arr[:, :, 1] > 200) & (arr[:, :, 2] > 200) & (arr[:, :, 3] > 128))
    white_n = int(white.sum())
    print(f"  intro_card.png {w}x{h}  center-band opaque frac={opaque_frac*100:.1f}%  near-white px={white_n}")
    check("intro_card.png non-zero alpha in 10-90% center band", opaque_frac > 0.01,
          f"opaque fraction={opaque_frac*100:.1f}%")
    check("intro_card.png has visible (near-white) title pixels", white_n > 100, f"white px={white_n}")
else:
    check("intro_card.png exists", False, INTRO_CARD)

# ---------- 6. t=0.3s frame shows the banner ----------
if 0.3 in frames:
    im = np.asarray(Image.open(frames[0.3]).convert("RGB")).astype(np.int32)
    h, w = im.shape[:2]
    mid = im[int(h * 0.30): int(h * 0.70), :, :]
    near_white = ((mid[:, :, 0] > 180) & (mid[:, :, 1] > 180) & (mid[:, :, 2] > 180)).sum()
    dark_scene = (mid.mean(axis=2) < 90).mean()
    print(f"  t=0.3s frame: near-white px in middle band={near_white}, dark fraction={dark_scene*100:.1f}%")
    check("t=0.3s frame shows banner (title text visible)", near_white > 150,
          f"near-white px={near_white}")

print()
n_fail = sum(1 for _, ok, _ in results if not ok)
print(f"RESULT: {len(results) - n_fail}/{len(results)} checks passed")
sys.exit(0 if n_fail == 0 else 1)
