"""basantapur: enclosed Basantapur Durbar Square (Kathmandu) courtyard set."""
import math
from sets import Batch, mat, emit_mat, _brick_mat, plane, sun, point


def _pagoda_tier(B, cx, cy, z0, w, d, h, wall_m, wood_m, roof_m, gold_m):
    """One Newari pagoda tier: brick core, corner pillars, carved struts, and sloped roof."""
    B.box((cx, cy, z0 + h * 0.5), (w, d, h), wall_m)
    for sx in (-1, 1):
        for sy in (-1, 1):
            B.box((cx + sx * (w * 0.5 + 0.35), cy + sy * (d * 0.5 + 0.35), z0 + h * 0.5),
                  (0.45, 0.45, h), wood_m)
    # Carved timber roof struts (tundal) along front & back
    rz = z0 + h
    for k in (-1, 0, 1):
        B.box((cx + k * (w * 0.32), cy + d * 0.5 + 0.55, rz - 0.35), (0.28, 0.9, 0.35), wood_m)
    for i, (rw, rd, rh) in enumerate(((w + 4.4, d + 4.4, 0.42), (w + 3.2, d + 3.2, 0.42), (w + 2.0, d + 2.0, 0.42))):
        B.box((cx, cy, rz + 0.21 + i * 0.40), (rw, rd, rh), roof_m)
    B.box((cx, cy, rz + 1.40), (w + 1.1, d + 1.1, 0.20), gold_m)
    return rz + 1.50


def _shophouse(B, cx, cy, w, d, h, wall_m, white_m, wood_m, roof_m, glow_m):
    """Multi-story Newari brick facade with carved Ankhi Jhyal windows and tiled roof."""
    B.box((cx, cy, h * 0.5), (w, d, h), wall_m)
    B.box((cx, cy + d * 0.5 + 0.05, 1.1), (w - 0.4, 0.15, 2.2), white_m)
    # Wooden arcade pillars
    n_pil = max(2, int(w // 4.5))
    for i in range(n_pil):
        px = cx - w * 0.38 + i * (w * 0.76 / max(1, n_pil - 1))
        B.box((px, cy + d * 0.5 + 0.55, 1.4), (0.35, 0.35, 2.8), wood_m)
    # Windows across upper stories
    for wz in (4.5, 8.0):
        if wz + 1.5 < h:
            for i in range(3):
                wx = cx - w * 0.30 + i * (w * 0.30)
                B.box((wx, cy + d * 0.5 + 0.08, wz), (1.9, 0.25, 2.2), wood_m)
                B.box((wx, cy + d * 0.5 + 0.15, wz), (1.2, 0.15, 1.4), glow_m)
    # Overhanging tiled roof
    B.box((cx, cy, h + 0.35), (w + 1.8, d + 1.8, 0.65), roof_m)
    B.box((cx, cy, h + 0.95), (w + 0.6, d + 0.6, 0.60), roof_m)


def build(rng, lk):
    pave = _brick_mat("basantapur_pave", "#a45e4a", "#8a4a39", "#c9b29d", scale=1.5)
    stone_walk = _brick_mat("basantapur_walk", "#9a9287", "#847c72", "#b7afa4", scale=1.2)
    brick = _brick_mat("basantapur_brick", "#984333", "#7b3325", "#c5a994", scale=2.2)
    wood = mat("basantapur_wood", "#3c2317", 0.78)
    roof = mat("basantapur_roof", "#5c2b21", 0.72)
    gold = mat("basantapur_gold", "#dfb040", 0.28, spec=0.80)
    stone = mat("basantapur_stone", "#8c867f", 0.85)
    whitewash = mat("basantapur_white", "#e6ddd0", 0.82)
    lantern_glow = emit_mat("basantapur_lantern", "#ffd28a", 3.5)
    window_warm = mat("basantapur_win", "#2a1b14", 0.55)
    marigold = mat("basantapur_marigold", "#f59e0b", 0.75)
    leaf = mat("basantapur_leaf", "#2f6b32", 0.80)

    # 1. Brick plaza floor + central stone promenade along running corridor (y in [-2.6, 2.6])
    plane("basantapur_ground", -200, -200, 200, 200, 0.0, pave)
    B_floor = Batch("basantapur_promenade")
    B_floor.box((0.0, 0.0, 0.01), (120.0, 5.2, 0.02), stone_walk)
    B_floor.box((0.0, -2.75, 0.04), (120.0, 0.35, 0.08), stone)
    B_floor.box((0.0, 2.75, 0.04), (120.0, 0.35, 0.08), stone)
    B_floor.build()

    B = Batch("basantapur_arch")

    # 2. Hero 3-tiered Pagoda Temple (Maju Dega style) at (0, -20)
    tx, ty = 0.0, -20.0
    for i, (pw, pd, ph) in enumerate(((19.5, 17.5, 1.4), (15.8, 13.8, 1.3), (12.2, 10.6, 1.2))):
        B.box((tx, ty, i * 1.3 + ph * 0.5), (pw, pd, ph), brick)
    for s in range(5):
        B.box((tx, ty + 7.4 + s * 0.7, 0.35 + (4 - s) * 0.7), (4.8, 0.8, 0.7), stone)
    z = 3.9
    z = _pagoda_tier(B, tx, ty, z, 8.6, 7.6, 4.2, brick, wood, roof, gold)
    # Ornate golden doorway (torana) on front face
    B.box((tx, ty + 3.95, 5.7), (2.4, 0.3, 3.0), wood)
    B.box((tx, ty + 4.10, 7.3), (2.9, 0.25, 0.8), gold)
    z = _pagoda_tier(B, tx, ty, z, 6.4, 5.6, 3.4, brick, wood, roof, gold)
    z = _pagoda_tier(B, tx, ty, z, 4.4, 3.8, 2.8, brick, wood, roof, gold)
    B.cone((tx, ty, z + 1.4), 0.75, 0.08, 2.8, gold, sides=8)

    # 3. Hanuman Dhoka Palace Wing (screen-left) & Shophouse Enclosure
    _shophouse(B, -21.0, -17.5, 17.0, 10.0, 11.0, brick, whitewash, wood, roof, window_warm)
    _shophouse(B, -39.0, -15.5, 16.0, 10.0, 10.0, whitewash, brick, wood, roof, window_warm)
    _shophouse(B, -47.0, -4.0, 10.0, 18.0, 9.5, brick, whitewash, wood, roof, window_warm)

    # 4. Right Shrine Pavilion & Newari Shophouses (screen-right)
    rx, ry = 20.5, -17.0
    B.box((rx, ry, 1.0), (10.0, 9.0, 2.0), brick)
    z_r = _pagoda_tier(B, rx, ry, 2.0, 6.0, 5.4, 3.6, brick, wood, roof, gold)
    B.cone((rx, ry, z_r + 0.9), 0.45, 0.06, 1.8, gold, sides=8)
    _shophouse(B, 37.5, -16.0, 16.0, 10.0, 10.5, brick, whitewash, wood, roof, window_warm)
    _shophouse(B, 46.5, -4.0, 10.0, 18.0, 9.5, whitewash, brick, wood, roof, window_warm)

    # 5. Back Courtyard Perimeter Facades (closes the horizon completely!)
    for bx, bw, bh in ((-31.0, 16.0, 12.0), (-14.0, 16.0, 11.0), (14.0, 16.0, 11.5), (31.0, 16.0, 12.5)):
        _shophouse(B, bx, -31.0, bw, 9.0, bh, brick, whitewash, wood, roof, window_warm)

    # 5b. South / +Y perimeter (behind the default camera position) — Newari shophouses
    # and a small chowk/piazza wall so reverse shots never stare into an empty horizon.
    south_row = [
        (-36.0, 30.0, 15.0, 11.0, brick, whitewash, wood, roof, window_warm),
        (-19.0, 28.0, 15.0, 12.0, whitewash, brick, wood, roof, window_warm),
        (-2.0,  29.0, 15.0, 12.5, brick, whitewash, wood, roof, window_warm),
        (15.0,  28.0, 15.0, 11.0, whitewash, brick, wood, roof, window_warm),
        (32.0,  30.0, 14.0, 12.0, brick, whitewash, wood, roof, window_warm),
    ]
    for sx, sy, sw, sh, wmat, w2, wwood, wr, wglow in south_row:
        _shophouse(B, sx, sy, sw, 9.0, sh, wmat, w2, wwood, wr, wglow)

    # 5c. Corner fillers — close the diagonal gaps between the N/S rows and E/W flanks
    # (e.g. the NW corner the gun closeup at az~-68deg looks straight through).
    _shophouse(B, -44.0, -28.0, 14.0, 9.0, 11.5, whitewash, brick, wood, roof, window_warm)   # NW
    _shophouse(B,  44.0, -28.0, 14.0, 9.0, 11.0, brick, whitewash, wood, roof, window_warm)    # NE
    _shophouse(B, -44.0,  22.0, 13.0, 10.0, 11.0, brick, whitewash, wood, roof, window_warm)   # SW
    _shophouse(B,  44.0,  24.0, 13.0, 10.0, 11.5, whitewash, brick, wood, roof, window_warm)   # SE

    # 6. Stone guardian plinths & marigold planters flanking the temple steps
    for lx in (-5.8, 5.8):
        B.box((lx, -10.5, 0.8), (1.7, 1.7, 1.6), stone)
        B.box((lx, -10.5, 2.1), (1.0, 1.1, 1.0), stone)
    for mx in (-10.5, 10.5):
        B.box((mx, -11.2, 0.45), (2.2, 1.4, 0.9), brick)
        B.box((mx, -11.2, 1.05), (1.9, 1.1, 0.45), leaf)
        B.box((mx, -11.2, 1.32), (1.7, 0.9, 0.28), marigold)

    # 7. Warm brass hanging lanterns along palace/temple eaves
    for lx, ly, lz in ((-16.0, -12.0, 3.6), (-25.0, -12.0, 3.6), (16.5, -12.0, 3.6), (24.5, -12.0, 3.6)):
        B.box((lx, ly, lz), (0.45, 0.45, 0.65), lantern_glow)

    B.build()

    # 8. High overhead Tibetan/Nepali prayer flags
    flags = Batch("basantapur_flags")
    fcols = [
        mat("flag_b", "#2563eb", 0.7),
        mat("flag_w", "#f1f5f9", 0.7),
        mat("flag_r", "#dc2626", 0.7),
        mat("flag_g", "#16a34a", 0.7),
        mat("flag_y", "#eab308", 0.7),
    ]
    for i in range(22):
        fx = -16.5 + i * 1.55
        fz = 11.8 - 1.1 * math.sin(math.pi * i / 21.0)
        flags.box((fx, -13.0, fz), (0.85, 0.06, 0.95), fcols[i % len(fcols)])
    flags.build()

    # Golden-hour key sun + soft warm courtyard fill
    sun(elev=24, az=-42, color="#ffd5a0", energy=3.1, angle=2.5)
    for lx in (-6.0, 6.0):
        point((lx, -10.0, 4.0), "#ffc988", energy=240.0, radius=1.2)
    point((0.0, 8.0, 7.5), "#dbeafe", energy=180.0, radius=4.0)
