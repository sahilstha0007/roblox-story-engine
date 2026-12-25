"""maze_gate: the town square in front of the maze's great gate (saved set; metadata in maze_gate.json).

Actors on the town plaza around the origin. Behind them (-y) the maze's outer wall (36 studs tall, y -17..-14) with
the great gate (x -7..7) between two tall pillars under a stone arch; through the gate a straight hall runs into the
maze, and a real random maze fills everything beyond the wall. Behind the camera (+y): the town (houses, trees,
lamps) and, far off, the maze wall again on the other side ("it wraps all the way around us").
The gate doors are props so they can slide shut: plan props {"prop": "maze_door", "pos": [-10.6, -15.5, 0], ...}
with a path to x -3.6 (left) / 3.6 (right). Start line painted at y -6. Looks: day (default), dusk, night.
Built for "the maze" (2026-11-20).
"""
import math

import maze_kit as M
import sets as S
import sets_school as K
from sets import Batch, mat, emit_mat, plane

WY0, WY1 = -17.0, -14.0          # outer wall (y range)
GX = 7.0                         # gate half-width


def build(rng, lk):
    m = M.materials(lk)
    night = m["night"]
    plane("mg_grass", -700, -700, 700, 700, 0.0, m["grass"])
    G = Batch("mg_ground")
    G.box((0, -150, 0.03), (520, 270, 0.06), m["dirt"])                      # maze floor
    G.box((0, 3.0, 0.04), (70, 34, 0.08), S.concrete_mat("mg_plaza", "#5f5850" if night else "#cdbfa8"))
    G.box((0, 60.0, 0.035), (12, 90, 0.07), S.concrete_mat("mg_road", "#bfb3a0"))
    G.box((0, -6.0, 0.1), (13.0, 0.5, 0.06), mat("mg_line", "#ffffff", 0.5))   # Runners' start line
    for x in (-6.5, 6.5):
        G.box((x, -6.0, 0.1), (0.5, 1.4, 0.06), mat("mg_line", "#ffffff", 0.5))
    G.build(shadows=False)

    B = Batch("mg_walls")
    # outer wall with the gate gap, pillars and arch
    M.wall(B, m, -262.0, WY0, -GX - 3.0, WY1)
    M.wall(B, m, GX + 3.0, WY0, 262.0, WY1)
    for sx in (-1, 1):
        x0, x1 = sorted((sx * GX, sx * (GX + 3.5)))
        B.box(((x0 + x1) / 2, (WY0 + WY1) / 2, (M.H + 6) / 2), (x1 - x0, 5.5, M.H + 6), m["stone"])
        B.box(((x0 + x1) / 2, (WY0 + WY1) / 2, M.H + 6.4), (x1 - x0 + 1, 6.5, 0.8), m["cap"])
    B.box((0, (WY0 + WY1) / 2, M.H + 2.5), (2 * GX + 1, 5.5, 5.0), m["stone"])          # arch beam over the gate
    B.box((0, WY1 + 0.1, M.H + 2.5), (2 * GX - 2, 0.3, 2.8), m["groove"])
    B.box((0, -24.0, 0.06), (2 * GX, 14, 0.06), m["dirt"])
    # the hall straight in through the gate
    M.wall(B, m, -GX - 3.0, -98.0, -GX, -48.0)
    M.wall(B, m, -GX - 3.0, -40.0, -GX, WY0)
    M.wall(B, m, GX, -98.0, GX + 3.0, WY0)
    M.wall(B, m, -GX - 3.0, -101.0, GX + 3.0, -98.0)
    M.ivy(B, m, rng, -262, -GX - 3.5, WY1, M.H, 1, n=40)
    M.ivy(B, m, rng, GX + 3.5, 262, WY1, M.H, 1, n=40)
    M.ivy_x(B, m, rng, -96, WY0, GX, M.H, -1, n=4)
    M.ivy_x(B, m, rng, -96, -48, -GX, M.H, 1, n=3)
    for (x, z, w, h) in ((-26, 9, 0.5, 6), (31, 14, 0.4, 8), (-60, 20, 0.5, 5), (75, 6, 0.4, 7)):   # cracks
        B.box((x, WY1 + 0.1, z), (w, 0.2, h), m["crack"])
    # the real maze beyond the wall, and far behind the town (it surrounds us)
    M.grid(B, m, rng, -232.0, -241.0, 232.0, WY0, 16.0, clear=[(-12, -104, 12, WY1 + 1)], seed=11, outer=False)
    M.grid(B, m, rng, -232.0, 150.0, 232.0, 342.0, 16.0, seed=12)
    B.build()

    # town: houses around the plaza and along the road (behind the camera at az 0)
    Hs = Batch("mg_town")
    spots = [(-44, 2, 270, 1.0), (44, 2, 90, 1.0), (-44, 26, 270, 1.1), (46, 28, 90, 0.9),
             (-20, 48, 0, 1.0), (20, 48, 0, 1.0), (-22, 78, 0, 1.1), (22, 80, 0, 1.0),
             (-62, 60, 270, 1.0), (64, 62, 90, 1.0), (-70, 100, 0, 1.2), (70, 104, 0, 1.0),
             (-28, 112, 0, 1.0), (30, 116, 0, 1.0), (-90, 20, 270, 1.0), (92, 18, 90, 1.0)]
    M.houses(Hs, m, rng, spots, night)
    leaf, trunk = mat("mg_leaf", "#3f9a3a", 0.85), mat("mg_trunk", "#7a4f2c", 0.8)
    for (x, y, s) in ((-32, 12, 1.1), (33, 14, 1.0), (-30, 36, 1.2), (32, 38, 1.1), (-8, 64, 1.0), (9, 70, 1.1),
                      (-50, 84, 1.2), (52, 88, 1.0), (-80, 48, 1.3), (82, 50, 1.2), (-36, -8, 1.0), (37, -9, 1.1)):
        K._round_tree(Hs, x, y, s, leaf, trunk, rng)
    Hs.build()
    pole = mat("mg_pole", "#334155", 0.5)
    L = Batch("mg_lamps")
    lamp_pts = [(-26, 16), (26, 16), (-7, 40), (7, 40)]
    for (x, y) in lamp_pts:
        L.box((x, y, 4.5), (0.35, 0.35, 9.0), pole)
        L.box((x, y, 9.2), (1.2, 1.2, 0.6), emit_mat("mg_bulb", "#ffe8a3", 6.0 if night else 0.8))
    L.build()
    # lanterns on the pillars and the wall (warm pools of light at dusk / night)
    pts = [(sx * (GX + 1.75), WY1 + 2.8, 9.0, 0, 1) for sx in (-1, 1)]
    pts += [(x, WY1, 8.0, 0, 1) for x in (-40, -24, 24, 40)]
    pts += [(sx * GX, y, 8.0, -sx, 0) for sx in (-1, 1) for y in (-30, -62, -88)]
    M.lanterns(pts, night or lk.get("name") == "dusk", energy=320.0)
    if night:
        M.fill_lights([(-8, 14, 9, 380), (8, 14, 9, 380), (0, 4, 10, 180), (0, -9, 8, 220)])
        try:
            import bpy
            for (x, y) in lamp_pts:
                Lt = bpy.data.lights.new("mg_lamp", "POINT")
                Lt.energy = 700.0
                Lt.color = (1.0, 0.9, 0.7)
                ob = bpy.data.objects.new("mg_lamp", Lt)
                bpy.context.scene.collection.objects.link(ob)
                ob.location = (x, y, 8.5)
        except Exception:
            pass
