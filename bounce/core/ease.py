"""Easing curves for the bounce style.

Every curve maps u in [0, 1] (time through one key-to-key transition) to progress, with f(0) = 0 and f(1) = 1.
Progress may dip below 0 (anticipation: the part first moves AWAY from the target) and rise above 1
(overshoot: it flies past the target) before settling, all inside the transition, like a keyed curve in
Moon Animator.

The main family is `keyed`: the curve is built from extremum "keys" exactly like an animator would key it:

    (0, 0) start -> (ta, -a) anticipation -> (to, 1 + o) overshoot -> settle extrema decaying by `decay`
    each half cycle -> (1, 1) rest.

Between neighbouring extrema the curve follows a half-cosine (the shape of a spring between its turning
points), so velocity is zero at every extremum and the motion reads as smooth and continuous. The travel
segment (anticipation -> overshoot) can be skewed with `snap` (>1 = leaves faster, arrives softer).

Presets live in PRESETS and are referenced by name everywhere else (`ease="pop"`). The defaults are tuned to the
measured curves in bounce/analysis/curves.md.
"""
import math

# ------------------------------------------------------------------ basic shapes


def linear(u):
    return u


def smooth(u):
    """Plain sine ease in-out (what Roblox's default 'Sine InOut' looks like)."""
    return 0.5 - 0.5 * math.cos(math.pi * u)


def _half_cos(u):
    return 0.5 - 0.5 * math.cos(math.pi * max(0.0, min(1.0, u)))


def _skew(u, snap):
    """Skew a 0..1 parameter: snap > 1 makes the first half faster (more of the move happens early)."""
    if snap == 1.0:
        return u
    return 1.0 - (1.0 - u) ** snap if snap > 1 else u ** (1.0 / snap)


# ------------------------------------------------------------------ Roblox EasingStyle formulas (for reference / A-B)

def back_inout(u, s=1.70158):
    s *= 1.525
    if u < 0.5:
        x = 2 * u
        return 0.5 * (x * x * ((s + 1) * x - s))
    x = 2 * u - 2
    return 0.5 * (x * x * ((s + 1) * x + s) + 2)


def back_out(u, s=1.70158):
    x = u - 1
    return x * x * ((s + 1) * x + s) + 1


def back_in(u, s=1.70158):
    return u * u * ((s + 1) * u - s)


def elastic_out(u, period=0.3):
    if u <= 0:
        return 0.0
    if u >= 1:
        return 1.0
    return 2 ** (-10 * u) * math.sin((u - period / 4) * (2 * math.pi) / period) + 1


# ------------------------------------------------------------------ the keyed bounce family

_cache = {}


def _extrema(a, ta, o, to, decay, n):
    """List of (u, value) turning points for the keyed bounce."""
    pts = [(0.0, 0.0)]
    if a > 1e-4 and ta > 1e-4:
        pts.append((ta, -a))
    if o > 1e-4:
        pts.append((to, 1.0 + o))
        # settle: n more half-cycles, amplitude multiplied by -decay each time, spread evenly up to u = 1
        rest = 1.0 - to
        k = n
        if k > 0:
            h = rest / (k + 1)
            amp = o
            for i in range(1, k + 1):
                amp *= -decay
                pts.append((to + h * i, 1.0 + amp))
    pts.append((1.0, 1.0))
    return pts


def keyed(u, a=0.10, ta=0.18, o=0.12, to=0.55, decay=0.35, n=1, snap=1.0):
    """The bounce curve.

    a      anticipation depth as a fraction of the move (0.1 = backs up 10 % before going)
    ta     when the anticipation peaks (fraction of the transition)
    o      overshoot past the target as a fraction of the move
    to     when the overshoot peaks
    decay  each later settle swing is this fraction of the previous one (sign alternates)
    n      number of settle swings after the overshoot (0 = overshoot then straight to rest)
    snap   skew of the travel segment (>1 = explosive start)
    """
    if u <= 0:
        return 0.0
    if u >= 1:
        return 1.0
    key = (a, ta, o, to, decay, n)
    pts = _cache.get(key)
    if pts is None:
        pts = _cache[key] = _extrema(a, ta, o, to, decay, n)
    for i in range(1, len(pts)):
        u1, v1 = pts[i]
        if u <= u1:
            u0, v0 = pts[i - 1]
            w = (u - u0) / (u1 - u0) if u1 > u0 else 1.0
            travel = (v0 <= 0.0 and v1 >= 1.0) or (i == 1 and len(pts) == 2)
            if travel:
                w = _skew(w, snap)
            return v0 + (v1 - v0) * _half_cos(w)
    return 1.0


def spring(u, zeta=0.45, freq=2.2, a=0.0, ta=0.15):
    """Physical alternative: under-damped 2nd-order step response, windowed so it lands on exactly 1 at u=1.

    zeta  damping ratio (lower = more wobble); freq = oscillation cycles across the transition.
    a/ta  optional anticipation dip blended in at the start.
    """
    if u <= 0:
        return 0.0
    if u >= 1:
        return 1.0
    w = 2 * math.pi * freq
    wd = w * math.sqrt(max(1e-6, 1 - zeta * zeta))
    x = 1 - math.exp(-zeta * w * u) * (math.cos(wd * u) + zeta * w / wd * math.sin(wd * u))
    # window the residual to 0 at u=1
    tail = 1 - math.exp(-zeta * w) * (math.cos(wd) + zeta * w / wd * math.sin(wd))
    x = x + (1 - tail) * smooth(u) * (u ** 2)
    if a > 0:
        x -= a * math.sin(math.pi * min(1.0, u / (2 * ta))) * (u < 2 * ta)
    return x


# ------------------------------------------------------------------ presets

def expo(u, k=5.0):
    """Camera ease-out: starts at full speed, velocity shrinks by a constant factor per frame (lerp toward the
    target). For a shot of N frames at 30 fps with per-frame alpha a: k = -N * ln(1 - a) (a=0.15 -> k=0.1625 N)."""
    return (1 - math.exp(-k * u)) / (1 - math.exp(-k))


def bell(u):
    """Beat punch velocity bell (3 fr in, 6 fr out of 10): smoothstep skewed early."""
    return _half_cos(_skew(u, 1.6))


def quad_out(u):
    return 1 - (1 - u) ** 2


def cubic_out(u):
    return 1 - (1 - u) ** 3


def quad_in(u):
    return u * u


PRESETS = {
    "out": dict(fn="quad_out"),
    "cam": dict(fn="expo", k=5.0),
    "camfast": dict(fn="expo", k=8.0),
    "bell": dict(fn="bell"),
    "cubicout": dict(fn="cubic_out"),
    "in": dict(fn="quad_in"),
    "linear": dict(fn="linear"),
    "smooth": dict(fn="smooth"),
    "back": dict(fn="back_inout"),
    "backout": dict(fn="back_out"),
    "elastic": dict(fn="elastic_out"),
    # keyed bounce presets (refined from analysis/curves.json by the engine team)
    "pop": dict(fn="keyed", a=0.10, ta=0.18, o=0.14, to=0.52, decay=0.35, n=1, snap=1.3),
    "soft": dict(fn="keyed", a=0.06, ta=0.20, o=0.08, to=0.60, decay=0.3, n=1, snap=1.0),
    "heavy": dict(fn="keyed", a=0.16, ta=0.30, o=0.06, to=0.72, decay=0.3, n=1, snap=1.0),
    "snap": dict(fn="keyed", a=0.12, ta=0.22, o=0.20, to=0.45, decay=0.40, n=2, snap=1.6),
    "wobble": dict(fn="keyed", a=0.05, ta=0.15, o=0.22, to=0.40, decay=0.45, n=3, snap=1.4),
    "overshoot": dict(fn="keyed", a=0.0, ta=0.0, o=0.14, to=0.55, decay=0.35, n=1, snap=1.2),
    "anticip": dict(fn="keyed", a=0.12, ta=0.25, o=0.0, to=1.0, decay=0.0, n=0, snap=1.0),
}

_FN = dict(linear=linear, smooth=smooth, back_inout=back_inout, back_out=back_out, back_in=back_in,
           elastic_out=elastic_out, keyed=keyed, spring=spring, quad_out=quad_out, quad_in=quad_in, expo=expo,
           bell=bell, cubic_out=cubic_out)


def get(spec):
    """spec: preset name, dict(fn=..., **params), or a callable. Returns f(u)."""
    if callable(spec):
        return spec
    if spec is None:
        spec = "pop"
    if isinstance(spec, str):
        spec = PRESETS[spec]
    spec = dict(spec)
    fn = _FN[spec.pop("fn", "keyed")]
    if not spec:
        return fn
    return lambda u: fn(u, **spec)


def register(name, **params):
    """Add/replace a preset at runtime (used by tuning agents)."""
    params.setdefault("fn", "keyed")
    PRESETS[name] = params


if __name__ == "__main__":
    for name in PRESETS:
        f = get(name)
        print("%-9s" % name, " ".join("%5.2f" % f(i / 20) for i in range(21)))
