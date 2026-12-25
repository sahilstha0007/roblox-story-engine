"""One-off: turn downloaded CC0 / royalty-free packs into assets/sfx (48 kHz mono wav, trimmed, peak-normalised).

    python bounce/tools/build_sfx_lib.py <kenney_extract_dir> <bigsoundbank_mp3_dir>

Sources: Kenney "Impact Sounds", "RPG Audio", "Interface Sounds" (CC0, kenney.nl) and BigSoundBank.com
(royalty-free, free for commercial use). See assets/sfx/LICENSES.md.
"""
import glob, os, subprocess, sys, wave
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, "assets", "sfx")
SR = 48000
KEN, BSB = sys.argv[1], sys.argv[2]


def load(p, ss=None, t=None, af=None):
    cmd = ["ffmpeg", "-v", "error", "-y"] + (["-ss", str(ss)] if ss is not None else []) + ["-i", p]
    cmd += (["-t", str(t)] if t else []) + (["-af", af] if af else []) + ["-ar", str(SR), "-ac", "1", "-f", "f32le", "-"]
    return np.frombuffer(subprocess.run(cmd, capture_output=True, check=True).stdout, np.float32).copy()


def save(name, a, peak=0.9, fade=0.01):
    a = a.copy()
    nz = np.where(np.abs(a) > 0.003 * np.abs(a).max())[0]
    if len(nz) and fade < 0.5:                      # trim silence for one-shots
        a = a[max(0, nz[0] - 48):nz[-1] + 480]
    f = int(fade * SR); a[:f] *= np.linspace(0, 1, f); a[-f:] *= np.linspace(1, 0, f)
    a *= peak / (np.abs(a).max() + 1e-9)
    w = wave.open(os.path.join(OUT, name + ".wav"), "w"); w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((np.clip(a, -1, 1) * 32767).astype(np.int16).tobytes()); w.close()


def ken(pattern):
    return sorted(glob.glob(os.path.join(KEN, "**", pattern), recursive=True))


# --- one-shots (numbered variants: name_0, name_1 ... the mixer picks at random) -----------------------------
groups = {
    "step_grass": "footstep_grass_*.ogg", "step_concrete": "footstep_concrete_*.ogg", "step_wood": "footstep_wood_*.ogg",
    "step_carpet": "footstep_carpet_*.ogg", "step_tile": "footstep0*.ogg",
    "hit_soft": "impactSoft_heavy_*.ogg", "hit_soft_light": "impactSoft_medium_*.ogg",
    "punch": "impactPunch_heavy_*.ogg", "punch_light": "impactPunch_medium_*.ogg",
    "metal": "impactMetal_medium_*.ogg", "metal_heavy": "impactMetal_heavy_*.ogg",
    "wood_knock": "impactWood_light_*.ogg", "plate": "impactPlate_light_*.ogg",
    "cloth": "cloth*.ogg", "door_open": "doorOpen_*.ogg", "door_close": "doorClose_*.ogg",
    "ui_pop": "select_00*.ogg", "ui_toggle": "toggle_00*.ogg", "ui_confirm": "confirmation_00*.ogg",
    "ui_error": "error_00*.ogg", "ui_glitch": "glitch_00*.ogg", "ui_drop": "drop_00*.ogg",
    "ui_maximize": "maximize_00*.ogg", "ui_question": "question_00*.ogg", "ui_scratch": "scratch_00*.ogg",
}
for name, pat in groups.items():
    fs = ken(pat)
    for i, f in enumerate(fs[:6]):
        save("%s_%d" % (name, i), load(f), peak=0.9)
    print(name, len(fs[:6]))
for i, n in enumerate(["2452", "2453", "2454", "2455", "2456"]):
    save("bodyfall_%d" % i, load(os.path.join(BSB, n + ".mp3")))
for i, n in enumerate(["1795", "1796", "1797"]):
    save("whoosh_%d" % i, load(os.path.join(BSB, n + ".mp3")))
for i, n in enumerate(["1667", "1668", "1669", "1670"]):
    save("bird_%d" % i, load(os.path.join(BSB, n + ".mp3")), peak=0.6)
save("fire_alarm", load(os.path.join(BSB, "2249.mp3"), 2, 12), fade=0.05)
# bus pass-by: loudest 6 s of the bus-stop recording
a = load(os.path.join(BSB, "0909.mp3"))
c = np.concatenate([[0], np.cumsum(a * a)])
e = np.zeros(len(a)); e[SR // 2:SR // 2 + len(a) - SR] = (c[SR:] - c[:-SR])[:len(a) - SR]   # 1 s moving energy
i = int(np.argmax(e[3 * SR:-3 * SR])) + 3 * SR
b = a[i - 3 * SR:i + 3 * SR]; b *= np.sin(np.linspace(0, np.pi, len(b))) ** 1.5
save("bus_pass", b, peak=0.8, fade=0.6)

# --- ambience beds (40 s loops, faded ends; mixer loops and crossfades) -----------------------------------------
AMB = {
    "amb_suburb": ("1347.mp3", 20, "highpass=f=120"),
    "amb_street": ("1713.mp3", 10, "highpass=f=100"),
    "amb_park": ("1082.mp3", 15, "highpass=f=120,lowpass=f=9000"),
    "amb_school_hall": ("1072.mp3", 60, "highpass=f=200,lowpass=f=2600,aecho=0.8:0.6:40|70:0.35|0.25"),
    "amb_night": ("0680.mp3", 5, None),
    "amb_house": ("2458.mp3", 5, None),
    "amb_playground": ("2740.mp3", 30, None) if os.path.exists(os.path.join(BSB, "2740.mp3")) else None,
}
for name, spec in AMB.items():
    if not spec:
        continue
    f, ss, af = spec
    save(name, load(os.path.join(BSB, f), ss, 40, af), peak=0.7, fade=1.0)
    print(name)
