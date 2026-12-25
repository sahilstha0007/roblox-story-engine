"""north_pole: snowy plaza in front of Santa's Workshop (saved set; metadata in north_pole.json).

Actors on the plaza around the origin, the workshop behind them (-y), its lit arch on the path, a big decorated
tree on screen-left, Santa's sleigh + reindeer on screen-right, snowy pines and cabins all around.
"""
import math

import sets as S
import sets_school as K
from sets import Batch, mat, emit_mat, _noise_mat, plane


def _candy_cane(B, x, y, h, red, white):
    n = int(h / 0.6)
    for k in range(n):
        B.box((x, y, 0.3 + k * 0.6), (0.5, 0.5, 0.6), red if k % 2 else white)
    B.box((x + 0.45, y, h + 0.25), (1.4, 0.5, 0.5), red)


def build(rng, lk):
    snow = _noise_mat("snow", "#eef4ff", "#ffffff", scale=10.0, rough=0.55, bump=0.25, detail=5)
    plane("snow", -900, -900, 900, 900, 0.0, snow)
    path = _noise_mat("snow_path", "#c9d6ea", "#dbe5f3", scale=30.0, rough=0.7, bump=0.15)
    G = Batch("np_ground")
    G.box((0, -10.0, 0.04), (9.0, 26.0, 0.08), path)
    G.box((0, 0.5, 0.04), (90.0, 8.0, 0.08), path)
    G.build()
    red, white = mat("cane_red", "#e0242c", 0.4), mat("cane_white", "#ffffff", 0.4)
    wall, trim = mat("ws_wall", "#c0392b", 0.7), mat("ws_trim", "#ffffff", 0.5)
    roof, wood = mat("ws_roof", "#1f6b45", 0.7), mat("ws_wood", "#7a4a2c", 0.6)
    glow = emit_mat("ws_window", "#ffd27a", 2.2)
    snowcap = mat("snowcap", "#f7fbff", 0.5)
    # workshop
    Y0, W, H = -30.0, 56.0, 16.0
    B = Batch("workshop")
    B.box((0, Y0 - 10, H / 2), (W, 20, H), wall)
    B.box((0, Y0 + 0.1, H + 0.4), (W + 1, 1.0, 0.8), trim)
    for k in range(-3, 4):
        if k == 0:
            continue
        x = k * 7.5
        B.box((x, Y0 + 0.1, 8.5), (4.0, 0.3, 5.0), trim)
        B.box((x, Y0 + 0.25, 8.5), (3.4, 0.1, 4.4), glow)
    B.box((0, Y0 + 0.15, 5.5), (9.0, 0.3, 11.0), trim)
    B.box((-2.1, Y0 + 0.3, 5.2), (4.0, 0.2, 10.4), wood)
    B.box((2.1, Y0 + 0.3, 5.2), (4.0, 0.2, 10.4), wood)
    B.box((0, Y0 + 0.2, 13.4), (24.0, 0.3, 3.0), mat("ws_sign", "#1f6b45", 0.5))
    for side in (-1, 1):                                   # pitched roof with a snow layer
        r = S.box("ws_roof", (side * W / 4, Y0 - 10, H + 4.4), (W / 2 + 2, 22.0, 0.8), roof, bevel=0)
        r.rotation_euler[0] = 0
        r.rotation_euler[1] = side * math.radians(-18)
        s2 = S.box("ws_snow", (side * W / 4, Y0 - 10, H + 5.0), (W / 2 + 2, 22.4, 0.5), snowcap, bevel=0)
        s2.rotation_euler[1] = side * math.radians(-18)
    B.box((0, Y0 - 10, H + 0.4), (W + 2, 22, 0.8), roof)
    _candy_cane(B, -5.0, -6.0, 6.0, red, white)
    _candy_cane(B, 5.0, -6.0, 6.0, red, white)
    _candy_cane(B, -5.0, -16.0, 6.0, red, white)
    _candy_cane(B, 5.0, -16.0, 6.0, red, white)
    for (x, y) in ((-40.0, -40.0), (42.0, -44.0), (-60.0, 20.0), (58.0, 24.0)):   # snowy cabins
        B.box((x, y, 4.0), (12, 10, 8), wood)
        B.box((x, y, 8.6), (13, 11, 1.2), snowcap)
        B.box((x, y + 5.05, 4.5), (2.4, 0.1, 2.4), glow)
    B.build()
    K.text("SANTA'S WORKSHOP", (0, Y0 + 0.45, 13.4), 1.8, "#ffd23f")
    # props (free-standing ones are occluders: hidden when they would block the subject)
    K.place("11466549093", (0.0, -19.0, 0.05), yaw=90, scale=0.8)              # lit arch over the path
    K.place("16638069675", (-24.0, -14.0, 0.0), yaw=0, scale=0.75)             # big decorated tree
    K.place("112611696733811", (-18.0, -8.0, 0.0), yaw=20, scale=0.6, occ=True)
    K.place("112611696733811", (-28.0, -6.0, 0.0), yaw=-30, scale=0.5, occ=True)
    K.place("126551004041772", (22.0, -12.0, 0.0), yaw=-70, scale=0.9, occ=True)   # Santa's sleigh
    for k, (x, y) in enumerate(((30.0, -6.0), (33.0, -3.0))):
        K.place("2593148613", (x, y, 0.0), yaw=-70, scale=1.1, occ=True)          # reindeer
    K.place("11901972106", (-14.0, 9.0, 0.0), yaw=160, scale=0.8, occ=True)
    K.place("125758123706494", (16.0, 10.0, 0.0), yaw=200, scale=0.7, occ=True)
    for x in (-34.0, 34.0):
        K.place("lamp", (x, 4.6, 0.05), yaw=180, scale=0.9, occ=True)
    for i in range(70):                                    # snowy pines all around, clear of the camera lane
        a = rng.uniform(0, 2 * math.pi)
        r = rng.uniform(34, 140)
        x, y = math.cos(a) * r, math.sin(a) * r
        if y > 0 and abs(x) < 26 + 0.3 * y:
            continue
        if -48 < y < -18 and abs(x) < 34:
            continue
        K.place("2620742046", (x, y, 0.0), yaw=rng.uniform(0, 360), scale=rng.uniform(0.35, 0.6), shadows=r < 70, occ=r < 80)
