#!/usr/bin/env python3
"""Declarative one-command episode compiler for town-story-engine.

Usage:
    python3 bounce/tools/make_episode.py episodes/demo.json --draft
    python3 bounce/tools/make_episode.py episodes/demo.json --quality preview
    python3 bounce/tools/make_episode.py episodes/demo.json --quality final

Episode JSON schema:
{
  "meta": { "title": "...", "duration_sec": 30, "fps": 24, "set": "basantapur", "tod": "golden", "style": "lookism_dramatic" },
  "cast": [
    { "id": "hero", "avatar": "gun_r15", "voice": "gun_r15", "pos": [0,0], "yaw": 0 },
    { "id": "rival", "avatar": "daniel_new_r15", "voice": "daniel_new_r15", "pos": [5,0], "yaw": 180 }
  ],
  "bgm": "assets/bgm/tense_loop.wav",
  "beats": [
    { "t": 0.0, "type": "intro_card", "actor": "hero", "title": "GUN PARK // SHIRO ONI", "dur": 0.75 },
    { "t": 1.0, "type": "dialogue", "actor": "hero", "text": "This town remembers every punch." },
    { "t": 3.0, "type": "walk", "actor": "hero", "to": [10, 0], "dur": 2.0 },
    { "t": 5.5, "type": "combat", "move": "clash_exchange", "attacker": "hero", "defender": "rival", "move_type": "uppercut", "outcome": "hit" },
    { "t": 7.0, "type": "emote", "actor": "rival", "kind": "anger", "dur": 0.8 },
    { "t": 7.5, "type": "camera", "shot": "ots", "speaker": "hero", "listener": "rival" },
    { "t": 11.0, "type": "pause", "dur": 0.5 }
  ]
}

All beat times are absolute video seconds. The compiler generates multi-voice TTS + word timings,
bakes WAV-driven lip sync & gestures, compiles Director camera cuts & look_at, runs per-shot
cached batch rendering, mixes auto-SFX + BGM, burns face-aware captions, and generates the
full Clip QA Report automatically.
"""
import argparse
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import time
import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "bounce", "core"))
sys.path.insert(0, os.path.join(ROOT, "bounce", "moves"))
sys.path.insert(0, os.path.join(ROOT, "bounce", "audio"))
sys.path.insert(0, os.path.join(ROOT, "bounce", "render"))

# Load settings module
spec = importlib.util.spec_from_file_location("settings", os.path.join(ROOT, "settings.py"))
settings = importlib.util.module_from_spec(spec)
spec.loader.exec_module(settings)

import anim
import walk
import combat
import social
import act
import voice_gen
import lipsync


def _parse_args():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("episode")
    ap.add_argument("--draft", action="store_true")
    ap.add_argument("--quality", choices=["preview", "final"], default=None)
    ap.add_argument("--res", default=None)
    ap.add_argument("--samples", type=int, default=None)
    ap.add_argument("--jobs", type=int, default=3)
    ap.add_argument("--no-cache", action="store_true")
    ap.add_argument("--music-db", default="21")
    ap.add_argument("--out", default=None)
    ap.add_argument("--prep-only", action="store_true",
                    help="TTS + lip sync + bake scene.json/intro_card.png/timings.json + chunk manifest. No Blender.")
    ap.add_argument("--join-only", action="store_true",
                    help="Assemble CI-rendered chunk frames in clip_dir into out.mp4. No Blender.")
    ap.add_argument("--chunk-frames", type=int, default=20,
                    help="Frames per CI render chunk (1-based manifest, default 20)")
    ap.add_argument("--outlines", choices=["on", "off"], default=None,
                    help="Manhwa outline/cel pass for CI chunks (default: on for cel styles)")
    return ap.parse_args()


def _load_ep(path):
    with open(path, encoding="utf8") as f:
        return json.load(f)


def _synth_dialogue(ep, clip_dir):
    """Generate multi-voice TTS + word timings -> audio/dialogue_timing.json + per-line WAVs + vo.wav."""
    audio_dir = os.path.join(clip_dir, "audio")
    os.makedirs(audio_dir, exist_ok=True)

    lines = []
    for beat in ep.get("beats", []):
        if beat.get("type") == "dialogue":
            actor_id = beat["actor"]
            voice = next((c["voice"] for c in ep["cast"] if c["id"] == actor_id), "narrator")
            t0 = beat["t"]
            text = beat["text"]
            lines.append((voice, t0, text))

    if not lines:
        # Create silent vo.wav for clips with no dialogue
        import wave
        SR = 24000
        duration = ep["meta"]["duration_sec"]
        n = int(duration * SR)
        silence = b'\x00' * (n * 2)
        with wave.open(os.path.join(audio_dir, "vo.wav"), "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(SR)
            wf.writeframes(silence)
        with open(os.path.join(clip_dir, "timings.json"), "w") as f:
            json.dump({"words": [], "times": [], "duration": ep["meta"]["duration_sec"],
                       "tts_fallback": False}, f)
        return {"duration": ep["meta"]["duration_sec"], "tracks": [], "words": [], "tts_fallback": False}

    timing = voice_gen.build_dialogue_tracks(lines, audio_dir)

    # Concatenate all dialogue lines into vo.wav at correct timing
    import wave
    SR = 24000
    duration = ep["meta"]["duration_sec"]
    total_samples = int(duration * SR)
    vo = np.zeros(total_samples, dtype=np.float32)
    for tr in timing["tracks"]:
        wav_path = tr["wav"]
        with wave.open(wav_path, "rb") as wf:
            assert wf.getframerate() == SR
            assert wf.getnchannels() == 1
            samples = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
        start = int(tr["t0"] * SR)
        end = min(start + len(samples), total_samples)
        vo[start:end] += samples[:end-start]

    vo = np.clip(vo, -1.0, 1.0)
    with wave.open(os.path.join(audio_dir, "vo.wav"), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes((vo * 32767.0).astype(np.int16).tobytes())

    # Write timings.json for story_render compatibility
    with open(os.path.join(clip_dir, "timings.json"), "w") as f:
        json.dump({"words": [w["word"] for w in timing["words"]],
                   "times": [[w["t0"], w["t1"]] for w in timing["words"]],
                   "duration": timing["duration"],
                   "tts_fallback": bool(timing.get("tts_fallback", False))}, f)
    return timing


def _build_scene(ep, timing):
    """Compile Director + moves into a single anim.Scene with all beats."""
    meta = ep["meta"]
    fps = meta.get("fps", 24)
    duration = meta["duration_sec"]
    set_name = meta.get("set", "baseplate")

    S = anim.Scene(ep["meta"].get("title", "episode"), duration=duration, set_name=set_name)
    if "look" in meta:
        S.look = meta["look"]
    # tod is passed via --tod flag to renderer, not stored in scene.look
    # style is passed via --style flag to renderer, not stored in scene

    actors = {}
    for c in ep["cast"]:
        a = S.actor(c["id"], avatar=c["avatar"], x=c.get("pos", [0,0])[0], y=c.get("pos", [0,0])[1], yaw=c.get("yaw", 0))
        actors[c["id"]] = a

    # Map voice->actor for lip sync
    voice_map = {c["voice"]: c["id"] for c in ep["cast"]}

    for beat in ep.get("beats", []):
        t = beat["t"]
        btype = beat["type"]
        if btype == "dialogue":
            a = actors[beat["actor"]]
            a.talking(t, beat.get("t_end", t + 1.0))
            a.face(t, beat.get("face", "neutral"))
            social.gesture_explain(a, t, beat.get("t_end", t + 1.0), energy=beat.get("energy", 0.8))
        elif btype == "walk":
            a = actors[beat["actor"]]
            walk.walk(a, t, beat["to"][0], beat["to"][1], scene=S, gait=beat.get("gait", "walk"))
        elif btype == "combat":
            if beat.get("move") == "clash_exchange":
                attacker = actors[beat["attacker"]]
                defender = actors[beat["defender"]]
                combat.clash_exchange(attacker, defender, t, move=beat.get("move_type", "uppercut"),
                                      outcome=beat.get("outcome", "hit"), scene=S,
                                      director=S.director if S.director is not None else None)
        elif btype == "emote":
            a = actors[beat["actor"]]
            a.emote(t, beat.get("kind", "excl"), duration=beat.get("dur", 0.8))
        elif btype == "camera":
            if S.director is None:
                from bounce.core import director
                S.director = director.Director(S)
            d = S.director
            if beat.get("shot") == "ots":
                d.shot_ots(t, beat.get("t_end", t + 2.0), actors[beat["speaker"]], actors[beat["listener"]])
            elif beat.get("shot") == "closeup":
                d.shot_closeup(t, beat.get("t_end", t + 2.0), actors[beat["actor"]])
            elif beat.get("shot") == "wide":
                d.shot_wide(t, beat.get("t_end", t + 2.0), actors[beat["actor"]])
            elif beat.get("shot") == "two_shot":
                d.shot_two_shot(t, beat.get("t_end", t + 2.0), actors[beat["a"]], actors[beat["b"]])
        elif btype == "intro_card":
            a = actors[beat["actor"]]
            a.face(t, "neutral")
            S.effect(t, "intro_card", actor=a.name, title=beat.get("title", ""), dur=beat.get("dur", 0.75))
        elif btype == "pause":
            pass

    # Keep every actor alive: full-length idle breathe layered under dialogue/combat
    for a in actors.values():
        act.idle_breathe(a, 0.0, duration)

    return S


def _render_episode(clip_dir, scene, args, timing=None, bgm_cfg=None):
    """Render using bounce/core/episode.py render_episode (per-shot cached, single scene)."""
    from bounce.core.episode import render_episode

    # Note: scene is already baked in main() after lip sync
    baked = scene.bake(24)
    print(f"DEBUG: baked look={baked.get('look')}, tod={baked.get('tod')}, style={baked.get('style')}")
    res = "360x640" if args.draft else ("540x960" if args.quality == "preview" else "1080x1920")
    samples = 4 if args.draft else (8 if args.quality == "preview" else 32)
    quality = "preview" if args.draft or args.quality == "preview" else "final"
    # tod and style from episode.json meta, with fallbacks
    tod = baked.get("tod", "golden")
    style = baked.get("style", "lookism_dramatic")
    base_look = baked.get("look", "day")

    # Render using the cached episode renderer
    out_mp4 = render_episode(
        clip_dir=clip_dir,
        scene_json=baked,
        res=res,
        samples=samples,
        tod=tod,
        style=base_look,
        shutter=0.18,
        dof=2.8,
        quality=quality,
        no_cache=args.no_cache,
        draft=args.draft,
        draft_res="360x640",
        draft_fps=15,
        timing=timing,
        bgm_cfg=bgm_cfg,
    )
    print(f"Rendered -> {out_mp4}")

    # Generate QA report
    _run_qa_report(clip_dir)


def _run_qa_report(clip_dir):
    """Generate the full clip QA report."""
    subprocess.run([sys.executable, os.path.join(ROOT, "tools", "engine_report.py"), "clip", clip_dir], check=True)


def _resolve_render_params(ep, baked, args):
    """Effective res/samples/style/tod/outlines for prep manifest + CI chunks."""
    meta = ep.get("meta", {})
    quality = "final" if getattr(args, "quality", None) == "final" else "preview"
    res = args.res or ("540x960" if quality == "preview" else "1080x1920")
    samples = args.samples or (8 if quality == "preview" else 32)
    style = meta.get("style") or (baked or {}).get("style") or "manhwa_cel"
    tod = meta.get("tod") or (baked or {}).get("tod") or "golden"
    outlines = args.outlines or ("on" if style in ("manhwa_cel", "lookism_dramatic") else "off")
    return dict(quality=quality, res=res, samples=int(samples), style=style, tod=tod, outlines=outlines)


def _prep_only(ep, clip_dir, baked, args):
    """CI prep: write scene.json + intro_card.png + 1-based chunk manifest. Zero Blender."""
    params = _resolve_render_params(ep, baked, args)
    W, H = [int(v) for v in params["res"].split("x")]

    bake_path = os.path.join(clip_dir, "scene.json")
    with open(bake_path, "w") as f:
        json.dump(baked, f)

    # Intro card PNG (same generator the join-time mux uses)
    for eff in baked.get("effects", []):
        if eff.get("kind") == "intro_card":
            try:
                import intro_card_image as _ici
                src = _ici.build_intro_card_image(eff.get("title", ""), width=W, height=H)
                if src and os.path.exists(src):
                    import shutil as _sh
                    _sh.copy2(src, os.path.join(clip_dir, "intro_card.png"))
                    print(f"DEBUG: intro_card generated at {os.path.join(clip_dir, 'intro_card.png')}")
            except Exception as e:
                print(f"WARN: intro_card generation failed: {e}")
            break

    fps = int(baked.get("fps", ep["meta"].get("fps", 24)))
    n_frames = len(baked.get("frames", []))
    chunk_frames = max(1, int(args.chunk_frames or 20))
    chunks = []
    for start in range(0, n_frames, chunk_frames):
        chunks.append({
            "chunk": f"chunk_{len(chunks):02d}",
            "f0": start + 1,  # 1-based, matches blender_render --frames
            "f1": min(start + chunk_frames, n_frames),
        })
    manifest = dict(
        episode=os.path.basename(args.episode),
        fps=fps,
        n_frames=n_frames,
        chunk_frames=chunk_frames,
        shutter=0.18,
        dof=2.8,
        chunks=chunks,
        **params,
    )
    manifest_path = os.path.join(clip_dir, "chunk_manifest.json")
    with open(manifest_path, "w") as f:
        json.dump(manifest, f, indent=2)
    print(f"PREP_ONLY_DONE manifest={manifest_path} chunks={len(chunks)} frames={n_frames} "
          f"res={params['res']} samples={params['samples']} style={params['style']} tod={params['tod']} outlines={params['outlines']}")
    return manifest_path


def _join_only(ep, clip_dir, args):
    """CI join: merge downloaded chunk frames + mux audio/captions. Zero Blender."""
    from bounce.core.episode import join_episode

    bake_path = os.path.join(clip_dir, "scene.json")
    if not os.path.exists(bake_path):
        raise FileNotFoundError(f"--join-only needs {bake_path} (run --prep-only first / download prep artifact)")

    scene_json = json.load(open(bake_path))
    timing = None
    dt_path = os.path.join(clip_dir, "audio", "dialogue_timing.json")
    if os.path.exists(dt_path):
        timing = json.load(open(dt_path))
    elif os.path.exists(os.path.join(clip_dir, "timings.json")):
        tj = json.load(open(os.path.join(clip_dir, "timings.json")))
        timing = {
            "duration": tj.get("duration", ep["meta"].get("duration_sec", 0)),
            "tracks": [],
            "words": [{"word": w, "t0": t[0], "t1": t[1], "speaker": "narrator"}
                      for w, t in zip(tj.get("words", []), tj.get("times", []))],
            "tts_fallback": tj.get("tts_fallback", False),
        }

    params = _resolve_render_params(ep, scene_json, args)
    manifest_path = os.path.join(clip_dir, "chunk_manifest.json")
    if os.path.exists(manifest_path):
        man = json.load(open(manifest_path))
        if not args.res and man.get("res"):
            params["res"] = man["res"]

    out_mp4 = join_episode(clip_dir, scene_json, timing=timing, res=params["res"], bgm_cfg=ep.get("bgm"))
    print(f"Rendered -> {out_mp4}")
    _run_qa_report(clip_dir)
    print("4/5 Done!")
    print(f"Output: {clip_dir}/out.mp4")


def main():
    args = _parse_args()
    ep = _load_ep(args.episode)

    clip_name = os.path.splitext(os.path.basename(args.episode))[0]
    clip_dir = args.out or os.path.join(ROOT, "bounce", "clips", clip_name)
    os.makedirs(clip_dir, exist_ok=True)

    if args.join_only:
        print(f"=== Join-only episode: {clip_name} ===")
        _join_only(ep, clip_dir, args)
        return

    print(f"=== Compiling episode: {clip_name} ===")
    print(f"Output: {clip_dir}")

    # 1. Synthesize dialogue + word timings
    print("1/5 Synthesizing multi-voice TTS...")
    timing = _synth_dialogue(ep, clip_dir)

    # 2. Build scene (Director + moves + lip sync)
    print("2/5 Building scene with Director & moves...")
    scene = _build_scene(ep, timing)

    # 3. Apply lip sync (WAV-driven talking_a/talking_o + head nods)
    print("  Applying lip sync...")
    baked = scene.bake(24)
    # Build voice->actor map from cast
    voice_to_actor = {c["voice"]: c["id"] for c in ep["cast"]}
    for tr in timing.get("tracks", []):
        tr["actor"] = voice_to_actor.get(tr["speaker"], tr["speaker"])
    lipsync.apply_lipsync(baked, timing["tracks"])

    if args.prep_only:
        print("3/5 Prep-only (TTS + bake + manifest, no Blender)...")
        _prep_only(ep, clip_dir, baked, args)
        print("4/5 Done!")
        print(f"Manifest: {clip_dir}/chunk_manifest.json")
        return

    # 4. Render (includes QA report)
    print("3/5 Rendering + QA...")
    _render_episode(clip_dir, scene, args, timing, ep.get("bgm"))

    print("4/5 Done!")
    print(f"Output: {clip_dir}/out.mp4")
    print(f"Report: {ROOT}/bounce/out/reports/{clip_name}_report.html")


if __name__ == "__main__":
    main()
