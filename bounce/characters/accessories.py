"""Procedural accessories as separate meshes snapped to rig attachments.

Types: hair (styles: short, messy, side_part, curtain, bob, long, ponytail, bun, buzz),
glasses (rect / round), fur_collar, chain, watch, bag (backpack).

Every piece is its own accessory mesh with stud-space UVs and a PBR material
preset (materials.PRESETS) - no flat-shaded legacy materials. Geometry is built
in Roblox world studs (+y up, -z forward), then written part-local so
blender/rbx_import.py parents it to the right body part.

spec["accessories"] examples:
    {"type": "hair", "style": "curtain", "color": "#2A1B12"}
    {"type": "glasses", "shape": "rect", "frame": "#1B1B1D", "frame_preset": "rubber_sole"}
    {"type": "fur_collar", "color": "#D9C7B0"}
    {"type": "chain", "color": "#FFC552"}
    {"type": "watch", "arm": "left", "band": "#3A2A20", "band_preset": "leather"}
    {"type": "bag", "color": "#6B4226", "accent": "#C9A24B"}
"""
import json
import math
import os

import numpy as np

from . import materials as M
from . import rig as RIG

ACC_BASE_ID = 930001


def _rgb(h):
    return list(M.hex_rgb(h))


def _normals(V, F):
    V = np.asarray(V, dtype=np.float64)
    F = np.asarray(F, dtype=np.int64)
    N = np.zeros_like(V)
    if len(F):
        fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
        for k in range(3):
            np.add.at(N, F[:, k], fn)
    ln = np.linalg.norm(N, axis=1, keepdims=True)
    ln[ln < 1e-9] = 1.0
    return N / ln


# --------------------------------------------------------------------------- mesh primitives (numpy, studs)
class Mesh:
    def __init__(self):
        self.V, self.F, self.UV = [], [], []

    def add(self, verts, faces, uvs):
        base = len(self.V)
        self.V.extend(np.asarray(verts, dtype=np.float64).tolist())
        self.F.extend([[int(i) + base for i in f] for f in faces])
        self.UV.extend(np.asarray(uvs, dtype=np.float64).tolist())

    def arrays(self):
        return np.asarray(self.V), np.asarray(self.F), np.asarray(self.UV)


def add_tube(m, pts, radii, sides=8, up=(0, 0, 1), cap=True):
    pts = np.asarray(pts, dtype=np.float64)
    radii = np.broadcast_to(np.asarray(radii, dtype=np.float64), (len(pts),)).copy()
    n = len(pts)
    tang = np.gradient(pts, axis=0)
    tang /= np.maximum(np.linalg.norm(tang, axis=1, keepdims=True), 1e-9)
    ref = np.asarray(up, dtype=np.float64)
    V, F, UV = [], [], []
    dist = 0.0
    for i in range(n):
        t = tang[i]
        if abs(np.dot(t, ref)) > 0.95:
            ref = np.array([1.0, 0, 0])
        a = np.cross(t, ref)
        a /= max(np.linalg.norm(a), 1e-9)
        b = np.cross(t, a)
        if i:
            dist += float(np.linalg.norm(pts[i] - pts[i - 1]))
        for k in range(sides + 1):
            ang = 2 * math.pi * k / sides
            V.append(pts[i] + radii[i] * (math.cos(ang) * a + math.sin(ang) * b))
            UV.append((dist, ang * float(radii[i])))
    for i in range(n - 1):
        for k in range(sides):
            a0 = i * (sides + 1) + k
            a1 = a0 + 1
            b0 = a0 + sides + 1
            b1 = b0 + 1
            F += [[a0, b0, b1], [a0, b1, a1]]
    m.add(V, F, UV)


def add_ellipsoid(m, center, radii, seg=14, rings=9, v_min=-90.0, v_max=90.0, phi0=0.0, phi1=360.0, uv_off=(0, 0)):
    cx, cy, cz = center
    rx, ry, rz = radii if hasattr(radii, "__len__") else (radii, radii, radii)
    V, F, UV = [], [], []
    full = abs((phi1 - phi0) - 360.0) < 1e-6
    cols = seg if full else seg
    nlat, nlon = rings, cols
    for i in range(nlat + 1):
        lat = math.radians(v_min + (v_max - v_min) * i / nlat)
        for j in range(nlon + 1):
            lon = math.radians(phi0 + (phi1 - phi0) * j / nlon)
            x = cx + rx * math.cos(lat) * math.sin(lon)
            y = cy + ry * math.sin(lat)
            z = cz - rz * math.cos(lat) * math.cos(lon)
            V.append((x, y, z))
            UV.append((uv_off[0] + lon * rx, uv_off[1] + lat * ry))
    w = nlon + 1
    for i in range(nlat):
        for j in range(nlon):
            a = i * w + j
            b = a + w
            F += [[a, a + 1, b + 1], [a, b + 1, b]]
    m.add(V, F, UV)


def add_box(m, center, size, uv_scale=1.0):
    cx, cy, cz = center
    sx, sy, sz = [s * 0.5 for s in size]
    corners = np.array([[-sx, -sy, -sz], [sx, -sy, -sz], [sx, sy, -sz], [-sx, sy, -sz],
                        [-sx, -sy, sz], [sx, -sy, sz], [sx, sy, sz], [-sx, sy, sz]]) + np.array(center)
    quads = [((0, 3, 2, 1), (sx * 2, sy * 2)), ((4, 5, 6, 7), (sx * 2, sy * 2)),
             ((0, 1, 5, 4), (sx * 2, sz * 2)), ((3, 7, 6, 2), (sx * 2, sz * 2)),
             ((0, 4, 7, 3), (sz * 2, sy * 2)), ((1, 2, 6, 5), (sz * 2, sy * 2))]
    V, F, UV = [], [], []
    for qi, (idx, (w, h)) in enumerate(quads):
        base = len(V)
        for k, ci in enumerate(idx):
            V.append(corners[ci])
            UV.append(((0 if k in (0, 3) else w) * uv_scale + qi * 3.0, (0 if k in (0, 1) else h) * uv_scale))
        F += [[base, base + 1, base + 2], [base, base + 2, base + 3]]
    m.add(V, F, UV)


def add_ribbon(m, pts, outward, widths, thick):
    """Flat hair lock: 4 verts across (outer/inner edge) with taper; thickness along outward vector."""
    pts = np.asarray(pts, dtype=np.float64)
    n = len(pts)
    out = np.asarray(outward, dtype=np.float64)
    out /= np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-9)
    widths = np.broadcast_to(np.asarray(widths, dtype=np.float64), (n,))
    V, F, UV = [], [], []
    dist = 0.0
    for i in range(n):
        t = pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]
        t /= max(np.linalg.norm(t), 1e-9)
        side = np.cross(out[i], t)
        side /= max(np.linalg.norm(side), 1e-9)
        w = widths[i] * 0.5
        if i:
            dist += float(np.linalg.norm(pts[i] - pts[i - 1]))
        ring = [pts[i] - side * w, pts[i] + out[i] * thick, pts[i] + side * w, pts[i] - out[i] * thick * 0.6]
        for k, p in enumerate(ring):
            V.append(p)
            UV.append((dist, k * w * 0.9))
    for i in range(n - 1):
        for k in range(4):
            a0 = i * 4 + k
            a1 = i * 4 + (k + 1) % 4
            b0 = a0 + 4
            b1 = a1 + 4
            F += [[a0, b0, b1], [a0, b1, a1]]
    m.add(V, F, UV)


# --------------------------------------------------------------------------- rig helpers
def _ctx(rig, rig_data):
    rig = rig.upper()
    base = rig_data or RIG.load_base(rig)
    atts = RIG.attachments_for(rig, base)
    for a in atts.values():
        part = a["part"]
        c = base["parts"][part]["center"]
        a["world"] = [float(v) + float(cc) for v, cc in zip(a["local"], c)]
    return rig, base, atts


def _part_center(base, part):
    return np.asarray(base["parts"][part]["center"], dtype=np.float64)


def _head(rig, base, atts):
    """Head sphere info in world studs: centre, radii, front z, top y."""
    c = np.asarray(atts["FaceCenterAttachment"]["world"], dtype=np.float64)
    if rig == "R6":
        return dict(c=c, rx=0.60, ry=0.60, rz=0.60, top=c[1] + 0.60, front=c[2] - 0.60)
    return dict(c=c, rx=0.60, ry=0.60, rz=0.60, top=c[1] + 0.57, front=c[2] - 0.60)


def _scalp(hd, phi, lat_deg, off=0.02, ry_off=0.0):
    lat = math.radians(lat_deg)
    rx, ry, rz = hd["rx"] + off, hd["ry"] + off + ry_off, hd["rz"] + off
    return np.array([hd["c"][0] + rx * math.cos(lat) * math.sin(phi),
                     hd["c"][1] + ry * math.sin(lat),
                     hd["c"][2] - rz * math.cos(lat) * math.cos(phi)])


# --------------------------------------------------------------------------- hair
HAIR_STYLES = ("short", "messy", "side_part", "curtain", "bob", "long", "ponytail", "bun", "buzz")


def build_hair(hd, style="short", seed=3):
    """Return Mesh + hair colour anchor. All geometry in world studs."""
    m = Mesh()
    rng = np.random.RandomState(seed)
    c = hd["c"]
    rx, ry, rz = hd["rx"], hd["ry"], hd["rz"]
    cap_off = 0.045 if style not in ("buzz",) else 0.02

    # 1) foundation cap: lat-long dome, hairline open on the forehead
    seg, rings = 28, 9
    V, F, UV = [], [], []
    for i in range(rings + 1):
        t = i / rings
        for j in range(seg + 1):
            phi = 2 * math.pi * j / seg - math.pi
            f = math.cos(phi)                          # +1 front, -1 back
            lat_min = -24.0 + 52.0 * max(f, 0.0) ** 1.4 - 22.0 * max(-f, 0.0) ** 1.5
            if style in ("bob", "long"):
                lat_min = -38.0 + 22.0 * max(f, 0.0) ** 1.4
            lat = math.radians(lat_min + (90.0 - lat_min) * (t ** 0.85))
            off = cap_off * (1.0 + 0.06 * math.sin(phi * 5 + t * 7))
            p = _scalp(hd, phi, math.degrees(lat), off)
            V.append(p)
            UV.append((phi * rx, lat * ry))
    w = seg + 1
    for i in range(rings):
        for j in range(seg):
            a = i * w + j
            b = a + w
            F += [[a, a + 1, b + 1], [a, b + 1, b]]
    m.add(V, F, UV)

    def lock(phi0, lat0, phi1, lat1, width, thick=0.045, bulge=0.06, hang=0.0, sway=0.0, z_push=0.0, steps=7):
        """One ribbon lock from scalp (phi0,lat0) to (phi1,lat1); hang = extra studs straight down."""
        pts, outs, ws = [], [], []
        for s in range(steps):
            t = s / (steps - 1)
            phi = phi0 + (phi1 - phi0) * (t ** 0.8)
            lat = lat0 + (lat1 - lat0) * t
            off = cap_off + bulge * math.sin(math.pi * min(1.0, t * 1.15)) + 0.015
            p = _scalp(hd, phi, lat, off)
            if s == 0:
                pts.append(p); outs.append(p - c); ws.append(width * 0.75)
                continue
            if lat < -60.0 and hang > 0:
                # below the head: continue straight down, drifting with sway
                prev = pts[-1]
                p = np.array([prev[0] + sway * (t - 0.3) * 0.06, prev[1] - hang / (steps - 1) * 1.9, prev[2] + z_push])
            else:
                p[2] += z_push * t
            pts.append(p)
            out = np.array([p[0] - c[0], 0.35 * (p[1] - c[1]), p[2] - c[2]])
            outs.append(out)
            ws.append(width * (1.0 - 0.82 * t ** 1.6))
        add_ribbon(m, pts, outs, ws, thick)
        return pts[-1]

    st = style
    if st == "buzz":
        return m
    if st in ("short", "messy"):
        n = 13 if st == "short" else 16
        for i in range(n):
            phi = -1.15 + 2.3 * i / (n - 1) + (rng.rand() - 0.5) * 0.12
            lat0 = 74 - 18 * abs(phi) / 1.15
            lat1 = 22 - 14 * rng.rand() - (10 if st == "messy" else 0)
            lock(phi, lat0, phi * 0.85 + (rng.rand() - 0.5) * 0.25, lat1, 0.15 + 0.04 * rng.rand(),
                 thick=0.055 if st == "messy" else 0.04, bulge=0.07, hang=0.0)
        for s in (-1, 1):
            for k in range(3):
                phi = s * (1.28 + 0.2 * k)
                lock(phi, 52 - 8 * k, phi + s * 0.06, -12 + 6 * k, 0.14, thick=0.04, bulge=0.05)
        for i in range(5):
            phi = math.pi - 0.7 + 1.4 * i / 4
            lock(phi, 55, phi, -34 + 6 * abs(i - 2), 0.17, thick=0.045, bulge=0.06, hang=0.12)
    elif st == "side_part":
        part_phi = -0.45
        for i in range(12):
            t = i / 11.0
            phi0 = part_phi + 0.05 + t * 2.2 - 1.1 if t > 0.5 else part_phi - (0.5 - t) * 0.9
            side = 1 if t > 0.45 else -1
            phi0 = part_phi + side * abs(t - 0.45) * 2.4
            lat0 = 72 - 25 * abs(phi0 - part_phi)
            sweep = 0.55 * side
            lock(phi0, lat0, phi0 + sweep * 0.7, 12 - 10 * abs(t - 0.5), 0.17, thick=0.038, bulge=0.075)
        for s in (-1, 1):
            for k in range(2):
                phi = s * (1.35 + 0.22 * k)
                lock(phi, 46 - 10 * k, phi + s * 0.05, -14 + 8 * k, 0.14, thick=0.036, bulge=0.05)
        for i in range(4):
            phi = math.pi - 0.55 + 1.1 * i / 3
            lock(phi, 52, phi, -30, 0.17, thick=0.04, bulge=0.055, hang=0.1)
    elif st == "curtain":
        for s in (-1, 1):
            for k in range(5):
                fx = 0.07 + 0.15 * k
                phi0 = s * fx
                lat0 = 76 - 6 * k
                phi1 = s * (0.55 + 0.22 * k)
                lat1 = 22 - 11 * k
                lock(phi0, lat0, phi1, lat1, 0.17, thick=0.042, bulge=0.075)
            for k in range(2):
                phi = s * (1.38 + 0.25 * k)
                lock(phi, 46 - 12 * k, phi + s * 0.04, -16 + 6 * k, 0.15, thick=0.04, bulge=0.055)
            for k in range(2):
                phi = s * (2.2 + 0.3 * k)
                lock(phi, 42, phi, -26, 0.16, thick=0.04, bulge=0.055, hang=0.1)
        lock(0.0, 88, 0.0, 72, 0.1, thick=0.03, bulge=0.03)
    elif st in ("bob", "long"):
        n = 22
        for i in range(n):
            phi = -math.pi + 2 * math.pi * (i + 0.5) / n
            f = math.cos(phi)
            if f > 0.55:                              # open face: fringe swept to the sides
                continue
            lat0 = 58 - 14 * max(f, 0)
            drop = 0.62 if st == "bob" else 1.0
            if st == "long":
                hang = 1.55 if f < -0.1 else 0.75
                z_push = 0.06 if f > 0.3 else (0.10 if f < -0.2 else 0.0)
            else:
                hang = 0.25 + 0.2 * max(-f, 0)
                z_push = 0.0
            lock(phi, lat0, phi + 0.04 * math.sin(i * 2.1), -76.0, 0.225, thick=0.055, bulge=0.07,
                 hang=hang, sway=0.18 * math.sin(i * 1.7), z_push=z_push, steps=10)
        for s in (-1, 1):                              # side-swept fringe
            for k in range(3):
                phi0 = s * (0.12 + 0.16 * k)
                lock(phi0, 72 - 5 * k, s * (0.7 + 0.14 * k), 4 - 8 * k, 0.17, thick=0.04, bulge=0.07)
    elif st == "ponytail":
        # sleek cap locks combed back
        for i in range(11):
            phi0 = -1.0 + 2.0 * i / 10
            lock(phi0 * 0.6, 74, phi0 * 0.4, 30, 0.13, thick=0.03, bulge=0.035)
        for s in (-1, 1):
            for k in range(3):
                phi = s * (1.15 + 0.25 * k)
                lock(phi, 48 - 8 * k, phi + s * 0.05, 8 - 8 * k, 0.13, thick=0.032, bulge=0.04)
        # gathered tail: 6 ribbons fanning from the back of the crown down the back
        base = _scalp(hd, math.pi, 34, 0.09)
        for k in range(6):
            a = (k - 2.5) / 2.5
            pts, outs, ws = [], [], []
            steps = 12
            for s in range(steps):
                t = s / (steps - 1)
                p = base + np.array([a * (0.07 + 0.22 * t), 0.14 * math.sin(t * 2.2) - 1.15 * t ** 1.25,
                                     0.12 + 0.20 * math.sin(t * 1.7) + 0.06 * t])
                pts.append(p)
                outs.append(np.array([a * 0.5, 0.1, 1.0]))
                ws.append(0.17 * (1.0 - 0.72 * t ** 1.3))
            add_ribbon(m, pts, outs, ws, 0.06)
    elif st == "bun":
        for i in range(9):
            phi0 = -0.9 + 1.8 * i / 8
            lock(phi0 * 0.75, 76, phi0 * 0.5, 28, 0.13, thick=0.03, bulge=0.04)
        for s in (-1, 1):
            for k in range(2):
                phi = s * (1.25 + 0.25 * k)
                lock(phi, 52 - 10 * k, phi + s * 0.04, 6 - 6 * k, 0.13, thick=0.03, bulge=0.045)
        add_ellipsoid(m, _scalp(hd, math.pi, 54, 0.16), (0.24, 0.22, 0.24), seg=12, rings=8)
    return m


# --------------------------------------------------------------------------- glasses
def build_glasses(atts, shape="rect", frame_preset="gold"):
    """Frames + lenses in world studs. Returns list of (suffix, Mesh, preset, tint)."""
    f = np.asarray(atts["FaceFrontAttachment"]["world"], dtype=np.float64)
    c = np.asarray(atts["FaceCenterAttachment"]["world"], dtype=np.float64)
    ey = c[1] + 0.06
    ez = f[2] - 0.075
    ex = 0.205
    frame = Mesh(); lens = Mesh()
    rx, ry = (0.115, 0.095) if shape == "rect" else (0.105, 0.105)
    for s in (-1, 1):
        cx = s * ex
        # rim: closed tube loop (rounded rect / circle)
        pts = []
        for k in range(17):
            a = 2 * math.pi * k / 16
            if shape == "rect":
                px = math.copysign(abs(math.cos(a)) ** 0.55, math.cos(a)) * rx
                py = math.copysign(abs(math.sin(a)) ** 0.55, math.sin(a)) * ry
            else:
                px, py = math.cos(a) * rx, math.sin(a) * ry
            pts.append([cx + px * 1.04, ey + py * 1.04, ez])
        add_tube(frame, pts, 0.017, sides=6, up=(0, 0, 1), cap=False)
        # lens disc
        V, F, UV = [], [], []
        seg = 14
        V.append((cx, ey, ez)); UV.append((cx, ey))
        for k in range(seg):
            a = 2 * math.pi * k / seg
            V.append((cx + math.cos(a) * rx, ey + math.sin(a) * ry, ez))
            UV.append((cx + math.cos(a) * rx, ey + math.sin(a) * ry))
        for k in range(seg):
            F.append([0, 1 + k, 1 + (k + 1) % seg])
        lens.add(V, F, UV)
        # temple arm back to the ear
        tx = s * (ex + rx + 0.01)
        add_tube(frame, [[tx, ey + ry * 0.55, ez], [tx + s * 0.035, ey + ry * 0.6, ez + 0.12],
                         [tx + s * 0.02, ey + ry * 0.3, c[2] + 0.02], [tx + s * 0.0, ey - 0.02, c[2] + 0.10]],
                 [0.015, 0.015, 0.014, 0.011], sides=6, up=(1, 0, 0))
    # bridge
    add_tube(frame, [[-ex + rx, ey + 0.03, ez], [0, ey + 0.055, ez - 0.012], [ex - rx, ey + 0.03, ez]],
             0.015, sides=6, up=(0, 0, 1))
    return [("frame", frame, frame_preset, None), ("lens", lens, "glass_lens", "#DCE9F2")]


# --------------------------------------------------------------------------- fur collar
def build_fur_collar(atts, size=1.0):
    neck = np.asarray(atts["NeckAttachment"]["world"], dtype=np.float64)
    c = neck + np.array([0.0, -0.10, 0.02])
    m = Mesh()
    R, r = 0.62 * size, 0.175 * size
    seg, ring = 30, 9
    V, F, UV = [], [], []
    for i in range(seg + 1):
        a = 2 * math.pi * i / seg
        cx, cz = c[0] + math.sin(a) * R, c[2] - math.cos(a) * R * 0.92
        for k in range(ring + 1):
            b = 2 * math.pi * k / ring
            bump = 1.0 + 0.16 * math.sin(i * 2.7 + k * 1.3) + 0.10 * math.sin(i * 5.1 + 1.7)
            rr = r * bump
            V.append((cx + math.sin(a) * math.cos(b) * rr, c[1] + math.sin(b) * rr * 0.85, cz - math.cos(a) * math.cos(b) * rr))
            UV.append((a * R, b * r))
    w = ring + 1
    for i in range(seg):
        for k in range(ring):
            a = i * w + k
            F += [[a, a + w, a + w + 1], [a, a + w + 1, a + 1]]
    m.add(V, F, UV)
    return m


# --------------------------------------------------------------------------- chain
def build_chain(atts, drop=0.42):
    neck = np.asarray(atts["NeckAttachment"]["world"], dtype=np.float64)
    front = np.asarray(atts["BodyFrontAttachment"]["world"], dtype=np.float64)
    m = Mesh()
    pts, radii = [], []
    n = 26
    for i in range(n):
        t = i / (n - 1)
        a = (t * 2 - 1)                       # -1..1 across the chest
        x = a * 0.36
        y = neck[1] - 0.02 - drop * (1 - a * a) ** 0.9
        z = front[2] - 0.035 - 0.05 * (1 - a * a)
        pts.append([x, y, z])
        radii.append(0.030 if i % 2 == 0 else 0.022)
    add_tube(m, pts, radii, sides=7, up=(0, 0, 1))
    # pendant: small medallion at the lowest point
    add_ellipsoid(m, [0.0, neck[1] - 0.02 - drop - 0.045, front[2] - 0.085], (0.062, 0.07, 0.016), seg=12, rings=5)
    return m


# --------------------------------------------------------------------------- watch
def build_watch(atts, arm="left", rig="R6"):
    w = np.asarray(atts["LeftWristAttachment" if arm == "left" else "RightWristAttachment"]["world"], dtype=np.float64)
    s = -1.0 if arm == "left" else 1.0
    if rig == "R6":
        rad = 0.545
    else:
        rad = 0.26
    band = Mesh(); metal = Mesh(); dial = Mesh()
    # band: short ellipse sleeve around the arm axis (vertical in rest pose)
    pts = [[w[0], w[1] + 0.09, w[2]], [w[0], w[1] - 0.09, w[2]]]
    V, F, UV = [], [], []
    seg = 18
    for i, yy in enumerate((w[1] + 0.10, w[1] - 0.10)):
        for k in range(seg + 1):
            a = 2 * math.pi * k / seg
            V.append((w[0] + math.cos(a) * rad, yy, w[2] + math.sin(a) * rad * 0.92))
            UV.append((k * 0.19, i * 0.2))
    for k in range(seg):
        a = k
        F += [[a, a + 1, a + seg + 2], [a, a + seg + 2, a + seg + 1]]
    band.add(V, F, UV)
    # bezel + dial on the outer side of the wrist
    bx, by, bz = w[0] + s * (rad - 0.015), w[1], w[2] - 0.05
    add_ellipsoid(metal, (bx, by, bz), (0.035, 0.13, 0.13), seg=16, rings=6)
    add_ellipsoid(dial, (bx + s * 0.022, by, bz), (0.018, 0.095, 0.095), seg=16, rings=6)
    return band, metal, dial


# --------------------------------------------------------------------------- bag
def build_bag(atts, rig="R6", size=1.0):
    back = np.asarray(atts["BodyBackAttachment"]["world"], dtype=np.float64)
    c = back + np.array([0.0, -0.28 * size, 0.235 * size])
    body = Mesh(); flap = Mesh(); metal = Mesh(); strap = Mesh()
    sx, sy, sz = 0.86 * size, 0.98 * size, 0.36 * size
    add_box(body, c, (sx, sy, sz))
    # rounded front pocket + flap
    add_box(flap, [c[0], c[1] + sy * 0.30, c[2] + sz * 0.5 + 0.015], (sx * 0.96, sy * 0.42, 0.05))
    add_box(body, [c[0], c[1] - sy * 0.22, c[2] + sz * 0.5 + 0.03], (sx * 0.62, sy * 0.32, 0.06))
    add_box(metal, [c[0], c[1] + sy * 0.14, c[2] + sz * 0.5 + 0.05], (0.14, 0.11, 0.035))
    # shoulder straps: over the shoulder to the chest
    front = np.asarray(atts["BodyFrontAttachment"]["world"], dtype=np.float64)
    for s in (-1, 1):
        pts = [[c[0] + s * 0.25, c[1] + sy * 0.48, c[2] - 0.02],
               [c[0] + s * 0.30, c[1] + sy * 0.62, (c[2] + back[2]) * 0.5],
               [c[0] + s * 0.34, c[1] + sy * 0.66, front[2] + 0.06],
               [c[0] + s * 0.36, c[1] + sy * 0.15, front[2] - 0.015],
               [c[0] + s * 0.36, c[1] - sy * 0.28, front[2] - 0.02]]
        add_tube(strap, pts, 0.03, sides=6, up=(0, 0, 1))
    return body, flap, metal, strap


# --------------------------------------------------------------------------- assembly
def _acc_entry(acc_id, name, part, m, preset, tint_hex, center, attach=None, normal_strength=None):
    V, F, UV = m.arrays()
    if len(F) == 0:
        return None
    V = V - np.asarray(center, dtype=np.float64)
    N = _normals(V, F)
    e = dict(id=acc_id, name=name, part=part, texture=None, tint=_rgb(tint_hex or M.PRESETS[preset]["default"]),
             roughness=M.PRESETS[preset]["rough_base"], specular=M.PRESETS[preset].get("specular", 0.5),
             verts=np.round(V, 5).tolist(), normals=np.round(N, 4).tolist(),
             uvs=np.round(UV, 4).tolist(), faces=[[int(i) for i in f] for f in F],
             material=dict(preset=preset, tint=tint_hex or M.PRESETS[preset]["default"]))
    if attach:
        e["attach"] = attach
    return e


def build_accessories(spec, out_dir=None, rig="R6", rig_data=None):
    """Build spec['accessories'] (and spec['hair'] shortcut) -> list of avatar.json accessory entries."""
    rig, base, atts = _ctx(rig, rig_data)
    hd = _head(rig, base, atts)
    items = list(spec.get("accessories") or [])
    if spec.get("hair") and not any(isinstance(a, dict) and a.get("type") == "hair" for a in items):
        items.insert(0, dict(type="hair", **spec["hair"]) if isinstance(spec["hair"], dict) else dict(type="hair"))
    out = []
    aid = ACC_BASE_ID

    def emit(name, part, m, preset, tint, attach=None):
        nonlocal aid
        e = _acc_entry(aid, name, part, m, preset, tint, _part_center(base, part), attach=attach)
        aid += 1
        if e:
            out.append(e)

    for it in items:
        if isinstance(it, int) or (isinstance(it, str) and it.isdigit()):
            it = dict(type="item", id=int(it))
        if isinstance(it, str):
            it = dict(type=it)
        t = it.get("type")
        if t in ("item", "fetch"):
            from . import fetch as F, fit as FIT
            item_obj, folder = F.resolve_item(it)
            e = F.item_entry(item_obj, folder, out_dir=out_dir, entry_id=aid)
            aid += 1
            if it.get("color"):
                e["tint"] = _rgb(it["color"])
                if e.get("material"):
                    e["material"]["tint"] = it["color"]
            if it.get("preset") and e.get("material"):
                e["material"]["preset"] = it["preset"]
            e = FIT.fit_entry(e, rig, base, atts=atts, margin=float(it.get("margin", 0.02)),
                              head_clear=it.get("head_clear", True), body_clear=it.get("body_clear", True))
            out.append(e)
        elif t == "hair":
            part = atts["HatAttachment"]["part"]
            m = build_hair(hd, it.get("style", "short"), seed=int(it.get("seed", 3)))
            emit("hair_" + it.get("style", "short"), part, m, "hair", it.get("color", "#2A1B12"), "HatAttachment")
        elif t == "glasses":
            part = atts["FaceFrontAttachment"]["part"]
            for suffix, m, preset, tint in build_glasses(atts, it.get("shape", "rect"), it.get("frame_preset", "gold")):
                emit("glasses_" + suffix, part, m, preset, it.get("frame", tint) if suffix == "frame" else tint, "FaceFrontAttachment")
        elif t == "fur_collar":
            part = atts["NeckAttachment"]["part"]
            emit("fur_collar", part, build_fur_collar(atts, float(it.get("size", 1.0))), "fur", it.get("color", "#D9C7B0"), "NeckAttachment")
        elif t == "chain":
            part = atts["BodyFrontAttachment"]["part"]
            emit("chain", part, build_chain(atts, float(it.get("drop", 0.42))), "gold", it.get("color", "#FFC552"), "BodyFrontAttachment")
        elif t == "watch":
            arm = it.get("arm", "left")
            att = "LeftWristAttachment" if arm == "left" else "RightWristAttachment"
            part = atts[att]["part"]
            band, metal, dial = build_watch(atts, arm, rig)
            emit("watch_band", part, band, it.get("band_preset", "leather"), it.get("band", "#3A2A20"), att)
            emit("watch_bezel", part, metal, "gold", "#FFC552", att)
            emit("watch_dial", part, dial, "eye", "#F4F1EA", att)
        elif t == "bag":
            part = atts["BodyBackAttachment"]["part"]
            body, flap, metal, strap = build_bag(atts, rig, float(it.get("size", 1.0)))
            emit("bag_body", part, body, it.get("preset", "leather"), it.get("color", "#6B4226"), "BodyBackAttachment")
            emit("bag_flap", part, flap, it.get("preset", "leather"), it.get("flap", "#4E2F1B"), "BodyBackAttachment")
            emit("bag_buckle", part, metal, "gold", "#FFC552", "BodyBackAttachment")
            emit("bag_strap", part, strap, "canvas", it.get("strap", "#8B7A5E"), "BodyBackAttachment")
        else:
            raise ValueError("unknown accessory type %r (have hair, glasses, fur_collar, chain, watch, bag)" % (t,))
    return out


def _check():
    fake_item = dict(id=880001, name="stub hair", kind="hair", attachment="HairAttachment", part="Head", preset="hair",
                     tint="#5A3A22", roughness=0.42, specular=0.5,
                     verts=[[0.1, 0.1, 0.1], [0.3, 0.1, 0.1], [0.1, 0.3, 0.1], [0.1, 0.1, 0.3]],
                     normals=[[0, 1, 0]] * 4, uvs=[[0, 0], [1, 0], [0, 1], [1, 1]],
                     faces=[[0, 1, 2], [0, 1, 3]])
    spec = dict(accessories=[dict(type="hair", style=s) for s in HAIR_STYLES] + [
        dict(type="glasses"), dict(type="fur_collar"), dict(type="chain"),
        dict(type="watch", arm="left"), dict(type="bag"), dict(type="item", item=fake_item)])
    from . import fit as FIT
    for rig in ("R6", "R15"):
        accs = build_accessories(spec, rig=rig)
        assert len(accs) > 20, len(accs)
        base = RIG.load_base(rig)
        hv = FIT._head_vol(base, 0.02)
        item_acc = next(a for a in accs if a["name"] == "item_880001_hair")
        assert item_acc["attach"] == "HairAttachment" and "canonical" not in item_acc
        W = np.asarray(item_acc["verts"]) + np.asarray(base["parts"]["Head"]["center"])
        assert not FIT._inside(W, hv).any(), "fetched item not fitted clear of the head on " + rig
        assert item_acc["material"] == dict(preset="hair", tint="#5A3A22")
        for a in accs:
            V = np.asarray(a["verts"]); F = np.asarray(a["faces"]); N = np.asarray(a["normals"]); UV = np.asarray(a["uvs"])
            assert len(F) and len(N) == len(V) and len(UV) == len(V) and np.isfinite(V).all(), a["name"]
            assert np.isfinite(N).all() and F.max() < len(V), a["name"]
            assert abs(float(np.linalg.norm(N, axis=1).mean()) - 1.0) < 0.05, a["name"]
            if a.get("material"):
                assert a["material"]["preset"] in M.PRESETS, a["name"]
            assert UV.std() > 1e-4, a["name"]
        # bit of sanity on placement: hair sits above the head centre, bag behind the torso
        hair = next(a for a in accs if a["name"] == "hair_curtain")
        assert np.asarray(hair["verts"])[:, 1].max() > 0.3, "hair not on top of head"
        bag = next(a for a in accs if a["name"] == "bag_body")
        assert np.asarray(bag["verts"])[:, 2].min() > 0.0, "bag not behind the torso (+z)"
    print("accessories check OK: %d styles, all meshes valid on R6 + R15" % len(HAIR_STYLES))


if __name__ == "__main__":
    _check()
