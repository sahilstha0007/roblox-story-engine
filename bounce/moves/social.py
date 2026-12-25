#!/usr/bin/env python3
"""Story & comedy acting move pack for R15 characters."""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), "core")]
import act
import walk


def shove(actor, target, t, scene=None):
    """Two-handed forward shove + target recoil."""
    ax, ay = actor.value("root.x", t), actor.value("root.y", t)
    bx, by = target.value("root.x", t), target.value("root.y", t)
    dx, dy = bx - ax, by - ay
    d = max(0.1, math.hypot(dx, dy))
    ux, uy = dx / d, dy / d
    yaw = math.degrees(math.atan2(-ux, uy))
    actor.move(t, 0.08, {"root.yaw": yaw, "larm.swing": 20, "rarm.swing": 20, "torso.pitch": -4}, ease="in")
    actor.move(t + 0.10, 0.10, {"larm.swing": 88, "rarm.swing": 88, "torso.pitch": 16}, ease="out")
    target.move(t + 0.14, 0.18, {
        "root.x": bx + ux * 0.85, "root.y": by + uy * 0.85,
        "torso.pitch": -14, "head.nod": -12, "larm.raise": 22, "rarm.raise": 22,
    }, ease="out")
    target.face(t + 0.14, "shocked")
    if scene is not None:
        scene.emit_event(t + 0.14, "impact", intensity=0.45, pos=(bx, by, 2.8))
    actor.move(t + 0.28, 0.18, {"larm.swing": 8, "rarm.swing": 8, "torso.pitch": 0}, ease="smooth")
    target.move(t + 0.36, 0.22, {"torso.pitch": 0, "head.nod": 0, "larm.raise": 0, "rarm.raise": 0}, ease="smooth")
    return t + 0.58


def point_accuse(actor, t0, t1, target=None, scene=None):
    """Accusatory point with angled torso and hold across [t0, t1]."""
    if target is not None:
        ax, ay = actor.value("root.x", t0), actor.value("root.y", t0)
        bx, by = target.value("root.x", t0), target.value("root.y", t0)
        if math.hypot(bx - ax, by - ay) > 0.1:
            actor.move(t0, 0.10, {"root.yaw": math.degrees(math.atan2(-(bx - ax), by - ay))}, ease="out")
    actor.face(t0, "angry")
    actor.move(t0, 0.14, {"rarm.swing": 92, "rarm.raise": 6, "torso.pitch": 8, "torso.twist": 14, "larm.swing": -10}, ease="out")
    actor.move(max(t0 + 0.16, t1 - 0.16), 0.16, {"rarm.swing": 0, "rarm.raise": 0, "torso.pitch": 0, "torso.twist": 0, "larm.swing": 0}, ease="smooth")
    return t1


def gesture_explain(actor, t0, t1, energy=1.0, scene=None):
    """Expressive conversational hand gestures during dialogue."""
    tt = t0
    step = 0.26
    i = 0
    while tt + step <= t1 + 1e-6:
        s = 1 if i % 2 == 0 else -1
        actor.move(tt, step * 0.55, {
            "larm.swing": 38 + 18 * energy * s,
            "rarm.swing": 38 - 18 * energy * s,
            "larm.raise": 12 * energy,
            "rarm.raise": 12 * energy,
            "torso.twist": 5 * energy * s,
            "head.nod": 4 * s,
        }, ease="smooth")
        tt += step
        i += 1
    actor.move(t1, 0.16, {"larm.swing": 0, "rarm.swing": 0, "larm.raise": 0, "rarm.raise": 0, "torso.twist": 0, "head.nod": 0}, ease="smooth")
    return t1


def gesture_shrug(actor, t, scene=None):
    """Quick shoulders/palms-out shrug + head tilt."""
    actor.move(t, 0.14, {"larm.swing": 32, "rarm.swing": 32, "larm.raise": 28, "rarm.raise": 28, "head.tilt": 12, "torso.pitch": -4}, ease="out")
    actor.move(t + 0.42, 0.18, {"larm.swing": 0, "rarm.swing": 0, "larm.raise": 0, "rarm.raise": 0, "head.tilt": 0, "torso.pitch": 0}, ease="smooth")
    return t + 0.60


def facepalm(actor, t0, t1, scene=None):
    """Right hand rises to forehead with head drop."""
    actor.face(t0, "sad")
    actor.move(t0, 0.18, {"rarm.swing": 128, "rarm.raise": -18, "head.nod": 20, "torso.pitch": 8}, ease="out")
    actor.move(max(t0 + 0.2, t1 - 0.18), 0.18, {"rarm.swing": 0, "rarm.raise": 0, "head.nod": 0, "torso.pitch": 0}, ease="smooth")
    return t1


def double_take(actor, t, target, scene=None):
    """Glance away -> pause -> snappy head/torso whip toward target + shocked + '!' emote."""
    actor.look_at(t, t + 0.22, target, weight=0.6, blend=0.06)
    actor.move(t + 0.22, 0.12, {"head.turn": 28, "torso.twist": 10}, ease="out")
    actor.move(t + 0.36, 0.10, {"head.nod": -10, "root.z": 0.12, "larm.raise": 24, "rarm.raise": 24}, ease="out")
    actor.look_at(t + 0.36, t + 1.1, target, weight=1.0, blend=0.08)
    actor.face(t + 0.36, "shocked")
    actor.emote(t + 0.36, "excl", duration=0.75)
    actor.move(t + 0.48, 0.16, {"root.z": 0.0, "larm.raise": 0, "rarm.raise": 0, "head.nod": 0, "torso.twist": 0}, ease="smooth")
    return t + 0.70


def dramatic_turn(actor, t, new_yaw, scene=None):
    """Head leads the turn, shoulders follow, feet pivot cleanly."""
    actor.move(t, 0.12, {"head.turn": 25}, ease="out")
    end_t = walk.turn(actor, t + 0.06, yaw=new_yaw)
    actor.move(end_t, 0.14, {"head.turn": 0}, ease="smooth")
    return end_t + 0.14


def phone_scroll(actor, t0, t1, scene=None):
    """Attach smartphone prop in right hand and angle head downward with subtle scroll motion."""
    actor.hold_prop("smartphone", hand="right", t0=t0, t1=t1)
    actor.move(t0, 0.16, {"rarm.swing": 62, "rarm.raise": -10, "head.nod": 18, "torso.pitch": 5}, ease="out")
    tt = t0 + 0.2
    i = 0
    while tt + 0.35 <= t1 + 1e-6:
        s = 1 if i % 2 == 0 else -1
        actor.move(tt, 0.2, {"rarm.swing": 62 + 3 * s, "head.nod": 18 + 2 * s}, ease="smooth")
        tt += 0.35
        i += 1
    actor.move(t1, 0.16, {"rarm.swing": 0, "rarm.raise": 0, "head.nod": 0, "torso.pitch": 0}, ease="smooth")
    return t1


def sit_bench(actor, t0, t1, seat_z=0.5, scene=None):
    """Seated posture with thighs forward and knees bent cleanly (R15)."""
    dz = seat_z - 1.95
    actor.move(t0, 0.20, {
        "root.z": dz, "root.ground": 0.0,
        "lleg.swing": 82, "rleg.swing": 82, "torso.pitch": -4,
        "larm.swing": 18, "rarm.swing": 18,
    }, ease="smooth")
    actor.move(t1, 0.20, {"root.z": 0.0, "root.ground": 1.0, "lleg.swing": 0, "rleg.swing": 0, "torso.pitch": 0, "larm.swing": 0, "rarm.swing": 0}, ease="smooth")
    return t1


def lean_wall(actor, t0, t1, scene=None):
    """Casual back-against-wall lean with crossed arm and slight head tilt."""
    actor.move(t0, 0.20, {
        "torso.pitch": -8, "torso.roll": 5, "head.tilt": -6,
        "larm.swing": 38, "larm.raise": -18, "rarm.swing": 24, "rleg.swing": 14,
    }, ease="smooth")
    actor.move(t1, 0.20, {"torso.pitch": 0, "torso.roll": 0, "head.tilt": 0, "larm.swing": 0, "larm.raise": 0, "rarm.swing": 0, "rleg.swing": 0}, ease="smooth")
    return t1
