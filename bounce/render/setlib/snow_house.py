"""snow_house: snowy yard in front of a cozy house with a big Christmas tree (saved set; metadata in snow_house.json).

Snow ground, a warm house behind the actors (-y) with glowing windows and a door,
a tall decorated Christmas tree on screen-left, snowy pines and candy canes around.
Actors act on the snow in front of the house, around the origin.
"""
import math

import sets as S
import sets_school as K
from sets import Batch, mat, emit_mat, _noise_mat, plane


def build(rng, lk):
    snow = _noise_mat("sh_snow", "#eef4ff", "#ffffff", scale=10.0, rough=0.55, bump=0.25, detail=5)
    plane("sh_snow", -900, -900, 900, 900, 0.0, snow)
    red, white = mat("sh_cane_red", "#e0242c", 0.4), mat("sh_cane_white", "#ffffff", 0.4)
    wall, trim = mat("sh_wall", "#b91c1c", 0.7), mat("sh_trim", "#ffffff", 0.5)
    roof = mat("sh_roof", "#374151", 0.7)
    snowcap = mat("sh_snowcap", "#f7fbff", 0.5)
    glow = emit_mat("sh_window", "#ffd27a", 2.2)
    B = Batch("sh_house")
    # house body behind the actors
    B.box((2, -18, 5.0), (26, 10, 10), wall)
    B.box((2, -18, 10.4), (28, 12, 0.8), roof)
    B.box((2, -18, 11.0), (27, 11, 0.6), snowcap)
    # door centre with frame and wreath
    B.box((2, -12.9, 3.4), (3.6, 0.3, 6.8), trim)
    B.box((2, -12.75, 3.4), (2.8, 0.15, 6.0), mat("sh_door", "#166534", 0.6))
    B.box((2, -12.6, 5.4), (1.4, 0.12, 1.4), mat("sh_wreath", "#16a34a", 0.6))
    B.box((2.9, -12.6, 3.4), (0.3, 0.2, 0.3), mat("sh_knob", "#ffd23f", 0.35))
    # glowing windows
    for x in (-6.0, 10.0):
        B.box((x, -12.9, 5.6), (4.2, 0.3, 3.6), trim)
        B.box((x, -12.75, 5.6), (3.6, 0.15, 3.0), glow)
        B.box((x, -12.65, 5.6), (0.25, 0.1, 3.0), trim)
        B.box((x, -12.65, 5.6), (3.6, 0.1, 0.25), trim)
    # porch step + path
    B.box((2, -11.8, 0.35), (6, 2.2, 0.7), trim)
    B.build()
    # big decorated Christmas tree, screen-left (built with boxes/cones like the workshop tree prop style)
    T = Batch("sh_tree")
    green = mat("sh_treegreen", "#166534", 0.7)
    trunk = mat("sh_trunk", "#7a4a2c", 0.7)
    T.cone((-12, -8, 0), 4.2, 0.4, 9.0, green, sides=10)
    T.cone((-12, -8, 6.5), 2.8, 0.3, 6.0, green, sides=10)
    T.box((-12, -8, 1.2), (1.2, 1.2, 2.4), trunk)
    star = emit_mat("sh_star", "#ffd23f", 3.0)
    T.box((-12, -8, 13.4), (1.1, 1.1, 1.1), star, yaw=45)
    cols = ["#e0242c", "#f59e0b", "#2563eb", "#ec4899", "#ffffff"]
    for i in range(14):
        c = mat("sh_orb%d" % i, cols[i % len(cols)], 0.35)
        a = i * 2.4
        r = 3.4 - (i * 0.16)
        z = 2.6 + i * 0.62
        T.box((-12 + r * math.cos(a), -8 + r * math.sin(a), z), (0.5, 0.5, 0.5), c)
    T.build()
    # presents under the tree
    cols2 = ["#e0242c", "#16a34a", "#2563eb"]
    P = Batch("sh_undertree")
    for i, (x, y) in enumerate(((-13.5, -6.0), (-10.8, -6.4), (-12.2, -5.2))):
        c = mat("sh_ut%d" % i, cols2[i], 0.5)
        P.box((x, y, 0.65), (1.3, 1.3, 1.3), c, yaw=i * 20)
        P.box((x, y, 1.32), (0.35, 1.36, 0.08), white, yaw=i * 20)
    P.build()
    # candy canes along the path
    C = Batch("sh_canes")
    for x in (-4.0, 4.0, -7.0, 7.0):
        for k in range(8):
            C.box((x, -4.0 - (abs(x) - 4) * 0.6, 0.3 + k * 0.55), (0.45, 0.45, 0.55), red if k % 2 else white)
        C.box((x + 0.4, -4.0 - (abs(x) - 4) * 0.6, 5.0), (0.45, 0.45, 0.5), red)
    C.build()
    # snowy pines around, clear of the camera lane and the house
    for i in range(44):
        a = rng.uniform(0, 2 * math.pi)
        r = rng.uniform(22, 120)
        x, y = math.cos(a) * r, math.sin(a) * r
        if y > 0 and abs(x) < 24 + 0.3 * y:
            continue
        if -26 < y < -10 and abs(x - 2) < 20:
            continue
        K.place("2620742046", (x, y, 0.0), yaw=rng.uniform(0, 360), scale=rng.uniform(0.4, 0.75), shadows=r < 70, occ=r < 80)
    K.place("2620742046", (18.0, -7.0, 0.0), yaw=200, scale=0.7, occ=True)
    K.place("2620742046", (-19.0, -5.0, 0.0), yaw=80, scale=0.6, occ=True)
