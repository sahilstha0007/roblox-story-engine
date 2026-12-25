"""WALKING move family: walk / turn / stop / face / release.

    walk(a, t, x, y, scene=None, gait="walk")  turn into the heading, step cycle to (x, y), stop with the weight
                                               carrying forward and springing back. Returns the time the stop
                                               pose is hit (the springs settle ~4 fr later).
    turn(a, t, yaw, whip=False)                snappy turn in place, feet lead the body. Returns end time.
    stop(a, t, gait="walk")                    weight-forward stop (walk() calls it). Returns end time.
    face(a, t, x, y)                           turn() toward a point.
    release(a, t)                              hand the legs back to other moves (jump, fall, sit ...): the
                                               "planted feet" compensation fades out over 2 fr from t.

Gaits (P["gaits"]): walk (brisk, 10-fr cycle), carry (arms locked forward, load bounces 1 fr late),
stagger (hurt, 10-fr cycle, hunched, hands on face, limping bob/roll), scurry (5-fr cycle, lean 10),
run (7.5-fr cycle). Every step length is a whole number of 24-fps frames (final deliverable) and the
contacts are snapped onto the 24-fps grid, so the contact pose is always rendered.

How it works
- PLANTED FEET: the first walk()/turn() on an actor installs one "plant" layer. Whenever the actor is not
  inside a walk it keeps both soles where they are: the legs counter-rotate any torso pitch / roll (legs are
  Torso children) including the hip shift a lean or tilt causes. So stops, holds, hunches, turns and gestures on
  a standing actor never skid the feet. Call release(a, t) before a move that animates the legs freely.
- Inside a walk the legs are driven by DISTANCE: hip distance s(t) picks the step phase; the stance foot's offset
  falls linearly with s, so the planted foot never skates whatever the speed profile. Footprints between the
  first and last are centred on the leaning hip (sin(lean) behind the root), so the landing foot is flat on the
  floor at contact. Leg angle = asin((offset + hip shift) / 2) + torso pitch; roll is compensated on raise.
- Body roll leans toward the stance leg (raises the swing hip -> swing foot clears the stance foot).
- Free arms are SPRUNG KEYS per step (2-fr travel, std spring -> 12-15 % overshoot, then a hold), the carry
  load is a sprung dip per contact (bags bounce once, 1 fr after the body). Lean, head, carry arms and
  hands-to-face are sprung keys too. Bob, pitch bob, roll and a trailing head bob are additive layers.
- Turns: root.yaw is keyed fast; a per-actor layer makes the torso trail the legs by P["turn_body_lag"] and
  the head trail a further P["turn_head_lag"] (saturated at P["turn_twist_max"]); the legs counter-twist so the
  feet point along root.yaw at once (feet lead the body).
"""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "core"))
import anim  # noqa: E402

F = 1 / 30.0
LEG = 2.0   # hip pivot -> sole (studs, R6)

P = dict(
    grid_fps=24,
    toe_off=0.15,               # double support: trailing foot stays planted for this fraction of each step                # contacts are snapped onto this frame grid (the final render fps); 0 = off
    # ---------------------------------------------------------------- turning (STYLE: 180 in 3 fr, feet lead)
    turn_time_180=2.0 * F,      # keyed yaw travel for 180 deg (scaled by sqrt(angle/180), min 1 fr)
    whip_time=1.0 * F,          # whip turn (Mom 6B f204.5-205.5: 90 deg in ~1 fr); used for turns into a walk
    turn_spring=(4.0 * F, 0.62),  # root.yaw spring set on actors that use turn(): ~8 % overshoot
    turn_body_lag=0.7 * F,      # torso trails the legs (the legs counter-twist, so the feet visibly lead)
    turn_head_lag=0.8 * F,      # head trails the torso by a further ~1 fr
    turn_twist_max=40.0,        # saturation of the leg/torso and torso/head twist (deg)
    turn_dip=0.03,              # standalone turn: small root sink (stud); the crouch is torso/head + kick ...
    turn_dip_time=1.5 * F,      # ... over 1.5 fr, the yaw starts from the low point
    turn_kick=28.0,             # lead leg lifts and steps out (swing deg) 1.5 fr before the yaw ...
    turn_roll=7.0,              # ... while the body rolls onto the planted leg so the kicked foot clears the floor
    turn_crouch=8.0,            # torso pitch in the dip (wQ f180-181: arms drop, body dips) ...
    turn_crouch_head=10.0,      # ... and head nod
    turn_arm_out=16.0,          # mid-turn: outside arm flies out (raise) ...
    turn_arm_in=-4.0,           # ... inside arm tucks: asymmetric, no T-pose on the face-on frame
    turn_tilt=12.0,             # head tilts toward the turn mid-spin
    walk_turn_rise=0.10,        # turn INTO a walk: up-anticipation (Mom rises 0.12 before the exit turn)
    walk_turn_overlap=1.0 * F,  # walk translation starts this long after the yaw starts
    # ---------------------------------------------------------------- stop (STYLE: weight carries forward)
    stop_extra=9.0,             # default; per gait below. Torso pitches this much past the walk lean ...
    stop_in=2.0 * F,            # ... in 2 fr (starts stop_lead before arrival) ...
    stop_lead=2.0 * F,
    stop_out=2.0 * F,           # ... then is released to upright in 2 fr; the torso spring gives the wobble
    stop_arms=22.0,             # free arms swing forward with the stop then fall back
    stop_head=12.0,             # head nods forward and is released 1 fr after the torso (overshoots most)
    stop_dip=0.04,              # weight dip on the plant (soles clip the floor by this much for 2 fr)
    plant_fade=2.0 * F,         # release(): planted-feet compensation fades over this
    # ---------------------------------------------------------------- gaits
    # step: s per step (must be k / 24 s); amp: leg swing at contact (deg); lean: torso pitch (deg);
    # bob: body float at passing (stud); pitch_bob: extra lean at contact; arm: sprung arm swing per step (deg)
    # around arm_fwd; roll: toward the stance leg (negative); head_bob: trailing head nod (deg, +1.25 fr)
    gaits=dict(
        walk=dict(step=5 * F, amp=30.0, lean=7.0, bob=0.035, bob_delay=0.0, pitch_bob=1.5,
                  arm=30.0, arm_fwd=0.0, arm_raise=4.0, arm_lag=1.0 * F, head_nod=-3.0, head_bob=3.0,
                  roll=-3.0, swing_raise=0.0, accel=3 * F, decel=5 * F, stop_extra=9.0),
        carry=dict(step=5 * F, amp=25.0, lean=6.0, bob=0.035, bob_delay=0.0, pitch_bob=1.0,
                   arm=0.0, carry_swing=82.0, carry_raise=-6.0, load_bob=6.0, head_nod=-4.0, head_bob=2.5,
                   roll=-3.0, swing_raise=3.0, accel=3 * F, decel=5 * F, stop_extra=6.0),
        stagger=dict(step=5 * F, amp=30.0, lean=11.0, bob=0.12, bob_delay=0.0, pitch_bob=2.0,
                     arm=0.0, face_swing=128.0, face_raise=-25.0, head_nod=25.0, head_bob=5.0,
                     roll=-6.0, limp=0.45, swing_raise=3.0, accel=4 * F, decel=6 * F, stop_extra=5.0),
        scurry=dict(step=2.5 * F, amp=18.0, lean=10.0, bob=0.04, bob_delay=0.0, pitch_bob=1.0,
                    arm=22.0, arm_fwd=22.0, arm_raise=10.0, arm_lag=0.5 * F, head_nod=-4.0, head_bob=2.0,
                    roll=-2.0, swing_raise=0.0, accel=2 * F, decel=4 * F, stop_extra=10.0),
        run=dict(step=3.75 * F, amp=42.0, lean=20.0, bob=0.14, bob_delay=1.2 * F, pitch_bob=3.0,
                 arm=45.0, arm_fwd=15.0, arm_raise=8.0, arm_lag=0.5 * F, head_nod=-10.0, head_bob=4.0,
                 roll=-3.0, swing_raise=0.0, accel=4 * F, decel=6 * F, stop_extra=14.0),
    ),
)


# ------------------------------------------------------------------ helpers

def _heading(ax, ay, x, y):
    return math.degrees(math.atan2(-(x - ax), (y - ay)))


def _near(yaw, cur):
    while yaw - cur > 180:
        yaw -= 360
    while yaw - cur < -180:
        yaw += 360
    return yaw


def _sat(v, m):
    return m * math.tanh(v / m)


def _asind(v):
    return math.degrees(math.asin(max(-1.0, min(1.0, v))))


def _leg_comp(pitch, roll, hip_back=None):
    """Leg channel offsets that keep the soles under the hips' rest spot when the torso pitches / rolls about its
    centre: legs counter-rotate (legs are torso children) and lean to undo the hip shift (hips 1 stud below)."""
    if hip_back is None:
        hip_back = math.sin(math.radians(pitch))
    sw = _asind(hip_back / LEG) + pitch
    ex = _asind(math.sin(math.radians(roll)) * 0.5)
    return sw, roll + ex


def _plant(a, t):
    """Install (once) the per-actor planted-feet layer and open a plant window at t."""
    wk = getattr(a, "_wk", None)
    if wk is None:
        wk = a._wk = dict(win=[], segs=[])

        def _plant_layer(actor, tt):
            w = None
            for t0, t1 in actor._wk["win"]:
                if t0 - 1e-9 <= tt:
                    if t1 is None or tt <= t1:
                        w = 1.0
                    elif tt <= t1 + P["plant_fade"]:
                        u = (tt - t1) / P["plant_fade"]
                        w = 0.5 + 0.5 * math.cos(math.pi * u)
            if not w:
                return {}
            for s0, s1, fn in reversed(actor._wk["segs"]):
                if s0 - 1e-9 <= tt <= s1:
                    out = fn(actor, tt)
                    break
            else:
                pitch = actor._raw("torso.pitch", tt)
                roll = actor._raw("torso.roll", tt)
                sw, rc = _leg_comp(pitch, roll)
                out = {"legs.swing": sw, "lleg.raise": -rc, "rleg.raise": rc}
            if w < 1:
                out = {k: v * w for k, v in out.items()}
            return out
        a.layer(_plant_layer)
    if not wk["win"] or (wk["win"][-1][1] is not None and wk["win"][-1][1] < t):
        wk["win"].append((t, None))


def release(a, t):
    """Stop the planted-feet compensation at t (fades over 2 fr). Call before jump/fall/sit-type moves."""
    wk = getattr(a, "_wk", None)
    if wk and wk["win"] and wk["win"][-1][1] is None:
        wk["win"][-1] = (wk["win"][-1][0], t)
    return t


def _yaw_lag_layer(a):
    """Install once per actor: torso follows root.yaw late, head later still; the legs counter-twist so the feet
    face root.yaw immediately (feet lead the body)."""
    if getattr(a, "_walk_yawlag", False):
        return
    a._walk_yawlag = True
    a.spring["root.yaw"] = P["turn_spring"]

    def _yl(actor, t):
        y0 = actor._raw("root.yaw", t)
        y1 = actor._raw("root.yaw", t - P["turn_body_lag"])
        y2 = actor._raw("root.yaw", t - P["turn_body_lag"] - P["turn_head_lag"])
        tw = _sat(y1 - y0, P["turn_twist_max"])
        hd = _sat(y2 - y1, P["turn_twist_max"])
        if abs(tw) < 1e-4 and abs(hd) < 1e-4:
            return {}
        # Left Leg euler Z = -lleg.twist, Right Leg Z = +rleg.twist: cancel the torso twist on both legs
        return {"torso.twist": tw, "head.turn": hd, "lleg.twist": tw, "rleg.twist": -tw}
    a.layer(_yl)


# ------------------------------------------------------------------ turn

def turn(a, t, yaw, scene=None, into_walk=False, side=None, whip=None):
    """Snappy turn in place to absolute yaw (deg).

    Standalone (wQ f180-185): 1.5-fr crouch (lead leg steps out 30, trailing leg back 28, torso 8 / head 10
    forward, arms drop, 0.06 root sink), then the yaw: 180 deg keyed over 2 fr + spring = ~3 fr, ~8 %
    overshoot; feet point along the new yaw at once, torso trails 0.7 fr, head 0.8 fr more; mid-spin the outside
    arm flies out 16, the inside arm tucks, the head tilts 12 toward the turn.
    into_walk (6B f201-205): rise 0.1 stud for 1.5 fr, lead foot lifts, then a 1-fr whip.
    whip=True forces the 1-fr whip on a standalone turn. Returns the time the yaw key lands."""
    _plant(a, t)
    _yaw_lag_layer(a)
    cur = a.value("root.yaw", t)
    yaw = _near(yaw, cur)
    if side is not None and abs(abs(yaw - cur) - 180) < 1:
        yaw = cur + 180 * side
    delta = yaw - cur
    if abs(delta) < 2:
        return t
    mag = abs(delta)
    whip = into_walk if whip is None else whip
    dur = P["whip_time"] if whip else max(1.0 * F, P["turn_time_180"] * math.sqrt(mag / 180.0))
    left = delta > 0                       # yaw + = turn left
    lead, trail = ("lleg", "rleg") if left else ("rleg", "lleg")
    arm_out, arm_in = ("rarm", "larm") if left else ("larm", "rarm")
    k = min(1.0, mag / 90.0)
    ant = P["turn_dip_time"]
    if into_walk:
        a.move(t, ant, {"root.z": P["walk_turn_rise"], lead + ".swing": P["turn_kick"] * 0.6 * k}, ease="out")
    else:
        # roll + = toward own right: roll onto the trailing (planted) leg
        a.move(t, ant, {"root.z": -P["turn_dip"] * k, "torso.pitch": P["turn_crouch"] * k,
                        "torso.roll": P["turn_roll"] * k * (1 if left else -1),
                        "head.nod": P["turn_crouch_head"] * k, "arms.raise": -6 * k,
                        lead + ".swing": P["turn_kick"] * k}, ease="out")
    ty = t + ant
    a.move(ty, dur, {"root.yaw": yaw}, ease="linear")
    a.move(ty, dur + F, {lead + ".swing": 0, "torso.roll": 0, "root.z": 0.0}, ease="smooth")
    if not into_walk:
        a.move(ty, dur, {"torso.pitch": 0, "head.nod": 0, "head.tilt": -P["turn_tilt"] * (1 if left else -1) * k,
                         arm_out + ".raise": P["turn_arm_out"] * k, arm_in + ".raise": P["turn_arm_in"] * k},
               ease="out")
        a.move(ty + dur + 2 * F, 3 * F, {"head.tilt": 0, "arms.raise": 0}, ease="smooth")
    return ty + dur


def face(a, t, x, y, scene=None, **kw):
    """turn() toward point (x, y)."""
    ax, ay = a.value("root.x", t), a.value("root.y", t)
    return turn(a, t, _heading(ax, ay, x, y), scene=scene, **kw)


# ------------------------------------------------------------------ stop

def stop(a, t, gait="walk", scene=None):
    """Weight-forward stop at arrival time t.

    Torso pitches stop_extra deg past the walk lean in 2 fr (starting 2 fr before arrival), is released to
    upright in 2 fr; the torso spring overshoots back and wobbles once, still ~5 fr later. The head nods 12
    forward and is released 1 fr after the torso, so it whips last and overshoots most. Free arms swing forward
    22 then fall back; a 0.04-stud dip on the plant. Carry keeps the arms locked (the load dips instead).
    The planted-feet layer keeps the soles still through all of it. Returns the time the pose is hit."""
    _plant(a, t)
    G = P["gaits"].get(gait, P["gaits"]["walk"])
    t0 = t - P["stop_lead"]
    lean = G["lean"]
    a.move(t0, P["stop_in"], {"torso.pitch": lean + G.get("stop_extra", P["stop_extra"]),
                              "head.nod": G["head_nod"] + P["stop_head"]}, ease="out")
    t1 = t0 + P["stop_in"]
    end_pitch, end_nod = (G["lean"] * 0.6, G["head_nod"] * 0.8) if gait == "stagger" else (0.0, 0.0)
    t2 = a.move(t, P["stop_out"], {"torso.pitch": end_pitch}, ease="smooth")
    a.move(t + F, P["stop_out"], {"head.nod": end_nod}, ease="smooth")
    a.move(t - 1 * F, 1.5 * F, {"root.z": -P["stop_dip"]}, ease="out")
    a.move(t + 0.5 * F, 2.5 * F, {"root.z": 0}, ease="smooth")
    if gait == "carry":
        a.move(t, 1.5 * F, {"arms.swing": G["carry_swing"] - G["load_bob"]}, ease="out")
        a.move(t + 1.5 * F, 2.5 * F, {"arms.swing": G["carry_swing"]}, ease="smooth")
    elif gait != "stagger":   # stagger: hands stay on the face
        a.move(t0, P["stop_in"], {"arms.swing": P["stop_arms"]}, ease="out")
        a.move(max(t1, t), P["stop_out"] + F, {"arms.swing": 0, "arms.raise": 0}, ease="smooth")
    return t2


# ------------------------------------------------------------------ walk

def _profile(D, v, ta, td):
    """Distance-time profile: smooth velocity ramp-up over ta, cruise, linear velocity decay over td (ease-out
    stop). Returns (duration, s(t), v(t), cruise v)."""
    tc = D / v - ta / 2 - td / 2
    if tc < 0:   # short walk: scale the cruise speed down
        v = D / (ta / 2 + td / 2)
        tc = 0.0
    T = ta + tc + td

    def s(t):
        if t <= 0:
            return 0.0
        if t < ta:   # v(t) = v (1 - cos(pi t / ta)) / 2
            return v * (t / 2 - ta / (2 * math.pi) * math.sin(math.pi * t / ta))
        s1 = v * ta / 2
        if t < ta + tc:
            return s1 + v * (t - ta)
        s2 = s1 + v * tc
        if t < T:
            u = t - ta - tc
            return s2 + v * (u - u * u / (2 * td))
        return D

    def vel(t):
        if t <= 0 or t >= T:
            return 0.0
        if t < ta:
            return v * (0.5 - 0.5 * math.cos(math.pi * t / ta))
        if t < ta + tc:
            return v
        return v * (1 - (t - ta - tc) / td)
    return T, s, vel, v


def _t_at(s_of, target, T):
    lo, hi = 0.0, T
    for _ in range(50):
        mid = (lo + hi) / 2
        if s_of(mid) < target:
            lo = mid
        else:
            hi = mid
    return hi


def _swing_ease(u):
    """Swing foot: leaves fast, lands soft (reaches the front pose a little early, so contact reads)."""
    u = max(0.0, min(1.0, u))
    w = min(1.0, u / 0.85)
    return 0.5 - 0.5 * math.cos(math.pi * (1 - (1 - w) ** 1.4))


def _feet(phi, nsteps, d, sh):
    """Foot offsets ahead of the root (studs) for left/right at step coordinate phi in [0.5, nsteps + 0.5].
    Contacts at integer phi; phi = 0.5 / nsteps + 0.5 = legs together. First swing leg = right. Footprint k
    (planted at phi = k, 1 <= k < nsteps) sits sh further back (centred on the leaning hip); the first and last
    (rest) footprints are unshifted, so nothing pops at the start or the end."""
    def shk(k):
        return sh if 1 <= k < nsteps else 0.0
    j = int(math.floor(phi))
    u = phi - j
    h = d / 2
    stance_off = h - u * d - shk(j)
    uo = P["toe_off"]
    if j == 0:                       # start half step
        sw = (h - shk(1)) * _swing_ease((u - 0.5) * 2)
    else:
        # double support: the trailing foot stays locked for the first uo of the step (the rising hip lifts it
        # off the floor in place), then swings
        back = -h - shk(j - 1)
        if u < uo:
            sw = back - u * d
        else:
            st = back - uo * d
            if phi >= nsteps:        # end half step: the foot lands early, before the body stops
                e = _swing_ease((u - uo) / (0.4 - uo))
                sw = st * (1 - e)
            else:
                e = _swing_ease((u - uo) / (1 - uo))
                sw = st * (1 - e) + (h - shk(j + 1)) * e
    if j % 2 == 0:                   # j=0: left planted, right swings
        return stance_off, sw, u
    return sw, stance_off, u


def walk(a, t, x, y, scene=None, gait="walk", stop_at_end=True):
    """Walk in a straight line to (x, y) with gait walk|carry|stagger|scurry|run.

    Timing (reference fr @30): turn into the heading if needed (rise 1.5 fr, 1-fr whip, translation 1 fr after
    the yaw starts); speed ramps up over 2-4 fr; step 5 fr (walk/carry/stagger), 3.75 (run), 2.5 (scurry), each
    a whole number of 24-fps frames, contacts snapped to the 24-fps grid; legs +-amp at contact; arms reach
    each swing pose in 2 fr and overshoot 12-15 % (std spring); bob lowest at contact (+0.5 fr geometric),
    highest at passing; head bob trails 1.25 fr; ease-out stop over 4-6 fr into stop().
    Returns the stop pose time (or the arrival time if stop_at_end=False)."""
    G = P["gaits"][gait]
    _plant(a, t)
    ax, ay = a.value("root.x", t), a.value("root.y", t)
    dx, dy = x - ax, y - ay
    D = math.hypot(dx, dy)
    if D < 0.1:
        return t
    hd = _heading(ax, ay, x, y)
    cur = a.value("root.yaw", t)
    if abs(_near(hd, cur) - cur) > 10:
        te = turn(a, t, hd, scene=scene, into_walk=True)
        t0 = max(t, te - P["whip_time"] + P["walk_turn_overlap"])
    else:
        _yaw_lag_layer(a)
        a.move(t, 2 * F, {"root.yaw": _near(hd, cur)}, ease="smooth")
        t0 = t
    # stride: fit a whole number of steps, starting and ending with a half step
    d0 = 2 * LEG * math.sin(math.radians(G["amp"]))
    n = max(1, int(round(D / d0)))
    d = D / n
    v = d / G["step"]
    T, s_of, v_of, vc = _profile(D, v, G["accel"], G["decel"])
    # contact k happens at s = (k - 0.5) d; snap contact 2 (or 1) onto the render grid
    contacts = [_t_at(s_of, (k - 0.5) * d, T) for k in range(1, n + 1)]
    if P["grid_fps"]:
        g = 1.0 / P["grid_fps"]
        ref = t0 + contacts[min(1, n - 1)]
        t0 += math.ceil(ref / g - 1e-6) * g - ref
    t1 = t0 + T
    a.hold(t0, ["root.x", "root.y"])
    a.ch["root.x"].key(t1, x, lambda u: s_of(u * T) / D)
    a.ch["root.y"].key(t1, y, lambda u: s_of(u * T) / D)

    # keyed (sprung) posture, from the translation start (not before: Mom rises upright, turns, then leans)
    pose = {"torso.pitch": G["lean"], "head.nod": G["head_nod"]}
    if gait == "carry":
        pose.update({"arms.swing": G["carry_swing"], "arms.raise": G["carry_raise"]})
    elif gait == "stagger":
        pose.update({"arms.swing": G["face_swing"], "arms.raise": G["face_raise"]})
    else:
        pose.update({"arms.raise": G.get("arm_raise", 0.0), "arms.swing": G.get("arm_fwd", 0.0)})
    a.move(t0, 3 * F, pose, ease="out")

    # per-step sprung keys: free arms swing opposite the landing leg; carry load dips 1 fr after contact
    for k, tc in enumerate(contacts, start=1):
        tk = t0 + tc
        a.event(tk, "step", gait=gait)
        if scene is not None:
            scene.emit_event(tk, "footstep", actor=a.name, gait=gait)
        if G.get("arm"):
            A = G["arm"] * (0.7 if k == 1 else 1.0)
            sgn = 1 if k % 2 == 1 else -1        # contact 1 = right foot forward -> left arm forward
            a.move(tk + G["arm_lag"] - F, 2 * F, {"larm.swing": G["arm_fwd"] + sgn * A,
                                                  "rarm.swing": G["arm_fwd"] - sgn * A}, ease="out")
        if gait == "carry" and k < n:
            a.move(tk, 1.5 * F, {"arms.swing": G["carry_swing"] - G["load_bob"]}, ease="out")
            a.move(tk + 1.5 * F, 2 * F, {"arms.swing": G["carry_swing"]}, ease="smooth")

    bob, bdel = G["bob"], G["bob_delay"]
    sh = math.sin(math.radians(G["lean"]))
    limp = G.get("limp", 0.0)

    def phi_at(tt):
        return 0.5 + s_of(tt - t0) / d

    def bobn(tt):
        ph = phi_at(tt - bdel)
        j = int(math.floor(ph))
        lf = 1 + limp * (1 if j % 2 else -1)
        return lf * (0.5 - 0.5 * math.cos(2 * math.pi * ph))   # 0 at contact, max at passing

    def _walk(actor, tt):
        w = v_of(tt - t0) / vc
        ph = phi_at(tt)
        j = int(math.floor(ph))
        lo, ro, u = _feet(ph, n, d, sh)
        pb = G["pitch_bob"] * w * math.cos(2 * math.pi * phi_at(tt - bdel))   # most forward at contact
        pitch = actor._raw("torso.pitch", tt) + pb
        hb = math.sin(math.radians(pitch))     # hips sit this far behind the torso centre
        lt = _asind((lo + hb) / LEG) + pitch
        rt = _asind((ro + hb) / LEG) + pitch
        lf = 1 + limp * (1 if j % 2 else -1)
        roll_l = G["roll"] * w * lf * math.sin(math.pi * ph)   # j even: left stance -> lean left (negative)
        rl = roll_l + actor._raw("torso.roll", tt)
        _, rc = _leg_comp(0.0, rl)
        out = {"lleg.swing": lt, "rleg.swing": rt, "root.z": bob * w * bobn(tt), "torso.pitch": pb,
               "torso.roll": roll_l, "lleg.raise": -rc, "rleg.raise": rc}
        if G.get("swing_raise"):
            ue = 0.4 if ph >= n else 1.0          # the final half step lands at u = 0.4
            q = max(0.0, min(1.0, (ph - j - P["toe_off"]) / (ue - P["toe_off"])))
            kk = math.sin(math.pi * q) * (1.0 if j > 0 else 0.0)
            sl = "rleg.raise" if j % 2 == 0 else "lleg.raise"
            out[sl] += G["swing_raise"] * kk
        out["head.nod"] = -0.6 * G["pitch_bob"] * w * math.cos(2 * math.pi * phi_at(tt - F)) \
            + G["head_bob"] * w * (0.5 - bobn(tt - 1.25 * F)) * 2
        return out

    a._wk["segs"].append((t0, t1, _walk))
    if not stop_at_end:
        return t1
    if scene is not None and gait in ("run", "scurry"):
        scene.effect(t1 - 2 * F, "dust", pos=(x + dx / D * 0.8, y + dy / D * 0.8, 0.0))
        scene.emit_event(t1 - 2 * F, "skid", actor=a.name, gait=gait, pos=(x, y, 0.0))
    return stop(a, t1, gait=gait, scene=scene)
