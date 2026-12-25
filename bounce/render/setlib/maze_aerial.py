"""maze_aerial: the whole town and the maze ring around it, for aerial shots (saved set; metadata in
maze_aerial.json).

The town (houses, trees, a plaza at the origin) fills x/y -56..56, walled in by the maze's inner wall with the great
gate on the -y side. The maze (a real random maze, 16-stud cells, 36-stud walls) fills the ring out to +-232, and
open fields with hills lie beyond. For the aerial: a beat "frames": [{"name": "maze_ring", "pos": [0, 0, 0],
"size": [470, 470, 36]}] and a shot {"on": "prop:maze_ring", "size": "wide", "height": "top"}.
Built for "the maze" (2026-11-20).
"""
import maze_kit as M
import sets as S
import sets_school as K
from sets import Batch, plane, mat


def build(rng, lk):
    m = M.materials(lk)
    night = m["night"]
    plane("ma_grass", -1500, -1500, 1500, 1500, 0.0, m["grass"])
    G = Batch("ma_ground")
    for (cx, cy, sx, sy) in ((0, 144, 470, 176), (0, -144, 470, 176), (144, 0, 176, 112), (-144, 0, 176, 112)):
        G.box((cx, cy, 0.03), (sx, sy, 0.06), m["dirt"])
    G.box((0, 0, 0.04), (30, 30, 0.08), S.concrete_mat("ma_plaza", "#cdbfa8"))
    G.box((0, -34, 0.04), (8, 40, 0.08), S.concrete_mat("ma_road", "#bfb3a0"))
    G.build(shadows=False)
    B = Batch("ma_maze")
    M.grid(B, m, rng, -232.0, -232.0, 232.0, 232.0, 16.0, clear=[(-57, -57, 57, 57)], seed=61, ivy_p=0.0)
    for (x0, y0, x1, y1) in ((-57.5, 54.5, 57.5, 57.5), (-57.5, -57.5, -54.5, 57.5), (54.5, -57.5, 57.5, 57.5),
                             (-57.5, -57.5, -7.0, -54.5), (7.0, -57.5, 57.5, -54.5)):      # inner wall + gate
        M.wall(B, m, x0, y0, x1, y1)
    B.build()
    Hs = Batch("ma_town")
    spots = []
    for gx in (-40, -20, 20, 40):
        for gy in (-40, -22, 22, 40):
            spots.append((gx, gy, 0 if gy < 0 else 180, 0.9))
    for gx in (-40, 40):
        spots.append((gx, 0, 90 if gx > 0 else 270, 0.9))
    M.houses(Hs, m, rng, spots, night)
    leaf, trunk = mat("ma_leaf", "#3f9a3a", 0.85), mat("ma_trunk", "#7a4f2c", 0.8)
    for k in range(26):
        x, y = rng.uniform(-52, 52), rng.uniform(-52, 52)
        if abs(x) < 17 and abs(y) < 17:
            continue
        K._round_tree(Hs, x, y, rng.uniform(0.8, 1.2), leaf, trunk, rng)
    hill = mat("ma_hill", "#4f9e3a", 0.9)
    for k in range(14):
        import math
        a = rng.uniform(0, 6.283)
        r = rng.uniform(330, 600)
        Hs.cone((math.cos(a) * r, math.sin(a) * r, 0), rng.uniform(60, 120), 15, rng.uniform(20, 45), hill, 12)
    Hs.build()
