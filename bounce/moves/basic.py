"""Move library: each move writes keys / layers onto an Actor and returns the time it ends.

All timing numbers live in STYLE (seconds / degrees / studs) so the tuning agents change one table, not code.
They start from first guesses and are replaced by the measured values in bounce/analysis/STYLE.md.
"""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "core"))
import anim  # noqa: E402

F = 1 / 30.0   # one reference frame

STYLE = dict(
    # walk
    walk_speed=7.0,          # studs/s
    walk_period=0.53,        # seconds per full cycle (two steps)
    walk_leg=34.0,           # leg swing amplitude (deg)
    walk_arm=38.0,           # arm swing amplitude (deg)
    walk_bob=0.28,           # body drop at contact (studs)
    walk_lean=7.0,           # forward lean while walking (deg)
    walk_twist=6.0,          # torso twist with the stride (deg)
    walk_ramp=0.18,          # accel/decel time (s)
    walk_head_lag=2 * F,
    # stop
    stop_lean=12.0,          # lean forward past upright on stopping (deg)
    stop_time=10 * F,
    # turning
    turn_time=6 * F,
    # jump
    jump_crouch=7 * F, jump_sink=0.55, jump_air=0.62, jump_height=4.5,
    land_time=12 * F, land_sink=0.6,
    # fall
    fall_time=9 * F, fall_settle=14 * F,
    # sit
    sit_time=9 * F,
    # idle
    idle_period=1.6, idle_bob=0.06, idle_arm=3.0,
)


def _env(t, t0, t1, ramp):
    if t < t0 or t > t1:
        return 0.0
    a = min(1.0, (t - t0) / ramp) if ramp > 0 else 1.0
    b = min(1.0, (t1 - t) / ramp) if ramp > 0 else 1.0
    s = min(a, b)
    return 0.5 - 0.5 * math.cos(math.pi * s)


def trapezoid(ramp_frac):
    """Position progress for constant speed with smooth accel/decel over ramp_frac of the time at each end."""
    r = max(1e-3, min(0.49, ramp_frac))
    vmax = 1.0 / (1.0 - r)

    def f(u):
        if u < r:
            return vmax * (u * u / (2 * r))
        if u > 1 - r:
            w = 1 - u
            return 1 - vmax * (w * w / (2 * r))
        return vmax * (r / 2 + (u - r))
    return f


# ------------------------------------------------------------------ idle


def idle(a, t0, t1=1e9, amount=1.0):
    S = STYLE

    @a.layer
    def _idle(actor, t):
        w = _env(t, t0, t1, 0.25) * amount
        if w <= 0:
            return {}
        ph = 2 * math.pi * (t - t0) / S["idle_period"]
        return {"root.z": -S["idle_bob"] * w * (0.5 - 0.5 * math.cos(ph)),
                "torso.pitch": 1.2 * w * math.sin(ph),
                "head.nod": -1.5 * w * math.sin(ph - 0.6),
                "arms.raise": S["idle_arm"] * w * (0.5 - 0.5 * math.cos(ph - 0.4)),
                "arms.swing": 1.5 * w * math.sin(ph - 0.8)}
    return t1


# ------------------------------------------------------------------ turning / looking


def face_dir(a, t, x, y):
    """Turn to face point (x, y). Returns end time."""
    ax, ay = a.value("root.x", t), a.value("root.y", t)
    yaw = math.degrees(math.atan2(-(x - ax), (y - ay)))
    cur = a.value("root.yaw", t)
    while yaw - cur > 180:
        yaw -= 360
    while yaw - cur < -180:
        yaw += 360
    if abs(yaw - cur) < 2:
        return t
    d = STYLE["turn_time"] * (0.6 + 0.4 * abs(yaw - cur) / 90)
    a.move(t, d, {"root.yaw": yaw}, ease="pop")
    # head leads the turn, torso twists back then settles
    a.move(t, d * 0.6, {"head.turn": max(-35, min(35, (yaw - cur) * 0.3))}, ease="pop")
    a.move(t + d * 0.6, d * 0.8, {"head.turn": 0}, ease="pop")
    return t + d


# ------------------------------------------------------------------ walking


def walk(a, t0, x, y, speed=None, turn=True, stop=True):
    """Walk in a straight line to (x, y). Returns arrival time (after the stop settle if stop=True)."""
    S = STYLE
    speed = speed or S["walk_speed"]
    if turn:
        t0 = face_dir(a, t0, x, y) - 2 * F
    ax, ay = a.value("root.x", t0), a.value("root.y", t0)
    dist = math.hypot(x - ax, y - ay)
    if dist < 0.05:
        return t0
    ramp = S["walk_ramp"]
    dur = dist / speed + ramp
    t1 = t0 + dur
    a.hold(t0, ["root.x", "root.y"])
    a.ch["root.x"].key(t1, x, trapezoid(ramp / dur))
    a.ch["root.y"].key(t1, y, trapezoid(ramp / dur))
    period = S["walk_period"]

    @a.layer
    def _walk(actor, t):
        w = _env(t, t0, t1, ramp)
        if w <= 0:
            return {}
        ph = 2 * math.pi * (t - t0) / period
        s = math.sin(ph)
        hl = S["walk_head_lag"]
        sh = math.sin(2 * math.pi * (t - hl - t0) / period)
        return {"lleg.swing": S["walk_leg"] * w * s,
                "rleg.swing": -S["walk_leg"] * w * s,
                "larm.swing": -S["walk_arm"] * w * math.sin(ph - 0.35),
                "rarm.swing": S["walk_arm"] * w * math.sin(ph - 0.35),
                "arms.raise": 6 * w,
                "root.z": -S["walk_bob"] * w * s * s,
                "torso.pitch": S["walk_lean"] * w,
                "torso.twist": S["walk_twist"] * w * s,
                "head.nod": 2.5 * w * sh * sh - S["walk_lean"] * 0.5 * w,
                "head.turn": -S["walk_twist"] * 0.7 * w * sh}
    if stop:
        return stop_settle(a, t1 - ramp * 0.5)
    return t1


def stop_settle(a, t):
    """Weight carries forward when stopping: lean past upright, spring back, arms swing through."""
    S = STYLE
    d = S["stop_time"]
    a.move(t, d * 0.45, {"torso.pitch": S["stop_lean"], "head.nod": -S["stop_lean"] * 0.6,
                         "arms.swing": S["stop_lean"] * 2.0}, ease="out")
    a.move(t + d * 0.45, d * 1.6, {"torso.pitch": 0, "head.nod": 0, "arms.swing": 0}, ease="wobble")
    return t + d * 2.05


# ------------------------------------------------------------------ jumping


def jump(a, t0, dx=0.0, dy=0.0, height=None, dust=None):
    """Crouch, launch, air, land with a squash-like sink and bounce back. dx/dy = travel. Returns end time."""
    S = STYLE
    h = height or S["jump_height"]
    tc = t0 + S["jump_crouch"]
    # anticipation: sink, lean in, arms back
    a.move(t0, S["jump_crouch"], {"root.z": -S["jump_sink"], "torso.pitch": 14, "head.nod": -6,
                                  "arms.swing": -40, "arms.raise": 10, "lleg.swing": 18, "rleg.swing": -10},
           ease="heavy")
    air = S["jump_air"] * math.sqrt(h / 4.5)
    tl = tc + air
    # rise and fall: parabola on z; travel on x/y
    a.ch["root.z"].key(tc + air * 0.5, h, "out")
    a.ch["root.z"].key(tl, 0.0, "in")
    if dx or dy:
        a.hold(tc, ["root.x", "root.y"])
        a.ch["root.x"].key(tl, a.value("root.x", tc) + dx, "linear")
        a.ch["root.y"].key(tl, a.value("root.y", tc) + dy, "linear")
    # air pose: stretch up then tuck
    a.move(tc, air * 0.35, {"torso.pitch": -8, "head.nod": 6, "arms.swing": 20, "arms.raise": 70,
                            "lleg.swing": -12, "rleg.swing": 22}, ease="snap")
    a.move(tc + air * 0.55, air * 0.45, {"torso.pitch": 6, "arms.raise": 35, "arms.swing": 10,
                                         "lleg.swing": 16, "rleg.swing": -6}, ease="soft")
    return land(a, tl, dust=dust)


def land(a, t, dust=None):
    S = STYLE
    d = S["land_time"]
    a.move(t, d * 0.25, {"root.z": -S["land_sink"], "torso.pitch": 16, "head.nod": 10, "arms.raise": 55,
                         "arms.swing": -10, "legs.swing": 0}, ease="out")
    a.move(t + d * 0.25, d * 1.4, {"root.z": 0.0, "torso.pitch": 0, "head.nod": 0, "arms.raise": 0,
                                   "arms.swing": 0}, ease="wobble")
    if dust is not None:
        dust.effect(t, "dust", pos=(a.value("root.x", t), a.value("root.y", t), 0.0))
    return t + d * 1.65


# ------------------------------------------------------------------ falling


def fall(a, t0, direction=1, scene=None):
    """Trip and fall flat (direction 1 = face down forward, -1 = onto the back). Bounces on the floor."""
    S = STYLE
    ft = S["fall_time"]
    # anticipation: catch balance the other way, arms flail up
    a.move(t0, 4 * F, {"torso.pitch": -10 * direction, "arms.raise": 40, "arms.swing": 30 * direction,
                       "head.nod": -12 * direction}, ease="out")
    t1 = t0 + 4 * F
    a.move(t1, ft, {"torso.pitch": 92 * direction, "head.nod": -20 * direction, "arms.swing": 150 * direction,
                    "arms.raise": 25, "lleg.swing": -8, "rleg.swing": 6}, ease="in")
    ti = t1 + ft
    # impact: small bounce up, overshoot of the body angle, settle
    a.move(ti, S["fall_settle"], {"torso.pitch": 90 * direction, "head.nod": 0, "arms.swing": 170 * direction},
           ease="wobble")
    a.ch["root.z"].key(ti, 0.0, "in")
    a.ch["root.z"].key(ti + 4 * F, 0.45, "out")
    a.ch["root.z"].key(ti + 8 * F, 0.0, "in")
    a.ch["root.z"].key(ti + 11 * F, 0.12, "out")
    a.ch["root.z"].key(ti + 14 * F, 0.0, "in")
    if scene is not None:
        fx, fy = a.forward(ti)
        scene.effect(ti, "dust", pos=(a.value("root.x", ti) + fx * 2.5 * direction,
                                      a.value("root.y", ti) + fy * 2.5 * direction, 0.0), spread=2.6)
    return ti + S["fall_settle"]


def get_up(a, t0):
    a.move(t0, 8 * F, {"torso.pitch": 45, "arms.swing": 60, "arms.raise": 10, "head.nod": -10}, ease="heavy")
    a.move(t0 + 8 * F, 12 * F, {"torso.pitch": 0, "arms.swing": 0, "arms.raise": 0, "head.nod": 0,
                                "legs.swing": 0}, ease="pop")
    return t0 + 20 * F


# ------------------------------------------------------------------ sitting


def sit(a, t0):
    """Sit on the floor: legs out in front, body drops, bounces once."""
    S = STYLE
    d = S["sit_time"]
    a.move(t0, 3 * F, {"root.z": 0.25, "torso.pitch": -6, "arms.raise": 20}, ease="out")   # little hop up first
    a.move(t0 + 3 * F, d, {"root.z": 0.0, "legs.swing": 90, "torso.pitch": 0, "arms.swing": 25,
                           "arms.raise": 8, "head.nod": 6}, ease="pop")
    a.move(t0 + 3 * F + d, 10 * F, {"head.nod": 0, "arms.swing": 18}, ease="wobble")
    return t0 + 3 * F + d + 10 * F


def stand_up(a, t0):
    a.move(t0, 4 * F, {"torso.pitch": 20, "arms.swing": 40}, ease="heavy")
    a.move(t0 + 4 * F, 10 * F, {"legs.swing": 0, "torso.pitch": 0, "arms.swing": 0, "arms.raise": 0,
                                "head.nod": 0}, ease="pop")
    return t0 + 14 * F


def wave(a, t0, reps=2, arm="rarm"):
    a.move(t0, 6 * F, {arm + ".raise": 160, arm + ".swing": 10, "head.tilt": 8}, ease="snap")
    t = t0 + 6 * F
    for i in range(reps):
        a.move(t, 5 * F, {arm + ".raise": 135}, ease="pop")
        a.move(t + 5 * F, 5 * F, {arm + ".raise": 165}, ease="pop")
        t += 10 * F
    a.move(t, 9 * F, {arm + ".raise": 0, arm + ".swing": 0, "head.tilt": 0}, ease="pop")
    return t + 9 * F
