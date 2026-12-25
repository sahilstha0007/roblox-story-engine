"""playground: the park's playground up close (saved set; metadata in playground.json). Night by default.

The park (paths, lamps, trees, houses) with a playground built around the stage: the big sandbox right behind the
actors (centre (0, -10): things can rise out of it), a slide on screen-left, a jungle gym and a swing set on
screen-right, a low fence and two extra lamps so faces stay readable at night. Built for "cooties" (the Cootie
Queen lives under the sandbox); use "look": "day" on a beat for the daytime playground.
"""
import math

import proplib
import sets_school as K
from sets import Batch, mat, emit_mat


def _lib(name, x, y, yaw=0.0, scale=1.0):
    r = proplib.build(name)
    r.location = (x, y, 0.0)
    r.rotation_euler = (0, 0, math.radians(yaw))
    r.scale = (scale, scale, scale)
    return r


def build(rng, lk):
    K.park(rng, lk)
    _lib("sandbox", 0.0, -10.0, 0, 1.25)                 # 11 x 10.5 studs, sand top ~0.7
    _lib("slide", -15.0, -9.0, 20)
    _lib("jungle_gym", 14.0, -11.0, -15, 1.1)
    _lib("swing_set", 27.0, -9.0, -30)
    B = Batch("pg_fence")
    wood = mat("pg_fence", "#c08a4d", 0.8)
    for k in range(-14, 15):                             # low picket fence behind the playground
        B.box((k * 2.4, -20.0, 1.0), (0.35, 0.35, 2.0), wood)
    B.box((0.0, -20.0, 1.5), (68.0, 0.25, 0.3), wood)
    B.box((0.0, -20.0, 0.7), (68.0, 0.25, 0.3), wood)
    pole, glow = mat("pg_pole", "#334155", 0.5), emit_mat("pg_bulb", "#ffe8a3", 6.0)
    for x in (-8.0, 8.0):                                # playground lamps (keep faces readable at night)
        B.box((x, -16.0, 4.0), (0.3, 0.3, 8.0), pole)
        B.box((x, -16.0, 8.1), (1.0, 1.0, 0.5), glow)
    B.build()
    try:
        import bpy
        for x in (-8.0, 8.0):
            L = bpy.data.lights.new("pg_lamp", "POINT")
            L.energy = 900.0 if lk.get("name") == "night" or lk.get("night") else 0.0
            L.color = (1.0, 0.9, 0.7)
            L.shadow_soft_size = 1.5
            ob = bpy.data.objects.new("pg_lamp", L)
            bpy.context.scene.collection.objects.link(ob)
            ob.location = (x, -15.0, 7.5)
        if lk.get("name") == "night" or lk.get("night"):    # soft moonlit front fill: faces toward the camera side
            for (x, y, z, e) in ((-7.0, 12.0, 7.0, 1400.0), (7.0, 12.0, 7.0, 1400.0), (0.0, 4.0, 9.0, 700.0),
                               (0.0, -3.0, 7.0, 900.0)):   # last: lights faces turned toward the sandbox
                L = bpy.data.lights.new("pg_fill", "POINT")
                L.energy = e
                L.color = (0.78, 0.84, 1.0)
                L.shadow_soft_size = 6.0
                L.use_shadow = False
                ob = bpy.data.objects.new("pg_fill", L)
                bpy.context.scene.collection.objects.link(ob)
                ob.location = (x, y, z)
    except Exception:
        pass
