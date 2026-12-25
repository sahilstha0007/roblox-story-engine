"""Set showcase: Sahil + Prashna standing in one set (SET=<name>), one wide shot.

    SET=bedroom python bounce/run.py bounce/scenes/setshow.py --fps 24 --sheet-only --out bounce/out/setshow_bedroom
"""
import os, sys
B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(B, "core"), os.path.join(B, "moves"), os.path.join(B, "camera")]
import anim, shots as C  # noqa
import act  # noqa


def build():
    name = os.environ.get("SET", "bedroom")
    S = anim.Scene("setshow_" + name, duration=2 / 24, set_name=name)
    sahil = S.actor("sahil", avatar="sahil", x=-1.7, y=0.0, yaw=0)
    prashna = S.actor("prashna", avatar="prashna", x=1.7, y=0.0, yaw=0)
    act.pose(sahil, 0.0, "rest")
    act.pose(prashna, 0.0, "rest")
    C.shot(S, 0, [sahil, prashna], size="medium", height="chest", az=0, move="hold")  # (unchanged)
    return S
