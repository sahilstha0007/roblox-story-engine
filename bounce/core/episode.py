#!/usr/bin/env python3
"""Per-shot cached episode renderer: Blender shot caching + FFmpeg concat + audio + face-aware captions."""
import glob
import hashlib
import json
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BOUNCE = os.path.dirname(HERE)
ROOT = os.path.dirname(BOUNCE)
sys.path[:0] = [ROOT, os.path.join(BOUNCE, "audio")]

import settings
import sfx_mixer
import captions


def _split_shots(frames):
    """Split baked frames into [(shot_idx, f0_zero, f1_zero_excl), ...] by cut index."""
    if not frames:
        return []
    shots = []
    start = 0
    cur_cut = frames[0].get("cut", 0)
    for i in range(1, len(frames)):
        c = frames[i].get("cut", 0)
        if c != cur_cut:
            shots.append((len(shots), start, i))
            start = i
            cur_cut = c
    shots.append((len(shots), start, len(frames)))
    return shots


_CODE_HASH_CACHE = {}


def _file_sha(relpath):
    """SHA-256 (12 hex) of a repo file, cached per process. Missing file -> 'missing'."""
    if relpath not in _CODE_HASH_CACHE:
        path = os.path.join(ROOT, relpath)
        try:
            with open(path, "rb") as f:
                _CODE_HASH_CACHE[relpath] = hashlib.sha256(f.read()).hexdigest()[:12]
        except OSError:
            _CODE_HASH_CACHE[relpath] = "missing"
    return _CODE_HASH_CACHE[relpath]


def _code_fingerprint(scene_json):
    """Hashes of the code that affects rendered pixels, so renderer edits bust the shot cache."""
    set_name = scene_json.get("set") or ""
    return {
        "blender_render.py": _file_sha("bounce/render/blender_render.py"),
        "vfx.py": _file_sha("bounce/render/vfx.py"),
        "manhwa_look.py": _file_sha("bounce/render/manhwa_look.py"),
        "intro_card_image.py": _file_sha("bounce/render/intro_card_image.py"),
        f"setlib/{set_name}.py": _file_sha(f"bounce/render/setlib/{set_name}.py") if set_name else "none",
    }


def _shot_hash(scene_json, f0, f1, res, samples, tod, style, shutter, dof, draft=False, draft_res="360x640", draft_fps=15, quality="preview"):
    fps = float(scene_json["fps"])
    t0, t1 = f0 / fps, f1 / fps
    payload = {
        "frames": scene_json["frames"][f0:f1],
        "effects": [e for e in scene_json.get("effects", []) if (t0 - 0.5) <= e["t"] <= (t1 + 0.5)],
        "set": scene_json.get("set"),
        "actors": scene_json.get("actors"),
        "held": scene_json.get("held"),
        "held_props": scene_json.get("held_props"),
        "props": scene_json.get("props"),
        "look": scene_json.get("look"),
        "res": res,
        "samples": samples,
        "tod": tod,
        "style": style,
        "shutter": shutter,
        "dof": dof,
        "draft": draft,
        "draft_res": draft_res,
        "draft_fps": draft_fps,
        "quality": quality,
        "code": _code_fingerprint(scene_json),
    }
    blob = json.dumps(payload, sort_keys=True).encode("utf8")
    return hashlib.sha256(blob).hexdigest()[:12]


def render_episode(
    clip_dir,
    scene_json,
    timing=None,
    res="540x960",
    samples=10,
    tod="golden",
    style="lookism_dramatic",
    shutter=0.18,
    dof=2.8,
    quality="preview",
    no_cache=False,
    draft=False,
    draft_res="360x640",
    draft_fps=15,
    bgm_cfg=None,
):
    """Render all shots with per-shot SHA-256 caching, concat, mix audio, burn captions -> out.mp4."""
    os.makedirs(clip_dir, exist_ok=True)
    cache_root = os.path.join(clip_dir, "cache")
    os.makedirs(cache_root, exist_ok=True)
    frames_all_dir = os.path.join(clip_dir, "frames")
    os.makedirs(frames_all_dir, exist_ok=True)

    bake_path = os.path.join(clip_dir, "scene.json")
    with open(bake_path, "w") as f:
        json.dump(scene_json, f)

    fps = int(scene_json["fps"])
    frames = scene_json["frames"]
    shots = _split_shots(frames)
    shot_mp4s = []
    merged_meta = {"fps": fps, "res": [int(v) for v in res.split("x")], "frames": []}

    for sidx, f0, f1 in shots:
        shot_id = f"shot_{sidx:02d}"
        h = _shot_hash(scene_json, f0, f1, res, samples, tod, style, shutter, dof, draft, draft_res, draft_fps, quality)
        sdir = os.path.join(cache_root, f"{shot_id}_{h}")
        smp4 = os.path.join(sdir, "shot.mp4")
        smeta = os.path.join(sdir, "scene_meta.json")

        if not no_cache and os.path.exists(smp4) and os.path.exists(smeta):
            print(f"[CACHE HIT] {shot_id} ({h})", flush=True)
        else:
            fdir = os.path.join(sdir, "frames")
            os.makedirs(fdir, exist_ok=True)
            cmd = [
                settings.blender_exe(), "-b",
                "--python", os.path.join(BOUNCE, "render", "blender_render.py"),
                "--", bake_path, fdir,
                "--res", res, "--samples", str(samples),
                "--frames", f"{f0 + 1}-{f1}",
                "--shutter", str(shutter),
                "--dof", str(dof),
                "--quality", quality,
                "--style", style,
            ]
            if draft:
                cmd += ["--draft", "--draft-res", draft_res, "--draft-fps", str(draft_fps)]
            if tod:
                cmd += ["--tod", tod]
            proc = subprocess.run(cmd)
            # Blender outputs frames with GLOBAL frame numbers (f0+1 through f1)
            last_png = os.path.join(fdir, f"{f1:04d}.png")
            if not os.path.exists(last_png):
                raise RuntimeError(f"Shot {shot_id} render failed (missing {last_png}, exit={proc.returncode})")
            # Copy rendered PNGs into clip frames/ for QA contact strips
            for fn in range(f0 + 1, f1 + 1):
                src_p = os.path.join(fdir, f"{fn:04d}.png")
                if os.path.exists(src_p):
                    shutil.copy2(src_p, os.path.join(frames_all_dir, f"{fn:04d}.png"))
            subprocess.run([
                "ffmpeg", "-v", "error", "-y", "-framerate", str(fps),
                "-start_number", str(f0 + 1),
                "-i", os.path.join(fdir, "%04d.png"),
                "-frames:v", str(f1 - f0),
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "17",
                smp4,
            ], check=True)

        if os.path.exists(smeta):
            sm = json.load(open(smeta))
            # Each shot's scene_meta.json has frames with GLOBAL frame numbers.
            # Just concatenate all frames from each shot (no slicing needed).
            merged_meta["frames"].extend(sm["frames"])
        shot_mp4s.append(smp4)

    meta_out = os.path.join(clip_dir, "scene_meta.json")
    print(f"DEBUG: Writing scene_meta.json to {meta_out}, frames={len(merged_meta['frames'])}")
    with open(meta_out, "w") as f:
        json.dump(merged_meta, f)
    print(f"DEBUG: scene_meta.json written, size={os.path.getsize(meta_out)}")

    # Concat shots cleanly
    concat_txt = os.path.join(clip_dir, "shots.txt")
    with open(concat_txt, "w") as f:
        for mp in shot_mp4s:
            f.write(f"file '{mp}'\n")
    silent_mp4 = os.path.join(clip_dir, "silent.mp4")
    subprocess.run([
        "ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", concat_txt,
        "-c", "copy", silent_mp4,
    ], check=True)

    return _mux_final(clip_dir, scene_json, timing, res, bgm_cfg, meta_out, silent_mp4)


def _mux_final(clip_dir, scene_json, timing, res, bgm_cfg, meta_out, silent_mp4):
    """Audio mix (dialogue+SFX+BGM) + intro overlay + caption burn -> out.mp4. No Blender."""
    # Audio mix & face-aware captions
    audio_dir = os.path.join(clip_dir, "audio")
    os.makedirs(audio_dir, exist_ok=True)
    
    # Step 1: Mix dialogue + SFX
    dialogue_wav = os.path.join(audio_dir, "dialogue.wav")
    sfx_mixer.mix_audio(scene_json, timing or {}, dialogue_wav)
    
    # Step 2: Generate SFX only (for BGM ducking)
    sfx_wav = os.path.join(audio_dir, "sfx_only.wav")
    sfx_mixer.mix_sfx_only(scene_json, sfx_wav)
    
    # Step 3: Apply BGM with silence drops and ducking (always create final_audio.wav)
    final_wav = os.path.join(audio_dir, "final_audio.wav")
    if bgm_cfg and str(bgm_cfg).strip():
        bgm_track = bgm_cfg if isinstance(bgm_cfg, str) else bgm_cfg.get("track", "default")
        import bgm
        bgm.apply_bgm_and_silence(scene_json, dialogue_wav, sfx_wav, final_wav, bgm_track)
    else:
        # No BGM - just copy dialogue+SFX to final_audio.wav
        shutil.copy2(dialogue_wav, final_wav)

    out_mp4 = os.path.join(clip_dir, "out.mp4")
    W, H = [int(v) for v in res.split("x")]

    # Detect intro_card effects from scene JSON and generate a crisp 2D overlay PNG
    intro_card_path = None
    for eff in scene_json.get("effects", []):
        if eff.get("kind") == "intro_card":
            try:
                import sys as _sys
                _sys.path.insert(0, os.path.join(BOUNCE, "render"))
                import intro_card_image as _ici
                intro_card_path = _ici.build_intro_card_image(eff.get("title", ""), width=W, height=H)
                if intro_card_path and os.path.exists(intro_card_path):
                    # Copy to clip dir with predictable name
                    dst = os.path.join(clip_dir, "intro_card.png")
                    shutil.copy2(intro_card_path, dst)
                    intro_card_path = dst
                    print(f"DEBUG: intro_card generated at {intro_card_path}")
                    break
            except Exception as e:
                print(f"WARN: intro_card generation failed: {e}")

    if timing and timing.get("words"):
        ass_path = os.path.join(clip_dir, "captions.ass")
        captions.build_ass(timing, meta_out, ass_path, res=(W, H))
        vf_parts = [f"ass={ass_path}"]
        if intro_card_path:
            ic_t0 = 0.0
            ic_t1 = 1.0
            for eff in scene_json.get("effects", []):
                if eff.get("kind") == "intro_card":
                    ic_t0 = float(eff.get("t", 0.0))
                    ic_t1 = ic_t0 + float(eff.get("dur", 0.75))
                    break
            vf_parts.append(
                f"overlay=0:0:enable='between(t,{ic_t0},{ic_t1})':format=auto"
            )
            ffmpeg_cmd = [
                "ffmpeg", "-v", "error", "-y",
                "-i", silent_mp4, "-i", intro_card_path, "-i", final_wav,
                "-filter_complex", f"[0:v][1:v]overlay=0:0:enable='between(t,{ic_t0},{ic_t1})'[vtmp];[vtmp]ass={ass_path}[vout]",
                "-map", "[vout]", "-map", "2:a",
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18",
                "-c:a", "aac", "-b:a", "192k", "-shortest", out_mp4,
            ]
        else:
            ffmpeg_cmd = [
                "ffmpeg", "-v", "error", "-y", "-i", silent_mp4, "-i", final_wav,
                "-vf", f"ass={ass_path}",
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18",
                "-c:a", "aac", "-b:a", "192k", "-shortest", out_mp4,
            ]
        subprocess.run(ffmpeg_cmd, check=True)
    else:
        if intro_card_path:
            ic_t0 = 0.0
            ic_t1 = 0.85
            for eff in scene_json.get("effects", []):
                if eff.get("kind") == "intro_card":
                    ic_t0 = float(eff.get("t", 0.0))
                    ic_t1 = ic_t0 + float(eff.get("dur", 0.75))
                    break
            subprocess.run([
                "ffmpeg", "-v", "error", "-y",
                "-i", silent_mp4, "-i", intro_card_path, "-i", final_wav,
                "-filter_complex", f"[0:v][1:v]overlay=0:0:enable='between(t,{ic_t0},{ic_t1})'[vout]",
                "-map", "[vout]", "-map", "2:a",
                "-c:v", "libx264", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "192k", "-shortest", out_mp4,
            ], check=True)
        else:
            subprocess.run([
                "ffmpeg", "-v", "error", "-y", "-i", silent_mp4, "-i", final_wav,
                "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", out_mp4,
            ], check=True)

    print("WROTE", out_mp4)
    return out_mp4


def join_episode(clip_dir, scene_json, timing=None, res="540x960", bgm_cfg=None):
    """Assemble CI-rendered chunk frames into out.mp4 (merge metas, encode, mux). No Blender.

    Expects clip_dir/chunks/chunk_*/frames/*.png (global frame numbers) and per-chunk
    scene_meta*.json next to each frames/ dir.
    """
    fps = int(scene_json.get("fps", 24))
    frames_all_dir = os.path.join(clip_dir, "frames")
    os.makedirs(frames_all_dir, exist_ok=True)

    chunks_root = os.path.join(clip_dir, "chunks")
    chunk_dirs = sorted(
        d for d in glob.glob(os.path.join(chunks_root, "chunk_*")) if os.path.isdir(d)
    )
    if not chunk_dirs:
        raise RuntimeError(f"join_episode: no chunk dirs under {chunks_root}")

    merged_frames = []
    n_copied = 0
    for cd in chunk_dirs:
        fdir = os.path.join(cd, "frames")
        if not os.path.isdir(fdir):
            fdir = cd
        for png in sorted(glob.glob(os.path.join(fdir, "*.png"))):
            shutil.copy2(png, os.path.join(frames_all_dir, os.path.basename(png)))
            n_copied += 1
        for meta_p in sorted(glob.glob(os.path.join(cd, "scene_meta*.json"))):
            try:
                merged_frames.extend(json.load(open(meta_p)).get("frames", []))
            except Exception as e:
                print(f"WARN: could not read {meta_p}: {e}")
    if n_copied == 0:
        raise RuntimeError("join_episode: no chunk frames found")

    merged_frames.sort(key=lambda f: f.get("frame", 0))
    meta_out = os.path.join(clip_dir, "scene_meta.json")
    with open(meta_out, "w") as f:
        json.dump({"fps": fps, "res": [int(v) for v in res.split("x")], "frames": merged_frames}, f)
    print(f"DEBUG: merged scene_meta.json frames={len(merged_frames)} pngs={n_copied}")

    silent_mp4 = os.path.join(clip_dir, "silent.mp4")
    subprocess.run([
        "ffmpeg", "-v", "error", "-y", "-framerate", str(fps),
        "-i", os.path.join(frames_all_dir, "%04d.png"),
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "17",
        silent_mp4,
    ], check=True)

    # Point dialogue track wavs at this machine's audio dir (prep ran elsewhere)
    if timing:
        audio_dir = os.path.join(clip_dir, "audio")
        for tr in timing.get("tracks", []):
            local = os.path.join(audio_dir, os.path.basename(tr.get("wav", "")))
            if os.path.exists(local):
                tr["wav"] = local

    return _mux_final(clip_dir, scene_json, timing, res, bgm_cfg, meta_out, silent_mp4)
