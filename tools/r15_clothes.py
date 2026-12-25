#!/usr/bin/env python3
"""Procedural low-poly 3D clothing shells and glasses for R15 Manhwa characters."""
import math
import numpy as np


def _hex_f(h):
    h = h.lstrip("#")
    return [round(int(h[i:i + 2], 16) / 255.0, 4) for i in (0, 2, 4)]


def _finalize_acc(name, part, tint_hex, verts, faces, uvs=None, roughness=0.72, acc_id=920001):
    V = np.asarray(verts, dtype=np.float64)
    F = np.asarray(faces, dtype=np.int64)
    N = np.zeros_like(V)
    v0, v1, v2 = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
    fn = np.cross(v1 - v0, v2 - v0)
    for k in range(3):
        np.add.at(N, F[:, k], fn)
    ln = np.linalg.norm(N, axis=1, keepdims=True)
    ln[ln < 1e-9] = 1.0
    N = N / ln
    if uvs is None:
        # Clean non-collapsed planar wrap UVs so EEVEE never sees zero-area UV derivatives
        u = 0.5 + 0.45 * np.arctan2(V[:, 0], -V[:, 2]) / math.pi
        ymin, ymax = float(V[:, 1].min()), float(V[:, 1].max())
        v = 0.05 + 0.90 * (V[:, 1] - ymin) / max(ymax - ymin, 1e-4)
        uvs = np.stack([u, v], axis=1)
    return {
        "id": acc_id,
        "name": name,
        "part": part,
        "texture": "",
        "tint": _hex_f(tint_hex),
        "roughness": roughness,
        "verts": np.round(V, 5).tolist(),
        "normals": np.round(N, 4).tolist(),
        "uvs": np.round(uvs, 5).tolist(),
        "faces": F.tolist(),
    }


def _part_radial_fn(part_verts, n_y=12, n_th=24):
    """Build smooth r(theta, y) lookup directly from reshaped part geometry so shells hug tightly without clipping."""
    V = np.asarray(part_verts, dtype=np.float64)
    ylo, yhi = float(V[:, 1].min()), float(V[:, 1].max())
    ys = np.linspace(ylo, yhi, n_y)
    ths = np.linspace(-math.pi, math.pi, n_th, endpoint=False)
    vang = np.arctan2(V[:, 0], -V[:, 2])  # 0 = front (-Z), +pi/2 = +X, +-pi = back (+Z)
    vrad = np.hypot(V[:, 0], V[:, 2])
    grid = np.zeros((n_y, n_th), dtype=np.float64)
    dy_band = (yhi - ylo) / max(n_y - 1, 1) * 1.15
    dth_band = 2.0 * math.pi / n_th * 1.35

    for iy, yv in enumerate(ys):
        ymask = np.abs(V[:, 1] - yv) <= dy_band
        if not np.any(ymask):
            ymask = np.ones(len(V), dtype=bool)
        for it, th in enumerate(ths):
            dth = np.abs((vang - th + math.pi) % (2 * math.pi) - math.pi)
            m = ymask & (dth <= dth_band)
            if np.any(m):
                grid[iy, it] = float(vrad[m].max())
            else:
                m2 = ymask
                grid[iy, it] = float(np.percentile(vrad[m2], 80)) if np.any(m2) else 0.35

    # Smooth along theta and y slightly to avoid sharp radial kinks
    pad_g = np.concatenate([grid[:, -1:], grid, grid[:, :1]], axis=1)
    grid = 0.25 * pad_g[:, :-2] + 0.50 * pad_g[:, 1:-1] + 0.25 * pad_g[:, 2:]

    def sample(y_val, theta_rad):
        ty = np.clip((y_val - ylo) / max(yhi - ylo, 1e-6) * (n_y - 1), 0.0, n_y - 1.0001)
        iy0 = int(math.floor(ty))
        fy = ty - iy0
        iy1 = min(iy0 + 1, n_y - 1)
        ang = (theta_rad + math.pi) % (2 * math.pi) - math.pi
        fth = (ang + math.pi) / (2 * math.pi) * n_th
        it0 = int(math.floor(fth)) % n_th
        it1 = (it0 + 1) % n_th
        ft = fth - math.floor(fth)
        r0 = grid[iy0, it0] * (1 - ft) + grid[iy0, it1] * ft
        r1 = grid[iy1, it0] * (1 - ft) + grid[iy1, it1] * ft
        return r0 * (1 - fy) + r1 * fy

    return sample, ylo, yhi


def _add_extruded_tube_strip(V, F, rings_outer, rings_inner, closed_loop=False):
    """Stitch an outer grid + inner grid into a manifold watertight shell."""
    n_y = len(rings_outer)
    n_t = len(rings_outer[0])
    o_base = len(V)
    for r in rings_outer:
        V.extend(r)
    i_base = len(V)
    for r in rings_inner:
        V.extend(r)

    def idx_o(y, k):
        return o_base + y * n_t + (k % n_t)

    def idx_i(y, k):
        return i_base + y * n_t + (k % n_t)

    kend = n_t if closed_loop else (n_t - 1)
    # Outer surface (outward winding)
    for y in range(n_y - 1):
        for k in range(kend):
            a, b = idx_o(y, k), idx_o(y, k + 1)
            c, d = idx_o(y + 1, k), idx_o(y + 1, k + 1)
            F.append([a, b, d]); F.append([a, d, c])
    # Inner surface (inward winding)
    for y in range(n_y - 1):
        for k in range(kend):
            a, b = idx_i(y, k), idx_i(y, k + 1)
            c, d = idx_i(y + 1, k), idx_i(y + 1, k + 1)
            F.append([a, d, b]); F.append([a, c, d])
    # Top & bottom rims
    for k in range(kend):
        # Bottom rim (y=0)
        F.append([idx_o(0, k), idx_i(0, k + 1), idx_o(0, k + 1)])
        F.append([idx_o(0, k), idx_i(0, k), idx_i(0, k + 1)])
        # Top rim (y=n_y-1)
        yn = n_y - 1
        F.append([idx_o(yn, k), idx_o(yn, k + 1), idx_i(yn, k + 1)])
        F.append([idx_o(yn, k), idx_i(yn, k + 1), idx_i(yn, k)])
    # Front/back vertical edge caps when open
    if not closed_loop:
        for y in range(n_y - 1):
            F.append([idx_o(y, 0), idx_o(y + 1, 0), idx_i(y + 1, 0)])
            F.append([idx_o(y, 0), idx_i(y + 1, 0), idx_i(y, 0)])
            kt = n_t - 1
            F.append([idx_o(y, kt), idx_i(y + 1, kt), idx_o(y + 1, kt)])
            F.append([idx_o(y, kt), idx_i(y, kt), idx_i(y + 1, kt)])


def _build_jacket_torso(parts, spec, base_id):
    """Build 3D blazer/jacket/cardigan shell on UpperTorso (+ lapels + lower waist hem)."""
    accs = []
    ut = parts["UpperTorso"]
    lt = parts["LowerTorso"]
    r_ut, ylo, yhi = _part_radial_fn(ut["verts"])
    r_lt, lylo, lyhi = _part_radial_fn(lt["verts"])

    style = spec.get("top_style", "blazer")
    j_col = spec.get("jacket_color", "#1D2029")
    lapel_col = spec.get("lapel_color", j_col)
    has_collar = spec.get("collar", True)
    thick = 0.026 if style in ("blazer", "bomber", "cardigan") else 0.022

    # Open front arc from +theta_open around the back (+pi / -pi) to -theta_open
    n_y = 8
    n_t = 17
    # Extend top higher so jacket closes up to the neck, eliminating the hollow collar gap
    y_top = ylo + (yhi - ylo) * 1.0   # full UpperTorso height (was 0.84)
    ys = np.linspace(ylo - 0.03, y_top, n_y)
    ro, ri = [], []
    for iy, yv in enumerate(ys):
        ty = iy / (n_y - 1)
        if style == "blazer":
            # Tighter collar fit: reduce open angle at neck (ty=1.0) to prevent gap showing background
            # was: 12.0 + 18.0 * (ty ** 1.4) -> max 30° at neck
            # now: 6.0 + 10.0 * (ty ** 1.4) -> max 16° at neck
            open_deg = 6.0 + 10.0 * (ty ** 1.4)
        elif style == "bomber":
            open_deg = 18.0 + 8.0 * ty
        else:
            open_deg = 22.0 + 12.0 * ty
        thetas = np.linspace(math.radians(open_deg), 2.0 * math.pi - math.radians(open_deg), n_t)
        ring_o, ring_i = [], []
        for th in thetas:
            r_base = r_ut(yv, th) + 0.014
            # INCREASE shoulder clearance to prevent arm clipping into sleeve
            if ty > 0.72:
                r_base += 0.022 * ((ty - 0.72) / 0.28)
            # Taper the top ring inward toward the neck so the shoulder doesn't float open
            if ty > 0.88:
                pinch = 1.0 - 0.30 * ((ty - 0.88) / 0.12)  # squeeze to 70% at neck
                r_base *= pinch
            ring_o.append([math.sin(th) * (r_base + thick), yv, -math.cos(th) * (r_base + thick)])
            ring_i.append([math.sin(th) * (r_base - 0.008), yv, -math.cos(th) * (r_base - 0.008)])
        ro.append(ring_o)
        ri.append(ring_i)

    V, F = [], []
    _add_extruded_tube_strip(V, F, ro, ri, closed_loop=False)
    accs.append(_finalize_acc(f"{base_id}_jacket_ut", "UpperTorso", j_col, V, F, roughness=0.72, acc_id=920101))

    # Notched 3D lapels for blazers / open jackets / cardigans
    if style in ("blazer", "open_jacket", "cardigan"):
        LV, LF = [], []
        l_ys = np.linspace(ylo + (yhi - ylo) * 0.34, ylo + (yhi - ylo) * 0.85, 5)
        for side in (-1.0, 1.0):
            r_out, r_in = [], []
            for i, yv in enumerate(l_ys):
                tf = i / 4.0
                th_inner = side * math.radians(12.0 + 16.0 * (tf ** 1.2))
                w_lapel = 0.09 + 0.06 * math.sin(math.pi * tf * 0.85)
                th_outer = th_inner + side * math.radians(w_lapel * 90.0)
                if side > 0:
                    t_pair = [th_inner, th_outer]
                else:
                    t_pair = [th_outer, th_inner]
                row_o, row_i = [], []
                for th in t_pair:
                    rb = r_ut(yv, th) + thick + 0.030
                    row_o.append([math.sin(th) * (rb + 0.014), yv, -math.cos(th) * (rb + 0.014)])
                    row_i.append([math.sin(th) * (rb - 0.008), yv, -math.cos(th) * (rb - 0.008)])
                r_out.append(row_o); r_in.append(row_i)
            _add_extruded_tube_strip(LV, LF, r_out, r_in, closed_loop=False)
        accs.append(_finalize_acc(f"{base_id}_lapels", "UpperTorso", lapel_col, LV, LF, roughness=0.68, acc_id=920102))

    # LowerTorso slim coat hem flap (hugs straight hip cleanly without horizontal flare)
    if style in ("blazer", "open_jacket", "cardigan"):
        HV, HF = [], []
        hy0 = lyhi - (lyhi - lylo) * 0.58
        hys = np.linspace(hy0, lyhi + 0.04, 4)
        hro, hri = [], []
        for i, yv in enumerate(hys):
            ty = i / 3.0
            open_deg = 16.0 - 4.0 * ty if style == "blazer" else 24.0
            thetas = np.linspace(math.radians(open_deg), 2.0 * math.pi - math.radians(open_deg), 15)
            row_o, row_i = [], []
            for th in thetas:
                rb = r_lt(yv, th) + 0.014
                row_o.append([math.sin(th) * (rb + 0.018), yv, -math.cos(th) * (rb + 0.018)])
                row_i.append([math.sin(th) * (rb - 0.006), yv, -math.cos(th) * (rb - 0.006)])
            hro.append(row_o); hri.append(row_i)
        _add_extruded_tube_strip(HV, HF, hro, hri, closed_loop=False)
        accs.append(_finalize_acc(f"{base_id}_jacket_lt", "LowerTorso", j_col, HV, HF, roughness=0.72, acc_id=920103))

    # Skip wrist cuff cylinder rings so wrists taper cleanly with painted shirt cuffs
    return accs


def _build_collar_and_tie(parts, spec, base_id):
    """3D folded shirt collar + tie/bow or turtleneck ring on UpperTorso."""
    accs = []
    ut = parts["UpperTorso"]
    r_ut, ylo, yhi = _part_radial_fn(ut["verts"])
    c_col = spec.get("collar_color", "#F4F4F0")

    if spec.get("turtleneck"):
        TV, TF = [], []
        thetas = np.linspace(-math.pi, math.pi, 18, endpoint=False)
        tys = np.linspace(ylo + (yhi - ylo) * 0.82, yhi + 0.06, 4)
        ro, ri = [], []
        for yv in tys:
            row_o, row_i = [], []
            for th in thetas:
                rb = r_ut(yv, th) + 0.032
                row_o.append([math.sin(th) * rb, yv, -math.cos(th) * rb])
                row_i.append([math.sin(th) * (rb - 0.024), yv, -math.cos(th) * (rb - 0.024)])
            ro.append(row_o); ri.append(row_i)
        _add_extruded_tube_strip(TV, TF, ro, ri, closed_loop=True)
        accs.append(_finalize_acc(f"{base_id}_turtleneck", "UpperTorso", spec.get("shirt_color", "#1B1C22"),
                                  TV, TF, roughness=0.80, acc_id=920201))
        return accs

    # Clean 3D neck-band collar strictly on upper neck above jacket shoulders (zero chest Z-fighting)
    if spec.get("collar", True):
        CV, CF = [], []
        cys = np.linspace(ylo + (yhi - ylo) * 0.88, ylo + (yhi - ylo) * 0.98, 3)
        ro, ri = [], []
        for i, yv in enumerate(cys):
            open_deg = 20.0 - 6.0 * (i / 2.0)
            thetas = np.linspace(math.radians(open_deg), 2.0 * math.pi - math.radians(open_deg), 15)
            row_o, row_i = [], []
            for th in thetas:
                rb = r_ut(yv, th) + 0.015 + (0.008 if i == 0 else 0.002)
                row_o.append([math.sin(th) * rb, yv, -math.cos(th) * rb])
                row_i.append([math.sin(th) * max(0.08, rb - 0.014), yv, -math.cos(th) * max(0.08, rb - 0.014)])
            ro.append(row_o); ri.append(row_i)
        _add_extruded_tube_strip(CV, CF, ro, ri, closed_loop=False)
        accs.append(_finalize_acc(f"{base_id}_collar", "UpperTorso", c_col, CV, CF, roughness=0.65, acc_id=920202))

    # 3D Tie or Bow resting cleanly proud of front chest (-Z)
    neckwear = spec.get("neckwear")  # "tie" | "bow" | None
    n_col = spec.get("neckwear_color", "#16171C")
    if neckwear == "tie":
        y_top = ylo + (yhi - ylo) * 0.79
        y_bot = ylo + (yhi - ylo) * 0.22
        ys_t = np.linspace(y_bot, y_top, 6)
        ro, ri = [], []
        for i, yv in enumerate(ys_t):
            tf = i / 5.0
            hw = 0.014 if i == 0 else (0.068 - 0.022 * tf)
            rb = r_ut(yv, 0.0) + 0.018
            zf = -(rb + 0.020)
            zb = -(rb - 0.004)
            ro.append([[-hw, yv, zf], [hw, yv, zf]])
            ri.append([[-hw, yv, zb], [hw, yv, zb]])
        TV, TF = [], []
        _add_extruded_tube_strip(TV, TF, ro, ri, closed_loop=False)
        accs.append(_finalize_acc(f"{base_id}_tie3d", "UpperTorso", n_col, TV, TF, roughness=0.58, acc_id=920203))
    elif neckwear == "bow":
        y_c = ylo + (yhi - ylo) * 0.73
        rb = r_ut(y_c, 0.0) + 0.022
        zf = -(rb + 0.028)
        zb = -(rb - 0.004)
        BV, BF = [], []
        for wing_x0, wing_x1, h0, h1 in ((-0.16, -0.02, 0.08, 0.03), (0.02, 0.16, 0.03, 0.08), (-0.035, 0.035, 0.035, 0.035)):
            ro = [[[wing_x0, y_c - h0, zf], [wing_x1, y_c - h1, zf]],
                  [[wing_x0, y_c + h0, zf], [wing_x1, y_c + h1, zf]]]
            ri = [[[wing_x0, y_c - h0, zb], [wing_x1, y_c - h1, zb]],
                  [[wing_x0, y_c + h0, zb], [wing_x1, y_c + h1, zb]]]
            _add_extruded_tube_strip(BV, BF, ro, ri, closed_loop=False)
        accs.append(_finalize_acc(f"{base_id}_bow3d", "UpperTorso", n_col, BV, BF, roughness=0.60, acc_id=920204))
    return accs


def _build_pleated_skirt(parts, spec, base_id):
    """Flared pleated 3D skirt shell parented to LowerTorso with generous hip clearance (zero thigh poke)."""
    lt = parts["LowerTorso"]
    r_lt, ylo, yhi = _part_radial_fn(lt["verts"])
    s_col = spec.get("skirt_color", "#1D2847")

    n_y = 5
    n_t = 32
    y_top = yhi + 0.04
    y_bot = ylo - 0.54
    ys = np.linspace(y_bot, y_top, n_y)
    thetas = np.linspace(-math.pi, math.pi, n_t, endpoint=False)
    ro, ri = [], []
    for iy, yv in enumerate(ys):
        down = 1.0 - iy / (n_y - 1)
        row_o, row_i = [], []
        for k, th in enumerate(thetas):
            # Clear maximum thigh/hip radius at this theta across LowerTorso height + generous padding
            r_hip = max(r_lt(yhi * 0.65, th), r_lt(0.0, th), r_lt(ylo * 0.6, th)) + 0.085
            pleat = 0.024 * (down ** 0.7) * (1.0 if k % 2 == 0 else 0.0)
            flare = r_hip * (1.06 + 0.34 * (down ** 0.9)) + pleat
            row_o.append([math.sin(th) * flare, yv, -math.cos(th) * flare])
            row_i.append([math.sin(th) * max(0.2, flare - 0.022), yv, -math.cos(th) * max(0.2, flare - 0.022)])
        ro.append(row_o); ri.append(row_i)
    V, F = [], []
    _add_extruded_tube_strip(V, F, ro, ri, closed_loop=True)
    return [_finalize_acc(f"{base_id}_skirt3d", "LowerTorso", s_col, V, F, roughness=0.76, acc_id=920301)]


def _build_shoes_3d(parts, spec, base_id):
    """Tight sculpted sole welt on both feet without dipping below y_min or protruding like saucers."""
    accs = []
    sole_col = spec.get("sole_color", "#EAE8E2")
    for idx, side in enumerate(("Left", "Right")):
        fn = side + "Foot"
        r_f, ylo, yhi = _part_radial_fn(parts[fn]["verts"], n_y=6, n_th=16)
        ys = np.linspace(ylo + 0.004, ylo + (yhi - ylo) * 0.24, 3)
        thetas = np.linspace(-math.pi, math.pi, 16, endpoint=False)
        ro, ri = [], []
        for yv in ys:
            row_o, row_i = [], []
            for th in thetas:
                rb = r_f(yv, th) + 0.006
                row_o.append([math.sin(th) * rb, yv, -math.cos(th) * rb])
                row_i.append([math.sin(th) * (rb - 0.014), yv, -math.cos(th) * (rb - 0.014)])
            ro.append(row_o); ri.append(row_i)
        V, F = [], []
        _add_extruded_tube_strip(V, F, ro, ri, closed_loop=True)
        accs.append(_finalize_acc(f"{base_id}_shoe_welt_{side}", fn, sole_col, V, F, roughness=0.55, acc_id=920401 + idx))
    return accs


def _build_glasses(parts, style, base_id, head_scale=1.0):
    """Slim 3D glasses seated cleanly in front of the eyes on Head."""
    accs = []
    hv = np.asarray(parts["Head"]["verts"], dtype=np.float64)
    z_front = float(hv[:, 2].min()) - 0.045 * head_scale
    eye_y = 0.085 * head_scale
    eye_dx = 0.225 * head_scale
    rx = (0.145 if style == "tinted_gold" else 0.130) * head_scale
    ry = (0.120 if style == "tinted_gold" else 0.125) * head_scale
    frame_col = "#D4AF37" if style == "tinted_gold" else "#1D1F26"
    wire_r = 0.015 * head_scale

    V, F = [], []
    n_seg = 16
    for sx in (-1.0, 1.0):
        cx = sx * eye_dx
        ro, ri = [], []
        for r_off, z_off in ((0.0, 0.0), (0.0, 0.018 * head_scale)):
            pass
        # Thin circular tube strip around eye center
        ring_a, ring_b = [], []
        for k in range(n_seg):
            a = 2.0 * math.pi * k / n_seg
            ca, sa = math.cos(a), math.sin(a)
            ring_a.append([cx + ca * (rx + wire_r), eye_y + sa * (ry + wire_r), z_front - 0.008])
            ring_b.append([cx + ca * (rx - wire_r), eye_y + sa * (ry - wire_r), z_front - 0.008])
        ro = [ring_a, [[p[0], p[1], z_front + 0.014] for p in ring_a]]
        ri = [ring_b, [[p[0], p[1], z_front + 0.014] for p in ring_b]]
        _add_extruded_tube_strip(V, F, ro, ri, closed_loop=True)

        # Side temple arm along head side
        tx = sx * (float(np.abs(hv[:, 0]).max()) + 0.025 * head_scale)
        ro_t = [[[cx + sx * rx, eye_y - wire_r, z_front], [tx, eye_y - wire_r, 0.12 * head_scale]],
                [[cx + sx * rx, eye_y + wire_r, z_front], [tx, eye_y + wire_r, 0.12 * head_scale]]]
        ri_t = [[[cx + sx * rx, eye_y - wire_r, z_front + 0.016], [tx - sx * 0.014, eye_y - wire_r, 0.12 * head_scale]],
                [[cx + sx * rx, eye_y + wire_r, z_front + 0.016], [tx - sx * 0.014, eye_y + wire_r, 0.12 * head_scale]]]
        _add_extruded_tube_strip(V, F, ro_t, ri_t, closed_loop=False)

    # Nose bridge bar
    bx0, bx1 = -eye_dx + rx - 0.01, eye_dx - rx + 0.01
    ro_b = [[[bx0, eye_y - wire_r * 0.8, z_front - 0.005], [bx1, eye_y - wire_r * 0.8, z_front - 0.005]],
            [[bx0, eye_y + wire_r * 0.8, z_front - 0.005], [bx1, eye_y + wire_r * 0.8, z_front - 0.005]]]
    ri_b = [[[bx0, eye_y - wire_r * 0.8, z_front + 0.012], [bx1, eye_y - wire_r * 0.8, z_front + 0.012]],
            [[bx0, eye_y + wire_r * 0.8, z_front + 0.012], [bx1, eye_y + wire_r * 0.8, z_front + 0.012]]]
    _add_extruded_tube_strip(V, F, ro_b, ri_b, closed_loop=False)

    # Note: name MUST contain 'glasses' so rbx_import does not displace vertices
    accs.append(_finalize_acc(f"{base_id}_glasses_frame", "Head", frame_col, V, F, roughness=0.28, acc_id=920501))

    if style == "tinted_gold":
        LV, LF = [], []
        for sx in (-1.0, 1.0):
            cx = sx * eye_dx
            center_i = len(LV)
            LV.append([cx, eye_y, z_front + 0.002])
            for k in range(n_seg):
                a = 2.0 * math.pi * k / n_seg
                LV.append([cx + math.cos(a) * (rx - wire_r * 0.5), eye_y + math.sin(a) * (ry - wire_r * 0.5), z_front + 0.002])
            for k in range(n_seg):
                LF.append([center_i, center_i + 1 + k, center_i + 1 + ((k + 1) % n_seg)])
        accs.append(_finalize_acc(f"{base_id}_glasses_tinted_lens", "Head", "#EAB308", LV, LF, roughness=0.18, acc_id=920502))
    return accs


def _box_into(V, F, cx, cy, cz, sx, sy, sz):
    """Append an axis-aligned box (8 verts / 12 tris) with outward faces."""
    b = len(V)
    for dx, dy, dz in ((-1,-1,-1),(1,-1,-1),(1,1,-1),(-1,1,-1),(-1,-1,1),(1,-1,1),(1,1,1),(-1,1,1)):
        V.append([cx + dx * sx / 2.0, cy + dy * sy / 2.0, cz + dz * sz / 2.0])
    for quad in ((0,1,2,3),(5,4,7,6),(4,0,3,7),(1,5,6,2),(3,2,6,7),(4,5,1,0)):
        F.append([b + quad[0], b + quad[1], b + quad[2]])
        F.append([b + quad[0], b + quad[2], b + quad[3]])


def _build_headphones(parts, spec, base_id):
    """Headphones resting around the neck: loose band ring on UpperTorso + two ear cups at the sides."""
    accs = []
    ut = parts["UpperTorso"]
    r_ut, ylo, yhi = _part_radial_fn(ut["verts"])
    y0 = ylo + (yhi - ylo) * 0.86
    y1 = ylo + (yhi - ylo) * 0.99
    thetas = np.linspace(-math.pi, math.pi, 20, endpoint=False)
    ro, ri = [], []
    for yv in (y1, y0):
        row_o, row_i = [], []
        for th in thetas:
            rb = r_ut(yv, th) + 0.085
            row_o.append([math.sin(th) * rb, yv, -math.cos(th) * rb])
            row_i.append([math.sin(th) * max(0.08, rb - 0.035), yv, -math.cos(th) * max(0.08, rb - 0.035)])
        ro.append(row_o); ri.append(row_i)
    V, F = [], []
    _add_extruded_tube_strip(V, F, ro, ri, closed_loop=True)
    accs.append(_finalize_acc(f"{base_id}_headphones_band", "UpperTorso", "#23242A", V, F, roughness=0.55, acc_id=920601))
    # Ear cups hanging at both sides of the neck
    r_side = float(r_ut((y0 + y1) / 2.0, math.pi / 2.0)) + 0.10
    CV, CF = [], []
    for sx in (-1.0, 1.0):
        _box_into(CV, CF, sx * r_side, (y0 + y1) / 2.0 - 0.04, 0.0, 0.10, 0.26, 0.32)
    accs.append(_finalize_acc(f"{base_id}_headphones_cups", "UpperTorso", "#34363F", CV, CF, roughness=0.5, acc_id=920602))
    return accs


def build_garments(parts, spec, base_id, head_scale=1.0):
    """Build all 3D garment shells and glasses specified in `spec`."""
    accs = []
    if not spec:
        return accs
    if spec.get("top_style") in ("blazer", "open_jacket", "bomber", "cardigan"):
        accs.extend(_build_jacket_torso(parts, spec, base_id))
    if spec.get("collar", True) or spec.get("turtleneck") or spec.get("neckwear"):
        accs.extend(_build_collar_and_tie(parts, spec, base_id))
    if spec.get("skirt"):
        accs.extend(_build_pleated_skirt(parts, spec, base_id))
    if spec.get("glasses"):
        accs.extend(_build_glasses(parts, spec["glasses"], base_id, head_scale=head_scale))
    if spec.get("headphones"):
        accs.extend(_build_headphones(parts, spec, base_id))
    return accs
