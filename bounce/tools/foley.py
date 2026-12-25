"""Automatic foley + ambience from a baked segment (events, actor positions, camera, set).

    import foley
    fx, amb = foley.segment(bake, t_base, set_name, prev_set)
    fx  -> [[t, name, gain], ...]   (sample names from assets/sfx, mixed by audio_tools/mix.py)
    amb -> [t0, t1, name, db_under_voice]

Rules (what makes it feel produced, not sloppy):
- every foot contact of a VISIBLE actor makes a step on the surface under it (core/setinfo.py surface map):
  grass / concrete / tile / wood / carpet. Runs louder, scurries softer, extras quieter.
- loudness falls off with distance to the camera (9 studs = full, never below 0.15 x), so the hero in a
  close-up is crisp and a crowd far back is a texture.
- body impacts: a body fall + a soft punch; legs flopping, sitting, getting up: cloth / soft hits;
  jumps: cloth on take-off, a soft hit + step on landing.
- story-placed effects (sparkle, ding, boing, ...) pass through untouched.
- a whoosh only when the PLACE changes at a cut (not on every cut).
- one ambience bed per segment from the set (amb_* in setinfo), crossfaded at the cuts.
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "core"))
import setinfo  # noqa: E402

STEP_GAIN = {"walk": 0.14, "carry": 0.14, "stagger": 0.16, "run": 0.22, "scurry": 0.11}
EXTRA = 0.4


def _frame(bake, t):
    fps = bake["fps"]
    i = max(0, min(len(bake["frames"]) - 1, int(round(t * fps))))
    return bake["frames"][i]


def _att(fr, actor):
    st = fr["actors"].get(actor)
    if not st or not st.get("vis", True):
        return 0.0, None
    loc = st["loc"]
    c = fr["cam"]["pos"]
    d = math.dist(loc, c)
    return max(0.15, min(1.0, 9.0 / max(1e-3, d))), loc


def segment(bake, base, set_name, prev_set=None):
    fx = []
    dur = len(bake["frames"]) / bake["fps"]
    for e in bake.get("events", []):
        t = e["t"]
        if t < 0 or t >= dur:
            continue
        if not e.get("actor"):   # timeline events (cut/emote/...) carry no actor; foley only does actor sounds
            continue
        fr = _frame(bake, t)
        a, loc = _att(fr, e["actor"])
        if not a:
            continue
        g = a * (EXTRA if e["actor"].startswith("x") and e["actor"][1:].isdigit() else 1.0)
        surf = setinfo.surface(set_name, loc[0], loc[1])
        T = round(base + t, 3)
        n = e["name"]
        if n == "step":
            gg = STEP_GAIN.get(e.get("gait", "walk"), 0.2) * g
            if gg >= 0.04:
                fx.append([T, "step_" + surf, round(gg, 3)])
        elif n == "impact":
            if e.get("what") == "butt":
                fx.append([T, "hit_soft_light", round(0.5 * g, 3)])
            else:
                fx.append([T, "bodyfall", round(0.85 * g, 3)])
                fx.append([T, "punch_light", round(0.25 * g, 3)])
        elif n == "flop":
            fx.append([T, "hit_soft_light", round(0.3 * g, 3)])
        elif n in ("hit", "up", "sit"):
            fx.append([T, "cloth", round(0.35 * g, 3)])
        elif n == "takeoff":
            fx.append([T, "cloth", round(0.3 * g, 3)])
        elif n == "land":
            fx.append([T, "step_" + surf, round(0.35 * g * e.get("heavy", 1.0), 3)])
            fx.append([T, "hit_soft_light", round(0.35 * g * e.get("heavy", 1.0), 3)])
    if prev_set is not None and _place(prev_set) != _place(set_name):
        fx.append([round(base, 3), "whoosh", 0.2])
    info = setinfo.get(set_name)
    amb = None
    if info.get("ambience"):
        name, db = info["ambience"]
        amb = [round(base, 3), round(base + dur, 3), name, db]
    return fx, amb


def _place(set_name):
    return set_name[:-6] if set_name.endswith("_night") else set_name
