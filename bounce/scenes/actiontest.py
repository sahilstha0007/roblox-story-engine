"""Action check: SET=dining_room|bedroom|park python bounce/run.py bounce/scenes/actiontest.py --fps 24 --sheet-only"""
import os, sys
B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(B, "core"), os.path.join(B, "moves"), os.path.join(B, "camera")]
import anim, shots as C, sit as SI, act as A, use as U, propinfo  # noqa


def build():
    st = os.environ.get("SET", "dining_room")
    S = anim.Scene("actiontest_" + st, duration=3.0, set_name=st)
    if st == "dining_room":
        leo = S.actor("leo", avatar="red", x=0.0, y=-7.6, yaw=0)
        mia = S.actor("mia", avatar="mia", x=4.0, y=-1.0, yaw=0)
        SI.sit(leo, 0.1, seat=dict(propinfo.seat(st, "chair3"), box=False), scene=S)
        leo.held = [["cookie", 0.0, 3.0]]
        U.eat(leo, 1.2, 3.0)
        mia.held = []
        U.give(mia, S.actor("jax", avatar="jax", x=6.6, y=-1.0, yaw=90), 1.5, "pizza_slice")
        for a in S.actors:
            U.alive_layer(a, 0, 3)
        C.shot(S, 0.0, leo, size="medium", height="chest", az=0, move="hold")
        C.shot(S, 1.0, leo, size="medium", height="chest", az=15, move="hold")
        C.shot(S, 1.9, S.actors[1:], size="medium", height="chest", az=0, world_az=True, move="hold", pose_t=1.6)
    elif st == "bedroom":
        kid = S.actor("leo", avatar="red", x=-4.0, y=-3.0, yaw=0)
        U.lie(kid, 0.2, -8.6, -3.6, 2.6, 0.0, face="sleep")
        U.sleep_layer(kid, 0.7, 3.0)
        C.shot(S, 0.0, kid, size="medium", height="high", az=-40, move="hold", pose_t=1.0)
        C.shot(S, 1.5, kid, size="close", height="high", az=-60, move="hold", pose_t=1.6)
    else:
        S.props.append(dict(kind="lib", prop="swing_set", name="swings", pos=(0.0, -2.0, 0.0), yaw=0,
                            size=propinfo.size("swing_set")))
        mia = S.actor("mia", avatar="mia", x=-2.2, y=0.5, yaw=0)
        sw = propinfo.seat(st, "swing1", S.props)
        U.hold_ropes(mia, SI.sit(mia, 0.1, seat=dict(sw, box=False), scene=S))
        leo = S.actor("leo", avatar="red", x=-10.0, y=5.0, yaw=-90)
        U.ride(S, leo, 0.2, 2.8, 10.0, 5.0)
        C.shot(S, 0.0, mia, size="wide", height="chest", az=0, move="hold", pose_t=1.5)
        C.shot(S, 1.5, leo, size="medium", height="chest", az=-50, move="hold", follow=True)
    return S
