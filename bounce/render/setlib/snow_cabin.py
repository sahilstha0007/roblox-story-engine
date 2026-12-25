"""snow_cabin: snowy forest clearing with an old wooden cabin (saved set; metadata in snow_cabin.json).

Snow ground, snowy pines around, a brown cabin behind the actors (-y) with a glowing window,
a door, a snow roof, and a pile of wrapped presents beside Gary's spot.
Actors act on the snow in front of the cabin, around the origin.
"""
import math

import sets as S
import sets_school as K
from sets import Batch, mat, emit_mat, _noise_mat, plane


def build(rng, lk):
    snow = _noise_mat("sc_snow", "#eef4ff", "#ffffff", scale=10.0, rough=0.55, bump=0.25, detail=5)
    plane("sc_snow", -900, -900, 900, 900, 0.0, snow)
    # footprints trail in the snow (dark flat discs in a line toward the cabin door)
    fp = mat("sc_foot", "#b9cbe4", 0.8)
    F = Batch("sc_footprints")
    for i in range(9):
        x = -6.0 + i * 1.1
        y = 4.5 - i * 0.85
        side = 0.35 if i % 2 else -0.35
        F.box((x + side, y, 0.03), (0.55, 0.9, 0.06), fp, yaw=35)
    F.build(shadows=False)
    wood = mat("sc_wood", "#7a4a2c", 0.7)
    wood2 = mat("sc_wood2", "#5c3a1c", 0.7)
    snowcap = mat("sc_snowcap", "#f7fbff", 0.5)
    glow = emit_mat("sc_window", "#ffd27a", 2.2)
    B = Batch("sc_cabin")
    # cabin body behind the actors
    B.box((0, -16, 4.5), (22, 10, 9), wood)
    for k in range(6):  # log lines
        B.box((0, -10.9, 1.2 + k * 1.4), (22.2, 0.25, 0.35), wood2)
    # door (centre-left) with frame
    B.box((-4, -10.9, 3.2), (3.4, 0.3, 6.4), wood2)
    B.box((-4, -10.75, 3.2), (2.6, 0.15, 5.6), mat("sc_door", "#8b5a2b", 0.6))
    B.box((-3.1, -10.6, 3.2), (0.3, 0.2, 0.3), mat("sc_knob", "#ffd23f", 0.35))
    # glowing windows
    B.box((4.5, -10.9, 5.0), (3.6, 0.3, 3.2), wood2)
    B.box((4.5, -10.75, 5.0), (3.0, 0.15, 2.6), glow)
    B.box((-9.5, -10.9, 5.0), (3.0, 0.3, 2.6), wood2)
    B.box((-9.5, -10.75, 5.0), (2.4, 0.15, 2.0), glow)
    # snow roof
    B.box((0, -16, 9.6), (24, 12, 0.8), snowcap)
    B.box((0, -16, 10.3), (20, 9, 0.7), snowcap)
    B.build()
    # pile of wrapped presents beside the cabin front (screen-right)
    cols = ["#e0242c", "#16a34a", "#2563eb", "#f59e0b", "#7c3aed", "#ec4899"]
    P = Batch("sc_presents")
    spots = [(7.5, -7.5, 0), (9.3, -7.8, 0), (8.4, -6.2, 0), (7.8, -7.2, 1), (9.0, -7.4, 1), (8.4, -7.0, 2)]
    for i, (x, y, lvl) in enumerate(spots):
        s = 1.5 - lvl * 0.25
        z = 0.75 + lvl * 1.2
        c = mat("sc_pr%d" % i, cols[i % len(cols)], 0.5)
        ribbon = mat("sc_pb%d" % i, "#ffffff", 0.4)
        P.box((x, y, z), (s, s, s), c, yaw=i * 15)
        P.box((x, y, z + s / 2 + 0.02), (s * 0.3, s + 0.06, 0.08), ribbon, yaw=i * 15)
        P.box((x, y, z + s / 2 + 0.02), (s + 0.06, s * 0.3, 0.08), ribbon, yaw=i * 15)
    P.build()
    # snowy pines all around, clear of the camera lane and the cabin
    for i in range(46):
        a = rng.uniform(0, 2 * math.pi)
        r = rng.uniform(20, 120)
        x, y = math.cos(a) * r, math.sin(a) * r
        if y > 0 and abs(x) < 24 + 0.3 * y:
            continue
        if -24 < y < -8 and abs(x) < 18:
            continue
        K.place("2620742046", (x, y, 0.0), yaw=rng.uniform(0, 360), scale=rng.uniform(0.4, 0.75), shadows=r < 70, occ=r < 80)
    # a couple of close pines framing the sides
    K.place("2620742046", (-16.0, -6.0, 0.0), yaw=40, scale=0.7, occ=True)
    K.place("2620742046", (17.0, -5.0, 0.0), yaw=120, scale=0.65, occ=True)
