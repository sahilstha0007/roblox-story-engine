#!/usr/bin/env python3
"""J High classroom: wooden desks, chalkboard, sunlit windows, removable camera-side wall."""
import math
import sets_school as K
from sets import Batch, mat, emit_mat, _brick_mat, concrete_mat, plane, sun, point


def build(rng, lk):
    # Materials
    floor_mat = concrete_mat("cls_floor", "#d4d0c8")
    desk_wood = mat("cls_desk", "#6b4423", 0.65)
    desk_top = mat("cls_desk_top", "#8b5a2b", 0.55)
    chair_wood = mat("cls_chair", "#5a3818", 0.7)
    chalkboard = mat("cls_chalk", "#1a3b1a", 0.85)
    chalk_dust = emit_mat("cls_chalk_dust", "#8a8a8a", 0.15)
    window_glass = emit_mat("cls_glass", "#a8c8f0", 0.35)
    window_frame = mat("cls_win_frame", "#4a3b2a", 0.6)
    wall_mat = mat("cls_wall", "#f0ebe0", 0.8)
    wall_trim = mat("cls_trim", "#e8e0d0", 0.6)
    ceiling_mat = mat("cls_ceil", "#faf8f0", 0.7)
    door_mat = mat("cls_door", "#6b4423", 0.7)
    poster_mat = mat("cls_poster", "#c8b8a0", 0.8)
    locker_mat = mat("cls_locker", "#9a9a9a", 0.6)

    # Room dimensions: 16x12x4 studs (standard classroom)
    W, D, H = 16.0, 12.0, 4.0

    # Floor
    plane("cls_floor", 0, 0, W, D, 0.0, floor_mat)

    # Walls (ceiling/walls as boxes)
    B = Batch("cls_room")
    # Ceiling
    B.box((W/2, D/2, H), (W, D, 0.1), ceiling_mat)
    # Walls (back, left, right, front-with-door)
    B.box((W/2, D, H/2), (W, 0.15, H), wall_mat)      # back wall (y=D)
    B.box((0, D/2, H/2), (0.15, D, H), wall_mat)      # left wall (x=0)
    B.box((W, D/2, H/2), (0.15, D, H), wall_mat)      # right wall (x=W)
    # Front wall with doorway (removable camera-side wall)
    door_w, door_h = 1.6, 2.2
    B.box((W/2, 0, H/2), (W - door_w, 0.15, H/2), wall_mat)  # left of door
    B.box((W/2 + (W - door_w)/2 + door_w/2, 0, H/2), (W - door_w, 0.15, H/2), wall_mat)  # right of door
    B.box((W/2, door_h/2, H/2), (door_w, 0.15, H - door_h), wall_mat)  # above door
    # Door frame
    B.box((W/2, door_h/2, 0.05), (door_w + 0.2, 0.1, door_h + 0.1), door_mat)
    # Trim
    B.box((W/2, D, H), (W, 0.1, 0.15), wall_trim)
    B.box((W/2, 0, H), (W, 0.1, 0.15), wall_trim)
    B.box((0, D/2, H), (0.1, D, 0.15), wall_trim)
    B.box((W, D/2, H), (0.1, D, 0.15), wall_trim)
    B.box((W/2, D/2, 0), (W, D, 0.1), wall_trim)
    B.build()

    # Chalkboard on back wall (y=D)
    B2 = Batch("cls_chalkboard")
    B2.box((W/2, D - 0.05, 2.2), (10.0, 0.08, 2.8), chalkboard)
    # Chalk tray
    B2.box((W/2, D - 0.3, 0.15), (10.5, 0.2, 0.25), mat("cls_tray", "#4a3b2a", 0.7))
    # Chalk dust particles (emissive)
    for _ in range(8):
        cx = rng.uniform(2.0, W - 2.0)
        cz = rng.uniform(1.0, 3.5)
        B2.box((cx, D - 0.02, cz), (0.3, 0.02, 0.3), chalk_dust)
    B2.build()

    # Windows on left wall (x=0) - three tall windows
    for i in range(3):
        wx = 0.05
        wy = 2.5 + i * 3.5
        wz = 1.2
        bw, bh = 2.8, 2.0
        B3 = Batch(f"cls_window_{i}")
        # Glass
        B3.box((wx, wy, wz), (0.05, bw, bh), window_glass)
        # Frame
        B3.box((wx, wy, wz), (0.12, bw + 0.1, 0.1), window_frame)  # top
        B3.box((wx, wy, wz + bh), (0.12, bw + 0.1, 0.1), window_frame)  # bottom
        B3.box((wx, wy, wz), (0.12, 0.1, bh), window_frame)  # left
        B3.box((wx + bw, wy, wz), (0.12, 0.1, bh), window_frame)  # right
        B3.build()

    # Teacher's desk (front center, facing students)
    B4 = Batch("cls_teacher_desk")
    B4.box((W/2, 1.0, 0.7), (2.0, 0.8, 1.4), desk_wood)  # base
    B4.box((W/2, 1.0, 1.55), (2.1, 0.85, 0.1), desk_top)  # top
    # Drawers
    for dx in (-0.7, 0.7):
        B4.box((W/2 + dx, 1.55, 0.85), (0.45, 0.6, 0.6), desk_wood)
    B4.build()

    # Student desks (6 rows x 4 cols = 24 desks)
    desk_rows, desk_cols = 6, 4
    start_x = 1.5
    start_y = 3.0
    spacing_x = 3.0
    spacing_y = 1.8
    for r in range(desk_rows):
        for c in range(desk_cols):
            dx = start_x + c * spacing_x
            dy = start_y + r * spacing_y
            B5 = Batch(f"cls_desk_{r}_{c}")
            B5.box((dx, dy, 0.7), (1.1, 0.6, 1.4), desk_wood)  # legs + base
            B5.box((dx, dy, 1.55), (1.15, 0.65, 0.1), desk_top)
            # Chair behind desk
            B5.box((dx, dy + 1.0, 0.4), (0.6, 0.6, 0.8), chair_wood)
            B5.box((dx, dy + 1.3, 1.0), (0.55, 0.55, 0.1), chair_wood)  # seat
            B5.box((dx, dy + 1.55, 1.5), (0.55, 0.08, 0.55), chair_wood)  # back
            B5.build()

    # Teacher's chair
    B6 = Batch("cls_teacher_chair")
    B6.box((W/2, 0.0, 0.4), (0.6, 0.6, 0.8), chair_wood)
    B6.box((W/2, -0.3, 1.0), (0.55, 0.55, 0.1), chair_wood)
    B6.box((W/2, -0.55, 1.5), (0.55, 0.08, 0.55), chair_wood)
    B6.build()

    # Lockers on right wall (x=W)
    for i in range(4):
        ly = 1.5 + i * 2.8
        B7 = Batch(f"cls_locker_{i}")
        B7.box((W - 0.3, ly, 1.0), (0.6, 1.2, 2.0), locker_mat)
        B7.box((W - 0.6, ly, 2.1), (0.6, 1.2, 0.1), locker_mat)  # top
        B7.build()

    # Posters on walls
    posters = [
        ("cls_poster_1", -0.05, 5.0, 2.5, 1.5, 2.0, "#c88080"),
        ("cls_poster_2", W + 0.05, 7.0, 2.5, 1.5, 2.0, "#80a0c8"),
        ("cls_poster_3", 8.0, D + 0.05, 3.0, 2.0, 2.0, "#a0c880"),
    ]
    for name, x, y, z, w, h, color in posters:
        B8 = Batch(name)
        m = mat(name + "_mat", color, 0.7)
        B8.box((x, y, z), (0.08, w, h), m)
        B8.build()

    # Lighting
    # Main fluorescent rows (3 rows)
    for i in range(3):
        lx = W/2
        ly = 2.5 + i * 3.5
        lz = H - 0.2
        light = emit_mat(f"cls_fluoro_{i}", "#f0f5ff", 2.5)
        B9 = Batch(f"cls_light_{i}")
        B9.box((lx, ly, lz), (8.0, 0.4, 0.08), light)
        B9.build()

    # Sunlight through windows (god rays)
    sun(elev=45, az=-90, color="#fff8e0", energy=2.5, angle=3.0)
    # Soft fill from windows
    for i in range(3):
        wy = 2.5 + i * 3.5
        point((-0.5, wy, 2.0), "#e8f0ff", energy=180, radius=3.0)

    # Subtle room tone
    point((W/2, D/2, 2.5), "#f5f0e8", energy=80, radius=10.0)


# Cutaway wall for camera-side (front wall) - register with sets.cutaway()
# The front wall (y=0) is the camera-side wall and should be cut away when camera is inside.
# This is handled by the scene builder using sets.cutaway() on the front wall objects.
