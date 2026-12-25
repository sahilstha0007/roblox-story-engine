#!/usr/bin/env python3
"""Multi-voice local TTS synthesis + word-boundary timing extraction."""
import asyncio
import json
import os
import subprocess
import wave
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
VOICES = json.load(open(os.path.join(HERE, "voices.json")))


def _offline_synth_wav(text, out_wav, pitch_hz=175.0):
    """Zero-dependency offline speech-cadence WAV fallback when Edge/Kokoro are unavailable."""
    sr = 24000
    words = [w for w in text.strip().split() if w]
    dur = max(0.6, len(words) * 0.34)
    n = int(dur * sr)
    t = np.arange(n) / sr
    sig = np.zeros(n, dtype=np.float64)
    times = []
    cur = 0.04
    for w in words:
        wd = max(0.18, min(0.55, 0.14 + 0.045 * len(w)))
        i0, i1 = int(cur * sr), min(n, int((cur + wd) * sr))
        if i1 > i0:
            tw = np.arange(i1 - i0) / sr
            env = np.sin(np.pi * tw / (i1 - i0) * sr) ** 0.6
            f0 = pitch_hz * (1.0 + 0.12 * np.sin(2 * np.pi * 3.2 * tw))
            sig[i0:i1] += 0.32 * env * (np.sin(2 * np.pi * f0 * tw) + 0.45 * np.sin(4 * np.pi * f0 * tw))
        times.append((w, round(cur, 3), round(cur + wd * 0.9, 3)))
        cur += wd + 0.04
    sig = np.clip(sig, -0.95, 0.95)
    with wave.open(out_wav, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes((sig * 32767.0).astype(np.int16).tobytes())
    return dur, times


async def _edge_tts_async(text, voice, rate, pitch, out_mp3):
    import edge_tts
    comm = edge_tts.Communicate(text, voice=voice, rate=rate, pitch=pitch, boundary="WordBoundary")
    word_times = []
    with open(out_mp3, "wb") as f:
        async for chunk in comm.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                t0 = chunk["offset"] / 10_000_000.0
                dur = chunk["duration"] / 10_000_000.0
                word_times.append((chunk["text"], round(t0, 3), round(t0 + dur, 3)))
    return word_times


def _wav_duration(wav_path):
    with wave.open(wav_path, "rb") as wf:
        return wf.getnframes() / float(wf.getframerate())


def synthesize_line(speaker, text, out_wav):
    """Synthesize a single dialogue line to 24kHz mono WAV and return (duration_sec, [(word, t0, t1)])."""
    # used_fallback attr records whether the offline synth path was taken
    cfg = VOICES.get(speaker, VOICES["narrator"])
    out_mp3 = out_wav.replace(".wav", ".mp3")
    if os.environ.get("TSE_OFFLINE_TTS") == "1":
        synthesize_line.used_fallback = True
        return _offline_synth_wav(text, out_wav)
    try:
        word_times = asyncio.run(_edge_tts_async(text, cfg["edge"], cfg["rate"], cfg["pitch"], out_mp3))
        if os.path.exists(out_mp3) and os.path.getsize(out_mp3) > 500:
            subprocess.run(
                ["ffmpeg", "-v", "error", "-y", "-i", out_mp3, "-ac", "1", "-ar", "24000", out_wav],
                check=True,
            )
            dur = _wav_duration(out_wav)
            if not word_times:
                words = text.split()
                step = dur / max(1, len(words))
                word_times = [(w, round(i * step, 3), round((i + 0.9) * step, 3)) for i, w in enumerate(words)]
            return dur, word_times
    except Exception as e:
        print(f"WARN edge_tts failed for {speaker}, using offline fallback: {e}")
    synthesize_line.used_fallback = True
    return _offline_synth_wav(text, out_wav)


def build_dialogue_tracks(lines, out_dir):
    """Synthesize dialogue lines: [(speaker, t_start, text), ...].
    Returns dict with per-line wavs + global dialogue_timing.json.
    """
    os.makedirs(out_dir, exist_ok=True)
    tracks = []
    all_words = []
    max_end = 0.0
    synthesize_line.used_fallback = False
    tts_fallback = os.environ.get("TSE_OFFLINE_TTS") == "1"
    for idx, (speaker, t0, text) in enumerate(lines):
        wav_p = os.path.join(out_dir, f"line_{idx:02d}_{speaker}.wav")
        dur, wtimes = synthesize_line(speaker, text, wav_p)
        tracks.append(dict(idx=idx, speaker=speaker, t0=t0, dur=round(dur, 3), wav=wav_p, text=text))
        for w, wt0, wt1 in wtimes:
            all_words.append(dict(word=w, t0=round(t0 + wt0, 3), t1=round(t0 + wt1, 3), speaker=speaker))
        max_end = max(max_end, t0 + dur)
    tts_fallback = tts_fallback or getattr(synthesize_line, "used_fallback", False)
    timing = dict(duration=round(max_end, 3), tracks=tracks, words=all_words, tts_fallback=tts_fallback)
    with open(os.path.join(out_dir, "dialogue_timing.json"), "w") as f:
        json.dump(timing, f, indent=2)
    return timing
