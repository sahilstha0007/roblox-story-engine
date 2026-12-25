"""SITTING, STANDING and IDLE/HOLDS (bounce style, see STYLE.md 2-3 and analysis/notes_sit.md).

    sit(a, t, seat=None, scene=None, face=None)    collapse onto the floor, or onto a box seat (seat=dict(h=1.2))
    stand_up(a, t, kind="unroll"|"pop", face=None) grounded 5-fr unroll (default) or the comedy pop
    sit_idle(a, t0, t1)                            seated sway, +-0.25 stud at the head, uneven 9/13 fr halves
    hold(a, t0, t1, kind="alive"|"dead")           moving hold (tiny drift) or zero motion
    attitude(a, t, roll=10, face=None)             settle into a wide, flat-footed tilted stance
    turn(a, t, yaw)                                turn in place with a dip

Every function returns its end time (seconds). Frame counts in the docstrings are 30 fps reference frames (fr).

Rig notes. The torso is the root body part: torso.pitch / roll also rotate the legs and arms. These moves key
`root.pivot = 1` at t=0 (hip pivot, see use_hip_pivot), so leans do not slide the feet or butt; a leg's WORLD
swing is legs.swing - torso.pitch. While sitting and standing up the legs are driven in world angles by a layer
(pin_sit), so the feet stay on the floor whatever the sprung torso does. root.z in ground mode is the height of
the lowest body point, so drops and rises are drawn as a base-height path pinned by the same layer.
"""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "core"))
import anim  # noqa: E402

F = 1 / 30.0

P = dict(
    # ---- turn
    turn_fr_180=3.0,      # 180 deg in 3 fr (STYLE)
    turn_dip_z=0.35,      # body dips mid-turn (ref wQ B26 ~0.4 stud)
    turn_head_tilt=22.0,  # head tilts mid-turn (ref ~30)
    turn_pitch=6.0,       # small torso dip (legs compensated, feet stay)
    turn_settle_fr=1.0,   # gap between the turn landing and the sit anticipation
    # ---- sit
    antic_fr=2.0,         # lean-forward anticipation before the drop
    antic_hold_fr=1.0,    # hold the extreme (ref wq_sit wind-up ~0.15 s incl. travel)
    antic_pitch=22.0,     # torso lean (legs stay plumb, feet planted)
    antic_arms=28.0,      # arms reach forward
    drop_fr=2.0,          # each leg slides out along the floor in 2 fr (ease-in); the hip falls onto contact
    leg_stagger_fr=0.75,  # second leg goes 0.75 fr after the first (ref f40 / f41)
    drop_roll=8.0,        # body rolls toward the first leg during the drop
    sit_back=1.2,         # root slides this far backward onto a box seat (studs)
    hop_fr=3.0,           # drop time when the seat is higher than the hip (hop up onto it)
    hop=0.30,             # apex when hopping UP onto a seat higher than the hip
    leg_splay=32.0,       # seated legs open in a V (deg each)
    sit_pitch=8.0,        # seated hunch (deg)
    land_pitch=10.0,      # torso pitch when the butt lands
    impact_pitch=36.0,    # torso folds on impact (landing +1 fr)
    unfold_over=-1.0,     # torso unfolds past upright to this pitch (~30 % of the unfold), landing +3.5 fr
    sit_arms_raise=38.0,  # seated arms out (deg); hands ~0.3 off the floor, "propped"
    sit_arms_swing=14.0,
    arms_fling=22.0,      # extra arm raise on impact (landing +1 fr), settles back
    head_rest=9.0,        # seated head nod (deg)
    head_whip=42.0,       # head whips down 35-45 deg, arrives at landing +1 fr (no spring)
    rebound_fr=1.5,       # head rebound (ref f42.5-f43.5)
    head_over=10.0,       # head rebounds this far past rest (tips back; ~30 % of the rebound with the spring)
    bump=0.04,            # butt rebound above the seat/floor (studs), never below it
    # ---- box seat prop
    box_w=2.6, box_d=1.8, box_color="#8a5a3c", box_front=0.6,
    # ---- stand up (unroll = default, ref wQ f162-f170)
    up_antic_fr=3.0,      # lean forward 3 fr (big deliberate action)
    up_antic_hold_fr=1.0,  # hold the extreme 1 fr
    up_antic_pitch=36.0,
    up_antic_arms=45.0,
    up_legs_fr=4.0,       # legs lead: from flat to under the body in 4 fr (no spring), starting 1 fr early
    up_legs_end=-8.0,     # leg world angle at the end of the leg swing (feet a little behind the hips)
    up_fr=5.0,            # torso unroll 5 fr; the torso spring overshoots ~7 % past upright
    up_over=-2.5,         # torso keyed past upright (lean back); with the spring ~-3 deg = ~7 %
    up_box_slide=0.6,     # off a box the forward slide happens in the first 60 % of the rise
    up_settle_fr=6.0,
    # ---- stand up kind="pop" (comedy)
    pop_fr=3.0, pop_hop=0.22,
    # ---- sit idle
    sway_roll=5.0,        # torso roll amplitude (deg) -> head top +-0.25 stud (hip pivot)
    sway_half_fr=(9.0, 13.0),  # uneven half periods (ref hat 5 fr one way, 8 the other)
    sway_sharp=1.6,       # >0 squares the wave a little (hangs at the extremes, STYLE loops)
    sway_head=0.3,        # head counter-tilt fraction, lags 2 fr
    sway_head_lag_fr=2.0,
    sway_arm_lag_fr=1.5,
    sway_ramp_fr=6.0,
    # ---- holds
    alive_deg=1.5,        # +-1-2 deg drift
    alive_drift_seated=0.03,  # root drift (studs) only when seated; standing bodies do not travel
    alive_period_fr=(47.0, 71.0, 89.0),
    alive_ramp_fr=4.0,
    # ---- attitude
    att_fr=2.5,           # travel 2-3 fr, the spring overshoots ~10 %
    att_head=0.10,        # extra head tilt as a fraction of the roll (head roll ~= torso roll, ref 0Il S4)
    att_stance=5.0,       # legs apart +-5 deg (world), flat-footed
    att_relax_max=0.0,    # the high-hip leg may go forward/out at most this much (0 = flat-footed block)
    att_arms_out=6.0,
)


# ------------------------------------------------------------------ helpers

def _v(a, c, t):
    return a.value(c, t)


def _fwd(yaw):
    r = math.radians(yaw)
    return -math.sin(r), math.cos(r)


def use_hip_pivot(a):
    """Key root.pivot = 1 (torso rotates about the hips) once at t=0, unless the actor already has pivot keys.
    The actor must be un-leaned at t=0 (switching the pivot during a lean slides the root by sin(lean))."""
    if not a.ch["root.pivot"].keys:
        a.ch["root.pivot"].key(0.0, 1.0, "linear")


def _leg_bottoms(pose):
    """Lowest z of the left and right leg (root space) for a partial pose dict (other channels 0)."""
    p = {c: 0.0 for c in anim.ALL}
    p.update(pose)
    eul = anim.joint_eulers(p)
    T = anim._euler(eul["Torso"])
    out = []
    for name in ("Left Leg", "Right Leg"):
        piv, half, cen = anim.PARTS[name]
        M = anim._mm(T, anim.joint_matrix(name, eul[name]))
        pw = anim._mv(T, piv)
        low = 1e9
        for sx in (-1, 1):
            for sy in (-1, 1):
                for sz in (-1, 1):
                    v = (cen[0] + sx * half[0], cen[1] + sy * half[1], cen[2] + sz * half[2])
                    low = min(low, anim._mv(M, v)[2] + pw[2])
        out.append(low)
    return out


def planted_legs(roll):
    """Leg channels for a wide, flat-footed stance under a torso roll: both legs +-att_stance outward in the
    world; the high-hip leg may go forward/out by up to att_relax_max deg to reach the floor. R6 legs are rigid
    boxes, so for roll > ~5 deg the high foot floats a little (accepted, ~0.1 stud at 10 deg).
    Returns {channel: value}."""
    s = P["att_stance"]
    base = {"torso.roll": roll, "lleg.raise": s - roll, "rleg.raise": s + roll, "lleg.swing": 0.0,
            "rleg.swing": 0.0}
    if abs(roll) < 0.2:
        return {c: base[c] for c in ("lleg.raise", "rleg.raise", "lleg.swing", "rleg.swing")}
    hi_leg = "lleg" if roll > 0 else "rleg"

    def pose(k):
        q = dict(base)
        q[hi_leg + ".swing"] = k
        q[hi_leg + ".raise"] = base[hi_leg + ".raise"] + k
        return q

    best = (1e9, 0.0)
    k = 0.0
    while k <= P["att_relax_max"] + 1e-6:
        bl, br = _leg_bottoms(pose(k))
        gap = (bl - br) if hi_leg == "lleg" else (br - bl)
        if gap <= 0.0:
            best = (0.0, k)
            break
        if gap < best[0]:
            best = (gap, k)
        k += 0.5
    q = pose(best[1])
    return {c: q[c] for c in ("lleg.raise", "rleg.raise", "lleg.swing", "rleg.swing")}


def _lowest_body(p):
    """Lowest z (root space) of the torso and legs only (arms may hang below a seat)."""
    eul = anim.joint_eulers(p)
    T = anim._euler(eul["Torso"])
    low = min(anim._mv(T, (sx, sy, sz))[2] for sx in (-1, 1) for sy in (-0.5, 0.5) for sz in (-1, 1))
    for name in ("Left Leg", "Right Leg"):
        piv, half, cen = anim.PARTS[name]
        M = anim._mm(T, anim.joint_matrix(name, eul[name]))
        pw = anim._mv(T, piv)
        for sx in (-1, 1):
            for sy in (-1, 1):
                for sz in (-1, 1):
                    v = (cen[0] + sx * half[0], cen[1] + sy * half[1], cen[2] + sz * half[2])
                    low = min(low, anim._mv(M, v)[2] + pw[2])
    return low + anim.TORSO_H


def _hip_z(p):
    """Height of the hip point (torso bottom centre) above the base, root space."""
    T = anim._euler(anim.joint_eulers(p)["Torso"])
    return anim._mv(T, (0, 0, -1))[2] + anim.TORSO_H


def _layer_window(t0, t1, ramp):
    def env(t):
        if t <= t0 or t >= t1:
            return 0.0
        u = min((t - t0) / ramp, (t1 - t) / ramp, 1.0)
        return 0.5 - 0.5 * math.cos(math.pi * u)
    return env


def _raw_pose(actor, t):
    return {c: actor._raw(c, t) for c in anim.ALL}


def _base_of(p):
    """Base height (feet origin) the bake gives for pose p in ground mode."""
    g = max(0.0, min(1.0, p["root.ground"]))
    return p["root.z"] - g * anim.lowest_point(anim.joint_eulers(p))


def _base_raw(actor, t):
    return _base_of(_raw_pose(actor, t))


def _lowest_raw(actor, t):
    return anim.lowest_point(anim.joint_eulers(_raw_pose(actor, t)))


def pin_base(a, t0, t1, path):
    """Layer: the body's base height follows path(t, b0, b1) exactly on [t0, t1] (no spring); b0/b1 are the
    base heights the springs give at t0/t1, so it is continuous at both ends."""
    cache = {}

    def ends(actor):
        key = id(actor._sim)
        if key not in cache:
            cache.clear()
            cache[key] = (_base_raw(actor, t0), _base_raw(actor, t1))
        return cache[key]

    @a.layer
    def _pin(actor, t):
        if t <= t0 or t >= t1:
            return {}
        b0, b1 = ends(actor)
        return {"root.z": path(t, b0, b1) - _base_raw(actor, t)}
    return t1


def pin_sit(a, t0, t1, legs_world, base_path):
    """Layer for sitting down / standing up on [t0, t1]:
      legs_world(leg, t, w0, w1) -> world swing (deg) of "lleg"/"rleg" (w0/w1 = the sprung world angles at
          the window ends, so it is continuous); the layer sets leg swing = world + sprung torso pitch.
      base_path(t, b0, b1, floor, pose) -> base height (or None = leave it), where floor = the base that puts
          the lowest point (with the pinned legs) exactly on the floor, pose = the pinned pose dict.
          b0/b1 = sprung base at the ends.
    Returns t1."""
    cache = {}

    def ends(actor):
        key = id(actor._sim)
        if key not in cache:
            cache.clear()
            p0, p1 = _raw_pose(actor, t0), _raw_pose(actor, t1)
            w0 = {g: p0[g + ".swing"] - p0["torso.pitch"] for g in ("lleg", "rleg")}
            w1 = {g: p1[g + ".swing"] - p1["torso.pitch"] for g in ("lleg", "rleg")}
            cache[key] = (w0, w1, _base_of(p0), _base_of(p1))
        return cache[key]

    @a.layer
    def _pin(actor, t):
        if t <= t0 or t >= t1:
            return {}
        w0, w1, b0, b1 = ends(actor)
        p = _raw_pose(actor, t)
        out = {}
        for g in ("lleg", "rleg"):
            tot = legs_world(g, t, w0[g], w1[g]) + p["torso.pitch"]
            out[g + ".swing"] = tot - p[g + ".swing"]
            p[g + ".swing"] = tot
        low = anim.lowest_point(anim.joint_eulers(p))
        floor = -low
        cur = p["root.z"] - low
        b = base_path(t, b0, b1, floor, p)
        if b is not None:
            out["root.z"] = b - cur
        return out
    return t1


def _blend(t, ta, tb, va, vb, ease=None):
    if t <= ta:
        return va
    if t >= tb:
        return vb
    u = (t - ta) / (tb - ta)
    u = ease(u) if ease else u
    return va + (vb - va) * u


def _smooth(u):
    return 0.5 - 0.5 * math.cos(math.pi * u)


# ------------------------------------------------------------------ turn

def turn(a, t, yaw):
    """Turn in place to `yaw`: 3 fr per 180 deg (min 1.5 fr). Mid-turn the body dips 0.35 stud (the root.z
    spring gives the rebound), the head tilts 22 deg and the torso dips 6 deg (legs compensated). Any attitude
    roll / stance is released at the start (re-apply attitude after if wanted). Returns the landing time."""
    use_hip_pivot(a)
    y0 = _v(a, "root.yaw", t)
    d = (yaw - y0 + 180) % 360 - 180
    if abs(d) < 1:
        return t
    dur = max(1.5, P["turn_fr_180"] * abs(d) / 180.0) * F
    h = dur * 0.5
    z0 = _v(a, "root.z", t)
    tp = P["turn_pitch"]
    a.move(t, dur, {"root.yaw": y0 + d}, ease="smooth")
    a.move(t, 2 * F, {"torso.roll": 0, "head.tilt": 0, "larm.raise": 0, "rarm.raise": 0,
                      **planted_legs(0)}, ease="smooth")
    a.move(t, h, {"root.z": z0 - P["turn_dip_z"], "torso.pitch": tp, "legs.swing": tp,
                  "head.tilt": P["turn_head_tilt"] * (1 if d > 0 else -1)}, ease="out")
    a.move(t + h, h + F, {"root.z": z0, "torso.pitch": 0, "legs.swing": 0, "head.tilt": 0}, ease="smooth")
    return t + dur


# ------------------------------------------------------------------ sit

def sit(a, t, seat=None, scene=None, face=None):
    """Sit down on the floor (seat None / h=0) or on a box seat (seat=dict(h=1.2, x=, y=, yaw=, box=True)).

    Timing (fr after t, after an optional turn of 3 fr / 180 deg + 1 fr; face swap 1 fr before the body moves):
      0-2     anticipation: torso leans 22 deg (hip pivot, legs plumb, feet planted), arms reach 28 deg;
              2-3 hold the extreme
      3-5     left leg slides out along the floor (no spring, ease-in), right leg 0.75 fr later; the hip
              falls onto floor contact (geometric: ~2 fr, gravity-like), body rolls 8 deg toward the first leg
      5.75    butt lands (tl); torso at 10 deg
      tl+1    torso folds to 36 deg, head whip 42 deg arrives (no spring), arms fling out +22 deg
      tl+1-3.5 torso unfolds past upright to -1 deg (~30 %), head rebounds with ~29 % overshoot,
              butt rebound +0.04 (never below contact)
      tl+6-9  still. Legs end in a 32 deg V, arms raised 38 deg.
    A box seat lower than the hip uses the same drop onto the seat (root slides back 1.2 studs); a seat
    >= 1.3 high is hopped onto (3 fr, apex +0.3). The box is added to scene.props when scene is given.
    Returns the time the pose is settled.
    """
    use_hip_pivot(a)
    seat = dict(seat or {})
    h = float(seat.get("h", 0.0))
    yaw0 = _v(a, "root.yaw", t)
    yaw = seat.get("yaw", yaw0)
    if face:
        a.face(t - F, face)
    t = turn(a, t, yaw)
    if abs(((yaw - yaw0 + 180) % 360) - 180) >= 1:
        t += P["turn_settle_fr"] * F
    fx, fy = _fwd(yaw)
    x0, y0 = _v(a, "root.x", t), _v(a, "root.y", t)
    back = P["sit_back"] if h > 0.05 else 0.0
    if "x" in seat and "y" in seat:
        sx, sy = seat["x"], seat["y"]
    else:
        sx, sy = x0 - fx * back, y0 - fy * back
    if scene is not None and h > 0.05 and seat.get("box", True):
        d = P["box_d"]
        c = P["box_front"] - d / 2
        scene.props.append(dict(kind="box", pos=(sx + fx * c, sy + fy * c, 0.0),
                                size=(P["box_w"], d, h) if abs(fx) < 0.5 else (d, P["box_w"], h),
                                color=seat.get("color", P["box_color"])))
    hopping = h + 1.5 >= 2.8
    floor_sit = h < 0.05
    ap, sp, lp, ip = P["antic_pitch"], P["sit_pitch"], P["land_pitch"], P["impact_pitch"]
    st = P["leg_stagger_fr"] * F
    dd = (P["hop_fr"] if hopping else P["drop_fr"]) * F

    # 1. anticipation (legs keyed = pitch so they stay plumb under the fixed hips)
    a.move(t, P["antic_fr"] * F, {"torso.pitch": ap, "legs.swing": ap, "arms.swing": P["antic_arms"],
                                  "arms.raise": 4, "head.nod": -8}, ease="smooth")
    ta = t + (P["antic_fr"] + P["antic_hold_fr"]) * F
    tl = ta + st + dd                              # second leg down = butt lands
    # 2. drop
    a.move(ta, dd, {"root.x": sx, "root.y": sy}, ease="in" if hopping else "out")
    a.move(ta, tl - ta, {"torso.pitch": lp, "arms.swing": P["sit_arms_swing"] + 10, "head.tilt": 0,
                         "torso.roll": -P["drop_roll"], "arms.raise": P["sit_arms_raise"] + 8,
                         "legs.twist": -P["leg_splay"], "legs.raise": 0,
                         "legs.swing": 90 + sp}, ease="smooth")
    a.move(ta, dd, {"root.z": h}, ease="in")      # rest target (ground mode: lowest point on the seat)
    a.move(tl, 2.5 * F, {"torso.roll": 0}, ease="smooth")
    # 3. impact: torso fold + unfold drawn exactly (no spring), head whip exact, arms fling
    a.nospring("torso.pitch", tl - 0.5 * F, tl + 8 * F)
    a.move(tl, F, {"torso.pitch": ip}, ease="out")
    a.move(tl + F, 2.5 * F, {"torso.pitch": P["unfold_over"]}, ease="smooth")
    a.move(tl + 3.5 * F, 2.0 * F, {"torso.pitch": sp + 1.5}, ease="smooth")
    a.move(tl + 5.5 * F, 1.5 * F, {"torso.pitch": sp}, ease="smooth")
    lag = a.lag.get("head", 0.0)
    a.nospring("head.nod", tl - 0.5 * F, tl + lag + 0.5 * F)
    # keys are sampled with the head lag (+1 fr): the whip key ends at tl and arrives on screen at tl+1
    a.move(tl - 1.5 * F, 1.5 * F, {"head.nod": P["head_whip"]}, ease="in")
    a.move(tl + F - lag, P["rebound_fr"] * F, {"head.nod": P["head_rest"] - P["head_over"]}, ease="smooth")
    a.move(tl + F - lag + P["rebound_fr"] * F, 2 * F, {"head.nod": P["head_rest"]}, ease="smooth")
    a.move(tl, F, {"arms.raise": P["sit_arms_raise"] + P["arms_fling"], "arms.swing": P["sit_arms_swing"]},
           ease="out")
    a.move(tl + F, 3 * F, {"arms.raise": P["sit_arms_raise"]}, ease="smooth")
    te = tl + 9 * F

    # legs in world angles: plumb during the lean, slide out (ease-in) one after the other, then flat
    def legs_world(g, tt, w0, w1):
        s0 = ta + (st if g == "rleg" else 0.0)
        if tt < s0:
            return w0
        if tt < s0 + dd:
            u = (tt - s0) / dd
            return w0 + (90.0 - w0) * u ** 1.5
        return _blend(tt, te - 3 * F, te, 90.0, w1)

    hop, bump = P["hop"], P["bump"]

    def base_path(tt, b0, b1, floor, pose):
        if tt < ta:
            return None                             # standing lean: ground contact as usual
        if tt < tl:
            if floor_sit:
                # geometric drop: the hip falls on a virtual leg 65 % lead / 35 % trailing leg, so the first leg
                # slides out along the floor and the trailing one sinks a little (reads as a buckling knee)
                q = dict(pose)
                wl = pose["lleg.swing"] - pose["torso.pitch"]
                wr = pose["rleg.swing"] - pose["torso.pitch"]
                wv = 0.65 * max(wl, wr) + 0.35 * min(wl, wr)
                q["lleg.swing"] = q["rleg.swing"] = wv + pose["torso.pitch"]
                return -anim.lowest_point(anim.joint_eulers(q))
            u = (tt - ta) / (tl - ta)
            if not hopping:
                return max(b0 + (b1 - b0) * u * u, floor)
            apex = max(b0, b1) + hop
            k = 0.55
            if u < k:
                w = u / k
                return b0 + (apex - b0) * (1 - (1 - w) ** 2)
            w = (u - k) / (1 - k)
            return max(apex + (b1 - apex) * w * w, floor)
        v = (tt - tl) / F
        off = bump * math.sin(math.pi * (v - 1.5) / 3.0) if 1.5 < v < 4.5 else 0.0
        if floor_sit:
            return floor + off
        return max(h - _lowest_body(pose) + off, floor)   # seat contact (arms may hang past the seat)

    pin_sit(a, t, te, legs_world, base_path)
    return te


# ------------------------------------------------------------------ stand up

def stand_up(a, t, kind="unroll", forward=None, face=None):
    """Stand up from a sit (floor or box).

    kind="unroll" (default, ref wQ f162-f170, grounded): 0-3 lean forward 36 deg with legs flat (hips fixed),
    arms forward 45 deg; 3-4 hold. Legs lead 1 fr early (no spring, world angles): they swing from flat to
    under the body over 4 fr (smooth), so the hips are pushed up by floor contact (feet never leave the floor);
    the torso unrolls 36 -> 0 over 5 fr starting at 4 and the spring overshoots ~7 % past upright (lean back),
    head 1 fr later; the body then settles back 0.28 over the planted feet. Off a box the root slides forward 1.2 studs in the first 60 % of the rise and the body
    rests on the seat until the feet take over. Still ~4 fr after the overshoot. Returns t + 15 fr.
    kind="pop": the comedy version: 3-fr pop, body flies 0.22 stud past standing (feet leave the floor).
    """
    use_hip_pivot(a)
    if face:
        a.face(t - F, face)
    if kind == "pop":
        return _stand_pop(a, t, forward)
    h = _v(a, "root.z", t)
    yaw = _v(a, "root.yaw", t)
    fx, fy = _fwd(yaw)
    on_box = h > 0.05
    fwd = (P["sit_back"] if on_box else 0.0) if forward is None else forward
    ap = P["up_antic_pitch"]
    da = P["up_antic_fr"] * F
    a.move(t, da, {"torso.pitch": ap, "legs.swing": 90 + ap, "arms.swing": P["up_antic_arms"],
                   "arms.raise": 10, "head.nod": -10}, ease="smooth")
    tp = t + da + P["up_antic_hold_fr"] * F       # torso starts to unroll
    tg = tp - F                                    # legs lead
    dl = P["up_legs_fr"] * F
    du = P["up_fr"] * F
    x0, y0 = _v(a, "root.x", tp), _v(a, "root.y", tp)
    a.move(tp, du, {"torso.pitch": P["up_over"], "torso.roll": 0, "arms.swing": 0, "arms.raise": 0,
                    "head.nod": 0, "head.tilt": 0}, ease="smooth")
    a.move(tp + du, 2 * F, {"torso.pitch": 0}, ease="smooth")
    a.move(tg, dl, {"legs.swing": 0, "legs.twist": 0, "legs.raise": 0}, ease="smooth")
    if fwd:
        a.move(tg, du * P["up_box_slide"], {"root.x": x0 + fx * fwd, "root.y": y0 + fy * fwd}, ease="out")
    a.move(tg, 2 * F, {"root.z": 0.0}, ease="smooth")
    te = tp + du + 6 * F
    wl = P["up_legs_end"]
    # the feet stay where they land: as the legs straighten from wl to plumb the body settles back over them
    back_shift = 2.0 * math.sin(math.radians(wl))
    xs, ys = x0 + fx * fwd, y0 + fy * fwd
    a.move(tg + dl, te - tg - dl, {"root.x": xs + fx * back_shift, "root.y": ys + fy * back_shift},
           ease="smooth")

    def legs_world(g, tt, w0, w1):
        if tt < tg:
            return w0
        if tt < tg + dl:
            return w0 + (wl - w0) * _smooth((tt - tg) / dl)
        return _blend(tt, tg + dl, te, wl, w1, _smooth)

    def base_path(tt, b0, b1, floor, pose):
        # floor: legs push the hips up from the floor; box: the seat holds the body until the feet take over
        if on_box and tt < tp + du:
            # the seat holds the hips (thighs 0.5 thick under them) until the feet take over
            return max(floor, h + 0.5 - _hip_z(pose))
        return floor

    pin_sit(a, t, te, legs_world, base_path)
    return tp + du + P["up_settle_fr"] * F


def _stand_pop(a, t, forward=None):
    """Comedy pop: lean 3 fr + hold 1, then a 3-fr pop that flies 0.22 stud past standing, drops back over
    3 fr. Returns the end time."""
    h = _v(a, "root.z", t)
    yaw = _v(a, "root.yaw", t)
    fx, fy = _fwd(yaw)
    on_box = h > 0.05
    fwd = (P["sit_back"] if on_box else 0.0) if forward is None else forward
    ap = P["up_antic_pitch"]
    da = P["up_antic_fr"] * F
    a.move(t, da, {"torso.pitch": ap, "legs.swing": 90 + ap, "arms.swing": P["up_antic_arms"],
                   "arms.raise": 6, "head.nod": -10}, ease="smooth")
    tp = t + da + P["up_antic_hold_fr"] * F
    du = P["pop_fr"] * F
    x0, y0 = _v(a, "root.x", tp), _v(a, "root.y", tp)
    a.move(tp, du, {"legs.swing": 0, "legs.twist": 0, "legs.raise": 0, "torso.pitch": 0, "torso.roll": 0,
                    "arms.swing": 0, "arms.raise": 0, "head.nod": 0, "head.tilt": 0}, ease="smooth")
    a.move(tp, du, {"root.x": x0 + fx * fwd, "root.y": y0 + fy * fwd}, ease="smooth")
    a.move(tp, du, {"root.z": 0.0}, ease="smooth")
    hop = P["pop_hop"]
    te = tp + du + 3 * F

    def path(tt, b0, b1):
        u = (tt - tp) / du
        if u < 1:
            return b0 + (b1 + hop - b0) * (1 - (1 - u) ** 2)
        w = (tt - tp - du) / (3 * F)
        return b1 + hop * (1 - w * w)
    pin_base(a, tp, te, path)
    return tp + du + 6 * F


# ------------------------------------------------------------------ seated idle

def sit_idle(a, t0, t1):
    """Seated moving hold: torso roll +-5 deg about the hips (head top +-0.25 stud) with uneven halves
    (9 fr one way, 13 fr back), slightly squared (hangs at the extremes); head counter-tilts 30 % 2 fr behind,
    arms stay plumb 1.5 fr behind. Fades in/out over 6 fr. Additive layer; returns t1."""
    use_hip_pivot(a)
    h1, h2 = (x * F for x in P["sway_half_fr"])
    A = P["sway_roll"]
    k = P["sway_sharp"]
    env = _layer_window(t0, t1, P["sway_ramp_fr"] * F)
    norm = math.tanh(k) if k > 0 else 1.0

    def wave(t):
        s = (t - t0) % (h1 + h2)
        w = math.sin(math.pi * s / h1) if s < h1 else -math.sin(math.pi * (s - h1) / h2)
        return math.tanh(k * w) / norm if k > 0 else w

    hl, al = P["sway_head_lag_fr"] * F, P["sway_arm_lag_fr"] * F

    @a.layer
    def _sway(actor, t):
        e = env(t)
        if e <= 0:
            return {}
        r = A * wave(t) * e
        rh = A * wave(t - hl) * env(t - hl)
        ra = A * wave(t - al) * env(t - al)
        return {"torso.roll": r, "head.tilt": -P["sway_head"] * rh, "arms.raise": (-ra, ra),
                "head.nod": 1.5 * abs(wave(t)) * e}
    return t1


# ------------------------------------------------------------------ holds

def hold(a, t0, t1, kind="alive", roll=None):
    """Hold the current pose from t0 to t1.

    kind="dead": zero motion (pins every target; the springs finish settling a move that just ended).
    kind="alive": the moving hold: smooth incommensurate drift on torso roll, head tilt/nod/turn and arms
    (+-1.5 deg, periods 47/71/89 fr), faded in/out over 4 fr. Standing bodies do not travel; seated ones get a
    0.03-stud root drift. roll=deg first settles into an attitude. Returns t1.
    """
    use_hip_pivot(a)
    if roll is not None:
        t0 = attitude(a, t0, roll)
    a.hold(t0)
    a.hold(t1)
    if kind == "dead":
        return t1
    seated = _v(a, "lleg.swing", t0) > 45
    env = _layer_window(t0, t1, P["alive_ramp_fr"] * F)
    seed = sum(ord(c) for c in a.name) + int(t0 * 30)
    ph = [((seed * (i + 3) * 2654435761) % 1000) / 1000.0 * 2 * math.pi for i in range(8)]
    Ts = [p * F for p in P["alive_period_fr"]]
    D = P["alive_deg"]
    X = P["alive_drift_seated"] if seated else 0.0

    def n(i, t):
        return 0.6 * math.sin(2 * math.pi * t / Ts[i % 3] + ph[i]) + \
            0.4 * math.sin(2 * math.pi * t / Ts[(i + 1) % 3] + ph[(i + 4) % 8])

    @a.layer
    def _alive(actor, t):
        e = env(t)
        if e <= 0:
            return {}
        out = {"torso.roll": D * n(0, t) * e, "head.tilt": D * n(1, t) * e, "head.nod": D * 0.7 * n(2, t) * e,
               "head.turn": D * n(3, t) * e, "arms.swing": D * n(4, t) * e}
        if X:
            out["root.x"] = X * n(5, t) * e
            out["root.y"] = X * 0.5 * n(6, t) * e
        return out
    return t1


def attitude(a, t, roll=10.0, face=None):
    """Settle into Potemer's attitude stance: the whole body rolled `roll` deg (STYLE default 10) about the
    hips, head roll about equal to the torso (+10 %), legs apart +-5 deg and flat-footed (the high-hip leg may
    go forward/out <= 6 deg; the remaining hip gap is split: high foot floats ~0.05, low foot sinks ~0.05), arms
    hang plumb and slightly out. Travel 2.5 fr; the springs overshoot ~10 % and
    settle ~5 fr later. Returns the settle time."""
    use_hip_pivot(a)
    if face:
        a.face(t - F, face)
    legs = planted_legs(roll)
    o = P["att_arms_out"]
    d = P["att_fr"] * F
    # rigid R6 legs cannot both touch under a hip tilt: split the gap, the high foot floats half of it and the
    # low foot sinks half of it into the floor (invisible from chest height)
    bl, br = _leg_bottoms(dict(legs, **{"torso.roll": roll}))
    sink = 0.5 * abs(bl - br)
    a.move(t, d, {"root.z": -sink, "torso.roll": roll, "head.tilt": roll * P["att_head"], **legs,
                  "larm.raise": o - roll, "rarm.raise": o + roll}, ease="smooth")
    return t + d + 6 * F
