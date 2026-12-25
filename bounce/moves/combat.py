#!/usr/bin/env python3
"""Lookism-style R15 combat move pack (anticipation -> snap -> hitstop -> follow-through)."""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), "core")]
import act
import walk


def _face_other(a, b, t):
    ax, ay = a.value("root.x", t), a.value("root.y", t)
    bx, by = b.value("root.x", t), b.value("root.y", t)
    dx, dy = bx - ax, by - ay
    if math.hypot(dx, dy) > 0.05:
        yaw = math.degrees(math.atan2(-dx, dy))
        a.move(t, 0.08, {"root.yaw": yaw}, ease="out")


def _forward_vec(a, t):
    yw = math.radians(a.value("root.yaw", t))
    return -math.sin(yw), math.cos(yw)


def martial_stance(actor, t0, t1, style="boxing", scene=None):
    """Living fighting guard with staggered feet grounded at Z=0 and rhythmic bob."""
    if style == "taekwondo":
        base = {"larm.swing": 55, "rarm.swing": 35, "larm.raise": 14, "rarm.raise": 18,
                "lleg.swing": 16, "rleg.swing": -16, "torso.twist": -18, "torso.pitch": 6, "head.turn": 16}
    elif style == "brawler":
        base = {"larm.swing": 62, "rarm.swing": 48, "larm.raise": 18, "rarm.raise": 22,
                "lleg.swing": 14, "rleg.swing": -14, "torso.twist": -14, "torso.pitch": 10, "head.nod": 6}
    else:  # boxing
        base = {"larm.swing": 76, "rarm.swing": 68, "larm.raise": -8, "rarm.raise": -8,
                "lleg.swing": 14, "rleg.swing": -14, "torso.twist": -16, "torso.pitch": 8, "head.nod": 5, "head.turn": 14}
    actor.move(t0, 0.16, base, ease="out")
    # Subtle guard sway across [t0+0.18, t1]
    tt = t0 + 0.18
    step = 0.28
    i = 0
    while tt + step <= t1 + 1e-6:
        s = 1 if i % 2 == 0 else -1
        actor.move(tt, step * 0.5, {
            "root.z": -0.04 if s > 0 else 0.0,
            "torso.roll": 3.5 * s,
            "larm.swing": base["larm.swing"] + 6 * s,
            "rarm.swing": base["rarm.swing"] - 6 * s,
        }, ease="smooth")
        tt += step
        i += 1
    return t1


def jab_cross(actor, t, hand="right", target=None, scene=None):
    """Snappy anticipation, torso rotation, full punch extension, and guard recovery."""
    if target is not None:
        _face_other(actor, target, t)
    is_r = (hand == "right")
    arm = "rarm" if is_r else "larm"
    other = "larm" if is_r else "rarm"
    sgn = 1.0 if is_r else -1.0

    # Anticipation chamber
    actor.move(t, 0.09, {arm + ".swing": 22, "torso.twist": -18 * sgn, "torso.pitch": 4, "root.z": -0.05}, ease="in")
    # Explosive snap
    t_hit = t + 0.18
    actor.move(t + 0.09, 0.09, {
        arm + ".swing": 102, arm + ".raise": -4, arm + ".twist": -25 * sgn,
        other + ".swing": 58, "torso.twist": 24 * sgn, "torso.pitch": 12, "root.z": 0.0,
    }, ease="out")
    if scene is not None:
        fx, fy = _forward_vec(actor, t_hit)
        px = actor.value("root.x", t_hit) + fx * 1.8
        py = actor.value("root.y", t_hit) + fy * 1.8
        pz = actor.value("root.z", t_hit) + 2.9
        scene.emit_event(t + 0.09, "whoosh", actor=actor.name, heavy=False, pos=(px, py, pz))
        scene.effect(t + 0.10, "punch_arc", pos=(px, py, pz), yaw=actor.value("root.yaw", t_hit), heavy=False, dur=0.14)
    # Recovery
    actor.move(t_hit + 0.08, 0.14, {arm + ".swing": 68, "torso.twist": 0, "torso.pitch": 6}, ease="smooth")
    return t_hit + 0.22


def uppercut(actor, t, hand="right", heavy=True, scene=None):
    """Deep knee-dip anticipation -> explosive upward torso/arm uppercut."""
    is_r = (hand == "right")
    arm = "rarm" if is_r else "larm"
    other = "larm" if is_r else "rarm"
    sgn = 1.0 if is_r else -1.0

    # Deep crouch anticipation
    actor.move(t, 0.14, {
        "root.z": -0.22, "torso.pitch": 18, "torso.twist": -28 * sgn,
        arm + ".swing": -12, arm + ".raise": 14, other + ".swing": 52,
        "lleg.swing": 20, "rleg.swing": -20,
    }, ease="in")
    t_hit = t + 0.26
    actor.move(t + 0.14, 0.12, {
        "root.z": 0.06 if heavy else 0.02,
        "torso.pitch": -12, "torso.twist": 32 * sgn,
        arm + ".swing": 142, arm + ".raise": -6, arm + ".twist": -18 * sgn,
        "head.nod": -8, "lleg.swing": 8, "rleg.swing": -8,
    }, ease="out")
    if scene is not None:
        fx, fy = _forward_vec(actor, t_hit)
        px = actor.value("root.x", t_hit) + fx * 1.7
        py = actor.value("root.y", t_hit) + fy * 1.7
        pz = actor.value("root.z", t_hit) + 3.2
        scene.emit_event(t + 0.14, "whoosh", actor=actor.name, heavy=True, pos=(px, py, pz))
        scene.effect(t + 0.16, "punch_arc", pos=(px, py, pz), yaw=actor.value("root.yaw", t_hit), heavy=True, dur=0.16)
    # Follow-through settle
    actor.move(t_hit + 0.10, 0.18, {
        "root.z": 0.0, "torso.pitch": 6, "torso.twist": 0, arm + ".swing": 72, "head.nod": 0,
    }, ease="smooth")
    return t_hit + 0.28


def roundhouse_kick(actor, t, leg="right", scene=None):
    """Stance pivot -> knee chamber -> sweeping high kick -> grounded landing."""
    is_r = (leg == "right")
    kleg = "rleg" if is_r else "lleg"
    sleg = "lleg" if is_r else "rleg"
    sgn = 1.0 if is_r else -1.0

    # Chamber
    actor.move(t, 0.12, {
        "root.z": -0.08, "torso.roll": -14 * sgn, "torso.twist": -20 * sgn,
        kleg + ".swing": 45, kleg + ".raise": 22, sleg + ".swing": -8,
        "larm.swing": 55, "rarm.swing": 45,
    }, ease="in")
    t_hit = t + 0.22
    actor.move(t + 0.12, 0.10, {
        "root.z": 0.02, "torso.roll": -24 * sgn, "torso.twist": 34 * sgn,
        kleg + ".swing": 96, kleg + ".raise": 44, sleg + ".swing": -14,
        "head.turn": -18 * sgn,
    }, ease="out")
    if scene is not None:
        fx, fy = _forward_vec(actor, t_hit)
        px = actor.value("root.x", t_hit) + fx * 1.9
        py = actor.value("root.y", t_hit) + fy * 1.9
        pz = actor.value("root.z", t_hit) + 2.6
        scene.emit_event(t + 0.12, "whoosh", actor=actor.name, heavy=True, pos=(px, py, pz))
        scene.effect(t + 0.14, "punch_arc", pos=(px, py, pz), yaw=actor.value("root.yaw", t_hit), heavy=True, dur=0.16)
    actor.move(t_hit + 0.08, 0.18, {
        "root.z": 0.0, "torso.roll": 0, "torso.twist": 0, kleg + ".swing": 0, kleg + ".raise": 0,
        sleg + ".swing": 0, "head.turn": 0,
    }, ease="smooth")
    return t_hit + 0.26


def dodge_slip(actor, t, side="left", scene=None):
    """Crisp weight drop and torso slip timed to evade incoming strikes."""
    if side == "lean_back":
        pose = {"root.z": -0.10, "torso.pitch": -22, "head.nod": 14, "larm.swing": 48, "rarm.swing": 48}
    else:
        sgn = -1.0 if side == "left" else 1.0
        pose = {"root.z": -0.14, "torso.roll": 22 * sgn, "torso.pitch": 12, "torso.twist": -14 * sgn,
                "larm.swing": 62, "rarm.swing": 62, "lleg.swing": 16, "rleg.swing": -16}
    actor.move(t, 0.12, pose, ease="out")
    if scene is not None:
        scene.emit_event(t + 0.04, "whoosh", actor=actor.name, heavy=False)
    actor.move(t + 0.24, 0.18, {
        "root.z": 0.0, "torso.roll": 0, "torso.pitch": 6, "torso.twist": 0, "head.nod": 0,
    }, ease="smooth")
    return t + 0.42


def block_brace(actor, t, duration=0.4, scene=None):
    """Crossed forearm high guard with subtle recoil."""
    actor.move(t, 0.10, {
        "root.z": -0.08, "torso.pitch": 10, "head.nod": 10,
        "larm.swing": 96, "rarm.swing": 96, "larm.raise": -26, "rarm.raise": -26,
        "larm.twist": 40, "rarm.twist": -40,
    }, ease="out")
    if scene is not None:
        scene.emit_event(t + 0.10, "block", actor=actor.name)
    actor.move(t + duration, 0.15, {
        "root.z": 0.0, "torso.pitch": 4, "head.nod": 0, "larm.raise": 0, "rarm.raise": 0,
        "larm.twist": 0, "rarm.twist": 0, "larm.swing": 55, "rarm.swing": 55,
    }, ease="smooth")
    return t + duration + 0.15


def stagger_back(actor, t, intensity=1.0, scene=None):
    """Head snap back, chest recoil, stumble step, shocked face, and dust."""
    fx, fy = _forward_vec(actor, t)
    x0, y0 = actor.value("root.x", t), actor.value("root.y", t)
    actor.face(t, "shocked")
    actor.move(t, 0.10, {
        "root.x": x0 - fx * 0.75 * intensity, "root.y": y0 - fy * 0.75 * intensity,
        "root.z": 0.05, "torso.pitch": -18 * intensity, "head.nod": -24 * intensity,
        "larm.swing": 35, "rarm.swing": 45, "larm.raise": 28, "rarm.raise": 28,
        "lleg.swing": -20, "rleg.swing": 24,
    }, ease="out")
    if scene is not None:
        scene.effect(t + 0.06, "dust", pos=(x0, y0, 0.0))
    actor.move(t + 0.28, 0.24, {
        "root.z": 0.0, "torso.pitch": 0, "head.nod": 0,
        "larm.swing": 12, "rarm.swing": 12, "larm.raise": 0, "rarm.raise": 0,
        "lleg.swing": 0, "rleg.swing": 0,
    }, ease="smooth")
    return t + 0.52


def knockback_slide(actor, t, dist=2.5, scene=None):
    """Braced backward skid with low crouch, dust trail, and skid SFX event."""
    fx, fy = _forward_vec(actor, t)
    x0, y0 = actor.value("root.x", t), actor.value("root.y", t)
    x1, y1 = x0 - fx * dist, y0 - fy * dist
    actor.face(t, "shocked")
    actor.move(t, 0.10, {
        "root.z": -0.10, "torso.pitch": -14, "head.nod": -16,
        "larm.swing": 65, "rarm.swing": 65, "larm.raise": 26, "rarm.raise": 26,
        "lleg.swing": 24, "rleg.swing": -18,
    }, ease="out")
    actor.move(t + 0.05, 0.45, {"root.x": x1, "root.y": y1}, ease="out")
    if scene is not None:
        scene.emit_event(t + 0.06, "skid", actor=actor.name, pos=(x0, y0, 0.0))
        for dt in (0.08, 0.22, 0.36):
            u = dt / 0.45
            scene.effect(t + dt, "dust", pos=(x0 + (x1 - x0) * u, y0 + (y1 - y0) * u, 0.0))
    actor.move(t + 0.55, 0.22, {
        "root.z": 0.0, "torso.pitch": 4, "head.nod": 0,
        "larm.swing": 20, "rarm.swing": 20, "larm.raise": 0, "rarm.raise": 0,
        "lleg.swing": 0, "rleg.swing": 0,
    }, ease="smooth")
    return t + 0.77


def clash_exchange(attacker, defender, t, move="uppercut", outcome="hit", scene=None, director=None):
    """High-level paired combat exchange with auto-alignment, hitstop, trauma, VFX, and SFX."""
    _face_other(attacker, defender, t)
    _face_other(defender, attacker, t)

    if move == "jab_cross":
        end_a = jab_cross(attacker, t, hand="right", scene=scene)
        t_contact = t + 0.17
    elif move == "roundhouse_kick":
        end_a = roundhouse_kick(attacker, t, leg="right", scene=scene)
        t_contact = t + 0.21
    else:
        end_a = uppercut(attacker, t, hand="right", heavy=True, scene=scene)
        t_contact = t + 0.25

    dx, dy = defender.value("root.x", t_contact), defender.value("root.y", t_contact)
    dz = defender.value("root.z", t_contact) + 3.1

    if outcome == "dodge":
        end_d = dodge_slip(defender, t_contact - 0.08, side="left", scene=scene)
    elif outcome == "block":
        end_d = block_brace(defender, t_contact - 0.08, duration=0.35, scene=scene)
        if scene is not None:
            scene.emit_event(t_contact, "impact", intensity=0.45, blocked=True, pos=(dx, dy, dz))
            scene.effect(t_contact, "impact", pos=(dx, dy, dz), radius=1.1, n=5, style="burst")
    else:
        end_d = stagger_back(defender, t_contact, intensity=1.15, scene=scene)
        if scene is not None:
            heavy = (move in ("uppercut", "roundhouse_kick"))
            scene.emit_event(t_contact, "impact", intensity=1.0 if heavy else 0.7, blocked=False, pos=(dx, dy, dz))
            scene.effect(t_contact, "impact", pos=(dx, dy, dz), radius=1.6, n=8, style="burst")
            if heavy:
                scene.emit_event(t_contact, "impact_frame", actor=attacker.name, target=defender.name, frames=2)
                scene.effect(t_contact, "impact_frame", frames=2)
        if director is not None:
            director.cam_trauma(t_contact, strength=0.65 if move != "jab_cross" else 0.4, decay=0.32)

    return max(end_a, end_d)
