"""Gatekeeper check (the maze, 2026-11-20): python bounce/run.py bounce/scenes/gktest.py --fps 24 --sheet-only
-> one still each: the giant over a kid in the hall (wide, low), its face close, the "reach" pose with red eyes, the
"wide" pose (arms wall to wall), and the giant leaning down to sniff (path pitch). SET=maze_hall by default.
"""
import os, sys
B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(B, "core"), os.path.join(B, "moves"), os.path.join(B, "camera")]
import anim, shots as C  # noqa

SC = float(os.environ.get("SC", 3.2))
POSES = [("gatekeeper", 0.0), ("gatekeeper", 0.0), ("gatekeeper:reach:red", 0.0), ("gatekeeper:wide", 0.0),
         ("gatekeeper", 28.0)]
if os.environ.get("FRONT"):                    # FRONT=1: each pose straight on from far down the hall
    POSES = [("gatekeeper", 0.0), ("gatekeeper:reach:red", 0.0), ("gatekeeper:wide", 0.0), ("gatekeeper", 28.0)]


def build():
    n = len(POSES)
    S = anim.Scene("gktest", duration=n / 24, set_name=os.environ.get("SET", "maze_hall"))
    if os.environ.get("LOOK"):
        S.look = os.environ["LOOK"]
    kid = S.actor("red", avatar="red", x=-4.0 if os.environ.get("FRONT") else 0.0, y=4.0, yaw=0 if os.environ.get("FRONT") else 180)
    for k, (style, pitch) in enumerate(POSES):
        y = -34.0 if os.environ.get("FRONT") else -10.0
        t0, t1 = k / 24, (k + 1) / 24 - 1e-3
        vis = [[0.0, k == 0]] + ([[t0, True]] if k else []) + [[t1 + 1e-4, False]]
        keys = [(0.0, 0.0, y, 0.0, 0.0, pitch), (S.duration + 0.1, 0.0, y, 0.0, 0.0, pitch)]
        S.props.append(dict(kind="turkey", pos=(0.0, y, 0.0), yaw=0.0, scale=SC, path=keys, style=style, vis=vis))
    giant = dict(pos=(0.0, -10.0, 0.0), size=(4.0 * SC, 2.5 * SC, 7.4 * SC))
    face = dict(pos=(0.0, -10.0 + 1.8 * SC, 6.0 * SC), size=(2.4 * SC, 2.0 * SC, 2.0 * SC))
    if os.environ.get("FRONT"):
        for k in range(n):
            C.shot(S, k / 24, kid, size="wide", height="chest", az=0, move="hold", world_az=True)
        return S
    C.shot(S, 0 / 24, kid, size="wide", height="ground", az=0, move="hold", world_az=True)
    C.shot(S, 1 / 24, face, size="medium", height="chest", az=0, move="hold")
    C.shot(S, 2 / 24, giant, size="medium", height="chest", az=20, move="hold")
    C.shot(S, 3 / 24, giant, size="medium", height="chest", az=0, move="hold")
    C.shot(S, 4 / 24, kid, size="medium", height="ground", az=0, move="hold", world_az=True)
    return S
