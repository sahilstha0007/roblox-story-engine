"""dining_room: Thanksgiving dining room + kitchen counter (saved set; metadata in dining_room.json).

Long dinner table behind the actors (y -5), kitchen counter on screen-right, autumn windows, pumpkins, garland.
Indoor: every wall and the ceiling are cutaways.
"""
import math

import sets as S
import sets_school as K
from sets import Batch, mat, emit_mat, _noise_mat, plane, cutaway


def build(rng, lk):
    X0, X1, Y0, Y1, H = -18.0, 18.0, -13.0, 11.0, 11.0
    planks = _noise_mat("dr_planks", "#a8683a", "#96592f", scale=6.0, rough=0.5, bump=0.1, detail=2)
    plane("dr_floor", X0 - 30, Y0 - 30, X1 + 30, Y1 + 30, 0.0, planks)
    wall, wain = mat("dr_wall", "#f3d9a4", 0.8), mat("dr_wain", "#8c3b2a", 0.6)
    trim = mat("trim", "#fff8ec", 0.5)
    sky = emit_mat("dr_window", "#ffd9a0", 1.6)
    leaves = [mat("leaf%d" % i, c, 0.7) for i, c in enumerate(("#e2711d", "#c0392b", "#f4b400", "#a0522d"))]

    def wall_group(name, center, size, p, n, extra=None):
        B = Batch(name)
        cx, cy = center
        B.box((cx, cy, 2.0), (size[0], size[1], 4.0), wain)
        B.box((cx, cy, 4.0 + (H - 4.0) / 2), (size[0], size[1], H - 4.0), wall)
        if extra:
            extra(B)
        cutaway(B.build(), p, n)

    def back(B):                                    # windows with autumn light, garland, pictures
        for x in (-11.0, 0.0, 11.0):
            B.box((x, Y0 + 0.3, 6.0), (5.4, 0.2, 4.8), trim)
            B.box((x, Y0 + 0.42, 6.0), (4.8, 0.1, 4.2), sky)
            B.box((x, Y0 + 0.5, 6.0), (0.2, 0.1, 4.2), trim)
        for k in range(40):                         # leaf garland along the top
            x = X0 + 1 + k * (X1 - X0 - 2) / 39
            B.box((x, Y0 + 0.4, 9.6 + 0.3 * math.sin(k * 0.8)), (0.7, 0.2, 0.5), leaves[k % 4])

    def right(B):                                   # kitchen counter + cabinets on x = +X1
        B.box((X1 - 1.5, 3.0, 1.7), (3.0, 12.0, 3.4), mat("cabinet", "#6b8f71", 0.6))
        B.box((X1 - 1.5, 3.0, 3.5), (3.2, 12.2, 0.3), mat("counter_top", "#efe7da", 0.3))
        B.box((X1 - 0.6, 3.0, 7.6), (1.2, 12.0, 3.0), mat("cabinet", "#6b8f71", 0.6))
        B.box((X1 - 1.2, -1.0, 3.9), (1.0, 1.6, 0.5), mat("cutboard", "#c58a50", 0.6))

    wall_group("dr_back", (0, Y0 - 0.25), (X1 - X0, 0.5), (0, Y0, 0), (0, 1, 0), back)
    wall_group("dr_front", (0, Y1 + 0.25), (X1 - X0, 0.5), (0, Y1, 0), (0, -1, 0))
    wall_group("dr_left", (X0 - 0.25, (Y0 + Y1) / 2), (0.5, Y1 - Y0), (X0, 0, 0), (1, 0, 0))
    wall_group("dr_right", (X1 + 0.25, (Y0 + Y1) / 2), (0.5, Y1 - Y0), (X1 - 3.2, 0, 0), (-1, 0, 0), right)
    # dinner table along x behind the actors
    T = Batch("table")
    wood = mat("table_wood", "#6e3b1f", 0.5)
    T.box((0, -6.0, 2.8), (20.0, 5.0, 0.4), wood)
    for x in (-9.3, 9.3):
        for y in (-8.0, -4.0):
            T.box((x, y, 1.3), (0.5, 0.5, 2.6), wood)
    T.box((0, -6.0, 3.02), (20.4, 5.4, 0.06), mat("tablecloth", "#e98a2e", 0.8))
    T.box((0, -6.0, 3.06), (20.6, 1.4, 0.04), mat("runner", "#7a2e1d", 0.8))
    plate, gold = mat("plate", "#fbfbf8", 0.3), mat("gold", "#d4a017", 0.3)
    for x in range(-8, 9, 4):
        for y in (-7.8, -4.2):
            T.cone((x, y, 3.06), 0.75, 0.75, 0.06, plate, sides=16)
    ham, glaze = mat("ham", "#c9625a", 0.5), mat("ham_glaze", "#a8452e", 0.5)
    T.cone((0, -6.0, 3.06), 1.4, 1.4, 0.08, gold, sides=20)                  # the ham (the last line)
    T.cone((0, -6.0, 3.12), 1.1, 0.7, 1.1, ham, sides=12)
    T.cone((0, -6.0, 4.2), 0.7, 0.2, 0.35, glaze, sides=12)
    for x, c in ((-5.0, "#d97b29"), (5.0, "#7b3f1c"), (-2.5, "#f1c27d"), (2.6, "#7cb342")):   # pies, dishes
        T.cone((x, -6.0, 3.06), 0.9, 0.9, 0.35, mat("dish%d" % int(x * 10), c, 0.5), sides=16)
    for x in (-7.5, 7.5):                                                    # candles
        T.box((x, -6.0, 3.6), (0.25, 0.25, 1.1), mat("candle", "#fff3e0", 0.5))
        T.box((x, -6.0, 4.25), (0.15, 0.15, 0.25), emit_mat("flame", "#ffb347", 6.0))
    for x in range(-8, 9, 4):                                                # chairs on the far side
        T.box((x, -10.0, 1.4), (1.8, 1.8, 0.3), wood)
        T.box((x, -10.85, 2.8), (1.8, 0.3, 2.8), wood)
    T.build()
    T = Batch("pumpkins")
    pumpkin = mat("pumpkin", "#ef7d1a", 0.6)
    for (x, y, s) in ((-15.5, -10.5, 1.3), (-14.0, -11.5, 0.9), (15.0, 8.5, 1.1), (-15.0, 8.0, 1.0)):
        T.cone((x, y, 0.0), s, s * 0.95, s * 1.1, pumpkin, sides=10)
        T.box((x, y, s * 1.25), (0.2, 0.2, 0.4), mat("stem", "#4b6b2b", 0.6))
    T.build()
    S.point((0, -6.0, 7.0), "#ffcf8a", 600.0, 1.0)
    C = Batch("dr_ceiling")
    C.box((0, 0, H + 0.2), (X1 - X0 + 60, Y1 - Y0 + 60, 0.4), mat("ceiling", "#fbf6ee", 0.8))
    C.cone((0, -6.0, H - 0.3), 1.6, 0.6, 0.3, emit_mat("chandelier", "#ffe0a8", 4.0), sides=12)
    cutaway(C.build(shadows=False), (0, 0, H), (0, 0, -1))
    K.area_light((0, -2.0, H - 0.4), (8.0, 8.0), 1200.0, "#ffe8cc", shadow=True, square=True)
    K.area_light((0, Y0 + 1.0, 6.0), (30.0, 5.0), 500.0, "#ffd9a0", shadow=False, rot=(math.radians(90), 0, 0))
