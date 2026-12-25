#!/usr/bin/env python3
"""Multi-camera director and declarative shot grammar for town-story-engine."""
import json
import math
import os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def _eye_height(avatar_name):
    for sub in ("avatars_r15", "avatars_classic"):
        mp = os.path.join(ROOT, "assets", sub, avatar_name, "rig_meta.json")
        if os.path.exists(mp):
            try:
                return float(json.load(open(mp)).get("eye_height", 4.1))
            except Exception:
                pass
    return 4.1


def _actor_xy(actor, t):
    return actor.value("root.x", t), actor.value("root.y", t)


def _actor_yaw(actor, t):
    return actor.value("root.yaw", t)


def _norm_deg(a):
    while a > 180.0:
        a -= 360.0
    while a < -180.0:
        a += 360.0
    return a


def _az_from_vec(dx, dy):
    """Return Camera az (deg) such that camera sits along vector (dx, dy) from target."""
    # Camera pos offset from target: (-sin(az), +cos(az))
    return math.degrees(math.atan2(-dx, dy))


class Director:
    """Declarative multi-camera shot scheduler layered onto anim.Scene."""

    def __init__(self, scene):
        self.scene = scene
        self.shots = []       # list of dicts(t0, t1, kind, cam, focus_actor)
        self._traumas = []    # list of (t0, strength, decay)

    def _add_shot(self, t0, t1, kind, cam, focus_actor=None):
        self.shots.append(dict(t0=t0, t1=t1, kind=kind, cam=cam, focus_actor=focus_actor))
        if t0 > 1e-6:
            self.scene.emit_event(t0, "cut", shot_kind=kind)
        return cam

    def _base_cam(self, t0, **kw):
        c = self.scene.cam if t0 <= 1e-6 and not self.shots else self.scene.cut(t0, **kw)
        if t0 <= 1e-6 and not self.shots:
            for k, v in kw.items():
                c.ch[k].default = v
        # Attach global trauma sampler once per camera
        c.layer(self._trauma_fn)
        return c

    def _trauma_fn(self, t):
        ox = oy = oz = r = 0.0
        for t0, strength, decay in self._traumas:
            u = t - t0
            if 0.0 <= u <= decay * 3.0:
                env = strength * math.exp(-u / max(decay, 1e-4))
                ox += env * 0.35 * math.sin(u * 47.0 + 0.7)
                oy += env * 0.25 * math.sin(u * 53.0 + 1.9)
                oz += env * 0.30 * math.cos(u * 61.0 + 0.3)
                r += env * 4.5 * math.sin(u * 41.0 + 2.1)
        if ox or oy or oz or r:
            return dict(tx=ox, ty=oy, tz=oz, roll=r)
        return {}

    def cam_trauma(self, t, strength=0.6, decay=0.35):
        """Add deterministic high-frequency damped shake starting at time t."""
        self._traumas.append((t, strength, decay))

    def shot_wide(self, t0, t1, target_or_pos, az=0.0, el=12.0, dist=16.0, fov=48.0, follow=False):
        if hasattr(target_or_pos, "value"):
            x, y = _actor_xy(target_or_pos, t0)
            tz = _eye_height(target_or_pos.avatar) * 0.65
            c = self._base_cam(t0, tx=0.0 if follow else x, ty=0.0 if follow else y, tz=tz, dist=dist, az=az, el=el, fov=fov)
            if follow:
                c.follow(target_or_pos, lag=0.03, axes="xy")
            return self._add_shot(t0, t1, "wide", c, focus_actor=target_or_pos.name)
        tx, ty, tz = (target_or_pos[0], target_or_pos[1], target_or_pos[2] if len(target_or_pos) > 2 else 2.5)
        c = self._base_cam(t0, tx=tx, ty=ty, tz=tz, dist=dist, az=az, el=el, fov=fov)
        return self._add_shot(t0, t1, "wide", c)

    def shot_closeup(self, t0, t1, actor, side="front_34", tight=1.0, follow=True, push=0.0):
        eyez = _eye_height(actor.avatar)
        yw = _actor_yaw(actor, t0)
        offset = {"front": 0.0, "front_34": -28.0, "front_left": 28.0, "profile_r": -75.0, "profile_l": 75.0}.get(side, -28.0)
        az = _norm_deg(yw + offset)
        dist = 5.4 / max(tight, 0.4)
        c = self._base_cam(
            t0,
            tx=0.0 if follow else _actor_xy(actor, t0)[0],
            ty=0.0 if follow else _actor_xy(actor, t0)[1],
            tz=eyez - 0.15,
            dist=dist, az=az, el=4.5, fov=38.0,
        )
        if follow:
            c.follow(actor, lag=0.02, axes="xy")
        if push:
            import anim
            c.layer(anim.drift(t0, t1, dist=push))
        return self._add_shot(t0, t1, "closeup", c, focus_actor=actor.name)

    def shot_ots(self, t0, t1, speaker, listener, shoulder="right", dist_back=3.2, push=-0.20):
        """Over-the-shoulder shot framing speaker's face cleanly past listener."""
        sx, sy = _actor_xy(speaker, t0)
        lx, ly = _actor_xy(listener, t0)
        dx, dy = lx - sx, ly - sy
        d = max(0.5, math.hypot(dx, dy))
        ux, uy = dx / d, dy / d
        # Perpendicular right vector relative to listener->speaker
        px, py = (-uy, ux) if shoulder == "right" else (uy, -ux)
        # Camera sits cleanly beside listener's shoulder so speaker's face is unobstructed
        cam_dx = dx + ux * dist_back + px * 2.15
        cam_dy = dy + uy * dist_back + py * 2.15
        az = _az_from_vec(cam_dx, cam_dy)
        dist = math.hypot(cam_dx, cam_dy)
        ez = _eye_height(speaker.avatar) - 0.18
        c = self._base_cam(t0, tx=sx, ty=sy, tz=ez, dist=dist, az=az, el=4.5, fov=42.0)
        if push:
            import anim
            c.layer(anim.drift(t0, t1, dist=push))
        return self._add_shot(t0, t1, "ots", c, focus_actor=speaker.name)

    def shot_two_shot(self, t0, t1, actor_a, actor_b, angle="side_34", dist=None, push=-0.25):
        """Frame both characters cleanly in 9:16 without cropping either."""
        ax, ay = _actor_xy(actor_a, t0)
        bx, by = _actor_xy(actor_b, t0)
        mx, my = 0.5 * (ax + bx), 0.5 * (ay + by)
        sep = math.hypot(bx - ax, by - ay)
        dx, dy = bx - ax, by - ay
        base_az = _az_from_vec(-dy, dx) if sep > 0.2 else 0.0
        off = 22.0 if angle == "side_34" else -22.0
        az = _norm_deg(base_az + off)
        cam_dist = dist or max(10.5, sep * 1.9 + 5.5)
        ez = 0.5 * (_eye_height(actor_a.avatar) + _eye_height(actor_b.avatar)) * 0.65
        c = self._base_cam(t0, tx=mx, ty=my, tz=ez, dist=cam_dist, az=az, el=8.5, fov=46.0)
        if push:
            import anim
            c.layer(anim.drift(t0, t1, dist=push, az=3.0))
        return self._add_shot(t0, t1, "two_shot", c, focus_actor=actor_a.name)

    def shot_dutch(self, t0, t1, target, tilt_deg=12.0, zoom_delta=-0.6, az=None, el=7.0, dist=8.5):
        import anim
        if hasattr(target, "value"):
            tx, ty = _actor_xy(target, t0)
            tz = _eye_height(target.avatar) * 0.72
            yaw = _actor_yaw(target, t0)
            cam_az = az if az is not None else _norm_deg(yaw - 26.0)
            c = self._base_cam(t0, tx=0.0, ty=0.0, tz=tz, dist=dist, az=cam_az, el=el, roll=tilt_deg, fov=44.0)
            c.follow(target, lag=0.02, axes="xy")
            fname = target.name
        else:
            tx, ty, tz = target[0], target[1], target[2] if len(target) > 2 else 2.6
            c = self._base_cam(t0, tx=tx, ty=ty, tz=tz, dist=dist, az=az or -25.0, el=el, roll=tilt_deg, fov=44.0)
            fname = None
        if zoom_delta:
            c.layer(anim.drift(t0, t1, dist=zoom_delta))
        return self._add_shot(t0, t1, "dutch", c, focus_actor=fname)

    def whip_pan(self, t, from_target, to_target, duration=0.18, dist=9.0, el=8.0):
        """Fast eased whip pan between two targets."""
        ax, ay = _actor_xy(from_target, t) if hasattr(from_target, "value") else (from_target[0], from_target[1])
        bx, by = _actor_xy(to_target, t + duration) if hasattr(to_target, "value") else (to_target[0], to_target[1])
        az = -22.0
        if hasattr(to_target, "value"):
            az = _norm_deg(_actor_yaw(to_target, t) - 22.0)
        c = self._base_cam(t, tx=ax, ty=ay, tz=3.0, dist=dist, az=az, el=el, fov=44.0)
        c.move(t, duration, ease="in_out", tx=bx, ty=by)
        return self._add_shot(t, t + duration + 0.5, "whip_pan", c)

    def dramatic_zoom(self, t0, t1, actor, fov_start=48.0, fov_end=30.0, side="front_34"):
        c = self.shot_closeup(t0, t1, actor, side=side, tight=0.85)
        c.ch["fov"].default = fov_start
        c.move(t0, max(0.1, t1 - t0), ease="out", fov=fov_end)
        return c

    def focus_at(self, t):
        cur = None
        for s in self.shots:
            if s["t0"] <= t + 1e-9:
                cur = s["focus_actor"]
        return cur
