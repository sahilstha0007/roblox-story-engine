"""Cooties kit check: python bounce/run.py bounce/scenes/bugtest.py --fps 24 --sheet-only -> one still per check.

Frames: a kid at bug stage 0.5 (spots on the arm), 1 (spots everywhere), 2 (antennae), 3 (wings), flying, cured;
then each creature style (beetle with cap, ladybug + sash, firefly, cootie swarm bug, the Cootie Queen).
"""
import os, sys
B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(B, "core"), os.path.join(B, "moves"), os.path.join(B, "camera"), os.path.join(B, "tools")]
import anim, shots as C, act as A  # noqa
import plan_story as P  # noqa

STAGES = [0.5, 1.0, 2.0, 3.0]
BUGS = [("beetle:#ef4444", 1.0, 0.0), ("ladybug:sash", 1.0, 0.0), ("firefly", 1.0, 2.5), ("cootie", 0.5, 0.0),
        ("queen", 3.5, 0.0)]


def build():
    n = len(STAGES) + 2 + len(BUGS)
    S = anim.Scene("bugtest", duration=n / 24, set_name=os.environ.get("SET", "park"))
    k = 0
    for i, st in enumerate(STAGES):                     # one kid per stage, side by side
        a = S.actor("k%d" % i, avatar="lily", x=-12.0 + i * 6.0, y=0.0, yaw=0)
        P.bug_to(a, 0.0, st, 0.0)
        A.pose(a, 0.0, {"larm.swing": 40})
        C.shot(S, k / 24, a, size="medium", height="chest", az=25 if i % 2 else -25, move="hold")
        k += 1
    fl = S.actor("flyer", avatar="red", x=14.0, y=0.0, yaw=0)
    P.bug_to(fl, 0.0, 3.0, 0.0)
    P.fly_to(fl, 0.0, 4.0, 0.0)
    C.shot(S, k / 24, fl, size="wide", height="chest", az=10, move="hold")
    k += 1
    cu = S.actor("cured", avatar="red", x=20.0, y=0.0, yaw=0)
    P.bug_to(cu, 0.0, 3.0, 0.0)
    P.bug_to(cu, k / 24 - 0.01, 0.0, 0.0)
    C.shot(S, k / 24, cu, size="medium", height="chest", az=0, move="hold")
    k += 1
    for j, (style, sc, z) in enumerate(BUGS):
        x, y = -30.0 + j * 14.0, -14.0
        keys = [(t / 12.0, x, y, 20.0, z, 0.0) for t in range(int(S.duration * 12) + 2)]
        S.props.append(dict(kind="turkey", pos=(x, y, 0.0), yaw=20.0, scale=sc, path=keys, style=style))
        h = 3.6 * sc
        C.shot(S, k / 24, dict(pos=(x, y, z), size=(2.5 * sc, 2.5 * sc, h + 0.5)), size="medium", height="chest",
               az=30, move="hold")
        k += 1
    return S
