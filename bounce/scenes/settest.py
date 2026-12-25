"""Set check: SET=<name> python bounce/run.py bounce/scenes/settest.py --fps 24 ... -> 6 stills (one per frame)."""
import os, sys
B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(B, "core"), os.path.join(B, "moves"), os.path.join(B, "camera")]
import anim, shots as C, crowd  # noqa

def build():
    name = os.environ.get("SET", "school_hall")
    S = anim.Scene("settest_" + name, duration=6 / 24, set_name=name)
    if os.environ.get("LOOK"):                 # LOOK=dusk|night|day: test a set under another look
        S.look = os.environ["LOOK"]
    leo = S.actor("leo", avatar="red", x=0.0, y=0.0, yaw=0)
    mia = S.actor("mia", avatar="mia", x=2.5, y=0.5, yaw=-30)
    crowd.walkers(S, 0.0, 1.0, n=5, seed=3)
    crowd.groups(S, 0.0, 1.0, n=3, seed=4)
    angles = (("wide", "chest", 0), ("medium", "chest", 30), ("medium", "chest", 180),
              ("wide", "high", 60), ("close", "chest", -40), ("wide", "ground", 120))
    if os.environ.get("ANGLES"):               # ANGLES="wide,high,0;medium,chest,90" to test other angles
        angles = [(a.split(",")[0], a.split(",")[1], float(a.split(",")[2])) for a in os.environ["ANGLES"].split(";")]
    S.duration = len(angles) / 24
    for i, (size, h, az) in enumerate(angles):
        C.shot(S, i / 24, [leo, mia], size=size, height=h, az=az, move="hold")
    return S
