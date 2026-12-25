"""JUMPING move family: jump, land, hop, tantrum_hops, pop_up.

Timing source: STYLE.md section 3 "Jump", analysis/motion_wQiOezOSMAM_a.md (CAMO jump f1-f17, DAD landing
f118-f129, RED tantrum hop f80-f89), motion_wQiOezOSMAM_b.md (tantrum jump P3), motion_6Bl1NGISmJQ_a.md
(kid excited hop f84-f89, kid pop-up f55-f66). Frame counts are 30 fps reference frames (fr).
Round 2 fixes: analysis/critique_jump_r1.md (see analysis/notes_jump.md).

How it is built
- The vertical path (crouch, unroll, ballistic arc, landing sink, rise, wobble) is NOT sprung: it is
  hand-keyed into a private per-actor channel added to root.z through one layer (`_zch`). Its timing is exact
  to the frame, and chained jumps simply continue from the landing crouch. The feet never leave the floor
  after contact: the landing "overshoot" is a 0.035-stud toe rise; the visible stretch is the torso/head
  springing past upright (plus a small keyed stretch).
- Pose channels (torso, head, arms, legs) use `a.move` keys and the actor's springs. Keys sit ~1 fr before
  the wanted visible arrival (spring delay, +1 fr arm/head lag).
- Arm/leg angles are torso-space; every pose here is specified in WORLD terms and converted
  (`swing_torso = swing_world + torso_pitch`), so crouch arms cross at the chest and landing arms do not fly
  back like wings.
- root.pivot = 1 during the move (torso pivots at the hips) so the crouch/landing lean does not slide the feet.
- Horizontal travel happens only between liftoff and contact (+3 % slide): no skating while planted.
- R6 is rigid (no squash, no knees): depth comes from torso pitch + leg splay + a modest sink.
"""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "core"))
import anim  # noqa: E402

F = 1 / 30.0  # one reference frame

P = dict(
    # ---- anticipation crouch (CAMO f1-f3): 2 fr down, extreme held 1 fr
    crouch_fr=2.0,
    crouch_hold_fr=1.0,
    crouch_sink=0.2,         # root.z sink (studs)
    crouch_pitch=32.0,       # torso forward (CAMO's drop is mostly knees; we keep the bow moderate)
    crouch_roll=20.0,        # torso roll away from a sideways jump (scaled by the sideways component)
    crouch_nod=20.0,         # head bowed / tucked
    crouch_arms={"swing_w": 85.0, "raise": -45.0},   # WORLD swing: forearms crossed in front of the chest
    crouch_legs=(32.0, -28.0),                       # leg splay, world angles (front, back)
    # ---- takeoff (CAMO f2-f4.5): unroll 2 fr with ease-in into the arc, arms lead
    unroll_fr=2.0,
    arms_lead_fr=1.0,        # arm keys start this much before the torso keys (they also lag +1 fr)
    # ---- air (CAMO f4.5-f10): 5.5 fr for ~0.7 stud clearance, apex hang ~2.5 fr
    air_fr=5.5,
    clearance=0.7,
    arc_pow=2.6,             # 2 = parabola; higher = flatter top (longer hang), faster takeoff/fall
    air_pitch=-14.0,         # torso leans back (halved on sideways jumps, where the lean is the roll)
    air_side=12.0,           # roll away from sideways travel, built after liftoff
    air_nod=-12.0,           # head tipped back, looking up
    air_arms=(130.0, 105.0),  # sideways V: lead arm, other arm (raise, deg)
    air_arm_swing=15.0,
    air_arms_fwd=(150.0, -45.0),  # forward/profile jumps: split-leap arms by WORLD swing (lead up, other back)
    air_legs=(50.0, -40.0),  # scissor: front leg forward, back leg back (world angle)
    air_drift=10.0,          # limbs keep drifting this many degrees across the hang (moving hold)
    # ---- landing (CAMO f10-f23, DAD f118-f129)
    land_sink=0.28,          # root.z sink (the rest of the drop is pitch + splay)
    land_sink_fr=1.5,
    land_hold_fr=0.75,
    land_rise_fr=4.5,        # bottom -> peak
    land_over=0.035,         # toe rise at the peak (studs) -- the feet stay planted
    land_under=0.02,         # one small dip after the peak (studs)
    land_settle_fr=5.0,      # peak -> still
    land_stretch={"torso.pitch": -6.0, "head.nod": -10.0},  # extension past upright at the peak (pose, not root)
    land_pitch=34.0,
    land_nod=22.0,
    land_arms={"swing_w": -30.0, "raise": 25.0},   # WORLD swing: arms trail ~30 deg back, slightly out
    land_legs=(40.0, -35.0),
    land_splay=20.0,         # legs.raise outward on landing (lowers the hips without sinking the feet)
    land_slide=0.03,         # fraction of the horizontal travel that happens after contact
    dust_spread=2.2,
    # ---- faces (hard swaps 1 fr before the body moves); None = leave as is
    face_crouch="angry",
    face_air="joy",
    face_land=None,
    # ---- small excited hop (kid, 6B f84-f89): no crouch
    hop_up_fr=1.5,
    hop_apex_fr=0.75,
    hop_down_fr=1.5,
    hop_height=0.5,
    hop_arms=78.0,           # + spring -> ~90 deg peak
    hop_land_sink=0.1,
    hop_face="joy",
    # ---- tantrum hops (RED f80-f102)
    tantrum_dip=0.2,
    tantrum_heights=(0.5, 0.42, 0.55),
    tantrum_airs=(6.0, 5.0, 6.5),
    tantrum_roll=(18.0, -12.0, 15.0),   # roll through the air: takeoff, apex, landing
    tantrum_land_fr=3.0,     # ground time between hops (landing compress = next dip)
    tantrum_face="scream",
    # ---- kid pop-up (6B f55-f66)
    pop_rise=1.7,
    pop_over=0.28,
    pop_arms=105.0,          # + spring -> ~125 deg ta-da
    # ---- rest pose to recover to
    rest=dict(),
)

REST_CH = ("torso.pitch", "torso.roll", "torso.twist", "head.nod", "head.turn", "head.tilt",
           "larm.swing", "larm.raise", "rarm.swing", "rarm.raise", "lleg.swing", "lleg.raise",
           "rleg.swing", "rleg.raise")


# ------------------------------------------------------------------ helpers

def _zch(a):
    """Per-actor private vertical channel added to root.z through one layer (keys exact, not sprung)."""
    ch = getattr(a, "_jump_z", None)
    if ch is None:
        ch = a._jump_z = anim.Channel(0.0)

        @a.layer
        def _jump_z_layer(actor, t):
            if not ch.keys:
                return {}
            return {"root.z": ch.sample(t)}
    return ch


def _zkey(a, t, v, ease="smooth"):
    ch = _zch(a)
    if not ch.keys:
        ch.key(-1.0, 0.0, "linear")
    ch.key(t, v, ease)


def _arc(a, t0, dur, h, base0=0.0, base1=0.0, pw=None, step=0.25 * F):
    """Ballistic-looking arc on the private z channel from t0 to t0+dur. Flat-topped by `pw`."""
    pw = P["arc_pow"] if pw is None else pw
    n = max(2, int(round(dur / step)))
    for i in range(1, n + 1):
        u = i / n
        y = h * (1 - abs(2 * u - 1) ** pw) + base0 + (base1 - base0) * u
        _zkey(a, t0 + dur * u, y, "linear")


def _pivot(a, t, v):
    """root.pivot (unsprung) eased to v over 0.5 fr: 1 = torso pivots at the hips (no foot slide on leans)."""
    if abs(a.value("root.pivot", t) - v) > 1e-6:
        a.move(t, 0.5 * F, {"root.pivot": v}, ease="linear")


def _travel_frame(a, t, dx, dy):
    """Travel direction in the actor's own frame -> (forward component, right component), each -1..1."""
    d = math.hypot(dx, dy)
    if d < 1e-6:
        return 0.0, 0.0
    fx, fy = a.forward(t)
    rx, ry = fy, -fx           # own right
    return (dx * fx + dy * fy) / d, (dx * rx + dy * ry) / d


def _legs(pitch, front, back, lead="l"):
    """Leg swing values so the legs make `front`/`back` WORLD angles while the torso is pitched `pitch`."""
    f, b = pitch + front, pitch + back
    return {"lleg.swing": f, "rleg.swing": b} if lead == "l" else {"lleg.swing": b, "rleg.swing": f}


def _air_legs(pitch, along, side, lead):
    """Scissor aimed along the travel: the front leg kicks toward the travel direction (sideways travel uses
    the leg's raise, so the kick reads on camera when jumping across the screen); the back leg tucks back."""
    fr, bk = P["air_legs"]
    out = _legs(pitch, fr, bk, lead)
    if abs(side) > 0.2:
        fl = "lleg" if side < 0 else "rleg"       # travel to own left -> left leg leads
        bl = "rleg" if fl == "lleg" else "lleg"
        k = min(1.0, abs(side))
        out = {fl + ".swing": pitch + fr * max(0.25, along), fl + ".raise": fr * 0.8 * k,
               bl + ".swing": pitch + bk, bl + ".raise": -8.0 * k}
    else:
        out.update({"lleg.raise": 0.0, "rleg.raise": 0.0})
    return out


def _lr(lead, v_lead, v_other, ch):
    l, r = (v_lead, v_other) if lead == "l" else (v_other, v_lead)
    return {"larm." + ch: l, "rarm." + ch: r}


def _air_arms(lead, pitch, along, drift=0.0):
    """Air arms. Sideways / standing: a V by raise (reads from the front). Forward travel (along > 0.5): a
    split-leap by swing (lead arm up-forward, other back) so no hand covers the face in profile."""
    if along > 0.5:
        up, back = P["air_arms_fwd"]
        out = _lr(lead, up + pitch - drift, back + pitch - drift, "swing")
        out.update(_lr(lead, 20.0, 35.0 + drift, "raise"))
        return out
    # V above the shoulders the Roblox way (act.overhead): swing 180 - s, raise r - 180 gives the same hand
    # direction as (swing s, raise r) but keeps the arms against the torso sides instead of over its top
    out = _lr(lead, P["air_arms"][0] + drift - 180.0, P["air_arms"][1] - drift - 180.0, "raise")
    out["arms.swing"] = 180.0 - (P["air_arm_swing"] - drift)
    return out


def _rest(a, t, dur, ease="smooth"):
    pose = {c: P["rest"].get(c, 0.0) for c in REST_CH}
    a.move(t, dur, pose, ease=ease)


def _face(a, t, name):
    if name:
        a.face(t, name)


# ------------------------------------------------------------------ moves

def jump(a, t, dx=0.0, dy=0.0, height=None, scene=None, crouch=True, recover=True, lead=None):
    """Big jump: crouch anticipation, takeoff with the arms leading, air pose (V arms or split leap, scissor
    legs, lean back), apex hang, landing sink, spring recovery. dx/dy = world travel (studs).

    Timing (reference frames from t; CAMO f1-f17):
      0-2   crouch (keyed from -1 so frame 1 already moves), 2-3 extreme held (= ref f1-f3); face_crouch at -1
      3-5   unroll 2 fr (ease-in; arms lead, torso unrolls incl. the crouch roll, head +1), liftoff at 5;
            face_air at 2
      5-10.7 air 5.5 fr (scaled by sqrt(height/0.7)), 0.7 stud clearance, hang ~2.5 fr, arms peak 1 fr
            before the apex, limbs drift until 2.5 fr before contact; horizontal travel only in the air
      10.7  contact (= ref f10): arms snap down on the contact frame, sink 1.5 fr, hold 0.75, rise 4.5 fr
            (feet planted, torso/head overshoot past upright), one dip, still 5 fr after the peak
    crouch=False: start from a landing crouch already held (chaining); the takeoff starts at t.
    recover=False: stop in the landing crouch and return the time its hold ends (use it as the next
    anticipation). lead: arm that goes highest ("l"/"r"); default = the arm trailing a sideways jump.
    Returns the end time."""
    h = P["clearance"] if height is None else height
    air = P["air_fr"] * F * math.sqrt(max(0.15, h) / P["clearance"])
    along, side = _travel_frame(a, t, dx, dy)
    moving = abs(dx) + abs(dy) > 1e-6
    lean_pitch = P["air_pitch"] * (1.0 if not moving else max(0.6, along if along > 0 else 0.6))
    lean_pitch *= (1.0 - 0.5 * min(1.0, abs(side)))
    lean_roll = -P["air_side"] * side
    cp = P["crouch_pitch"]
    if lead is None:
        lead = ("r" if side < 0 else "l") if abs(side) > 0.3 else "l"
    _pivot(a, t - 1.5 * F, 1.0)

    # ---- anticipation
    if crouch:
        tc = t + P["crouch_fr"] * F                 # crouch extreme
        th = tc + P["crouch_hold_fr"] * F           # release
        _face(a, t - F, P["face_crouch"])
        _zkey(a, t, 0.0, "smooth")
        _zkey(a, tc, -P["crouch_sink"], "out")
        _zkey(a, th, -P["crouch_sink"], "linear")
        ca = P["crouch_arms"]
        a.move(t - 1.0 * F, P["crouch_fr"] * F, dict(
            {"torso.pitch": cp, "torso.roll": -P["crouch_roll"] * side, "head.nod": P["crouch_nod"],
             "head.tilt": -8.0 * side, "arms.swing": ca["swing_w"] + cp, "arms.raise": ca["raise"],
             "legs.raise": 0.0},
            **_legs(cp, P["crouch_legs"][0], P["crouch_legs"][1], lead)), ease="out")
    else:
        th = t
        _zkey(a, t, _zch(a).sample(t), "linear")

    # ---- takeoff: unroll with ease-in (fastest when the feet leave the floor)
    _face(a, th - F, P["face_air"])
    tu = th + P["unroll_fr"] * F                    # liftoff
    _zkey(a, tu, 0.0, "in")
    t_land = tu + air
    a.event(tu, "takeoff")
    _arc(a, tu, air, h)
    # arms lead: start before the torso; the V peaks ~1 fr before the apex
    ta = th - P["arms_lead_fr"] * F
    a.move(ta, 2.0 * F, _air_arms(lead, lean_pitch, along), ease="out")
    # torso unrolls to upright-ish (incl. the crouch roll), head follows (+1 fr lag built into the actor)
    a.move(th + 0.5 * F, 1.75 * F, dict(
        {"torso.pitch": lean_pitch, "torso.roll": 0.0, "head.nod": P["air_nod"], "head.tilt": 0.0},
        **_air_legs(lean_pitch, along, side, lead)), ease="smooth")
    # hang: the sideways lean builds after liftoff; limbs keep drifting until 1 fr before contact
    tm = th + 1.5 * F
    a.move(tm, max(F, t_land - 2.5 * F - tm), dict(
        _air_arms(lead, lean_pitch * 0.85, along, P["air_drift"]),
        **{"torso.pitch": lean_pitch * 0.85, "torso.roll": lean_roll}), ease="smooth")

    # ---- horizontal travel: liftoff -> contact (linear), tiny slide after contact
    if moving:
        x0, y0 = a.value("root.x", tu), a.value("root.y", tu)
        s = P["land_slide"]
        a.hold(tu, ["root.x", "root.y"])
        a.ch["root.x"].key(t_land, x0 + dx * (1 - s), "linear")
        a.ch["root.y"].key(t_land, y0 + dy * (1 - s), "linear")
        a.ch["root.x"].key(t_land + 1.5 * F, x0 + dx, "out")
        a.ch["root.y"].key(t_land + 1.5 * F, y0 + dy, "out")

    # legs reach down for the catch ~1.5 fr before contact
    a.move(t_land - 2.0 * F, 1.5 * F, dict(_legs(lean_pitch * 0.5, 25.0, -12.0, lead),
                                          **{"lleg.raise": 6.0, "rleg.raise": 6.0}), ease="smooth")
    return land(a, t_land, scene=scene, recover=recover, lead=lead, side=side)


def land(a, t, scene=None, sink=None, recover=True, lead="l", side=0.0, heavy=1.0):  # noqa: C901
    """Landing at contact time t (reusable: jumps, drop-ins). Arms snap down on the contact frame, the body
    sinks into a lunge crouch, holds, and springs up; the feet stay planted (toe rise <= 0.035 stud) and the
    overshoot is the torso/head extending past upright. Dust puff at the feet.

    Timing (fr from contact; CAMO f10-f23, DAD f118-f129): arms keyed -2.5..-1 (visible arrival on contact), sink 1.5
    (ease-out), hold 0.75, rise 4.5 to the peak, one small dip, still ~5 fr after the peak. heavy>1 deepens
    and lengthens the sink. recover=False: stays in the crouch and returns the end of the hold.
    Returns the end time."""
    a.event(t, "land", heavy=heavy)
    s = (P["land_sink"] if sink is None else sink) * heavy
    tb = t + P["land_sink_fr"] * F * (1 + 0.3 * (heavy - 1))
    th = tb + P["land_hold_fr"] * F
    _pivot(a, t - 2.0 * F, 1.0)
    _zkey(a, t, 0.0, "in")
    _zkey(a, tb, -s, "out")
    _zkey(a, th, -s, "linear")
    lp = P["land_pitch"] * min(1.6, heavy)
    la = P["land_arms"]
    # arms on their own key so they land with contact (they lag +1 fr and spring)
    a.move(t - 2.5 * F, 1.5 * F, {"arms.raise": la["raise"], "arms.swing": la["swing_w"] + lp}, ease="in")
    # body pose: keyed ~1 fr early (spring delay)
    a.move(t - 1.0 * F, 1.5 * F, dict(
        {"torso.pitch": lp, "torso.roll": 0.4 * P["crouch_roll"] * side, "head.nod": P["land_nod"],
         "legs.raise": P["land_splay"]},
        **_legs(lp, P["land_legs"][0], P["land_legs"][1], lead)), ease="out")
    _face(a, t, P["face_land"])
    if scene is not None:
        scene.effect(t, "dust", pos=(a.value("root.x", t), a.value("root.y", t), 0.0),
                     spread=P["dust_spread"], n=7)
    if not recover:
        return th
    rise = P["land_rise_fr"] * F
    tp = th + rise
    _zkey(a, tp, P["land_over"], "smooth")
    tq = tp + 0.45 * P["land_settle_fr"] * F
    _zkey(a, tq, -P["land_under"], "smooth")
    te = tp + P["land_settle_fr"] * F
    _zkey(a, te, 0.0, "smooth")
    # unroll into a small extension past upright (the overshoot lives in the pose), then rest
    st = dict(P["land_stretch"], **{c: P["rest"].get(c, 0.0) for c in REST_CH if c not in P["land_stretch"]})
    a.move(th, 2.5 * F, st, ease="smooth")
    _rest(a, th + 2.5 * F, 2.5 * F, ease="smooth")
    _pivot(a, te, 0.0)
    return te


def hop(a, t, height=None, scene=None, arms=None):
    """Small excited hop, no crouch (kid 6B f84-f89): face swap at -1, up 1.5 fr (~0.5 stud), apex 0.75 fr,
    down 1.5 fr, arms out to ~90 deg peaking 0.5-1 fr after the body apex, 1-fr landing dip, arms settle
    without swinging into the body. Returns the end time."""
    h = P["hop_height"] if height is None else height
    ar = P["hop_arms"] if arms is None else arms
    up, ap, dn = P["hop_up_fr"] * F, P["hop_apex_fr"] * F, P["hop_down_fr"] * F
    _face(a, t - F, P["hop_face"])
    _pivot(a, t - 1.5 * F, 1.0)
    _zkey(a, t, 0.0, "smooth")
    _zkey(a, t + up, h, "out")
    _zkey(a, t + up + ap, h * 0.96, "smooth")
    tl = t + up + ap + dn
    a.event(t + up, "takeoff", small=True)
    a.event(tl, "land", heavy=0.5)
    _zkey(a, tl, 0.0, "in")
    _zkey(a, tl + 1.0 * F, -P["hop_land_sink"], "out")
    _zkey(a, tl + 3.5 * F, 0.02, "smooth")
    _zkey(a, tl + 6.0 * F, 0.0, "smooth")
    # arms fling out (lag +1 fr and spring put the peak just after the apex)
    a.move(t - 0.5 * F, 1.5 * F, {"arms.raise": ar, "arms.swing": 10.0, "torso.pitch": -6.0, "head.nod": -10.0,
                                 "lleg.swing": 8.0, "rleg.swing": -8.0, "legs.raise": 6.0}, ease="out")
    a.move(tl - 1.0 * F, 2.0 * F, {"arms.raise": 8.0, "arms.swing": 0.0, "torso.pitch": 3.0, "head.nod": 4.0,
                                   "legs.swing": 0.0, "legs.raise": 0.0}, ease="smooth")
    a.move(tl + 1.5 * F, 3.0 * F, {"torso.pitch": 0.0, "head.nod": 0.0, "arms.raise": 0.0}, ease="smooth")
    if scene is not None:
        scene.effect(tl, "dust", pos=(a.value("root.x", tl), a.value("root.y", tl), 0.0), spread=1.2, n=5,
                     size=0.35)
    _pivot(a, tl + 6.0 * F, 0.0)
    return tl + 6.0 * F


def tantrum_hops(a, t, n=3, scene=None):
    """Tantrum: a 1-fr hunch, then n hops in place, each a 1.5-fr dip (held 0.5), 5-6.5 fr air at 0.42-0.55
    stud (varied per hop), the torso roll swinging through upright AT the apex (18 -> -12 -> 15, alternating
    sides), head thrown back/sideways leading the arms, arms in a V, legs frog-kicking sideways. Cycle ~9 fr
    (RED f80-f102). Face `tantrum_face` 1 fr before the hunch. Returns the end time."""
    r0, r1, r2 = P["tantrum_roll"]
    dip = P["tantrum_dip"]
    gap = P["tantrum_land_fr"] * F           # ground time between hops (landing compress = next dip)
    _face(a, t - 2 * F, P["tantrum_face"])
    _pivot(a, t - 2.5 * F, 1.0)
    # hunch (the visible compress before hop 1, RED f80)
    a.move(t - 1.0 * F, 1.0 * F, {"torso.pitch": 15.0, "head.nod": 15.0, "arms.raise": 20.0}, ease="out")
    a.move(t + 0.5 * F, 1.5 * F, {"torso.pitch": -4.0}, ease="out")
    _zkey(a, t, 0.0, "smooth")
    _zkey(a, t + 1.0 * F, -dip, "out")
    _zkey(a, t + 1.5 * F, -dip, "linear")
    ts = t + 1.5 * F                          # arc start (liftoff)
    tl = ts
    for i in range(n):
        sg = 1 if i % 2 == 0 else -1
        hgt = P["tantrum_heights"][i % len(P["tantrum_heights"])]
        air = P["tantrum_airs"][i % len(P["tantrum_airs"])] * F
        _arc(a, ts, air, hgt + dip * 0.5, base0=-dip, base1=0.0, pw=2.0)
        tl = ts + air
        hi, lo = (130.0, 100.0) if sg > 0 else (100.0, 130.0)
        # takeoff: head leads (thrown back + sideways), roll one way, arms V, legs frog-kick sideways
        a.move(ts - 1.0 * F, 1.0 * F, {"head.tilt": 25.0 * sg, "head.nod": -25.0}, ease="out")
        a.move(ts - 0.5 * F, 1.5 * F, {"torso.roll": r0 * sg, "larm.raise": hi - 180.0, "rarm.raise": lo - 180.0,
                                       "arms.swing": 170.0, "lleg.raise": 35.0 if sg > 0 else 12.0,
                                       "rleg.raise": 12.0 if sg > 0 else 35.0,
                                       "lleg.swing": 10.0 * sg, "rleg.swing": -10.0 * sg}, ease="out")
        # swing through upright at the apex
        a.move(ts + air * 0.15, 2.0 * F, {"torso.roll": r1 * sg, "head.tilt": -10.0 * sg}, ease="smooth")
        # landing: roll back, legs together, head comes forward
        a.move(tl - 1.0 * F, 1.5 * F, {"torso.roll": r2 * sg * 0.6, "legs.swing": 0.0, "legs.raise": 4.0,
                                       "head.nod": -8.0}, ease="out")
        if scene is not None:
            scene.effect(tl, "dust", pos=(a.value("root.x", tl), a.value("root.y", tl), 0.0), spread=1.2, n=5,
                         size=0.35)
        if i < n - 1:                         # landing compress doubles as the next hop's dip
            _zkey(a, tl + 1.0 * F, -dip, "out")
            ts = tl + gap
            _zkey(a, ts, -dip, "linear")
    _zkey(a, tl + 1.0 * F, -0.12, "out")
    _zkey(a, tl + gap, 0.0, "smooth")
    te = tl + 1.5 * F
    a.move(te - 1.0 * F, 2.0 * F, {"arms.raise": 10.0, "arms.swing": 0.0, "torso.roll": 0.0, "head.tilt": 0.0},
           ease="smooth")
    _rest(a, te + 1.0 * F, 3.0 * F)
    _pivot(a, te + 6.0 * F, 0.0)
    return te + 6.0 * F


def pop_up(a, t, rise=None, over=None, scene=None):
    """Kid pop-up into frame from behind something (6B f55-f66). The actor waits `rise` studs low (keep it
    occluded or hidden before t), then: rise 2 fr to +28 % overshoot, apex HELD 1 fr, 5-fr ease-in-out down to
    rest with no second bounce. Arms "ta-da" ~120 deg the frame after the body apex, then 90 -> 45 -> rest over
    4 fr. Face: open grin ("joy") on the first descent frame, closed smile ("happy") 4 fr later.
    Returns the end time."""
    rise = P["pop_rise"] if rise is None else rise
    over = P["pop_over"] if over is None else over
    v0 = _zch(a).sample(t - 4 * F)
    _zkey(a, t - 4 * F - 1e-3, v0, "linear")   # hard step down (the actor is occluded/hidden here)
    _zkey(a, t - 4 * F, -rise, "linear")
    _zkey(a, t, -rise, "linear")
    _zkey(a, t + 2 * F, over * rise, "out")
    _zkey(a, t + 3 * F, over * rise, "linear")
    _zkey(a, t + 8 * F, 0.0, "smooth")
    a.move(t, 1.0 * F, {"arms.raise": P["pop_arms"], "arms.swing": 15.0, "head.nod": -8.0}, ease="out")
    a.move(t + 3.0 * F, 4.0 * F, {"arms.raise": 0.0, "arms.swing": 0.0, "head.nod": 0.0}, ease="smooth")
    _face(a, t + 3 * F, "joy")
    _face(a, t + 7 * F, "happy")
    return t + 10 * F
