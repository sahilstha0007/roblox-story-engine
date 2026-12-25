#!/usr/bin/env python3
"""Sculpted layered wolf / butterfly-cut R15 hair for Prashna.

Replaces the old dome-cap + curtain architecture with ~47 overlapping 3D tapered
ribbon clumps swept along Catmull-Rom splines with parallel-transport frames:
  tier 1  lifted crown / root-lift clumps from an off-centre S-curved part
  tier 2  asymmetric curtain bangs + delicate forehead/temple baby strands
  tier 3  staggered cheek -> shoulder feathered layers with outward-up flicks
  tier 4  shadowed inner back layer + broad S-wave flame hem + shoulder flips
  tier 5  razor-thin floating flyaway arches and edge wisps
Texture: 1024px atlas packed with two vertical strand strips (brighter outer
palette | darker warmer inner/shadow palette), baked root darkening, wavy fiber
contrast and silky sheen bands.  Set HAIR_PALETTE to "ash_blonde" for the
alternate creamy platinum + peach-tan palette.
"""
import sys, os, json, math
import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORK = os.environ.get("R15_WORK", os.path.expanduser("~/r15work"))
OUT = os.path.join(ROOT, "assets", "avatars_r15", "prashna_r15")
os.makedirs(WORK, exist_ok=True)
os.makedirs(OUT, exist_ok=True)

# ============================================================================
# palette + texture
# ============================================================================
HAIR_PALETTE = "espresso"      # "espresso" (Prashna default) | "ash_blonde"
SEGMENT_SCALE = 1.0            # 1.0 = silky smooth (~6k tris); ~0.62 => under 4k tris

PALETTES = {
    "espresso": {
        "outer": dict(deep=(28, 16, 11), mid=(104, 65, 42), light=(176, 124, 82),
                      sheen=(244, 209, 170), root=(48, 28, 18)),
        "inner": dict(deep=(15, 9, 6), mid=(46, 28, 19), light=(78, 49, 32),
                      sheen=(120, 84, 57), root=(28, 15, 10)),
    },
    "ash_blonde": {
        "outer": dict(deep=(156, 130, 102), mid=(218, 198, 169), light=(244, 232, 209),
                      sheen=(255, 252, 243), root=(166, 121, 82)),
        "inner": dict(deep=(102, 73, 50), mid=(158, 127, 94), light=(194, 167, 135),
                      sheen=(224, 204, 174), root=(126, 89, 60)),
    },
}

TEX_W, TEX_H = 1024, 1024
STRIP_W = 512


def smoothstep(e0, e1, val):
    if e1 == e0:
        return 0.0
    t = min(1.0, max(0.0, (val - e0) / (e1 - e0)))
    return t * t * (3.0 - 2.0 * t)


def smoothstep_np(e0, e1, a):
    t = np.clip((a - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _profile(n, rng):
    a = rng.normal(size=n)
    lo, hi = np.percentile(a, [3, 97])
    return np.clip((a - lo) / (hi - lo + 1e-9), 0.0, 1.0)


def _sample_profile(vals, u):
    n = len(vals)
    t = (u % 1.0) * n
    i = np.floor(t).astype(int)
    f = t - i
    f = f * f * (3.0 - 2.0 * f)
    return vals[i % n] * (1.0 - f) + vals[(i + 1) % n] * f


def _make_strip(pal, seed, is_inner):
    H, W = TEX_H, STRIP_W
    rng = np.random.default_rng(seed)
    u = np.linspace(0.0, 1.0, W, endpoint=False, dtype=np.float32)[None, :]
    v = np.linspace(0.0, 1.0, H, dtype=np.float32)[:, None]

    # wavy vertical strand fields (small lateral drift that changes down the length)
    wb = (0.028 * np.sin(2 * np.pi * (1.05 * v + 0.35 * np.sin(2 * np.pi * u + 0.3)) + 0.4) +
          0.012 * np.sin(2 * np.pi * (2.20 * v + 0.90 * u) + 1.7))
    wm = (0.014 * np.sin(2 * np.pi * (1.65 * v + 1.10 * u) + 0.9) +
          0.006 * np.sin(2 * np.pi * (3.00 * v - 0.70 * u) + 2.1))
    wf = (0.0055 * np.sin(2 * np.pi * (2.50 * v + 0.45 * u) + 0.2) +
          0.0030 * np.sin(2 * np.pi * (4.20 * v - 0.80 * u) + 1.4))

    # multi-scale strand profiles
    pa = _profile(20, rng)
    pb = _profile(68, rng)
    pc = _profile(176, rng)
    pd = _profile(288, rng)
    pe = _profile(132, rng)

    A = _sample_profile(pa, u + wb)
    B = _sample_profile(pb, u + wm)
    C = _sample_profile(pc, u + wf)
    D = _sample_profile(pd, u + wf * 0.65 + 0.003 * np.sin(2 * np.pi * (3.2 * v + 0.2)))
    Fbr = _sample_profile(pe, u + wf * 0.85 + 0.002)

    tone = 0.05 + 0.38 * A + 0.30 * B + 0.18 * C + 0.09 * D
    tone = np.clip(0.5 + (tone - 0.53) * 1.28, 0.0, 1.0)

    # lengthwise modulation + silky sheen bands
    long = 0.87 + 0.11 * np.sin(2 * np.pi * (1.18 * v + 0.14)) + 0.04 * np.sin(2 * np.pi * (2.65 * v + 0.42))
    tone = np.clip(tone * long, 0.0, 1.0)
    sheen1 = np.exp(-((v - 0.30) / 0.095) ** 2)
    sheen2 = np.exp(-((v - 0.61) / 0.13) ** 2)
    sheen_add = (0.19 * sheen1 + 0.075 * sheen2) * (0.50 + 0.50 * B)
    if is_inner:
        sheen_add *= 0.60
    tone = np.clip(tone + sheen_add, 0.0, 1.0)

    deep = np.array(pal["deep"], dtype=np.float32) / 255.0
    mid = np.array(pal["mid"], dtype=np.float32) / 255.0
    light = np.array(pal["light"], dtype=np.float32) / 255.0
    sheen = np.array(pal["sheen"], dtype=np.float32) / 255.0
    rootc = np.array(pal["root"], dtype=np.float32) / 255.0

    col = deep[None, None, :] + (mid - deep)[None, None, :] * smoothstep_np(0.16, 0.52, tone)[..., None]
    col = col + (light[None, None, :] - col) * smoothstep_np(0.55, 0.86, tone)[..., None]

    # crisp bright fibers
    fiber_src = 0.58 * D + 0.42 * Fbr
    flash = smoothstep_np(0.76, 0.98, fiber_src)
    flash *= 0.62 + 0.38 * np.sin(2 * np.pi * (1.20 * v + 0.22 * u) + 0.5) ** 2
    col = col + (sheen[None, None, :] - col) * (flash[..., None] * (0.58 if is_inner else 0.82))

    # dark grooves between locks
    groove = smoothstep_np(0.34, 0.06, C) * (0.55 + 0.45 * B)
    col *= (1.0 - 0.24 * groove[..., None])

    # warmer, darker root zone near v = 0
    root_t = 1.0 - smoothstep_np(0.0, 0.19, v)
    root_target = rootc[None, None, :] * (0.48 + 0.66 * tone[..., None])
    col = col * (1.0 - 0.46 * root_t[..., None]) + root_target * (0.46 * root_t[..., None])
    col *= (1.0 - 0.16 * root_t[..., None])
    if is_inner:
        # deepen the root zone of the shadow strip so the hidden core cap reads near-black, never grey
        col *= (0.20 + 0.80 * smoothstep_np(0.0, 0.22, v))[..., None]

    return np.clip(col * 255.0, 0.0, 255.0).astype(np.uint8)


def build_texture():
    pal = PALETTES[HAIR_PALETTE]
    outer = _make_strip(pal["outer"], 1101, False)
    inner = _make_strip(pal["inner"], 2202, True)
    tex = np.concatenate([outer, inner], axis=1)
    Image.fromarray(tex, "RGB").save(os.path.join(OUT, "acc_prashna_hair.png"))
    if HAIR_PALETTE == "ash_blonde":
        # alternate ash-blonde preview sits only in WORK so the asset stays Prashna espresso
        Image.fromarray(tex, "RGB").save(os.path.join(WORK, "acc_prashna_hair_ash_blonde.png"))


# ============================================================================
# geometry helpers
# ============================================================================
V, UV, F = [], [], []
CORE_V, CORE_UV, CORE_F = [], [], []
CLUMP_LOG = []
_last_bounds = []

HEAD_RX, HEAD_RY, HEAD_RZ, HEAD_P = 0.599, 0.571, 0.593, 4.0
SHELL_C = np.array([0.0, 0.015, 0.015])
SHELL_R = np.array([0.70, 0.82, 0.72])
SHELL_P = 3.0      # rounded-box crown shell: wraps the R15 square head corners instead of receding
COLS = np.array([-1.0, -0.5, 0.0, 0.5, 1.0])


def scalp_y(x, z):
    # rounded-cube (superellipsoid) head top -> hair roots/cores hug the real R15 skull
    q = 1.0 - (abs(x) / HEAD_RX) ** HEAD_P - (abs(z) / HEAD_RZ) ** HEAD_P
    return HEAD_RY * (max(q, 0.02) ** (1.0 / HEAD_P))


def part_x(z):
    # off-centre S-curved part running front -> back over the crown
    return 0.052 + 0.010 * math.sin(z * 5.0 + 0.4)


def shell_pt(theta_deg, beta_deg, rscale=1.0):
    # theta: 0 = front (-z), +90 = +x side, 180 = back (+z); beta: angle down from top pole
    th = math.radians(theta_deg)
    be = math.radians(beta_deg)
    dx = math.sin(be) * math.sin(th)
    dy = math.cos(be)
    dz = -math.sin(be) * math.cos(th)
    rx, ry, rz = SHELL_R * rscale
    den = ((abs(dx) / rx) ** SHELL_P + (abs(dy) / ry) ** SHELL_P + (abs(dz) / rz) ** SHELL_P) ** (1.0 / SHELL_P)
    return SHELL_C + np.array([dx, dy, dz]) / den


def outward_hint(p):
    # outward pseudo-normal of the head volume at p (used to seed ribbon frames)
    return np.array([p[0] / 0.60 ** 2, (p[1] + 0.04) / 0.58 ** 2, p[2] / 0.60 ** 2], dtype=float)


def catmull_rom(ctrl, per_seg=24):
    P = np.asarray(ctrl, dtype=float)
    ext = np.vstack([2.0 * P[0] - P[1], P, 2.0 * P[-1] - P[-2]])
    out = []
    for i in range(1, len(ext) - 2):
        p0, p1, p2, p3 = ext[i - 1], ext[i], ext[i + 1], ext[i + 2]
        t0 = 0.0
        t1 = t0 + max(1e-6, np.linalg.norm(p1 - p0) ** 0.5)
        t2 = t1 + max(1e-6, np.linalg.norm(p2 - p1) ** 0.5)
        t3 = t2 + max(1e-6, np.linalg.norm(p3 - p2) ** 0.5)
        for j in range(per_seg):
            t = t1 + (t2 - t1) * j / per_seg
            A1 = (t1 - t) / (t1 - t0) * p0 + (t - t0) / (t1 - t0) * p1
            A2 = (t2 - t) / (t2 - t1) * p1 + (t - t1) / (t2 - t1) * p2
            A3 = (t3 - t) / (t3 - t2) * p2 + (t - t2) / (t3 - t2) * p3
            B1 = (t2 - t) / (t2 - t0) * A1 + (t - t0) / (t2 - t0) * A2
            B2 = (t3 - t) / (t3 - t1) * A2 + (t - t1) / (t3 - t1) * A3
            out.append((t2 - t) / (t2 - t1) * B1 + (t - t1) / (t2 - t1) * B2)
    out.append(P[-1])
    return np.array(out)


def sample_path(ctrl, rows):
    dense = catmull_rom(ctrl, 24)
    d = np.linalg.norm(np.diff(dense, axis=0), axis=1)
    s = np.concatenate([[0.0], np.cumsum(d)])
    total = s[-1]
    if total < 1e-8:
        return np.repeat(dense[:1], rows, axis=0)
    targets = np.linspace(0.0, total, rows)
    return np.stack([np.interp(targets, s, dense[:, k]) for k in range(3)], axis=1)


def transport_frames(path, normal_hint):
    """Parallel-transport (rotation-minimising) frames along the sampled spline."""
    n = len(path)
    T = np.gradient(path, axis=0)
    T /= np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-9)
    nrm = np.asarray(normal_hint, dtype=float)
    nrm = nrm - np.dot(nrm, T[0]) * T[0]
    if np.linalg.norm(nrm) < 1e-6:
        alt = np.array([1.0, 0.0, 0.0]) if abs(T[0, 0]) < 0.8 else np.array([0.0, 0.0, 1.0])
        nrm = alt - np.dot(alt, T[0]) * T[0]
    nrm /= np.linalg.norm(nrm)
    Ns = [nrm]
    for i in range(1, n):
        v = np.cross(T[i - 1], T[i])
        sn = np.linalg.norm(v)
        cs = float(np.clip(np.dot(T[i - 1], T[i]), -1.0, 1.0))
        if sn > 1e-9:
            axis = v / sn
            ang = math.atan2(sn, cs)
            nrm = (nrm * math.cos(ang) + np.cross(axis, nrm) * math.sin(ang) +
                   axis * np.dot(axis, nrm) * (1.0 - math.cos(ang)))
        nrm = nrm - np.dot(nrm, T[i]) * T[i]
        ln = np.linalg.norm(nrm)
        if ln < 1e-8:
            alt = np.array([1.0, 0.0, 0.0]) if abs(T[i, 0]) < 0.8 else np.array([0.0, 0.0, 1.0])
            nrm = alt - np.dot(alt, T[i]) * T[i]
            ln = np.linalg.norm(nrm)
        nrm = nrm / max(ln, 1e-9)
        Ns.append(nrm)
    Ns = np.array(Ns)
    Bs = np.cross(T, Ns)
    Bs /= np.maximum(np.linalg.norm(Bs, axis=1, keepdims=True), 1e-9)
    return T, Ns, Bs


def add_clump(ctrl, width, thick=0.040, palette="outer", rows=16, root_w=0.34, peak_t=0.30,
              tip_pow=1.22, hold_pow=2.35, ridge_amp=1.0, cup=0.30, u_shift=0.0, v0=0.0, vspan=0.97,
              normal_hint=(0.0, 0.0, 1.0), twist=0.0, name="clump"):
    """Sweep a curved 5-column ridged crescent ribbon along a 3D spline."""
    rows = max(7, int(round(rows * SEGMENT_SCALE)))
    pts = sample_path(ctrl, rows)
    T, N, B = transport_frames(pts, normal_hint)
    t = np.linspace(0.0, 1.0, rows)
    if abs(twist) > 1e-6:
        ang = twist * smoothstep_np(0.12, 1.0, t)
        ca, sa = np.cos(ang)[:, None], np.sin(ang)[:, None]
        N2 = N * ca + B * sa
        B2 = B * ca - N * sa
        N, B = N2, B2

    # width: widest around t = 0.25-0.40, held broad through the feather body,
    # then narrowing sharply to a pointed flame tip at t = 1
    grow = root_w + (1.0 - root_w) * smoothstep_np(0.0, peak_t, t)
    tail_u = np.clip((t - peak_t) / (1.0 - peak_t), 0.0, 1.0)
    tail = (1.0 - tail_u ** hold_pow) ** tip_pow
    w = np.maximum(width * grow * tail, 0.0022)

    # thickness envelope: chunky ridge mid-length, slender root and pointed tip
    sin_env = np.sin(np.pi * np.clip(t * 1.03, 0.0, 1.0)) ** 0.62
    th_env = (0.42 + 0.58 * sin_env) * (1.0 - 0.62 * smoothstep_np(0.70, 1.0, t))
    th = thick * th_env

    strip_center = 0.25 if palette == "outer" else 0.75
    u_lo, u_hi = (0.008, 0.492) if palette == "outer" else (0.508, 0.992)

    bverts, buv, bnorm = [], [], []
    for i in range(rows):
        for c in COLS:
            prof = ridge_amp * ((1.0 - abs(c)) ** 0.88) - cup * (c * c)
            p = pts[i] + B[i] * (c * w[i]) + N[i] * (th[i] * prof)
            bverts.append(p)
            bnorm.append(N[i])
            uu = strip_center + c * 0.205 + u_shift
            uu = min(u_hi, max(u_lo, uu))
            buv.append([uu, v0 + vspan * t[i]])

    bfaces = []
    for i in range(rows - 1):
        for k in range(len(COLS) - 1):
            a = i * len(COLS) + k
            b = a + 1
            c2 = a + len(COLS)
            d = c2 + 1
            bfaces.append([a, b, c2])
            bfaces.append([b, d, c2])
    bv = np.array(bverts)
    bf = np.array(bfaces, dtype=int)
    tri = bv[bf]
    fn = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    bn = np.array(bnorm)
    avg_n = (bn[bf[:, 0]] + bn[bf[:, 1]] + bn[bf[:, 2]]) / 3.0
    if float(np.sum(np.einsum("ij,ij->i", fn, avg_n))) < 0.0:
        bf = bf[:, [0, 2, 1]]

    offset = len(V)
    V.extend(bv.tolist())
    UV.extend(buv)
    F.extend((bf + offset).tolist())
    CLUMP_LOG.append((name, len(bf), len(bv)))
    _last_bounds.append((name, bv.min(0).round(2).tolist(), bv.max(0).round(2).tolist()))


def add_core_cap():
    """Tight dark matte inner scalp/nape cap hidden under the clump layers."""
    CX, CY, CZ = 0.0, -0.010, 0.0
    RX, RY, RZ = 0.618, 0.590, 0.611
    PEXP = 4.0
    NT, NL = 36, 11
    bm_deg = [0, 35, 65, 90, 120, 150, 180]
    bm_val = [45, 52, 78, 110, 132, 140, 140]

    def beta_max(th):
        deg = abs(math.degrees(th))
        return math.radians(float(np.interp(deg, bm_deg, bm_val)))

    bverts, buv, bnorm = [], [], []
    center = np.array([CX, CY, CZ])

    def surf(th, be):
        dx = math.sin(be) * math.sin(th)
        dy = math.cos(be)
        dz = -math.sin(be) * math.cos(th)
        den = ((abs(dx) / RX) ** PEXP + (abs(dy) / RY) ** PEXP + (abs(dz) / RZ) ** PEXP) ** (1.0 / PEXP)
        return center + np.array([dx, dy, dz]) / den

    ptop = surf(0.0, 0.0)
    bverts.append(ptop)
    buv.append([0.75, 0.04])
    bnorm.append(ptop - center)
    ring0 = len(bverts)
    for k in range(NL):
        fk = (k + 1) / NL
        for j in range(NT):
            th = -math.pi + 2.0 * math.pi * j / NT
            be = beta_max(th) * fk
            p = surf(th, be)
            bverts.append(p)
            bnorm.append(p - center)
            # normal inner-strip strand texture (warm dark brown, not black) on the matte core
            uu = 0.57 + 0.36 * min(1.0, max(0.0, 0.5 + 0.5 * p[0] / RX))
            vv = 0.22 + 0.66 * min(1.0, max(0.0, (0.62 - p[1]) / 1.10))
            buv.append([uu, vv])

    bfaces = []
    for j in range(NT):
        bfaces.append([0, ring0 + (j + 1) % NT, ring0 + j])
    for k in range(NL - 1):
        for j in range(NT):
            a = ring0 + k * NT + j
            b = ring0 + k * NT + (j + 1) % NT
            c = a + NT
            d = b + NT
            bfaces.append([a, b, c])
            bfaces.append([b, d, c])
    bv = np.array(bverts)
    bf = np.array(bfaces, dtype=int)
    tri = bv[bf]
    fn = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    bn = np.array(bnorm)
    avg_n = (bn[bf[:, 0]] + bn[bf[:, 1]] + bn[bf[:, 2]]) / 3.0
    if float(np.sum(np.einsum("ij,ij->i", fn, avg_n))) < 0.0:
        bf = bf[:, [0, 2, 1]]
    offset = len(CORE_V)
    CORE_V.extend(bv.tolist())
    CORE_UV.extend(buv)
    CORE_F.extend((bf + offset).tolist())


# ============================================================================
# tier 1: lifted crown / root-lift clumps from the off-centre S-curved part
# ============================================================================
CROWN_THETAS = {1: [55.0, 75.0, 97.0, 119.0, 141.0, 162.0, 178.0],
                -1: [53.0, 73.0, 95.0, 117.0, 139.0, 160.0, 176.0]}
CROWN_ZROOTS = [-0.295, -0.205, -0.105, 0.0, 0.10, 0.20, 0.285]
CROWN_TIP_Y = {1: [-0.44, -0.60, -0.74, -0.86, -0.95, -1.01, -1.07],
               -1: [-0.50, -0.64, -0.78, -0.89, -0.98, -1.04, -1.09]}
CROWN_FLARE = {1: [0.075, 0.098, 0.114, 0.110, 0.092, 0.070, 0.050],
               -1: [0.068, 0.090, 0.108, 0.116, 0.098, 0.078, 0.054]}
CROWN_UP = {1: [0.050, 0.058, 0.064, 0.064, 0.060, 0.054, 0.048],
            -1: [0.048, 0.054, 0.060, 0.064, 0.062, 0.058, 0.052]}
CROWN_WIDTH = {1: [0.200, 0.222, 0.234, 0.238, 0.232, 0.226, 0.218],
               -1: [0.196, 0.218, 0.232, 0.238, 0.234, 0.226, 0.218]}


def build_crown():
    for side in (1, -1):
        for k in range(7):
            zr = CROWN_ZROOTS[k] + (0.010 if (side < 0 and k in (1, 3, 5)) else 0.0)
            xr = part_x(zr) + side * 0.012
            yr = scalp_y(xr, zr) + 0.014
            th = CROWN_THETAS[side][k]
            thr = math.radians(th)
            hx, hz = math.sin(thr), -math.cos(thr)
            P0 = np.array([xr, yr, zr])
            lift = 0.135 + 0.012 * math.sin(k * 1.25 + (0.4 if side > 0 else 1.8)) - 0.004 * k
            P1 = np.array([xr + hx * 0.070, yr + lift, zr + hz * 0.060 - 0.010])
            P2 = shell_pt(th, 33.0 + 1.8 * math.sin(k * 1.1 + (0.2 if side > 0 else 1.4)), 1.010)
            P3 = shell_pt(th + (1.5 if side > 0 else -1.5), 59.0 + 2.0 * math.sin(k * 0.8 + 0.5), 1.005)
            P4 = shell_pt(th, 86.0, 0.995)

            axis = np.array([0.0, 0.015])
            rvec0 = np.array([P4[0] - axis[0], P4[2] - axis[1]])
            r0 = max(np.linalg.norm(rvec0), 1e-8)
            rvec = rvec0 / r0
            tanv = np.array([-rvec[1], rvec[0]])

            def dp(y, rs, toff):
                xy = axis + rvec * (r0 * rs) + tanv * toff
                return np.array([xy[0], y, xy[1]])

            ph = 0.85 * k + (0.25 if side > 0 else 1.55)
            tipy = CROWN_TIP_Y[side][k]
            up = CROWN_UP[side][k]
            flare = CROWN_FLARE[side][k]
            y_low = tipy - up
            p5 = dp(-0.15, 1.002 + 0.010 * math.sin(ph), 0.018 * math.sin(ph + 0.3))
            y6 = -0.15 + (y_low + 0.15) * 0.52
            p6 = dp(y6, 1.016 + 0.018 * math.sin(ph + 0.9), 0.032 * math.sin(ph + 1.1))
            p7 = dp(y_low, 1.030 + flare * 0.48, 0.028 * math.sin(ph + 2.2))
            p8 = dp(tipy, 1.038 + flare, 0.020 * math.sin(ph + 3.0) + side * 0.012)
            ctrl = [P0, P1, P2, P3, P4, p5, p6, p7, p8]
            if k >= 5:
                _sp = sample_path(ctrl, 20)
                print("DBG crown", side, k, "ctrl_ymax", round(max(p[1] for p in ctrl), 3), "path_ymax", round(float(_sp[:,1].max()), 3), "P1", P1.round(2), "P2", P2.round(2), "P3", P3.round(2))
            add_clump(ctrl, CROWN_WIDTH[side][k], thick=0.046, palette="outer", rows=20,
                      root_w=0.40, peak_t=0.29, tip_pow=1.20, hold_pow=2.25, cup=0.28,
                      u_shift=0.010 * math.sin(k * 2.1 + side),
                      normal_hint=outward_hint(P0), name="crown%d" % k)

    # side-back hair panels: sit just outside the boxy head corners (radius ~0.74) so they
    # intercept the 3/4 camera rays that used to expose the inner core behind the ear
    for side in (1, -1):
        dz = 0.012 if side < 0 else 0.0
        ctrl = [(side * 0.500, 0.520, 0.160 + dz),
                (side * 0.600, 0.360, 0.235 + dz),
                (side * 0.640, 0.180, 0.285 + dz),
                (side * 0.625, 0.000, 0.300 + dz),
                (side * 0.630, -0.200, 0.305 + dz),
                (side * 0.640, -0.450, 0.310 + dz),
                (side * 0.695, -0.620, 0.315 + dz)]
        add_clump(ctrl, 0.300, thick=0.048, palette="outer", rows=18, root_w=0.36, peak_t=0.30,
                  tip_pow=1.22, hold_pow=2.3, cup=0.29, u_shift=0.010 * side,
                  normal_hint=(side * 0.82, 0.05, 0.57), name="side_panel%d" % side)

    # side jaw / ear locks: close the lower side gap behind the cheek locks and over the ear
    for side in (1, -1):
        if side > 0:
            ctrl = [(0.612, 0.430, -0.060), (0.672, 0.260, -0.125), (0.700, 0.060, -0.175),
                    (0.708, -0.150, -0.225), (0.700, -0.360, -0.238), (0.705, -0.520, -0.200),
                    (0.736, -0.625, -0.160)]
        else:
            ctrl = [(-0.612, 0.432, -0.074), (-0.672, 0.262, -0.139), (-0.700, 0.062, -0.189),
                    (-0.708, -0.148, -0.239), (-0.700, -0.358, -0.252), (-0.705, -0.518, -0.214),
                    (-0.738, -0.620, -0.174)]
        add_clump(ctrl, 0.185, thick=0.040, palette="outer", rows=16, root_w=0.34, peak_t=0.30,
                  tip_pow=1.20, hold_pow=2.3, cup=0.29, u_shift=0.008 * side,
                  normal_hint=(side * 1.0, 0.04, -0.18), name="side_jaw%d" % side)


# ============================================================================
# tier 2: asymmetric curtain bangs + delicate forehead / temple baby strands
# ============================================================================
BANG_R = [(0.060, 0.585, -0.310), (0.105, 0.675, -0.430), (0.225, 0.635, -0.555),
          (0.375, 0.540, -0.598), (0.520, 0.405, -0.590), (0.620, 0.245, -0.545),
          (0.672, 0.085, -0.495), (0.682, -0.075, -0.465), (0.742, -0.115, -0.475),
          (0.838, -0.035, -0.492)]
BANG_L = [(0.036, 0.590, -0.315), (0.020, 0.680, -0.440), (-0.085, 0.650, -0.565),
          (-0.245, 0.555, -0.603), (-0.400, 0.425, -0.597), (-0.530, 0.275, -0.565),
          (-0.618, 0.110, -0.515), (-0.665, -0.070, -0.475), (-0.705, -0.235, -0.455),
          (-0.785, -0.290, -0.455), (-0.880, -0.215, -0.470)]

# secondary temple sweeps: bridge the bangs and the crown clumps so no inner core peeks through
# (roots tucked back under the offset crown clumps so the front part stays clean)
TEMPLE_R = [(0.095, 0.635, -0.210), (0.175, 0.665, -0.325), (0.300, 0.590, -0.385),
            (0.425, 0.470, -0.385), (0.515, 0.320, -0.365), (0.575, 0.150, -0.330),
            (0.600, -0.020, -0.300)]
TEMPLE_L = [(0.000, 0.635, -0.210), (-0.010, 0.668, -0.330), (-0.120, 0.602, -0.395),
            (-0.250, 0.485, -0.395), (-0.355, 0.340, -0.375), (-0.430, 0.185, -0.345),
            (-0.470, 0.020, -0.315)]

WISP_A = [(0.040, 0.590, -0.320), (0.010, 0.655, -0.452), (-0.070, 0.610, -0.575),
          (-0.160, 0.520, -0.598), (-0.235, 0.440, -0.592)]
WISP_B = [(0.070, 0.588, -0.310), (0.130, 0.655, -0.443), (0.235, 0.600, -0.565),
          (0.330, 0.510, -0.595), (0.415, 0.430, -0.580)]


def build_bangs():
    add_clump(BANG_R, 0.140, thick=0.040, palette="outer", rows=21, root_w=0.24, peak_t=0.31,
              tip_pow=1.26, hold_pow=2.55, cup=0.30, u_shift=0.018, normal_hint=(0.22, -0.10, -1.0), name="bang_r")
    add_clump(BANG_L, 0.144, thick=0.040, palette="outer", rows=21, root_w=0.24, peak_t=0.31,
              tip_pow=1.26, hold_pow=2.55, cup=0.30, u_shift=-0.020, normal_hint=(-0.12, -0.10, -1.0), name="bang_l")
    for nm, ctrl in (("temple_r", TEMPLE_R), ("temple_l", TEMPLE_L)):
        add_clump(ctrl, 0.145, thick=0.036, palette="outer", rows=16, root_w=0.28, peak_t=0.30,
                  tip_pow=1.22, hold_pow=2.25, cup=0.29, u_shift=(0.012 if nm.endswith("r") else -0.014),
                  normal_hint=outward_hint(ctrl[0]), name=nm)
    for nm, ctrl, w, us in (("wisp_a", WISP_A, 0.020, -0.018),
                             ("wisp_b", WISP_B, 0.022, 0.020)):
        add_clump(ctrl, w, thick=0.013, palette="outer", rows=13, root_w=0.26, peak_t=0.30,
                  tip_pow=1.10, hold_pow=1.6, cup=0.26, u_shift=us, normal_hint=(0.0, -0.08, -1.0), name=nm)


# ============================================================================
# tier 3: staggered mid-length feathered winged layers (cheek -> chest)
# ============================================================================
MID_BASES = [
    # L1: cheekbone flick (front-most, short)
    dict(ctrl=[(0.455, 0.455, -0.330), (0.555, 0.340, -0.445), (0.625, 0.190, -0.490),
               (0.665, 0.000, -0.480), (0.672, -0.150, -0.455), (0.720, -0.205, -0.445),
               (0.815, -0.135, -0.455)],
         width=0.100, thick=0.032, rows=15, hint=(0.35, -0.05, -1.0),
         neg=dict(dlen=0.055, dx=-0.010, dz=0.010, wave=0.010, phase=0.8)),
    # L2: jaw / lower-cheek flick
    dict(ctrl=[(0.520, 0.430, -0.180), (0.615, 0.315, -0.305), (0.670, 0.150, -0.370),
               (0.690, -0.040, -0.385), (0.685, -0.240, -0.365), (0.730, -0.340, -0.350),
               (0.850, -0.255, -0.360)],
         width=0.122, thick=0.036, rows=16, hint=(0.55, 0.0, -0.85),
         neg=dict(dlen=0.040, dx=0.008, dz=0.005, wave=0.011, phase=1.7)),
    # L3: shoulder wing, front-draped with outward-up flick
    dict(ctrl=[(0.545, 0.425, -0.100), (0.640, 0.300, -0.235), (0.696, 0.125, -0.320),
               (0.715, -0.080, -0.355), (0.710, -0.320, -0.360), (0.745, -0.500, -0.345),
               (0.868, -0.405, -0.330)],
         width=0.138, thick=0.040, rows=17, hint=(0.85, 0.0, -0.45),
         neg=dict(dlen=-0.045, dx=-0.010, dz=0.012, wave=0.011, phase=0.5)),
    # L4: long S-wave chest / waist wing, front-draped over shoulder + arm
    dict(ctrl=[(0.575, 0.395, 0.000), (0.655, 0.270, -0.120), (0.700, 0.085, -0.215),
               (0.716, -0.150, -0.285), (0.706, -0.450, -0.330), (0.678, -0.760, -0.350),
               (0.692, -0.995, -0.342), (0.828, -0.915, -0.326)],
         width=0.150, thick=0.045, rows=18, hint=(1.0, 0.0, -0.10),
         neg=dict(dlen=0.070, dx=0.006, dz=0.012, wave=0.012, phase=2.1)),
]


def vary_side(ctrl, sign, dlen=0.0, dx=0.0, dz=0.0, wave=0.0, phase=0.0):
    out = []
    n = len(ctrl)
    for i, (x, y, z) in enumerate(ctrl):
        u = i / (n - 1.0)
        e = u ** 1.8
        em = math.sin(math.pi * u) ** 0.9
        ax = abs(x) + dx * e + wave * math.sin(2.0 * math.pi * 0.9 * u + phase) * em
        out.append((sign * ax, y - dlen * e, z + dz * e))
    return out


def build_mid_layers():
    for li, d in enumerate(MID_BASES):
        for side in (1, -1):
            if side > 0:
                ctrl = vary_side(d["ctrl"], 1)
            else:
                ctrl = vary_side(d["ctrl"], -1, **d["neg"])
            hx, hy, hz = d["hint"]
            add_clump(ctrl, d["width"] * (1.0 if side > 0 else 0.98), thick=d["thick"],
                      palette="outer", rows=d["rows"], root_w=0.30, peak_t=0.32, tip_pow=1.27,
                      hold_pow=2.45, cup=0.29, u_shift=(0.012 if side > 0 else -0.014) + 0.006 * li,
                      normal_hint=(side * abs(hx), hy, hz), name="mid%d_%d" % (li, side))


# ============================================================================
# tier 4: bold layered back & bottom hem (inner shadow + flame hem + flips)
# ============================================================================
def back_path(xr, yr, zr, xb, zb, xt, yt, zt, wave=0.04, phase=0.0, zwave=0.03,
              flick_up=-0.02, curl_x=0.03, curl_z=0.02):
    pre_x = xt - curl_x
    pre_z = zt - curl_z
    pre_y = yt - flick_up
    us = [0.0, 0.15, 0.32, 0.50, 0.68, 0.84, 0.93]
    pts = []
    for u in us:
        a = smoothstep(0.0, 0.34, u)
        b = smoothstep(0.34, 1.0, u)
        x = xr + (xb - xr) * a + (pre_x - xb) * b
        z = zr + (zb - zr) * a + (pre_z - zb) * b
        env = math.sin(math.pi * min(max(u, 0.0), 1.0)) ** 0.8
        x += wave * math.sin(2.0 * math.pi * 1.35 * u + phase) * env
        z += zwave * math.sin(2.0 * math.pi * 1.10 * u + phase + 1.2) * env
        y = yr + (pre_y - yr) * u
        pts.append((x, y, z))
    pts.append((xt, yt, zt))
    return pts


def add_back_clump(p, palette, width, thick, rows, hint=(0.0, 0.10, 1.0), u_shift=0.0, name="back"):
    xr, yr, zr, xb, zb, xt, yt, zt, wave, phase, zwave, flick_up, curl_x, curl_z = p
    ctrl = back_path(xr, yr, zr, xb, zb, xt, yt, zt, wave, phase, zwave, flick_up, curl_x, curl_z)
    add_clump(ctrl, width, thick=thick, palette=palette, rows=rows, root_w=0.36, peak_t=0.30,
              tip_pow=1.30, hold_pow=2.50, cup=0.30, u_shift=u_shift, normal_hint=hint, name=name)


# fields: xr,yr,zr, xb,zb, xt,yt,zt, wave, phase, zwave, flick_up, curl_x, curl_z
INNER_BACK = [
    (-0.07, 0.43, 0.39, -0.09, 0.555, -0.04, -1.62, 0.55, 0.035, 0.4, 0.015, -0.02, 0.03, 0.01),
    (0.09, 0.43, 0.39, 0.11, 0.565, 0.08, -1.70, 0.56, 0.035, 1.5, 0.015, -0.02, -0.03, 0.01),
    (-0.43, 0.36, 0.30, -0.56, 0.420, -0.68, -1.42, 0.40, 0.040, 3.0, 0.012, 0.03, 0.05, 0.02),
    (0.45, 0.36, 0.30, 0.58, 0.420, 0.70, -1.36, 0.38, 0.040, 1.9, 0.012, 0.03, -0.05, 0.02),
]
FLAMES = [
    # (params..., width) -- asymmetric long flame hem, outer tips flare past shoulders/waist
    ((-0.52, 0.36, 0.24, -0.72, 0.340, -0.92, -1.42, 0.30, 0.060, 0.3, 0.020, 0.10, -0.12, 0.03), 0.190),
    ((-0.36, 0.41, 0.36, -0.52, 0.580, -0.63, -1.68, 0.56, 0.055, 1.1, 0.015, 0.06, -0.06, 0.01), 0.205),
    ((-0.16, 0.43, 0.40, -0.22, 0.640, -0.30, -1.82, 0.62, 0.050, 2.0, 0.010, -0.02, 0.06, -0.01), 0.215),
    ((0.04, 0.44, 0.41, 0.04, 0.660, 0.03, -1.93, 0.65, 0.048, 2.8, 0.010, -0.035, 0.07, 0.00), 0.220),
    ((0.25, 0.42, 0.39, 0.32, 0.630, 0.42, -1.76, 0.63, 0.050, 0.5, 0.010, -0.02, -0.05, -0.01), 0.215),
    ((0.44, 0.39, 0.35, 0.56, 0.560, 0.66, -1.56, 0.55, 0.055, 1.8, 0.015, 0.03, 0.07, 0.01), 0.200),
    ((0.58, 0.34, 0.29, 0.75, 0.460, 0.94, -1.34, 0.36, 0.060, 2.5, 0.020, 0.09, 0.11, 0.04), 0.190),
]
SHOULDER_FLIPS = [
    # left side (-x) then right side (+x): params..., width, hint_side
    ((-0.48, 0.35, 0.20, -0.68, 0.220, -0.96, -0.80, 0.14, 0.050, 0.8, 0.020, 0.12, -0.11, 0.02), 0.170, -0.5),
    ((-0.53, 0.36, 0.30, -0.74, 0.340, -1.02, -1.15, 0.28, 0.055, 1.9, 0.020, 0.10, -0.12, 0.02), 0.180, -0.5),
    ((0.47, 0.36, 0.20, 0.67, 0.200, 0.94, -0.74, 0.12, 0.050, 2.4, 0.020, 0.12, 0.10, 0.02), 0.160, 0.5),
    ((0.54, 0.35, 0.32, 0.76, 0.330, 1.00, -1.06, 0.30, 0.055, 0.2, 0.020, 0.09, 0.10, 0.02), 0.180, 0.5),
]


def build_back():
    for i, p in enumerate(INNER_BACK):
        add_back_clump(p, "inner", 0.215 - 0.006 * (i % 3), 0.033, 14,
                       hint=(0.12 * p[0], 0.10, 1.0), u_shift=0.008 * math.sin(i + 0.5), name="inner%d" % i)
    for i, (p, w) in enumerate(FLAMES):
        add_back_clump(p, "outer", w, 0.042, 16,
                       hint=(0.16 * p[0], 0.10, 1.0), u_shift=0.010 * math.sin(i * 1.7 + 0.3), name="flame%d" % i)
    for i, (p, w, hs) in enumerate(SHOULDER_FLIPS):
        add_back_clump(p, "outer", w, 0.040, 15, hint=(hs, 0.10, 0.85), u_shift=0.008 * math.sin(i + 1.2),
                       name="flip%d" % i)


# ============================================================================
# tier 5: thin flyaway strands (silhouette breakers)
# ============================================================================
FLYAWAYS = [
    # outer cheek / shoulder edge wisps
    ([(0.600, 0.240, -0.370), (0.700, 0.080, -0.410), (0.800, -0.030, -0.420),
      (0.880, 0.015, -0.410), (0.935, 0.130, -0.400)],
     0.021, (0.60, 0.05, -0.80), 13, 0.004, "fly_cheek_r"),
    ([(-0.620, -0.140, -0.060), (-0.740, -0.320, -0.020), (-0.850, -0.380, 0.010),
      (-0.935, -0.300, 0.030), (-0.985, -0.155, 0.040)],
     0.020, (-0.60, 0.05, -0.40), 13, -0.006, "fly_shoulder_l"),
    ([(0.650, -0.360, -0.080), (0.770, -0.500, -0.050), (0.880, -0.520, -0.030),
      (0.960, -0.430, -0.020), (1.000, -0.280, -0.010)],
     0.019, (0.60, 0.05, -0.40), 13, 0.008, "fly_shoulder_r"),
]


def build_flyaways():
    for ctrl, w, hint, rows, us, nm in FLYAWAYS:
        add_clump(ctrl, w, thick=0.0075, palette="outer", rows=rows, root_w=0.45, peak_t=0.34,
                  tip_pow=1.12, hold_pow=1.55, cup=0.22, u_shift=us, normal_hint=hint, name=nm)


# ============================================================================
# build, orient, smooth normals, write
# ============================================================================
build_texture()
add_core_cap()
build_crown()
build_bangs()
build_mid_layers()
build_back()
build_flyaways()

def face_normals(vv, ff):
    return np.cross(vv[ff[:, 1]] - vv[ff[:, 0]], vv[ff[:, 2]] - vv[ff[:, 0]])


def finalize_geom(vlist, uvlist, flist):
    verts = np.array(vlist, dtype=float)
    faces = np.array(flist, dtype=int)
    N = np.zeros_like(verts)
    fn = face_normals(verts, faces)
    for k in range(3):
        np.add.at(N, faces[:, k], fn)
    ln = np.linalg.norm(N, axis=1, keepdims=True)
    ln[ln == 0] = 1.0
    N = N / ln
    used = np.unique(faces)
    remap = -np.ones(len(verts), dtype=int)
    remap[used] = np.arange(len(used))
    verts, N, uv, faces = verts[used], N[used], np.array(uvlist)[used], remap[faces]
    return verts, N, uv, faces


verts, N, uv, faces = finalize_geom(V, UV, F)
cverts, CN, cuv, cfaces = finalize_geom(CORE_V, CORE_UV, CORE_F)

acc = dict(id=910001, name="PrashnaHairR15", part="Head", texture="acc_prashna_hair.png", tint=[1.0, 1.0, 1.0],
           roughness=0.68, specular=0.42,
           verts=[[round(float(q), 5) for q in p] for p in verts],
           normals=[[round(float(q), 4) for q in p] for p in N],
           uvs=[[round(float(q), 5) for q in p] for p in uv],
           faces=[[int(i) for i in f] for f in faces])
core_acc = dict(id=910002, name="PrashnaHairCore", part="Head", texture="acc_prashna_hair.png", tint=[1.0, 1.0, 1.0],
                roughness=0.95, specular=0.04,
                verts=[[round(float(q), 5) for q in p] for p in cverts],
                normals=[[round(float(q), 4) for q in p] for p in CN],
                uvs=[[round(float(q), 5) for q in p] for p in cuv],
                faces=[[int(i) for i in f] for f in cfaces])
json.dump([acc, core_acc], open(os.path.join(WORK, "hair.json"), "w"))
tris = len(faces) + len(cfaces)
print("hair palette=%s verts %d faces(tris) %d clumps %d (core %d) bbox %s %s" % (
    HAIR_PALETTE, len(verts) + len(cverts), tris, len(CLUMP_LOG), len(cfaces),
    verts.min(0).round(2), verts.max(0).round(2)))
print("tiers:", " ".join("%s:%d" % (c[0], c[1]) for c in CLUMP_LOG[:6]), "...")
for _n, _lo, _hi in _last_bounds:
    if "-v" in __import__("sys").argv or _hi[1] > 0.80:
        print("  TOP", _n, _lo, _hi)
