"""Prop library check: python bounce/run.py bounce/scenes/proptest.py --fps 24 --sheet-only -> one still per prop."""
import os, sys
B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(B, "core"), os.path.join(B, "moves"), os.path.join(B, "camera")]
import anim, shots as C, sit as SI, act as A, propinfo  # noqa

FLOOR = [n for n, v in propinfo.PROPS.items() if not v.get("hand")]
if os.environ.get("HANDS"):
    FLOOR = []
HAND = [n for n in propinfo.PROPS if propinfo.PROPS[n].get("hand") and n not in ("phone", "camera")]
if os.environ.get("ONLY"):                      # ONLY=marker,sandbox -> just these
    _only = os.environ["ONLY"].split(",")
    FLOOR, HAND = [n for n in FLOOR if n in _only], [n for n in HAND if n in _only]


def build():
    n = len(FLOOR) + len(HAND)
    S = anim.Scene("proptest", duration=n / 24, set_name=os.environ.get("SET", "baseplate"))
    k = 0
    for i, name in enumerate(FLOOR):
        x = (i % 6) * 14.0 - 35
        y = -(i // 6) * 14.0
        sx, sy, sz = propinfo.size(name)
        p = dict(kind="lib", prop=name, name=name, pos=(x, y, 0.0), yaw=20, size=(sx, sy, sz))
        S.props.append(p)
        C.shot(S, k / 24, dict(pos=(x, y, 0.0), size=(max(sx, 1.5), max(sy, 1.5), max(sz, 1.5))), size="medium",
               height="high", az=25, move="hold")
        k += 1
    for j, item in enumerate(HAND):
        x, y = j * 6.0 - 30, -60.0
        a = S.actor("h%d" % j, avatar="red", x=x, y=y, yaw=0)
        A.pose(a, 0.0, {"rarm.swing": 75, "rarm.raise": -10})
        a.held = [[item, 0.0, S.duration]]
        C.shot(S, k / 24, a, size="close", height="chest", az=-35, move="hold", pose_t=S.duration)
        k += 1
    return S
