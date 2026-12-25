#!/usr/bin/env python3
"""Procedural Manhwa sculpted ribbon hair generator for all Lookism R15 hairstyles."""
import math
import os
import numpy as np
from PIL import Image


def _hex_rgb(h):
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], dtype=np.float64) / 255.0


def _smoothstep(e0, e1, x):
    t = max(0.0, min(1.0, (x - e0) / max(e1 - e0, 1e-9)))
    return t * t * (3.0 - 2.0 * t)


def _smoothstep_np(e0, e1, a):
    t = np.clip((a - e0) / max(e1 - e0, 1e-9), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _make_strand_strip(base_col, seed, is_inner):
    H, W = 256, 256
    u = np.linspace(-1.0, 1.0, W)[None, :]
    v = np.linspace(0.0, 1.0, H)[:, None]
    rng = np.random.default_rng(seed)

    # Rich manhwa multi-strand gradient + sheen highlight band near upper-mid length
    fine = np.zeros((1, W))
    for f, amp in ((11, 0.05), (29, 0.03), (67, 0.02)):
        fine += amp * np.sin(u * f + rng.uniform(0, 6.28))
    sheen = np.zeros((H, W)) if is_inner else 0.22 * np.exp(-((v - 0.36) / 0.14) ** 2) * np.exp(-((u) / 0.72) ** 2)
    root_dark = 1.0 - 0.24 * np.exp(-((v - 0.06) / 0.12) ** 2)
    tip_dark = 1.0 - 0.14 * _smoothstep_np(0.70, 1.0, v)
    edge_soft = 1.0 - 0.12 * (u ** 4)
    inner_mul = 0.58 if is_inner else 1.0

    shade = np.clip((root_dark * tip_dark * edge_soft * inner_mul + fine + sheen), 0.08, 1.35)
    col = np.clip(base_col[None, None, :] * shade[..., None] + sheen[..., None] * 0.22, 0.0, 1.0)
    return (col * 255.0).astype(np.uint8)


def _save_hair_tex(hair_hex, seed, outdir, name_prefix):
    base = _hex_rgb(hair_hex)
    outer = _make_strand_strip(base, seed, False)
    inner = _make_strand_strip(base, seed + 77, True)
    tex = np.concatenate([outer, inner], axis=1)
    fn = f"acc_hair_{name_prefix}.png"
    Image.fromarray(tex, "RGB").save(os.path.join(outdir, fn))
    return fn


def _catmull_rom(ctrl, per_seg=12):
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


def _sample_path(ctrl, rows):
    dense = _catmull_rom(ctrl, 12)
    d = np.linalg.norm(np.diff(dense, axis=0), axis=1)
    s = np.concatenate([[0.0], np.cumsum(d)])
    total = s[-1]
    if total < 1e-8:
        return np.repeat(dense[:1], rows, axis=0)
    targets = np.linspace(0.0, total, rows)
    return np.stack([np.interp(targets, s, dense[:, k]) for k in range(3)], axis=1)


def _transport(path, hint):
    n = len(path)
    T = np.gradient(path, axis=0)
    T /= np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-9)
    nrm = np.asarray(hint, dtype=float)
    nrm = nrm - np.dot(nrm, T[0]) * T[0]
    if np.linalg.norm(nrm) < 1e-6:
        alt = np.array([1.0, 0.0, 0.0]) if abs(T[0, 0]) < 0.8 else np.array([0.0, 0.0, 1.0])
        nrm = alt - np.dot(alt, T[0]) * T[0]
    nrm /= max(np.linalg.norm(nrm), 1e-9)
    Ns = [nrm]
    for i in range(1, n):
        v = np.cross(T[i - 1], T[i])
        sn = np.linalg.norm(v)
        cs = float(np.clip(np.dot(T[i - 1], T[i]), -1.0, 1.0))
        if sn > 1e-9:
            ax = v / sn
            ang = math.atan2(sn, cs)
            nrm = nrm * math.cos(ang) + np.cross(ax, nrm) * math.sin(ang) + ax * np.dot(ax, nrm) * (1.0 - math.cos(ang))
        nrm = nrm - np.dot(nrm, T[i]) * T[i]
        ln = np.linalg.norm(nrm)
        if ln < 1e-8:
            alt = np.array([1.0, 0.0, 0.0]) if abs(T[i, 0]) < 0.8 else np.array([0.0, 0.0, 1.0])
            nrm = alt - np.dot(alt, T[i]) * T[i]
            ln = np.linalg.norm(nrm)
        nrm /= max(ln, 1e-9)
        Ns.append(nrm)
    Ns = np.array(Ns)
    Bs = np.cross(T, Ns)
    Bs /= np.maximum(np.linalg.norm(Bs, axis=1, keepdims=True), 1e-9)
    return T, Ns, Bs


class _HairBuilder:
    def __init__(self, hs=1.0):
        self.hs = hs
        self.V, self.UV, self.F = [], [], []
        self.CV, self.CUV, self.CF = [], [], []
        self.shell_c = np.array([0.0, 0.03 * hs, 0.02 * hs])
        self.shell_r = np.array([0.65 * hs, 0.67 * hs, 0.65 * hs])

    def pt(self, theta_deg, beta_deg, rscale=1.0, dy=0.0):
        # theta 0 = front (-Z), +90 = +X, 180 = back (+Z); beta 0 = crown pole
        th = math.radians(theta_deg)
        be = math.radians(beta_deg)
        dx = math.sin(be) * math.sin(th)
        dy_p = math.cos(be)
        dz = -math.sin(be) * math.cos(th)
        rx, ry, rz = self.shell_r * rscale
        den = ((abs(dx) / rx) ** 3.2 + (abs(dy_p) / ry) ** 3.2 + (abs(dz) / rz) ** 3.2) ** (1.0 / 3.2)
        p = self.shell_c + np.array([dx, dy_p, dz]) / den
        p[1] += dy * self.hs
        return p

    def hint(self, p):
        return np.array([p[0] / 0.36, (p[1] + 0.04 * self.hs) / 0.34, p[2] / 0.36], dtype=float)

    def add_clump(self, ctrl, width, thick=0.040, palette="outer", rows=11, root_w=0.40, peak_t=0.30, tip_pow=1.20, cup=0.26, hint=None):
        pts = _sample_path(ctrl, rows)
        h = hint if hint is not None else self.hint(pts[len(pts) // 2])
        _, N, B = _transport(pts, h)
        t = np.linspace(0.0, 1.0, rows)
        grow = root_w + (1.0 - root_w) * _smoothstep_np(0.0, peak_t, t)
        tail_u = np.clip((t - peak_t) / max(1.0 - peak_t, 1e-6), 0.0, 1.0)
        tail = (1.0 - tail_u ** 2.2) ** tip_pow
        w = np.maximum(width * self.hs * grow * tail, 0.004 * self.hs)
        sin_e = np.sin(np.pi * np.clip(t * 1.02, 0.0, 1.0)) ** 0.6
        th = thick * self.hs * (0.45 + 0.55 * sin_e) * (1.0 - 0.55 * _smoothstep_np(0.72, 1.0, t))

        cols = np.array([-1.0, -0.5, 0.0, 0.5, 1.0])
        sc = 0.25 if palette == "outer" else 0.75
        ulo, uhi = (0.01, 0.49) if palette == "outer" else (0.51, 0.99)
        bv, buv, bn = [], [], []
        for i in range(rows):
            for c in cols:
                prof = ((1.0 - abs(c)) ** 0.88) - cup * (c * c)
                bv.append(pts[i] + B[i] * (c * w[i]) + N[i] * (th[i] * prof))
                bn.append(N[i])
                buv.append([min(uhi, max(ulo, sc + c * 0.20)), 0.03 + 0.94 * t[i]])
        bf = []
        for i in range(rows - 1):
            for k in range(4):
                a = i * 5 + k
                bf.append([a, a + 1, a + 5]); bf.append([a + 1, a + 6, a + 5])
        bv_arr = np.array(bv); bf_arr = np.array(bf, dtype=int); bn_arr = np.array(bn)
        tri = bv_arr[bf_arr]
        fn = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
        if float(np.sum(np.einsum("ij,ij->i", fn, (bn_arr[bf_arr[:, 0]] + bn_arr[bf_arr[:, 1]] + bn_arr[bf_arr[:, 2]]) / 3.0))) < 0:
            bf_arr = bf_arr[:, [0, 2, 1]]
        off = len(self.V)
        self.V.extend(bv_arr.tolist())
        self.UV.extend(buv)
        self.F.extend((bf_arr + off).tolist())

    def add_scalp_cap(self, side_beta=96.0, back_beta=138.0, front_beta=50.0, rscale=0.985):
        """Solid fitted inner scalp shell closing top, temples, and nape so zero white skin gaps ever show."""
        n_ring, n_th = 7, 20
        thetas = np.linspace(-180.0, 180.0, n_th, endpoint=False)
        ring_idxs = []
        # Top pole
        p_top = self.pt(0.0, 2.0, rscale=rscale)
        top_i = len(self.CV)
        self.CV.append(p_top.tolist())
        self.CUV.append([0.75, 0.15])
        for ir in range(1, n_ring):
            f = ir / (n_ring - 1)
            row = []
            for th in thetas:
                abs_t = abs(th)
                if abs_t < 65.0:
                    max_b = front_beta + (side_beta - front_beta) * (abs_t / 65.0)
                else:
                    max_b = side_beta + (back_beta - side_beta) * ((abs_t - 65.0) / 115.0)
                be = max_b * f
                row.append(len(self.CV))
                self.CV.append(self.pt(th, be, rscale=rscale).tolist())
                self.CUV.append([0.75, 0.15 + 0.70 * f])
            ring_idxs.append(row)
        # Stitch pole to first ring + ring pairs
        r0 = ring_idxs[0]
        for k in range(n_th):
            self.CF.append([top_i, r0[(k + 1) % n_th], r0[k]])
        for ir in range(n_ring - 2):
            a, b = ring_idxs[ir], ring_idxs[ir + 1]
            for k in range(n_th):
                k1 = (k + 1) % n_th
                self.CF.append([a[k], a[k1], b[k1]])
                self.CF.append([a[k], b[k1], b[k]])


def _finalize_geom(V, UV, F):
    verts = np.asarray(V, dtype=float)
    faces = np.asarray(F, dtype=int)
    N = np.zeros_like(verts)
    fn = np.cross(verts[faces[:, 1]] - verts[faces[:, 0]], verts[faces[:, 2]] - verts[faces[:, 0]])
    for k in range(3):
        np.add.at(N, faces[:, k], fn)
    ln = np.linalg.norm(N, axis=1, keepdims=True)
    ln[ln < 1e-9] = 1.0
    N /= ln
    return verts, N, np.asarray(UV, dtype=float), faces


def _crown_and_back(hb, n_back=12, len_back=128.0, lift=1.08, side_len=104.0, w=0.22):
    """Build full crown coverage curving down back nape and over both temples cleanly."""
    for th in np.linspace(-180.0, 180.0, n_back, endpoint=False):
        if abs(th) < 52.0:
            continue
        end_b = side_len if abs(th) < 105.0 else len_back
        hb.add_clump([hb.pt(th, 10.0, rscale=1.02), hb.pt(th, end_b * 0.52, rscale=lift),
                      hb.pt(th, end_b, rscale=lift * 0.99)], width=w, thick=0.050, rows=9)


def build_hair(style, hair_color, head_scale, outdir, name_prefix="char"):
    """Build custom sculpted Manhwa hair + inner scalp core for the given style name."""
    tex_fn = _save_hair_tex(hair_color, sum(ord(c) for c in style + name_prefix), outdir, name_prefix)
    hb = _HairBuilder(hs=head_scale)

    if style == "two_block":  # Daniel New: clean Korean layered two-block comma/curtain bangs
        hb.add_scalp_cap(side_beta=88.0, back_beta=130.0, front_beta=48.0)
        _crown_and_back(hb, n_back=14, len_back=128.0, lift=1.09, side_len=92.0, w=0.23)
        for th, eb, r2 in ((-44, 90, 1.12), (-26, 80, 1.14), (-10, 72, 1.15), (10, 72, 1.15), (26, 80, 1.14), (44, 90, 1.12)):
            # Curved comma bangs swooping cleanly around forehead/brows without hiding eyes
            sgn = -1.0 if th < 0 else 1.0
            hb.add_clump([hb.pt(th * 0.5, 16.0, 1.05), hb.pt(th, 46.0, r2), hb.pt(th + sgn * 10, eb, 1.06)],
                         width=0.17, thick=0.042, rows=9)

    elif style == "messy_bowl":  # OG Daniel: soft rounded shaggy bowl cut
        hb.add_scalp_cap(side_beta=92.0, back_beta=136.0, front_beta=52.0)
        _crown_and_back(hb, n_back=14, len_back=134.0, lift=1.12, side_len=96.0, w=0.24)
        for th in (-48, -32, -16, 0, 16, 32, 48):
            hb.add_clump([hb.pt(th * 0.7, 14.0, 1.06), hb.pt(th, 48.0, 1.14), hb.pt(th + 4, 72.0, 1.10)],
                         width=0.17, thick=0.044, rows=8)

    elif style == "slick_back":  # Gun & Jake: sharp swept-back silhouette + loose front stray locks
        hb.add_scalp_cap(side_beta=84.0, back_beta=132.0, front_beta=44.0)
        # Swept back ridges from hairline over crown toward nape
        for th0 in (-42, -24, -8, 8, 24, 42):
            th_back = 180.0 - th0 * 0.7
            hb.add_clump([hb.pt(th0, 48.0, 1.04), hb.pt(th0 * 0.9, 22.0, 1.16, dy=0.05),
                          hb.pt(th_back, 38.0, 1.12), hb.pt(th_back, 118.0, 1.05)],
                         width=0.21, thick=0.055, rows=12, hint=np.array([0.0, 1.0, 0.2]))
        _crown_and_back(hb, n_back=12, len_back=128.0, lift=1.06, side_len=82.0, w=0.20)
        # Iconic stray foreground hair locks (Gun / Jake)
        strays = ((-14, 74), (16, 68)) if "gun" in name_prefix else ((-28, 82), (-8, 70))
        for th, eb in strays:
            hb.add_clump([hb.pt(th, 36.0, 1.10), hb.pt(th + 5, 58.0, 1.13), hb.pt(th + 9, eb, 1.07)],
                         width=0.08, thick=0.025, rows=7)

    elif style == "swept_blonde":  # Goo: messy swept blonde hair with asymmetrical front swoops
        hb.add_scalp_cap(side_beta=88.0, back_beta=134.0, front_beta=48.0)
        for th0 in (-44, -22, 0, 22, 44):
            th_b = 180.0 - th0 * 0.8
            hb.add_clump([hb.pt(th0, 46.0, 1.06), hb.pt(th0, 18.0, 1.17, dy=0.05), hb.pt(th_b, 55.0, 1.12), hb.pt(th_b, 125.0, 1.05)],
                         width=0.22, thick=0.052, rows=11, hint=np.array([0.0, 1.0, 0.15]))
        _crown_and_back(hb, n_back=12, len_back=130.0, lift=1.08, side_len=90.0, w=0.21)
        for th, eb, dth in ((-30, 82, 12), (-10, 74, 10), (24, 76, -8)):
            hb.add_clump([hb.pt(th, 34.0, 1.12), hb.pt(th + dth * 0.6, 56.0, 1.15), hb.pt(th + dth, eb, 1.09)],
                         width=0.11, thick=0.030, rows=8)

    elif style == "logan_pomp":  # Logan: heavy swept-back blonde undercut pompadour
        hb.add_scalp_cap(side_beta=82.0, back_beta=132.0, front_beta=44.0)
        for th0 in (-36, -18, 0, 18, 36):
            th_b = 180.0 - th0 * 0.6
            hb.add_clump([hb.pt(th0, 46.0, 1.08), hb.pt(th0 * 0.8, 16.0, 1.24, dy=0.08), hb.pt(th_b, 58.0, 1.12), hb.pt(th_b, 126.0, 1.05)],
                         width=0.23, thick=0.062, rows=11, hint=np.array([0.0, 1.0, 0.15]))
        _crown_and_back(hb, n_back=10, len_back=126.0, lift=1.05, side_len=80.0, w=0.20)

    elif style == "pink_curtain":  # James Lee: iconic Korean idol pink parted curtain hair
        hb.add_scalp_cap(side_beta=94.0, back_beta=138.0, front_beta=46.0)
        _crown_and_back(hb, n_back=14, len_back=136.0, lift=1.12, side_len=98.0, w=0.24)
        for sgn in (-1.0, 1.0):
            for k, (th1, eb, w) in enumerate(((12, 82, 0.18), (26, 92, 0.18), (44, 102, 0.17))):
                hb.add_clump([hb.pt(sgn * 4.0, 20.0, 1.08), hb.pt(sgn * (th1 + 6), 54.0, 1.15), hb.pt(sgn * (th1 + 14), eb, 1.09)],
                             width=w, thick=0.044, rows=10)

    elif style == "shaggy_brown":  # Johan: layered shaggy brown hair dropping asymmetrically over brow
        hb.add_scalp_cap(side_beta=96.0, back_beta=142.0, front_beta=54.0)
        _crown_and_back(hb, n_back=15, len_back=142.0, lift=1.12, side_len=104.0, w=0.23)
        for th, eb, r2 in ((-48, 96, 1.13), (-30, 88, 1.16), (-14, 84, 1.16), (4, 82, 1.15), (22, 80, 1.14), (42, 92, 1.12)):
            hb.add_clump([hb.pt(th * 0.4, 12.0, 1.06), hb.pt(th, 52.0, r2), hb.pt(th + 5, eb, 1.08)],
                         width=0.16, thick=0.042, rows=9)

    elif style == "pompadour_tall":  # Vasco: broad layered swept-up pompadour + sharp side temples
        hb.add_scalp_cap(side_beta=86.0, back_beta=136.0, front_beta=42.0)
        _crown_and_back(hb, n_back=12, len_back=134.0, lift=1.08, side_len=84.0, w=0.21)
        for th0 in (-38, -20, -4, 12, 28, 42):
            hb.add_clump([hb.pt(th0, 44.0, 1.08), hb.pt(th0 * 0.78, 16.0, 1.24, dy=0.12),
                          hb.pt(180 - th0 * 0.6, 34.0, 1.16, dy=0.05), hb.pt(180 - th0 * 0.6, 108.0, 1.06)],
                         width=0.22, thick=0.058, rows=11, hint=np.array([0.0, 1.0, 0.25]))

    elif style == "spiky_undercut":  # Zack: crisp brushed-up spiky Korean undercut (no wide side ears)
        hb.add_scalp_cap(side_beta=84.0, back_beta=130.0, front_beta=44.0)
        _crown_and_back(hb, n_back=12, len_back=128.0, lift=1.07, side_len=80.0, w=0.20)
        for th, be1, be2, rs in ((-36, 36, 62, 1.18), (-18, 28, 54, 1.24), (0, 22, 48, 1.26), (18, 28, 54, 1.24), (36, 36, 62, 1.18),
                                 (-24, 14, 34, 1.25), (24, 14, 34, 1.25), (-52, 24, 52, 1.16), (52, 24, 52, 1.16)):
            p0 = hb.pt(th, 16.0, 1.05)
            p1 = hb.pt(th, be1, rs * 0.96, dy=0.08)
            p2 = hb.pt(th * 0.95, be2, rs + 0.06, dy=0.10)
            hb.add_clump([p0, p1, p2], width=0.16, thick=0.044, rows=8, tip_pow=1.50)

    elif style == "tidy_part":  # Beom: neat student side-part clearing glasses cleanly
        hb.add_scalp_cap(side_beta=86.0, back_beta=132.0, front_beta=46.0)
        _crown_and_back(hb, n_back=12, len_back=130.0, lift=1.08, side_len=88.0, w=0.21)
        for th, eb in ((-38, 84), (-18, 72), (6, 68), (24, 72), (42, 84)):
            hb.add_clump([hb.pt(-14, 18.0, 1.05), hb.pt(th, 46.0, 1.12), hb.pt(th + 8, eb, 1.06)],
                         width=0.16, thick=0.038, rows=8)

    elif style == "long_soft_wavy":  # Mira: soft brown long hair cascading cleanly BEHIND shoulders (no sleeve clip!)
        hb.add_scalp_cap(side_beta=106.0, back_beta=146.0, front_beta=48.0)
        for th in np.linspace(100.0, 260.0, 13):
            p0 = hb.pt(th, 12.0, 1.06)
            p1 = hb.pt(th, 78.0, 1.14)
            p2 = hb.pt(th, 132.0, 1.15)
            p3 = np.array([p2[0] * 1.04, -1.05 * head_scale, max(0.54 * head_scale, p2[2] + 0.08 * head_scale)])
            hb.add_clump([p0, p1, p2, p3], width=0.25, thick=0.050, rows=12, hint=np.array([0.0, 0.25, 1.0]))
        for sgn in (-1.0, 1.0):
            hb.add_clump([hb.pt(sgn * 12, 22.0, 1.06), hb.pt(sgn * 34, 58.0, 1.12), hb.pt(sgn * 54, 102.0, 1.08)],
                         width=0.15, thick=0.036, rows=9)
            hb.add_clump([hb.pt(sgn * 54, 22.0, 1.06), hb.pt(sgn * 72, 68.0, 1.12), hb.pt(sgn * 84, 118.0, 1.08)],
                         width=0.19, thick=0.042, rows=9)
            hb.add_clump([hb.pt(sgn * 84, 18.0, 1.05), hb.pt(sgn * 94, 72.0, 1.12), hb.pt(sgn * 102, 124.0, 1.08)],
                         width=0.20, thick=0.044, rows=9)

    elif style == "high_ponytail":  # Soojin: sleek pulled-back crown + high arched ponytail behind head
        hb.add_scalp_cap(side_beta=88.0, back_beta=138.0, front_beta=46.0)
        _crown_and_back(hb, n_back=12, len_back=132.0, lift=1.06, side_len=88.0, w=0.20)
        for sgn in (-1.0, 1.0):
            hb.add_clump([hb.pt(sgn * 8, 22.0, 1.05), hb.pt(sgn * 28, 54.0, 1.10), hb.pt(sgn * 48, 86.0, 1.06)],
                         width=0.13, thick=0.032, rows=8)
        # High arched ponytail ribbons curving from upper back crown down behind shoulders
        for dx, dw in ((-0.12, 0.16), (0.0, 0.20), (0.12, 0.16)):
            p0 = np.array([dx * 0.4 * head_scale, 0.34 * head_scale, 0.62 * head_scale])
            p1 = np.array([dx * 0.9 * head_scale, 0.48 * head_scale, 0.92 * head_scale])
            p2 = np.array([dx * 1.2 * head_scale, -0.05 * head_scale, 1.02 * head_scale])
            p3 = np.array([dx * 1.0 * head_scale, -0.92 * head_scale, 0.78 * head_scale])
            hb.add_clump([p0, p1, p2, p3], width=dw, thick=0.052, rows=12, hint=np.array([0.0, 0.35, 1.0]))

    elif style == "hime_cut":  # Hyeji: blunt straight bangs + cheek-level hime sidelocks + sleek back
        hb.add_scalp_cap(side_beta=92.0, back_beta=140.0, front_beta=52.0)
        for th in np.linspace(110.0, 250.0, 11):
            p2 = hb.pt(th, 134.0, 1.13)
            p3 = np.array([p2[0] * 1.02, -0.96 * head_scale, max(0.56 * head_scale, p2[2] + 0.06 * head_scale)])
            hb.add_clump([hb.pt(th, 12.0, 1.06), hb.pt(th, 78.0, 1.12), p2, p3], width=0.23, thick=0.044, rows=11, hint=np.array([0.0, 0.2, 1.0]))
        for th in (-30, -14, 0, 14, 30):
            hb.add_clump([hb.pt(th * 0.8, 18.0, 1.06), hb.pt(th, 46.0, 1.12), hb.pt(th, 62.0, 1.09)], width=0.16, thick=0.036, rows=7)
        for sgn in (-1.0, 1.0):
            hb.add_clump([hb.pt(sgn * 56, 20.0, 1.06), hb.pt(sgn * 66, 72.0, 1.12),
                          np.array([sgn * 0.66 * head_scale, -0.45 * head_scale, -0.18 * head_scale])],
                         width=0.15, thick=0.040, rows=9)

    elif style in ("wavy_bob", "mature_bob"):  # Mae (blonde wavy bob) & Mrs Park (warm mature bob)
        hb.add_scalp_cap(side_beta=94.0, back_beta=142.0, front_beta=48.0)
        flip = 1.14 if style == "wavy_bob" else 1.08
        for th in np.linspace(-180.0, 180.0, 14, endpoint=False):
            if abs(th) < 52.0:
                continue
            eb = 126.0 if abs(th) > 95.0 else 110.0
            hb.add_clump([hb.pt(th, 10.0, 1.05), hb.pt(th, 72.0, 1.11), hb.pt(th, eb, flip)],
                         width=0.23, thick=0.046, rows=10)
        for sgn, th0 in ((-1.0, -4.0), (1.0, 12.0)):
            hb.add_clump([hb.pt(th0, 18.0, 1.06), hb.pt(sgn * 28, 54.0, 1.11), hb.pt(sgn * 46, 86.0, 1.07)],
                         width=0.17, thick=0.036, rows=8)
        hb.add_clump([hb.pt(0.0, 14.0, 1.06), hb.pt(14.0, 42.0, 1.10), hb.pt(32.0, 68.0, 1.06)],
                     width=0.15, thick=0.034, rows=7)

    else:
        hb.add_scalp_cap()
        _crown_and_back(hb)

    v, n, uv, f = _finalize_geom(hb.V, hb.UV, hb.F)
    cv, cn, cuv, cf = _finalize_geom(hb.CV, hb.CUV, hb.CF)

    return [
        {
            "id": 910100,
            "name": f"{name_prefix}_hair_manhwa",
            "part": "Head",
            "texture": tex_fn,
            "tint": [1.0, 1.0, 1.0],
            "roughness": 0.45,
            "specular": 0.55,
            "verts": np.round(v, 5).tolist(),
            "normals": np.round(n, 4).tolist(),
            "uvs": np.round(uv, 5).tolist(),
            "faces": f.tolist(),
        },
        {
            "id": 910101,
            "name": f"{name_prefix}_hair_scalp_core",
            "part": "Head",
            "texture": tex_fn,
            "tint": [1.0, 1.0, 1.0],
            "roughness": 0.88,
            "specular": 0.08,
            "verts": np.round(cv, 5).tolist(),
            "normals": np.round(cn, 4).tolist(),
            "uvs": np.round(cuv, 5).tolist(),
            "faces": cf.tolist(),
        },
    ]
