"""Export real Roblox R6 animations (KeyframeSequence assets) to assets/anims/r6.json.

    python -m rbx.anims

Each animation: length, loop, times[], and per body part a list of [x, y, z, r00..r22] joint transforms (one per time).
Sources are Roblox's own default R6 animations (a KeyframeSequence asset id), or a KeyframeSequence found by name
inside a free Creator Store model: (model id, "sequence name"). All are real animations made in Roblox's editor.
"""
import json
import os

from . import fetch, rbxm

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "assets", "anims", "r6.json")
EMOTES = 6830462326                       # free model "R6 Emotes / Animations": 31 classic R6 emotes
IDS = dict(
    # Roblox's own default R6 animations
    idle=180435571, look=180435792, walk=180426354, jump=125750702, fall=180436148, sit=178130996,
    wave=128777973, point=128853357, cheer=129423030, laugh=129423131, dance=182435998,
    climb=180436334, hold=182393478, dance2=182436842, dance3=182436935, slash=129967390, lunge=129967478,
    # reactions and gestures (classic emotes)
    confused=(EMOTES, "Confused"), relief=(EMOTES, "Relief"), whoa=(EMOTES, "Whoa, Whoa, Whoa, Hold On."),
    clap=(EMOTES, "Clapping"), biglaugh=(EMOTES, "Loud Laugh"), hello=(EMOTES, "Hello World"),
    skip=(EMOTES, "Skipping Happily"), takel=(EMOTES, "Take The L"),
    # movement
    run=(121504470265621, "Run"), sneak=(121504470265621, "CrouchWalk"), crouch=(121504470265621, "CrouchIdle"),
    sadwalk=(73569473985176, "Sad Walk Animation"),
    # everyday actions
    chair=(14304628814, "Sit"), sleep=(4627825877, "SleepingR6"), eat=(17077115159, "Eat"),
    drink=(71636165009997, "Drink"),
)
PARTS = ("Torso", "Head", "Left Arm", "Right Arm", "Left Leg", "Right Leg")
IDENT = [0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1]


def _sequence(src):
    if isinstance(src, tuple):
        model, name = src
        for r in rbxm.load(fetch.fetch(model)):
            for d in [r] + list(r.descendants()):
                if d.class_name == "KeyframeSequence" and d.name == name:
                    return d
        raise SystemExit("no KeyframeSequence %r in model %s" % (name, model))
    return rbxm.load(fetch.fetch(src))[0]


def export():
    out = {}
    for name, src in IDS.items():
        seq = _sequence(src)
        kfs = sorted((k for k in seq.descendants() if k.class_name == "Keyframe"), key=lambda k: k.props.get("Time", 0))
        times = [float(k.props.get("Time", 0)) for k in kfs]
        tracks = {p: [] for p in PARTS}
        last = {p: IDENT for p in PARTS}
        for k in kfs:
            seen = {}
            for pose in k.descendants():
                if pose.class_name == "Pose" and pose.name in tracks and pose.props.get("CFrame"):
                    pos, rot = pose.props["CFrame"]
                    seen[pose.name] = [float(v) for v in pos] + [float(v) for v in rot]
            for p in PARTS:
                last[p] = seen.get(p, last[p])
                tracks[p].append(last[p])
        out[name] = dict(length=times[-1] if times else 0.0, loop=bool(seq.props.get("Loop", True)), times=times, tracks=tracks)
        print("%-9s %3d keyframes  %.2fs  loop=%s" % (name, len(times), out[name]["length"], out[name]["loop"]))
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump(out, open(OUT, "w"))
    print("wrote", OUT)


if __name__ == "__main__":
    export()
