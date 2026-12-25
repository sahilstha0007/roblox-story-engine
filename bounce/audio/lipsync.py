#!/usr/bin/env python3
"""Audio-driven WAV lip sync and subtle speech emphasis nods onto baked scene frames."""
import wave
import numpy as np


def _read_wav_mono(path):
    with wave.open(path, "rb") as wf:
        sr = wf.getframerate()
        raw = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
        if wf.getnchannels() > 1:
            raw = raw.reshape(-1, wf.getnchannels()).mean(axis=1)
    return sr, raw


def apply_lipsync(baked, tracks, add_head_nod=True):
    """Mutate baked['frames'] in-place using WAV RMS + zero-crossing brightness per speaker.

    Voice IDs (for example ``gun_r15``) and scene actor IDs (for example ``gun``) are
    deliberately different. Tracks may carry ``actor`` explicitly; otherwise the avatar
    map in the bake is used. Misses are reported instead of silently freezing a mouth.
    """
    fps = float(baked["fps"])
    frames = baked["frames"]
    n_fr = len(frames)
    avatars = baked.get("actors", {})
    qa = {"tracks": len(tracks), "applied_tracks": 0, "missed_tracks": [], "mouth_frames": 0}

    for tr in tracks:
        speaker = tr["speaker"]
        actor_name = tr.get("actor") or speaker
        if actor_name not in avatars:
            actor_name = next((name for name, avatar in avatars.items() if avatar == speaker), actor_name)
        t0 = float(tr["t0"])
        sr, sig = _read_wav_mono(tr["wav"])
        if len(sig) == 0:
            qa["missed_tracks"].append({"speaker": speaker, "actor": actor_name, "reason": "empty_wav"})
            continue
        if actor_name not in avatars:
            qa["missed_tracks"].append({"speaker": speaker, "actor": actor_name, "reason": "actor_not_in_scene"})
            continue
        qa["applied_tracks"] += 1
        f_start = max(0, int(round(t0 * fps)))
        win = max(1, int(sr / fps))
        # Normalize RMS to speech peak
        rms_vals = []
        zcr_vals = []
        for k in range(int(len(sig) / win)):
            seg = sig[k * win:(k + 1) * win]
            rms = float(np.sqrt(np.mean(seg ** 2)))
            zcr = float(np.mean(np.abs(np.diff(np.signbit(seg)))))
            rms_vals.append(rms)
            zcr_vals.append(zcr)
        peak = max(rms_vals) if rms_vals else 1.0
        peak = max(peak, 1e-4)

        for k, (rms, zcr) in enumerate(zip(rms_vals, zcr_vals)):
            fi = f_start + k
            if fi >= n_fr:
                break
            st = frames[fi]["actors"].get(actor_name)
            if st is None:
                continue
            lvl = rms / peak
            # Only drive mouth when no explicit non-neutral dramatic face overrides or override talking cleanly
            if lvl < 0.14:
                mouth = "neutral"
            elif zcr > 0.11 or lvl > 0.48:
                mouth = "talking_a"
            else:
                mouth = "talking_o"
            st["lipsync"] = mouth
            st["talking"] = mouth != "neutral"
            if mouth != "neutral":
                qa["mouth_frames"] += 1
            if st.get("face") in (None, "neutral", "talking_a", "talking_o"):
                if mouth != "neutral":
                    st["face"] = mouth
            if add_head_nod and lvl > 0.35:
                he = list(st["joints"]["Head"])
                he[0] += 0.045 * min(1.0, lvl)
                st["joints"]["Head"] = [round(v, 5) for v in he]
    if qa["missed_tracks"]:
        print("WARN lipsync missed tracks:", qa["missed_tracks"])
    baked["lipsync_qa"] = qa
    return baked
