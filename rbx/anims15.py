"""Export real Roblox R15 animations (KeyframeSequence assets) to assets/anims/r15.json.

    python -m rbx.anims15

Same format as rbx/anims.py (R6), with the 15 R15 body parts. Sources are Roblox's own default R15 animations
(the ones every R15 avatar uses in game), and R15 emotes found by name in the catalog (an emote asset is an
Animation whose AnimationId points at the KeyframeSequence).
"""
import json
import os
import urllib.parse
import urllib.request

from . import fetch, rbxm

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "assets", "anims", "r15.json")
PARTS = ("LowerTorso", "UpperTorso", "Head", "LeftUpperArm", "LeftLowerArm", "LeftHand", "RightUpperArm",
         "RightLowerArm", "RightHand", "LeftUpperLeg", "LeftLowerLeg", "LeftFoot", "RightUpperLeg", "RightLowerLeg",
         "RightFoot")
# Roblox's default R15 animations (the Animate script)
IDS = dict(
    idle=507766388, walk=507777826, run=507767714, jump=507765000, fall=507767968, climb=507765644,
    sit=2506281703, wave=507770239, point=507770453, dance=507771019, dance2=507776043, dance3=507777268,
    cheer=507770677, laugh=507770818, hold=507768375,
)
# our pose names -> R15 catalog emote names to look up (first hit that has a KeyframeSequence wins)
EMOTES = dict(
    confused=["Shrug"], clap=["Applaud", "Clap"], hello=["Hello"], whoa=["Hold On", "Whoa"],
    biglaugh=["Laugh", "Happy"], relief=["Sigh", "Relief"], skip=["Skip", "Happy"], takel=["Take The L", "L"],
    salute=["Salute"], tilt=["Tilt"], agree=["Agree"], disagree=["Disagree"], sad=["Sad"],
)
IDENT = [0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1]


def _sequence(asset):
    """KeyframeSequence for an asset id: either the sequence itself or an Animation/emote that points at one."""
    roots = rbxm.load(fetch.fetch(asset))
    for r in roots:
        for d in [r] + list(r.descendants()):
            if d.class_name == "KeyframeSequence":
                return d
    for r in roots:
        for d in [r] + list(r.descendants()):
            if d.class_name == "Animation" and d.props.get("AnimationId"):
                return _sequence(fetch.asset_id(d.props["AnimationId"]))
    return None


def _search_emote(name):
    url = ("https://catalog.roblox.com/v1/search/items/details?Category=12&Subcategory=39&Limit=10&Keyword=%s"
           % urllib.parse.quote(name))
    try:
        d = json.loads(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}),
                                              timeout=30).read())
    except Exception as e:
        print("  search %r failed: %s" % (name, e))
        return []
    return [(it["id"], it.get("name", "")) for it in d.get("data", [])]


def _export_one(seq):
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
    return dict(length=times[-1] if times else 0.0, loop=bool(seq.props.get("Loop", True)), times=times, tracks=tracks)


def export():
    out = {}
    for name, aid in IDS.items():
        seq = _sequence(aid)
        if seq is None:
            print("%-9s %s: no KeyframeSequence" % (name, aid))
            continue
        out[name] = _export_one(seq)
        out[name]["source"] = aid
        print("%-9s %3d keyframes  %.2fs  loop=%s  (%s)" % (name, len(out[name]["times"]), out[name]["length"], out[name]["loop"], aid))
    for name, words in EMOTES.items():
        done = False
        for w in words:
            for aid, title in _search_emote(w):
                try:
                    seq = _sequence(aid)
                except Exception:
                    seq = None
                if seq is None:
                    continue
                anim = _export_one(seq)
                if not anim["times"] or not any(anim["tracks"][p] != [IDENT] * len(anim["times"]) for p in PARTS):
                    continue
                anim["source"] = aid
                out[name] = anim
                print("%-9s %3d keyframes  %.2fs  emote %r (%s)" % (name, len(anim["times"]), anim["length"], title, aid))
                done = True
                break
            if done:
                break
        if not done:
            print("%-9s no R15 emote found (falls back)" % name)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump(out, open(OUT, "w"))
    print("wrote", OUT)


if __name__ == "__main__":
    export()
