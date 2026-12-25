#!/usr/bin/env python3
"""Event-synced SFX & dialogue FFmpeg audio mixer with automatic ambient ducking."""
import os
import subprocess
from gen_sfx import generate_all

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SFX_DIR = os.path.join(ROOT, "assets", "sfx")

EVENT_MAP = {
    "footstep": ("footstep_brick.wav", 0.32),
    "skid":     ("skid.wav", 0.65),
    "whoosh":   ("whoosh_light.wav", 0.58),
    "impact":   ("punch_heavy_boom.wav", 0.95),
    "block":    ("block_thud.wav", 0.72),
    "emote":    ("emote_pop.wav", 0.50),
}

AMB_MAP = {
    "basantapur": "amb_basantapur.wav",
    "j_high": "amb_j_high.wav",
    "alleyway_night": "amb_alley_night.wav",
}


def mix_audio(scene_json, timing, out_wav):
    """Mix dialogue tracks + timeline SFX events + ambient bed into normalized stereo WAV."""
    generate_all(force=False)
    dur = max(float(timing.get("duration", 0.0)), len(scene_json["frames"]) / float(scene_json["fps"]))
    set_name = scene_json.get("set", "j_high")

    inputs = []
    filters = []
    mix_labels = []
    idx = 0

    # 1. Ambient bed (looped & ducked -12 dB)
    amb_file = os.path.join(SFX_DIR, AMB_MAP.get(set_name, "amb_j_high.wav"))
    if os.path.exists(amb_file):
        inputs += ["-stream_loop", "-1", "-t", f"{dur:.3f}", "-i", amb_file]
        filters.append(f"[{idx}:a]volume=0.22[amb]")
        mix_labels.append("[amb]")
        idx += 1

    # 2. Dialogue tracks
    for tr in timing.get("tracks", []):
        if os.path.exists(tr["wav"]):
            ms = int(round(tr["t0"] * 1000))
            inputs += ["-i", tr["wav"]]
            filters.append(f"[{idx}:a]adelay={ms}|{ms},volume=1.15[dlg{idx}]")
            mix_labels.append(f"[dlg{idx}]")
            idx += 1

    # 3. Event-synced SFX (deduplicated slightly on footsteps so steps stay crisp)
    last_step_t = -1.0
    for ev in scene_json.get("events", []):
        kind = ev.get("kind") or ev.get("name")
        if kind == "step":
            kind = "footstep"
        if kind not in EVENT_MAP:
            continue
        t = float(ev["t"])
        if t < 0 or t > dur:
            continue
        if kind == "footstep":
            if t - last_step_t < 0.14:
                continue
            last_step_t = t
            fname = "footstep_asphalt.wav" if set_name in ("j_high", "alleyway_night") else "footstep_brick.wav"
            gain = 0.30
        elif kind == "whoosh" and ev.get("heavy"):
            fname, gain = "whoosh_heavy.wav", 0.72
        elif kind == "impact":
            inten = float(ev.get("intensity", 0.8))
            fname = "punch_heavy_boom.wav" if inten >= 0.8 else ("block_thud.wav" if ev.get("blocked") else "punch_hit.wav")
            gain = 0.95 if inten >= 0.8 else 0.72
        elif kind == "emote":
            em = ev.get("emote", "excl")
            fname = "emote_alert.wav" if em == "excl" else ("emote_anger.wav" if em == "anger" else "emote_pop.wav")
            gain = 0.55
        else:
            fname, gain = EVENT_MAP[kind]

        fpath = os.path.join(SFX_DIR, fname)
        if not os.path.exists(fpath):
            continue
        ms = int(round(t * 1000))
        inputs += ["-i", fpath]
        filters.append(f"[{idx}:a]adelay={ms}|{ms},volume={gain:.2f}[sfx{idx}]")
        mix_labels.append(f"[sfx{idx}]")
        idx += 1

    if not mix_labels:
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"anullsrc=r=24000:cl=stereo:d={dur:.3f}", out_wav], check=True)
        return out_wav

    joined = "".join(mix_labels)
    filters.append(f"{joined}amix=inputs={len(mix_labels)}:normalize=0,apad=whole_dur={dur:.3f},alimiter=limit=0.92,aformat=channel_layouts=stereo[outa]")
    cmd = ["ffmpeg", "-v", "error", "-y"] + inputs + ["-filter_complex", ";".join(filters), "-map", "[outa]", "-ar", "44100", out_wav]
    subprocess.run(cmd, check=True)
    return out_wav


def mix_sfx_only(scene_json, out_wav):
    """Mix only SFX + ambient (no dialogue) for BGM ducking reference."""
    generate_all(force=False)
    dur = len(scene_json["frames"]) / float(scene_json["fps"])
    set_name = scene_json.get("set", "j_high")

    inputs = []
    filters = []
    mix_labels = []
    idx = 0

    # 1. Ambient bed (looped & ducked -12 dB)
    amb_file = os.path.join(SFX_DIR, AMB_MAP.get(set_name, "amb_j_high.wav"))
    if os.path.exists(amb_file):
        inputs += ["-stream_loop", "-1", "-t", f"{dur:.3f}", "-i", amb_file]
        filters.append(f"[{idx}:a]volume=0.22[amb]")
        mix_labels.append("[amb]")
        idx += 1

    # 2. Event-synced SFX only (no dialogue)
    last_step_t = -1.0
    for ev in scene_json.get("events", []):
        kind = ev.get("kind") or ev.get("name")
        if kind == "step":
            kind = "footstep"
        if kind not in EVENT_MAP:
            continue
        t = float(ev["t"])
        if t < 0 or t > dur:
            continue
        if kind == "footstep":
            if t - last_step_t < 0.14:
                continue
            last_step_t = t
            fname = "footstep_asphalt.wav" if set_name in ("j_high", "alleyway_night") else "footstep_brick.wav"
            gain = 0.30
        elif kind == "whoosh" and ev.get("heavy"):
            fname, gain = "whoosh_heavy.wav", 0.72
        elif kind == "impact":
            inten = float(ev.get("intensity", 0.8))
            fname = "punch_heavy_boom.wav" if inten >= 0.8 else ("block_thud.wav" if ev.get("blocked") else "punch_hit.wav")
            gain = 0.95 if inten >= 0.8 else 0.72
        elif kind == "emote":
            em = ev.get("emote", "excl")
            fname = "emote_alert.wav" if em == "excl" else ("emote_anger.wav" if em == "anger" else "emote_pop.wav")
            gain = 0.55
        else:
            fname, gain = EVENT_MAP[kind]

        fpath = os.path.join(SFX_DIR, fname)
        if not os.path.exists(fpath):
            continue
        ms = int(round(t * 1000))
        inputs += ["-i", fpath]
        filters.append(f"[{idx}:a]adelay={ms}|{ms},volume={gain:.2f}[sfx{idx}]")
        mix_labels.append(f"[sfx{idx}]")
        idx += 1

    if not mix_labels:
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"anullsrc=r=24000:cl=stereo:d={dur:.3f}", out_wav], check=True)
        return out_wav

    joined = "".join(mix_labels)
    filters.append(f"{joined}amix=inputs={len(mix_labels)}:normalize=0,apad=whole_dur={dur:.3f},alimiter=limit=0.92,aformat=channel_layouts=stereo[outa]")
    cmd = ["ffmpeg", "-v", "error", "-y"] + inputs + ["-filter_complex", ";".join(filters), "-map", "[outa]", "-ar", "44100", out_wav]
    subprocess.run(cmd, check=True)
    return out_wav
