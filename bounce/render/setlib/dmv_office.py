"""dmv_office: beige government waiting room (saved set; metadata in dmv_office.json).

Long service counter along the back wall with a red LED number board, rows of plastic
waiting chairs facing it, a Wi-Fi router on a wall shelf, fire extinguisher by the side
wall, posters and buzzing ceiling panels. Indoor: walls/ceiling are cutaways.
Built for Huss Huss Town "The Door With No House" (the room inside the floating door).
"""
import math

import proplib
import sets as S
import sets_school as K
from sets import Batch, mat, emit_mat, plane, cutaway, _noise_mat


def _lib(name, x, y, yaw=0.0, scale=1.0):
    r = proplib.build(name)
    r.location = (x, y, 0.0)
    r.rotation_euler = (0, 0, math.radians(yaw))
    r.scale = (scale, scale, scale)
    return r


def build(rng, lk):
    X0, X1, Y0, Y1, H = -18.0, 18.0, -12.0, 12.0, 11.0
    try:
        floor = _noise_mat("dmv_floor", "#cfc4ae", "#bdb09a", scale=8.0, rough=0.5, bump=0.05)
    except Exception:
        floor = mat("dmv_floor", "#c9bda6", 0.5)
    plane("dmv_floor", X0 - 30, Y0 - 30, X1 + 30, Y1 + 30, 0.0, floor)
    wall, low = mat("dmv_wall", "#e3ddcb", 0.85), mat("dmv_low", "#a99f83", 0.7)
    trim = mat("dmv_trim", "#f5f1e6", 0.5)
    led = emit_mat("dmv_led", "#ff2a2a", 2.4)
    panel = emit_mat("dmv_panel", "#f5fbff", 1.8)

    def wall_group(name, center, size, p, n, extra=None):
        B = Batch(name)
        cx, cy = center
        B.box((cx, cy, 1.8), (size[0], size[1], 3.6), low)
        B.box((cx, cy, 3.6 + (H - 3.6) / 2), (size[0], size[1], H - 3.6), wall)
        if extra:
            extra(B)
        cutaway(B.build(), p, n)

    def back(B):
        # LED number board centre-back
        B.box((0.0, Y0 + 0.35, 7.4), (8.0, 0.25, 1.9), mat("dmv_board", "#14181f", 0.4))
        for i in range(5):
            B.box((-1.6 + i * 0.8, Y0 + 0.5, 7.4), (0.5, 0.06, 0.95), led)
        # window with blinds, screen-left
        B.box((-11.0, Y0 + 0.3, 6.4), (6.0, 0.2, 4.4), trim)
        B.box((-11.0, Y0 + 0.42, 6.4), (5.4, 0.1, 3.8), emit_mat("dmv_sky", "#cfeaff", 1.2))
        for i in range(6):
            B.box((-11.0, Y0 + 0.5, 4.9 + i * 0.6), (5.4, 0.06, 0.28), trim)
        # posters right
        for (x, c) in ((8.5, "#bfdbfe"), (11.5, "#fde68a"), (14.5, "#fecaca")):
            B.box((x, Y0 + 0.35, 6.8), (2.4, 0.12, 3.2), mat("dmv_poster_" + c[1:], c, 0.6))
        # router shelf (router prop placed in build body below)
        B.box((9.0, Y0 + 0.7, 4.15), (3.2, 0.9, 0.15), mat("dmv_shelf", "#8a7a5c", 0.6))

    def front(B):
        for (x, c) in ((-10.0, "#bfdbfe"), (-4.0, "#fde68a"), (3.0, "#fecaca"), (9.5, "#bbf7d0")):
            B.box((x, Y1 - 0.35, 6.6), (3.4, 0.12, 4.2), mat("dmv_fposter_" + c[1:], c, 0.6))

    wall_group("dmv_back", (0, Y0 - 0.25), (X1 - X0, 0.5), (0, Y0, 0), (0, 1, 0), back)
    wall_group("dmv_front", (0, Y1 + 0.25), (X1 - X0, 0.5), (0, Y1, 0), (0, -1, 0), front)
    wall_group("dmv_left", (X0 - 0.25, (Y0 + Y1) / 2), (0.5, Y1 - Y0), (X0, 0, 0), (1, 0, 0))
    wall_group("dmv_right", (X1 + 0.25, (Y0 + Y1) / 2), (0.5, Y1 - Y0), (X1, 0, 0), (-1, 0, 0))

    # service counter along the back (front face y=-8.3, top z=3.4) + ticket dispenser
    C = Batch("dmv_counter")
    C.box((0.0, -9.2, 1.6), (20.0, 1.8, 3.2), mat("dmv_counter", "#b8ab8d", 0.55))
    C.box((0.0, -9.2, 3.3), (20.6, 2.1, 0.2), mat("dmv_ctop", "#e8e2d2", 0.35))
    C.box((0.0, -8.25, 2.7), (12.0, 0.08, 0.5), emit_mat("dmv_strip", "#fde68a", 0.9))
    C.box((-6.0, -9.2, 4.0), (1.4, 1.0, 1.2), mat("dmv_dispenser", "#374151", 0.4))
    C.box((-6.0, -8.65, 4.1), (0.9, 0.08, 0.7), mat("dmv_dslot", "#f8fafc", 0.5))
    C.build()

    # rows of plastic waiting chairs facing the counter (yaw 180)
    for cx in (-6.0, -2.0, 2.0, 6.0):
        _lib("plastic_chair", cx, -2.0, yaw=180)
        _lib("plastic_chair", cx, 1.5, yaw=180)
    _lib("extinguisher", -15.0, -4.0, 0)

    # Wi-Fi router on the back-wall shelf
    r = proplib.build("router")
    r.location = (9.0, -11.2, 4.3)

    C2 = Batch("dmv_ceiling")
    C2.box((0, 0, H + 0.2), (X1 - X0 + 60, Y1 - Y0 + 60, 0.4), mat("dmv_ceiling", "#e6eef0", 0.8))
    C2.box((-6.0, -3.0, H - 0.15), (7.0, 2.2, 0.2), panel)
    C2.box((6.0, 3.0, H - 0.15), (7.0, 2.2, 0.2), panel)
    cutaway(C2.build(shadows=False), (0, 0, H), (0, 0, -1))
    K.area_light((0, -2.0, H - 0.4), (8.0, 8.0), 650.0, "#f4fbff", shadow=True, square=True)
    S.point((0, 4.0, 7.0), "#ffffff", 120.0, 1.0)
