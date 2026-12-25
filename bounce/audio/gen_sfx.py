#!/usr/bin/env python3
"""Procedural WAV SFX and ambient bed synthesizer for town-story-engine (zero external deps)."""
import os
import wave
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SFX_DIR = os.path.join(ROOT, "assets", "sfx")
SR = 24000


def _write_wav(path, sig):
    sig = np.clip(sig, -0.98, 0.98)
    pcm = (sig * 32767.0).astype(np.int16)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())


def _noise_band(n, f_lo, f_hi, rng):
    x = rng.standard_normal(n)
    spec = np.fft.rfft(x)
    freqs = np.fft.rfftfreq(n, 1.0 / SR)
    mask = (freqs >= f_lo) & (freqs <= f_hi)
    spec[~mask] = 0.0
    y = np.fft.irfft(spec, n=n)
    m = np.max(np.abs(y))
    return y / max(m, 1e-6)


def generate_all(force=False):
    os.makedirs(SFX_DIR, exist_ok=True)
    rng = np.random.default_rng(42)

    specs = {}

    # Footsteps
    n_fs = int(0.14 * SR)
    t_fs = np.arange(n_fs) / SR
    specs["footstep_brick.wav"] = (
        0.55 * np.sin(2 * np.pi * 115 * t_fs * np.exp(-18 * t_fs)) * np.exp(-32 * t_fs)
        + 0.35 * _noise_band(n_fs, 400, 2600, rng) * np.exp(-42 * t_fs)
    )
    specs["footstep_asphalt.wav"] = (
        0.45 * np.sin(2 * np.pi * 95 * t_fs * np.exp(-16 * t_fs)) * np.exp(-30 * t_fs)
        + 0.40 * _noise_band(n_fs, 600, 3400, rng) * np.exp(-45 * t_fs)
    )

    # Skid
    n_sk = int(0.42 * SR)
    t_sk = np.arange(n_sk) / SR
    specs["skid.wav"] = 0.50 * _noise_band(n_sk, 900, 4200, rng) * np.sin(np.pi * t_sk / 0.42) ** 0.7

    # Whooshes
    for name, dur, f0, f1 in (("whoosh_light.wav", 0.22, 220, 1400), ("whoosh_heavy.wav", 0.32, 140, 2000)):
        nw = int(dur * SR)
        tw = np.arange(nw) / SR
        env = np.sin(np.pi * tw / dur) ** 1.3
        specs[name] = 0.65 * _noise_band(nw, f0, f1, rng) * env

    # Punches & block
    n_ph = int(0.24 * SR)
    t_ph = np.arange(n_ph) / SR
    specs["punch_hit.wav"] = (
        0.75 * np.sin(2 * np.pi * (140 * np.exp(-14 * t_ph) + 45) * t_ph) * np.exp(-22 * t_ph)
        + 0.50 * _noise_band(n_ph, 250, 2800, rng) * np.exp(-28 * t_ph)
    )
    n_pb = int(0.42 * SR)
    t_pb = np.arange(n_pb) / SR
    specs["punch_heavy_boom.wav"] = (
        0.85 * np.sin(2 * np.pi * (120 * np.exp(-10 * t_pb) + 36) * t_pb) * np.exp(-11 * t_pb)
        + 0.55 * _noise_band(n_pb, 180, 3200, rng) * np.exp(-18 * t_pb)
    )
    specs["block_thud.wav"] = (
        0.70 * np.sin(2 * np.pi * 88 * t_ph * np.exp(-12 * t_ph)) * np.exp(-26 * t_ph)
        + 0.30 * _noise_band(n_ph, 120, 900, rng) * np.exp(-32 * t_ph)
    )

    # Emote pops
    n_em = int(0.18 * SR)
    t_em = np.arange(n_em) / SR
    specs["emote_pop.wav"] = 0.55 * np.sin(2 * np.pi * (420 + 680 * t_em / 0.18) * t_em) * np.exp(-16 * t_em)
    specs["emote_alert.wav"] = 0.55 * np.sin(2 * np.pi * 880 * t_em) * np.exp(-12 * t_em) + 0.35 * np.sin(2 * np.pi * 1320 * t_em) * np.exp(-14 * t_em)
    specs["emote_anger.wav"] = 0.55 * np.sin(2 * np.pi * 195 * t_em) * (1 + 0.4 * np.sin(2 * np.pi * 24 * t_em)) * np.exp(-10 * t_em)

    # Ambient beds (6s seamless loopable)
    n_amb = int(6.0 * SR)
    t_amb = np.arange(n_amb) / SR
    specs["amb_j_high.wav"] = 0.14 * _noise_band(n_amb, 120, 850, rng) + 0.04 * np.sin(2 * np.pi * 110 * t_amb)
    specs["amb_basantapur.wav"] = 0.14 * _noise_band(n_amb, 140, 1100, rng) + 0.05 * np.sin(2 * np.pi * 220 * t_amb) * (0.5 + 0.5 * np.sin(2 * np.pi * 0.4 * t_amb))
    specs["amb_alley_night.wav"] = 0.16 * _noise_band(n_amb, 80, 480, rng) + 0.06 * np.sin(2 * np.pi * 60 * t_amb)

    created = []
    for fname, sig in specs.items():
        p = os.path.join(SFX_DIR, fname)
        if force or not os.path.exists(p):
            _write_wav(p, sig)
            created.append(fname)
    return created


if __name__ == "__main__":
    c = generate_all(force=True)
    print(f"Generated {len(c)} SFX WAVs in {SFX_DIR}")
