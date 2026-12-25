"""Maze kit (2026-11-20, "the maze"): shared pieces for the maze sets in render/setlib/maze_*.py.

    mats = M.materials(lk)
    M.wall(B, mats, x0, y0, x1, y1, H)               axis-aligned stone wall block (grooves + cap + moss foot)
    M.ivy(B, mats, rng, x0, x1, y, z1, face)          ivy curtains on a wall face running along x (face +1/-1 = +y/-y)
    M.ivy_x(B, mats, rng, y0, y1, x, z1, face)        same for a wall face running along y (face = +x/-x)
    M.grid(B, mats, rng, x0, y0, x1, y1, cell, H, clear=[rects], seed)   a real random maze filling the rectangle
    M.lanterns(points, night)                         wall lanterns (emissive) + point lights at night
    M.houses(B, mats, rng, spots)                     simple Roblox houses for the town

Walls are 36 studs tall ("as tall as skyscrapers" next to 5-stud kids), 3 thick, grey stone with darker grooves
every 4 studs, a pale cap, moss at the foot and ivy curtains.
"""
import math
import random

from sets import Batch, mat, emit_mat, _noise_mat, _brick_mat

H = 36.0
T = 3.0


def materials(lk):
    night = lk.get("name") == "night" or bool(lk.get("night"))
    try:
        stone = _brick_mat("mz_stone", "#7f8489", "#979a9c", "#4f5357", scale=0.17)        # ~6 x 2.5 stud blocks
        dirt = _noise_mat("mz_dirt", "#9a7b55", "#b08f63", scale=14.0, rough=0.95, bump=0.2)
        grass = _noise_mat("mz_grass", "#58a83c", "#6dbf48", scale=18.0, rough=0.9, bump=0.15)
    except Exception:
        stone, dirt, grass = mat("mz_stone", "#9a9c9f", 0.9), mat("mz_dirt", "#a3845a", 0.95), mat("mz_grass", "#5fb043", 0.9)
    return dict(
        stone=stone, dirt=dirt, grass=grass, night=night,
        groove=mat("mz_groove", "#5d6066", 0.95),
        cap=mat("mz_cap", "#b9bcbf", 0.85),
        moss=mat("mz_moss", "#3f7d36", 0.95),
        grime=mat("mz_grime", "#5f665c", 0.95),
        ivy=mat("mz_ivy", "#2f8f3a", 0.9),
        ivy2=mat("mz_ivy2", "#46a842", 0.9),
        crack=mat("mz_crack", "#4b4e53", 0.95),
        wood=mat("mz_wood", "#8a5a35", 0.7),
        iron=mat("mz_iron", "#3a3f47", 0.5),
        glow=emit_mat("mz_lantern", "#ffcf6a", 5.0),
    )


def wall(B, m, x0, y0, x1, y1, h=H, grooves=False):
    cx, cy, sx, sy = (x0 + x1) / 2, (y0 + y1) / 2, abs(x1 - x0), abs(y1 - y0)
    B.box((cx, cy, h / 2), (sx, sy, h), m["stone"])
    B.box((cx, cy, h + 0.4), (sx + 0.6, sy + 0.6, 0.8), m["cap"])
    B.box((cx, cy, 0.6), (sx + 0.5, sy + 0.5, 1.2), m["moss"])
    B.box((cx, cy, 2.2), (sx + 0.2, sy + 0.2, 2.0), m["grime"])           # damp dark band above the moss
    if grooves:
        for k in range(1, int(h / 4)):
            B.box((cx, cy, k * 4.0), (sx + 0.16, sy + 0.16, 0.22), m["groove"])


def ivy(B, m, rng, x0, x1, y, z1, face, n=None):
    """Hanging ivy curtains on the face of a wall that runs along x at y (face +1: the +y side)."""
    n = n or max(1, int(abs(x1 - x0) / 7))
    for _ in range(n):
        x = rng.uniform(min(x0, x1) + 1.5, max(x0, x1) - 1.5)
        L = rng.uniform(6, z1 * 0.8)
        w = rng.uniform(1.5, 3.5)
        B.box((x, y + face * 0.15, z1 - L / 2), (w, 0.3, L), m["ivy"] if rng.random() < 0.6 else m["ivy2"])
        for k in range(3):                                   # leafy clumps
            B.box((x + rng.uniform(-w / 2, w / 2), y + face * 0.3, z1 - rng.uniform(0, L)), (1.1, 0.5, 1.1), m["ivy2"])


def ivy_x(B, m, rng, y0, y1, x, z1, face, n=None):
    n = n or max(1, int(abs(y1 - y0) / 7))
    for _ in range(n):
        y = rng.uniform(min(y0, y1) + 1.5, max(y0, y1) - 1.5)
        L = rng.uniform(6, z1 * 0.8)
        w = rng.uniform(1.5, 3.5)
        B.box((x + face * 0.15, y, z1 - L / 2), (0.3, w, L), m["ivy"] if rng.random() < 0.6 else m["ivy2"])
        for k in range(3):
            B.box((x + face * 0.3, y + rng.uniform(-w / 2, w / 2), z1 - rng.uniform(0, L)), (0.5, 1.1, 1.1), m["ivy2"])


def _hits(x0, y0, x1, y1, rects):
    for (a0, b0, a1, b1) in rects:
        if x0 < a1 and x1 > a0 and y0 < b1 and y1 > b0:
            return True
    return False


def grid(B, m, rng, x0, y0, x1, y1, cell=16.0, h=H, clear=(), seed=5, outer=True, ivy_p=0.25):
    """A perfect maze (randomised depth-first search) over cells of `cell` studs filling x0..x1, y0..y1. Wall
    segments that touch a `clear` rect (x0, y0, x1, y1) are skipped (hand-built halls, the town, the camera side)."""
    r = random.Random(seed)
    nx, ny = max(1, int(round((x1 - x0) / cell))), max(1, int(round((y1 - y0) / cell)))
    seen = [[False] * ny for _ in range(nx)]
    open_e, open_n = set(), set()                  # (i, j): wall east of / north of cell (i, j) removed
    stack = [(r.randrange(nx), r.randrange(ny))]
    seen[stack[0][0]][stack[0][1]] = True
    while stack:
        i, j = stack[-1]
        nb = [(i + di, j + dj, di, dj) for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1))
              if 0 <= i + di < nx and 0 <= j + dj < ny and not seen[i + di][j + dj]]
        if not nb:
            stack.pop()
            continue
        a, b, di, dj = r.choice(nb)
        if di == 1:
            open_e.add((i, j))
        elif di == -1:
            open_e.add((a, b))
        elif dj == 1:
            open_n.add((i, j))
        else:
            open_n.add((a, b))
        seen[a][b] = True
        stack.append((a, b))
    for k in range(nx * ny // 9):                  # a few loops: real mazes are not perfect trees
        i, j = r.randrange(nx - 1) if nx > 1 else 0, r.randrange(ny)
        open_e.add((i, j))
    segs = []
    for i in range(nx):
        for j in range(ny):
            cx0, cy0 = x0 + i * cell, y0 + j * cell
            if i < nx - 1 and (i, j) not in open_e:
                segs.append((cx0 + cell - T / 2, cy0 - T / 2, cx0 + cell + T / 2, cy0 + cell + T / 2))
            if j < ny - 1 and (i, j) not in open_n:
                segs.append((cx0 - T / 2, cy0 + cell - T / 2, cx0 + cell + T / 2, cy0 + cell + T / 2))
    if outer:
        segs += [(x0 - T / 2, y0 - T / 2, x1 + T / 2, y0 + T / 2), (x0 - T / 2, y1 - T / 2, x1 + T / 2, y1 + T / 2),
                 (x0 - T / 2, y0 - T / 2, x0 + T / 2, y1 + T / 2), (x1 - T / 2, y0 - T / 2, x1 + T / 2, y1 + T / 2)]
    for (a0, b0, a1, b1) in segs:
        if _hits(a0, b0, a1, b1, clear):
            continue
        near = min(abs(a0), abs(a1), abs(b0), abs(b1)) < 70
        wall(B, m, a0, b0, a1, b1, h, grooves=near)
        if near and rng.random() < ivy_p:
            if a1 - a0 > b1 - b0:
                ivy(B, m, rng, a0, a1, b1, h, 1, n=1)
            else:
                ivy_x(B, m, rng, b0, b1, a1, h, 1, n=1)
    return segs


def lanterns(points, night, energy=260.0):
    """Wall lanterns: points (x, y, z, face_dx, face_dy). Emissive box always; a point light only at night."""
    B = Batch("mz_lanterns")
    iron = mat("mz_lant_iron", "#2f343b", 0.5)
    glow = emit_mat("mz_lant_glow", "#ffcf6a", 6.0 if night else 1.5)
    for (x, y, z, fx, fy) in points:
        B.box((x + fx * 0.5, y + fy * 0.5, z), (0.9, 0.9, 1.3), glow)
        B.box((x + fx * 0.5, y + fy * 0.5, z + 0.8), (1.2, 1.2, 0.3), iron)
        B.box((x + fx * 0.25, y + fy * 0.25, z - 0.2), (0.3 + abs(fy) * 0.3, 0.3 + abs(fx) * 0.3, 0.2), iron)
    B.build()
    if night:
        try:
            import bpy
            for (x, y, z, fx, fy) in points:
                L = bpy.data.lights.new("mz_lant", "POINT")
                L.energy = energy
                L.color = (1.0, 0.78, 0.45)
                L.shadow_soft_size = 0.8
                ob = bpy.data.objects.new("mz_lant", L)
                bpy.context.scene.collection.objects.link(ob)
                ob.location = (x + fx * 1.6, y + fy * 1.6, z)
        except Exception:
            pass


def fill_lights(points, color=(0.72, 0.8, 1.0)):
    """Soft shadowless moon fills so faces read at night: (x, y, z, energy)."""
    try:
        import bpy
        for (x, y, z, e) in points:
            L = bpy.data.lights.new("mz_fill", "POINT")
            L.energy = e
            L.color = color
            L.shadow_soft_size = 6.0
            L.use_shadow = False
            ob = bpy.data.objects.new("mz_fill", L)
            bpy.context.scene.collection.objects.link(ob)
            ob.location = (x, y, z)
    except Exception:
        pass


HOUSE_COLS = ("#f4d58d", "#9fd3e6", "#f2a7a0", "#c9e4a6", "#e8d1f2", "#ffffff")
ROOF_COLS = ("#b5452f", "#3f5f8a", "#6b4a2f", "#2f6b4a")


def houses(B, m, rng, spots, night=False):
    """Simple chunky houses: spots (x, y, yaw_deg in 0/90/180/270, scale). Front door faces local +y."""
    win = emit_mat("mz_window", "#ffd98a", 2.4 if night else 0.6)
    for (x, y, yaw, s) in spots:
        w, d, h = 12 * s, 10 * s, 8 * s
        if yaw % 180:
            w, d = d, w
        body = mat("mz_house_%d" % (len(HOUSE_COLS) and rng.randrange(len(HOUSE_COLS))), rng.choice(HOUSE_COLS), 0.8)
        roof = mat("mz_roof", rng.choice(ROOF_COLS), 0.75)
        B.box((x, y, h / 2), (w, d, h), body)
        for k in range(3):                                          # stepped roof (blocky, Roblox style)
            B.box((x, y, h + 0.6 + k * 1.2), (w + 1 - k * (w / 4), d + 1 - (k * d / 4 if yaw % 180 else 0),
                                                1.2), roof)
        fx, fy = {0: (0, 1), 90: (-1, 0), 180: (0, -1), 270: (1, 0)}[int(yaw) % 360]
        for off in (-0.28, 0.28):
            px = x + fx * (d / 2 + 0.05) + (fy * off * w if fy else 0)
            py = y + fy * (d / 2 + 0.05) + (fx * off * w if fx else 0)
            if fx:
                px, py = x + fx * (w / 2 + 0.05), y + off * d
            B.box((px, py, h * 0.55), (0.3 if fx else 2.2 * s, 2.2 * s if fx else 0.3, 2.0 * s), win)
        dx = x + fx * ((w if fx else d) / 2 + 0.06)
        dy = y + fy * ((d if fy else w) / 2 + 0.06)
        B.box((dx, dy, 1.8 * s), (0.3 if fx else 1.8 * s, 1.8 * s if fx else 0.3, 3.6 * s), m["wood"])


def corridor(B, m, rng, y0, y1, half=10.0, gaps_left=(), gaps_right=(), cut=True, seed=21, grid_y=None):
    """A straight hall along y through the origin (x -half..half), 3-stud walls with openings (y ranges), a
    parallel hall beyond each wall (so a cutaway shows more maze, not void) and the random maze beyond that.
    The two side walls are cutaways: hidden whenever the camera is behind them (side angles work)."""
    from sets import cutaway

    def side(sx, gaps):
        W = Batch("mz_side_%s" % ("L" if sx < 0 else "R"))
        x0, x1 = sorted((sx * half, sx * (half + T)))
        ys = [y0] + [v for g in sorted(gaps) for v in g] + [y1]
        for a, b in zip(ys[::2], ys[1::2]):
            wall(W, m, x0, a, x1, b)
            ivy_x(W, m, rng, a, b, sx * half, H, -sx, n=max(1, int((b - a) / 14)))
        if cut:
            cutaway(W.build(), (sx * half, 0, 0), (-sx, 0, 0), margin=0.6)
        else:
            W.build()

    side(-1, gaps_left)
    side(1, gaps_right)
    gy0, gy1 = grid_y or (y0, y1)
    outer = half + T + 16.0                              # parallel halls are 16 wide
    r = random.Random(seed)
    for sx in (-1, 1):                                   # cross walls in the parallel halls
        y = gy0 + r.uniform(8, 30)
        while y < gy1 - 8:
            a, b = sorted((sx * (half + T), sx * outer))
            if abs(y) > 14:
                wall(B, m, a, y - T / 2, b, y + T / 2)
            y += r.uniform(26, 60)
    grid(B, m, rng, outer, gy0, outer + 16 * 13, gy1, 16.0, seed=seed + 1)
    grid(B, m, rng, -outer - 16 * 13, gy0, -outer, gy1, 16.0, seed=seed + 2)
    lant = [(sx * half, y, 8.0, -sx, 0) for sx in (-1, 1) for y in range(int(y0) + 12, int(y1) - 6, 22)
            if not any(g0 - 2 < y < g1 + 2 for g0, g1 in (gaps_left if sx < 0 else gaps_right))]
    return lant


DOOR_W, DOOR_H = 3.6, 5.6          # the tiny door in the outer wall (a kid fits; tiny next to a 36-stud wall)


def tiny_door_wall(B, m, y0, y1, x_extent=262.0, face=1, sign=True):
    """Outer wall slab y0..y1 across x with the tiny door opening at x = 0, a stone frame on the `face` side
    (+1 = the +y side) and, if sign, a red NO RUNNING plaque over it. The door leaf itself is a plan prop
    ("door_leaf", hinge at its x = 0 edge) so it can swing open."""
    import sets_school as K
    hw = DOOR_W / 2
    wall(B, m, -x_extent, y0, -hw, y1)
    wall(B, m, hw, y0, x_extent, y1)
    B.box((0, (y0 + y1) / 2, DOOR_H + (H - DOOR_H) / 2), (DOOR_W + 0.02, y1 - y0, H - DOOR_H), m["stone"])
    yf = y1 if face > 0 else y0
    fr = mat("mz_frame", "#6b7076", 0.85)
    for sx in (-1, 1):
        B.box((sx * (hw + 0.35), yf + face * 0.25, DOOR_H / 2), (0.7, 0.5, DOOR_H), fr)
    B.box((0, yf + face * 0.25, DOOR_H + 0.35), (DOOR_W + 1.4, 0.5, 0.7), fr)
    B.box((0, (y0 + y1) / 2, 0.05), (DOOR_W, y1 - y0, 0.1), m["groove"])              # threshold
    if sign:
        red = mat("mz_sign_red", "#dc2626", 0.5)
        B.box((0, yf + face * 0.2, DOOR_H + 1.9), (4.6, 0.25, 1.5), red)
        B.box((0, yf + face * 0.12, DOOR_H + 1.9), (4.9, 0.12, 1.8), mat("mz_sign_rim", "#f8fafc", 0.5))
        rot = (1.5708, 0, 3.14159) if face > 0 else (1.5708, 0, 0)
        K.text("NO RUNNING", (0, yf + face * 0.36, DOOR_H + 1.9), 0.62, "#ffffff", rot=rot)
