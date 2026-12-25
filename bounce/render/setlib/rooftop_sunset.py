#!/usr/bin/env python3
"""Rooftop sunset: chain-link fence, concrete roof, water tower, dramatic sunset skyline."""
import math
from sets import Batch, mat, emit_mat, _brick_mat, concrete_mat, plane, sun, point


def build(rng, lk):
    # Materials
    roof_concrete = concrete_mat("roof_conc", "#4a4a4a")
    fence_metal = mat("roof_fence", "#2a2d33", 0.6, spec=0.5)
    water_tower_metal = mat("roof_wt", "#6b5b4a", 0.55)
    tower_tank = mat("roof_tank", "#3a3f4a", 0.5)
    hvac_metal = mat("roof_hvac", "#3d3d3d", 0.6)
    roof_access = mat("roof_access", "#2a2a2a", 0.7)
    parapet_mat = mat("roof_parapet", "#3a3a3a", 0.8)
    vent_mat = mat("roof_vent", "#4a4a4a", 0.6)
    skylight_glass = emit_mat("roof_skylight", "#ffd8a0", 0.4)
    gravel = mat("roof_gravel", "#5a5550", 0.85)

    # Roof plane (40x40 studs)
    plane("roof_ground", -200, -200, 200, 200, 0.0, roof_concrete)
    # Gravel texture overlay near edges
    B_gravel = Batch("roof_gravel_edge")
    B_gravel.box((0, 0, 0.015), (42, 42, 0.03), gravel)
    B_gravel.build()

    # Parapet walls (chest-high, 1.2 studs)
    B_para = Batch("roof_parapet")
    B_para.box((0, 20, 0.6), (42, 0.3, 1.2), parapet_mat)    # back
    B_para.box((0, -20, 0.6), (42, 0.3, 1.2), parapet_mat)    # front
    B_para.box((20, 0, 0.6), (0.3, 42, 1.2), parapet_mat)     # right
    B_para.box((-20, 0, 0.6), (0.3, 42, 1.2), parapet_mat)    # left
    # Parapet caps
    B_para.box((0, 20, 1.35), (42, 0.25, 0.15), mat("para_cap", "#2a2a2a", 0.7))
    B_para.box((0, -20, 1.35), (42, 0.25, 0.15), mat("para_cap", "#2a2a2a", 0.7))
    B_para.box((20, 0, 1.35), (0.25, 42, 0.15), mat("para_cap", "#2a2a2a", 0.7))
    B_para.box((-20, 0, 1.35), (0.25, 42, 0.15), mat("para_cap", "#2a2a2a", 0.7))
    B_para.build()

    # Chain-link fence on top of parapet (front edge, removable for camera)
    # Fence posts every 2 studs along front parapet
    for fx in range(-19, 20, 2):
        # Post
        bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.06, depth=1.6, location=(fx, -20, 1.3 + 0.8))
        post = bpy.context.active_object
        post.data.materials.append(fence_metal)
        post.name = f"fence_post_{fx}"
        # Horizontal rails
        if fx > -19:
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(fx - 1, -20, 1.8))
            rail = bpy.context.active_object
            rail.scale = (2.0, 0.06, 0.06)
            bpy.ops.object.transform_apply(scale=True)
            rail.data.materials.append(fence_metal)
            rail.name = f"fence_rail_{fx}"
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(fx - 1, -20, 1.3))
        rail2 = bpy.context.active_object
        rail2.scale = (2.0, 0.06, 0.06)
        bpy.ops.object.transform_apply(scale=True)
        rail2.data.materials.append(fence_metal)
        rail2.name = f"fence_rail_low_{fx}"

    # Water tower (back right corner)
    B_wt = Batch("roof_water_tower")
    wt_x, wt_y = 14, 16
    # Support legs
    for lx, ly in ((wt_x - 2, wt_y - 2), (wt_x + 2, wt_y - 2), (wt_x - 2, wt_y + 2), (wt_x + 2, wt_y + 2)):
        B_wt.box((lx, ly, 5.0), (0.18, 0.18, 10.0), water_tower_metal)
    # Cross bracing
    for i in range(5):
        h = 1.0 + i * 2.0
        B_wt.box((wt_x, wt_y - 2.18, h), (4.36, 0.08, 0.08), water_tower_metal)
        B_wt.box((wt_x, wt_y + 2.18, h), (4.36, 0.08, 0.08), water_tower_metal)
        B_wt.box((wt_x - 2.18, wt_y, h), (0.08, 4.36, 0.08), water_tower_metal)
        B_wt.box((wt_x + 2.18, wt_y, h), (0.08, 4.36, 0.08), water_tower_metal)
    # Tank
    B_wt.box((wt_x, wt_y, 12.0), (4.0, 4.0, 3.0), tower_tank)
    # Tank cap
    B_wt.box((wt_x, wt_y, 13.6), (4.4, 4.4, 0.3), water_tower_metal)
    # Ladder
    for i in range(12):
        B_wt.box((wt_x - 2.2, wt_y, 1.0 + i * 1.0), (0.08, 0.08, 0.6), water_tower_metal)
        B_wt.box((wt_x - 1.8, wt_y, 1.0 + i * 1.0), (0.08, 0.08, 0.6), water_tower_metal)
    # Rungs
    for i in range(12):
        B_wt.box((wt_x - 2.0, wt_y, 1.0 + i * 1.0), (0.4, 0.05, 0.05), water_tower_metal)
    B_wt.build()

    # HVAC units (3 units scattered)
    hvac_positions = [(-14, -14), (14, -14), (-10, 16)]
    for i, (hx, hy) in enumerate(hvac_positions):
        B_hvac = Batch(f"roof_hvac_{i}")
        B_hvac.box((hx, hy, 0.6), (3.0, 2.0, 1.2), hvac_metal)
        B_hvac.box((hx, hy, 1.9), (3.2, 2.2, 0.3), mat(f"hvac_top_{i}", "#2a2a2a", 0.6))
        # Vent grates
        for vx in (-1.0, 0.0, 1.0):
            B_hvac.box((hx + vx, hy, 1.3), (0.5, 1.5, 0.15), vent_mat)
        B_hvac.build()

    # Roof access hatch / stairwell
    B_access = Batch("roof_access_hatch")
    B_access.box((0, 15, 0.6), (2.5, 3.0, 1.2), roof_access)
    B_access.box((0, 15, 1.9), (2.7, 3.2, 0.2), mat("access_cover", "#1a1a1a", 0.8))
    B_access.build()

    # Skylights (2)
    for i, (sx, sy) in enumerate(((-6, 5), (6, -5))):
        B_sky = Batch(f"roof_skylight_{i}")
        B_sky.box((sx, sy, 0.06), (2.5, 2.5, 0.12), skylight_glass)
        B_sky.box((sx, sy, 0.18), (2.7, 2.7, 0.12), window_frame if (wm := mat("win_frame", "#2a2a2a", 0.6)) else None)
        B_sky.build()

    # Dramatic sunset lighting
    # Low warm sun from the front (camera side)
    sun(elev=8, az=-5, color="#ff6b35", energy=3.5, angle=2.5)
    # Back rim light (warm)
    point((0, 25, 8), "#ff8840", energy=200, radius=8)
    # Side fill (cool)
    point((-25, 0, 6), "#4a90d9", energy=150, radius=10)
    point((25, 0, 6), "#4a90d9", energy=150, radius=10)
    # Soft ambient
    point((0, 0, 10), "#ffccaa", energy=80, radius=25)

    # Sky gradient and clouds handled by LOOKS["dusk"] in sets.py


# Camera-side wall (front parapet + fence) should be registered for cutaway
# This allows indoor/rooftop shots where camera is behind the front edge
# In scene builder: sets.cutaway(front_parapet_objects, (0, -20, 1), (0, 1, 0))
