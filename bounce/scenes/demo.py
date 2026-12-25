"""Bounce-style demo: walk, hop, jump, trip and fall, get up, walk to a crate, sit, wave.
One continuous performance by "red" (every move from the tuned move library, chained on one actor), "ben"
watching and reacting. Cut on the action, every shot opens moving and keeps drifting (camera/shots.py).

    python bounce/run.py bounce/scenes/demo.py --fps 24 --res 1080x1920 --quality final --out bounce/out/demo
"""
import os
import sys

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(B, "core"), os.path.join(B, "moves"), os.path.join(B, "camera")]
import anim  # noqa: E402
import walk as W  # noqa: E402
import jump as J  # noqa: E402
import fall as FL  # noqa: E402
import sit as SI  # noqa: E402
import act as A  # noqa: E402
import shots as C  # noqa: E402

F = anim.F30
CUTS = []      # (time, label) for the log


def build():
    S = anim.Scene("demo", duration=14.0, set_name="baseplate")
    red = S.actor("red", avatar="red", x=-11.0, y=0.0, yaw=-90)
    ben = S.actor("ben", avatar="ben", x=9.0, y=7.0, yaw=200)

    # ------------------------------------------------------------- red's performance
    t = 0.15
    t = W.walk(red, t, -4.0, 0.0, scene=S)                       # brisk walk in, weight-forward stop
    t_stop = t
    t = W.turn(red, t + 3 * F, 0.0, scene=S)                     # snap to face camera
    W.release(red, t + 2 * F)
    t_hop = t + 6 * F
    t = J.hop(red, t_hop, scene=S)                               # excited hop
    t_jump = t + 4 * F
    W.turn(red, t_jump - 6 * F, -90.0, scene=S)                  # face the travel direction
    W.release(red, t_jump - F)
    t = J.jump(red, t_jump, dx=5.0, scene=S)                     # big forward jump
    t_land = [e["t"] for e in S.events("land")] or [t_jump + 11 * F]   # liftoff 5 fr + ~6 fr air
    t_run = t + 2 * F
    rx = red.value("root.x", t_run)
    t = W.walk(red, t_run, rx + 6.0, 0.0, scene=S, gait="scurry", stop_at_end=False)
    W.release(red, t - F)
    t_trip = t
    t = FL.trip_fall(red, t_trip, scene=S)                       # toe catches -> face-down
    t_impact = [e["t"] for e in S.events("impact")] or [t_trip + 5 * F]
    t_up = t + 22 * F
    t = FL.get_up(red, t_up, scene=S)
    t_walk2 = t + 4 * F
    rx = red.value("root.x", t_walk2)
    t = W.walk(red, t_walk2, rx + 4.0, -3.0, scene=S)
    W.release(red, t)
    t_sit = t + 2 * F
    t = SI.sit(red, t_sit, seat=dict(h=1.2, yaw=0.0), scene=S, face="neutral")
    sit_t = [e["t"] for e in S.events("sit")] or [t_sit + 9 * F]
    SI.sit_idle(red, t, t + 1.6)
    t_wave = t + 0.5
    A.wave(red, t_wave, face="happy")

    # ------------------------------------------------------------- ben reacts
    A.look(ben, t_stop - 0.3, turn=-25)
    A.shock(ben, t_impact[0] + 2 * F)
    A.pose(ben, t_impact[0] + 0.9, "facepalm", face="smug")
    A.pose(ben, t_up + 0.3, "rest", face="neutral")
    SI.hold(ben, 0.0, 2.0, kind="alive")
    SI.hold(ben, t_up + 0.6, S.duration, kind="alive")

    S.duration = min(S.duration, t_wave + 2.2)

    # ------------------------------------------------------------- camera (cut on the action)
    def cut(tt, who, label, **kw):
        CUTS.append((round(tt, 2), label))
        return C.shot(S, tt, who, **kw)

    cut(0.0, red, "walk in wide", size="wide", height="high", az=35, move="push", amount=0.45)
    cut(0.55, red, "walk low 3/4", size="medium", height="ground", az=55, move="pull", amount=0.15,
        follow=True)
    c = cut(t_stop - 2 * F, red, "stop + turn", size="medium", height="chest", az=0, move="push", amount=0.3)
    C.punch(c, t_hop, amount=0.10)
    c = cut(t_jump + 2 * F, red, "jump wide", size="wide", height="ground", az=70, move="hold", follow=True)
    C.kick(c, t_land[0])
    cut(t_run + 4 * F, red, "scurry side-on", size="medium", height="chest", az=90, move="push", amount=0.3,
        follow=True)
    c = cut(t_impact[0] - 2 * F, red, "fall impact", size="wide", height="ground", az=120, move="hold")
    C.punch(c, t_impact[0], amount=0.14, frames=4)
    c = cut(t_impact[0] + 0.5, ben, "ben reacts", size="close", height="chest", az=10, move="push", amount=0.25)
    C.punch(c, t_impact[0] + 0.85, amount=0.12)
    cut(t_up - 2 * F, red, "get up", size="medium", height="chest", az=40, move="pull", amount=0.15,
        pose_t=t_up + 0.5)
    cut(t_walk2 + 0.35, red, "walk to crate", size="wide", height="chest", az=-40, move="push", amount=0.3,
        follow=True)
    c = cut(t_sit + 4 * F, red, "sit", size="medium", height="chest", az=-25, move="push", amount=0.3,
            pose_t=sit_t[0] + 12 * F)
    C.punch(c, sit_t[0], amount=0.12)
    c = cut(t_wave - 3 * F, red, "wave", size="medium", height="chest", az=10, move="push", amount=0.15)
    C.punch(c, t_wave + 2 * F, amount=0.08)

    S.caption(0.0, S.duration, "When you finally get outside", "title")
    C.check(S)
    S.caption(t_impact[0] - 0.1, t_up + 0.3, "Ben: Smooth", "sub")
    return S


if __name__ == "__main__":
    s = build()
    print("duration %.2f" % s.duration)
    for tt, lab in CUTS:
        print("%6.2f  %s" % (tt, lab))
    for e in s.events():
        print("event %-7s %-4s %.2f" % (e["name"], e["actor"], e["t"]))
