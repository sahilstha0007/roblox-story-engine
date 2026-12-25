"""maze_hall: inside the maze, a long stone hall (saved set; metadata in maze_hall.json). Night by default.

The hall runs along y through the origin, 20 studs wide (x -10..10) between 36-stud walls, with a side opening on
the left wall (y -36..-24) and on the right wall (y 20..32) for turning corners. Beyond each wall a parallel hall,
then the random maze. Side walls are cutaways, so side angles see the next hall instead of a wall. Wall lanterns
every ~22 studs; at night soft moon fills keep faces readable. Use plan props for the statue / puddle / fallen slab
/ sliding walls (proplib: statue_broken, puddle, fallen_slab, maze_slab). Built for "the maze" (2026-11-20).
"""
import maze_kit as M
from sets import Batch, plane


def build(rng, lk):
    m = M.materials(lk)
    night = m["night"]
    plane("mh_grass", -700, -700, 700, 700, 0.0, m["grass"])
    G = Batch("mh_floor")
    G.box((0, 0, 0.03), (600, 600, 0.06), m["dirt"])
    for k in range(40):                                           # pebbles and rubble along the walls
        x = rng.choice((-1, 1)) * rng.uniform(6.5, 9.6)
        y = rng.uniform(-140, 140)
        s = rng.uniform(0.4, 1.3)
        G.box((x, y, s / 2), (s, s * rng.uniform(0.8, 1.4), s), m["groove"], yaw=rng.uniform(0, 90))
    G.build(shadows=False)
    B = Batch("mh_maze")
    lant = M.corridor(B, m, rng, -150.0, 150.0, gaps_left=[(-36.0, -24.0)], gaps_right=[(20.0, 32.0)], seed=31)
    M.wall(B, m, -13.0, -153.0, 13.0, -150.0)                       # far end of the hall
    B.build()
    M.lanterns(lant, night, energy=240.0)
    if night:
        M.fill_lights([(-6, 12, 9, 520), (6, 12, 9, 520), (0, 3, 11, 260), (0, -8, 8, 260)])
