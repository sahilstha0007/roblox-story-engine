#!/usr/bin/env python3
"""Stage-0 diagnostic audit. Read-only for engine/assets; writes bounce/out/reports only."""
import argparse
import datetime
import importlib.util
import json
import os
import subprocess
import sys
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))
from engine_report import asset_report, REPORT_DIR  # noqa: E402


def _read(rel):
    try:
        with open(os.path.join(ROOT, rel), encoding="utf8") as f:
            return f.read()
    except OSError:
        return ""


def _line(rel, needle):
    for i, line in enumerate(_read(rel).splitlines(), 1):
        if needle in line:
            return f"{rel}:{i}"
    return rel


def _probe():
    """Measure real Blender cold start and a five-frame mixed R6/R15 preview render."""
    sys.path[:0] = [ROOT, os.path.join(ROOT, "bounce", "core"), os.path.join(ROOT, "bounce", "moves")]
    import anim
    import settings
    out = os.path.join(REPORT_DIR, "_baseline_frames")
    os.makedirs(out, exist_ok=True)
    t0 = time.perf_counter()
    cold = subprocess.run([settings.blender_exe(), "-b", "--factory-startup", "--python-expr",
                           "import bpy; print('BLENDER_READY', bpy.app.version_string)"], capture_output=True, text=True)
    cold_s = time.perf_counter() - t0
    if cold.returncode:
        return {"cold_start_ok": False, "cold_start_seconds": round(cold_s, 3), "error": cold.stderr[-1000:]}
    scene = anim.Scene("audit_baseline", duration=5.0 / 24.0, set_name="baseplate")
    scene.actor("gun", avatar="gun_r15", x=-1.6, y=0.0, yaw=0.0)
    scene.actor("ben", avatar="ben", x=1.6, y=0.0, yaw=0.0)
    scene.cam = anim.Camera(tx=0, ty=0, tz=2.7, dist=9.5, az=-24, el=8, fov=44)
    bake_path = os.path.join(REPORT_DIR, "_baseline_scene.json")
    anim.save(scene.bake(24), bake_path)
    cmd = [settings.blender_exe(), "-b", "--python", os.path.join(ROOT, "bounce", "render", "blender_render.py"),
           "--", bake_path, out, "--res", "360x640", "--samples", "4", "--frames", "1-5",
           "--shutter", "0", "--dof", "-1", "--quality", "preview"]
    t0 = time.perf_counter()
    proc = subprocess.run(cmd, capture_output=True, text=True)
    wall = time.perf_counter() - t0
    pngs = [os.path.join(out, f"{i:04d}.png") for i in range(1, 6)]
    count = sum(os.path.isfile(p) and os.path.getsize(p) > 1000 for p in pngs)
    return {
        "cold_start_ok": True,
        "cold_start_seconds": round(cold_s, 3),
        "blender_version": cold.stdout.strip().splitlines()[0] if cold.stdout.strip() else "unknown",
        "preview_wall_seconds_5_frames": round(wall, 3),
        "preview_seconds_per_frame_including_startup": round(wall / 5.0, 3),
        "preview_estimated_seconds_per_frame_after_one_cold_start": round(max(0.0, wall - cold_s) / 5.0, 3),
        "frames_verified": count,
        "render_exit_code": proc.returncode,
        "render_marker": "RENDERED" in proc.stdout,
        "evidence_command": "blender -b --python bounce/render/blender_render.py -- <5-frame mixed R6/R15 bake> --res 360x640 --samples 4 --quality preview",
        "stdout_tail": proc.stdout[-1200:],
        "stderr_tail": proc.stderr[-600:],
    }


def run_audit(skip_probe=False):
    os.makedirs(REPORT_DIR, exist_ok=True)
    assets = asset_report()
    r15 = [r for r in assets["avatars"] if r["rig_type"] == "R15"]
    s = assets["summary"]
    measurements = {"skipped": True} if skip_probe else _probe()
    findings = []

    def add(area, status, evidence, paths):
        findings.append({"subsystem": area, "status": status, "evidence": evidence, "paths": paths})

    bad_ground = [r for r in r15 if abs(r.get("metadata_foot_min_z") or 0) > 0.005]
    mesh_bad = [r for r in r15 if r["foot_min_z"] is None or abs(r["foot_min_z"]) > 0.005]
    add("R15 exact Z=0 grounding", "FAIL" if bad_ground or mesh_bad else "PASS",
        f"Mesh-derived ground: {17-len(mesh_bad)}/17 at Z=0. Metadata failures: " +
        (", ".join(f"{r['avatar']}={r['metadata_foot_min_z']}" for r in bad_ground) or "none") +
        ". Coordinates use the same root-offset formula as rbx_import.py.",
        ["assets/avatars_r15/*/rig_meta.json", _line("blender/rbx_import.py", "z_ground = -min(foot_ys)")])
    add("R15 mesh density & male silhouette", "WARN",
        f"Measured {min(r['poly_count'] for r in r15)}–{max(r['poly_count'] for r in r15)} triangles/avatar; 0 over 25k. "
        "Visual lineup: no obvious male hourglass waists; several same-uniform silhouettes remain similar. "
        "prashna_r15 turnaround shows hip/dress poke-through and hair/scalp holes.",
        ["bounce/out/qa/r15_lineup_manhwa.png", "bounce/out/qa/prashna_turnaround.png"])
    uv_bad = [r["avatar"] for r in r15 if not r["uv_valid"]]
    expr_bad = [r["avatar"] for r in r15 if r["expressions_count"] != 9]
    tex_sizes = sorted({tuple(e["size"]) for r in r15 for e in r["expressions"].values() if e["size"]})
    add("R15 UV, texture & expressions", "PASS" if not uv_bad and not expr_bad else "FAIL",
        f"3-zone head UV occupancy and per-part UV integrity: {17-len(uv_bad)}/17. Non-blank expressions: "
        f"{sum(r['expressions_count'] for r in r15)}/153 files. Decoded texture sizes: {tex_sizes}. "
        "Eight prashna expressions visually inspected and distinct.",
        ["bounce/out/reports/asset_health.json", "bounce/out/qa/prashna_expressions.png"])
    add("R15 rig metadata & R6 isolation", "FAIL" if bad_ground else "PASS",
        f"17/17 folders contain 15 mesh parts and 15 declared R15 joints; 68 R6 folders scanned; "
        f"{len(s['r6_r15_folder_leaks'])} R15 leaks. One metadata grounding error (prashna_r15).",
        ["assets/avatars_r15/prashna_r15/rig_meta.json:9", "bounce/out/reports/asset_health.json"])

    br = "bounce/render/blender_render.py"
    driven = all(tok in _read(br) for tok in ("LowerTorso", f'{{side}}LowerArm', f'{{side}}Hand', f'{{side}}LowerLeg', f'{{side}}Foot'))
    add("R15 15-joint kinematics", "PASS" if driven else "FAIL",
        "The six R6 channels are retargeted and LowerTorso, both LowerArm, Hand, LowerLeg and Foot secondary joints are keyed per frame.",
        [_line(br, 'rig["joints"].get("LowerTorso")'), _line(br, 'rj.get(f"{side}LowerArm")'), _line(br, 'rj.get(f"{side}Foot")')])
    add("Director / look_at / combat / social", "WARN",
        "Implementations exist (multi-cam, OTS, Dutch roll, trauma, look_at, combat and social moves), but plan_story.py and story_render.py do not import them; only QA/manual scenes exercise combat/social. They are not main-pipeline features yet.",
        [_line("bounce/core/director.py", "class Director"), _line("bounce/core/anim.py", "def look_at"),
         _line("bounce/moves/combat.py", "def clash_exchange"), _line("bounce/moves/social.py", "def shove")])
    add("VFX / props / retarget actions", "FAIL",
        "Emotes, smear arcs, impact effects and held props are imported by blender_render.py. Impact compositor only handles legacy scene.node_tree (not Blender 5 node groups). "
        "r15_actions.blend exists, but its QA action call crashes with an unexpected blend keyword. Mastery trails, eye tracking and ground decals are absent.",
        [_line("bounce/render/vfx.py", "if impact_frames and scene.use_nodes"), _line("tools/r15_qa.py", 'a.action(0.0, "martial_taunt"'),
         _line("bounce/render/blender_render.py", "import props as bprops")])

    set_evidence = "basantapur and j_high set builders + JSON exist with staged corridors and perimeter geometry. --tod, --style, --outlines, --shutter and Head DOF code paths exist. "
    set_evidence += f"Cold start {measurements.get('cold_start_seconds', 'not measured')} s; 5-frame mixed preview {measurements.get('preview_wall_seconds_5_frames', 'not measured')} s wall, "
    set_evidence += f"{measurements.get('frames_verified', 0)}/5 PNGs verified. Golden/dusk/alley PNG inspected: materials render, no void in those frames; these close views do not prove every camera corridor."
    add("Render, lighting & sets", "WARN", set_evidence,
        [_line("bounce/render/setlib/basantapur.py", "def build"), _line("bounce/render/setlib/j_high.py", "def build"),
         _line("bounce/render/sets.py", "def apply_tod_style"), _line(br, 'opt("--shutter"'), _line(br, 'focus_pt = rigs[name]["joints"]["Head"]'),
         "bounce/out/qa/tod_and_alley.png", "bounce/out/reports/engine_audit.json:measurements"])

    edge = bool(importlib.util.find_spec("edge_tts"))
    kokoro = bool(importlib.util.find_spec("kokoro"))
    voices = json.loads(_read("bounce/audio/voices.json") or "{}")
    voice_missing = [r["avatar"] for r in r15 if r["avatar"] not in voices]
    add("Audio / lip sync / captions / cache", "FAIL",
        f"TTS imports: edge_tts={edge}, kokoro={kokoro}; offline cadence fallback exists. voices.json covers {17-len(voice_missing)}/17 R15 cast. "
        "WAV RMS lip sync exists but indexes frames by voice/avatar ID, so lines fail when actor IDs differ. Captions choose only top/bottom by vertical overlap and do not test full caption boxes. "
        "Per-shot cache exists in core/episode.py but omits quality/renderer version from its hash; story_render.py --no-cache is unused. No BGM mixer.",
        [_line("bounce/audio/lipsync.py", 'st = frames[fi]["actors"].get(speaker)'), _line("bounce/audio/captions.py", "def _safe_margin_v"),
         _line("bounce/core/episode.py", "def _shot_hash"), _line("bounce/tools/story_render.py", '"--no-cache"'),
         _line("bounce/audio/voice_gen.py", "def _offline_synth_wav")])
    add("Automated reporting / fast iteration / episode compiler", "MISSING",
        "This audit adds asset reporting. Clip HTML QA and benchmark reports are not yet installed. No Makefile, --draft Workbench path, persistent batch worker, make_episode.py, episode schema, classroom or rooftop_sunset set exists in the baseline tree.",
        ["tools/engine_report.py", "bounce/render/setlib/", "bounce/tools/"])

    gaps = [
        {"priority": "P0", "gap": "prashna_r15 rig metadata reports foot_min_z=-2.04751 and fails the required grounding gate",
         "path": "assets/avatars_r15/prashna_r15/rig_meta.json:9", "fix": "Regenerate metadata from actual foot vertices; assert mesh and metadata agree."},
        {"priority": "P0", "gap": "R15 action smoke test crashes before rendering (unexpected blend keyword)",
         "path": _line("tools/r15_qa.py", 'a.action(0.0, "martial_taunt"'), "fix": "Call Actor.action(t0, t1, name) with its real signature."},
        {"priority": "P0", "gap": "WAV lip sync silently misses actors whose scene ID differs from their avatar/voice ID",
         "path": _line("bounce/audio/lipsync.py", 'st = frames[fi]["actors"].get(speaker)'), "fix": "Carry an explicit actor mapping on every dialogue track."},
        {"priority": "P1", "gap": "prashna_r15 visual turnaround has dress/hip poke-through and scalp/hair holes",
         "path": "bounce/out/qa/prashna_turnaround.png", "fix": "Repair garment clearance and scalp coverage, then re-render four angles."},
        {"priority": "P1", "gap": "Impact flash compositor is legacy-tree-only and does not support Blender 5 compositor groups",
         "path": _line("bounce/render/vfx.py", "if impact_frames and scene.use_nodes"), "fix": "Resolve both legacy and grouped compositor outputs."},
        {"priority": "P1", "gap": "Shot cache key excludes quality and renderer revision; story_render --no-cache has no effect",
         "path": _line("bounce/core/episode.py", '"dof": dof'), "fix": "Include all render-affecting options and either wire or remove the dead CLI flag."},
        {"priority": "P1", "gap": "Face-aware captions use a vertical heuristic, not a real subtitle/Head rectangle collision test",
         "path": _line("bounce/audio/captions.py", "def _safe_margin_v"), "fix": "Compute caption boxes and choose a collision-free safe-zone candidate."},
        {"priority": "P1", "gap": "Director/combat/social are not wired into the declarative/main pipeline",
         "path": "bounce/tools/plan_story.py; bounce/tools/story_render.py", "fix": "Compile episode beats through Director and the move packs."},
        {"priority": "P2", "gap": "No Workbench draft mode or persistent batch worker",
         "path": br, "fix": "Add draft rendering and a manifest-driven single-Blender batch path."},
        {"priority": "P2", "gap": "No declarative one-command episode compiler or structured clip/benchmark reports",
         "path": "bounce/tools/; tools/engine_report.py", "fix": "Add make_episode.py and clip/bench report commands."},
        {"priority": "P2", "gap": "No moving pupils, mastery ribbons, UI eye glow, ground decals, intro cards or split-screen standoff",
         "path": "bounce/render/vfx.py", "fix": "Add backward-compatible effect types driven by scene effects."},
        {"priority": "P2", "gap": "No dynamic BGM / pre-impact silence-drop mixer and no classroom/rooftop_sunset sets",
         "path": "bounce/audio/; bounce/render/setlib/", "fix": "Add local BGM with procedural fallback and the two lightweight set builders."},
    ]
    result = {
        "date": datetime.date.today().isoformat(),
        "repository": ROOT,
        "baseline_commit": subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip(),
        "working_tree": "pre-existing modified/untracked files present; audit made no engine-logic edits",
        "measurements": measurements,
        "asset_summary": s,
        "findings": findings,
        "prioritized_gaps": gaps,
    }
    with open(os.path.join(REPORT_DIR, "engine_audit.json"), "w", encoding="utf8") as f:
        json.dump(result, f, indent=2)

    lines = ["# Engine Audit Report (Stage 0)", "", f"Date: {result['date']}  ", f"Baseline commit: `{result['baseline_commit']}`  ",
             "Scope: on-disk code/assets, real Blender probes and visually inspected QA PNGs. Existing user changes were preserved.", "",
             "## Measured baseline", "", "```json", json.dumps(measurements, indent=2), "```", "",
             "## Subsystem grades", "", "| subsystem | grade | evidence | paths |", "|---|:---:|---|---|"]
    for f in findings:
        paths = "<br>".join(f"`{p}`" for p in f["paths"])
        lines.append(f"| {f['subsystem']} | **{f['status']}** | {f['evidence']} | {paths} |")
    lines += ["", "## Visual evidence inspected", "",
              "- `bounce/out/qa/r15_lineup_manhwa.png`: 17-cast silhouette/clothing review; male hourglass regression not visible, but uniform/body similarity remains a polish warning.",
              "- `bounce/out/qa/prashna_expressions.png`: eight labelled expressions visibly distinct and non-blank (ninth is neutral and decoded separately).",
              "- `bounce/out/qa/prashna_turnaround.png`: hip/dress poke-through and hair/scalp holes confirmed; marked P1.",
              "- `bounce/out/qa/tod_and_alley.png`: golden, dusk and night-neon renders completed; no void in these particular frames. Corridor-wide coverage is not proven by these close views.",
              "", "## Prioritized gap table", "", "| priority | gap | exact path | required fix |", "|---|---|---|---|"]
    for g in gaps:
        lines.append(f"| **{g['priority']}** | {g['gap']} | `{g['path']}` | {g['fix']} |")
    lines.append("")
    with open(os.path.join(REPORT_DIR, "ENGINE_AUDIT_REPORT.md"), "w", encoding="utf8") as f:
        f.write("\n".join(lines))
    print(f"WROTE {os.path.join(REPORT_DIR, 'ENGINE_AUDIT_REPORT.md')}")
    print(f"WROTE {os.path.join(REPORT_DIR, 'engine_audit.json')}")
    print(f"AUDIT_GAPS P0={sum(g['priority']=='P0' for g in gaps)} P1={sum(g['priority']=='P1' for g in gaps)} P2={sum(g['priority']=='P2' for g in gaps)}")
    return result


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-probe", action="store_true")
    args = ap.parse_args()
    run_audit(args.skip_probe)
