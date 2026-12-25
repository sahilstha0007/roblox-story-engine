"""j_high: Lookism J High School courtyard & Seoul urban perimeter set."""
import math
import sets_school as K
from sets import Batch, mat, emit_mat, _brick_mat, concrete_mat, asphalt_mat, plane, sun, point


def build(rng, lk):
    concrete = concrete_mat("jh_concrete", "#b4b2b8")
    asphalt = asphalt_mat("jh_asphalt")
    dark_conc = mat("jh_dark_conc", "#6e717a", 0.85)
    wall_conc = mat("jh_wall", "#c7c5cc", 0.82)
    brick = _brick_mat("jh_brick", "#8f4338", "#75352c", "#c8bcb4", scale=1.6)
    trim = mat("jh_trim", "#e8e6ea", 0.55)
    frame = mat("jh_frame", "#262932", 0.45)
    glass = emit_mat("jh_glass", "#9ec5e8", 0.75)
    metal = mat("jh_metal", "#3b404d", 0.42, spec=0.65)
    lamp_glow = emit_mat("jh_lamp", "#ffe5b0", 3.5)
    line_w = mat("jh_white", "#ecebe6", 0.65)

    # Paved courtyard & street
    plane("jh_ground", -220, -220, 220, 220, 0.0, concrete)
    G = Batch("jh_pave")
    G.box((0.0, 5.5, 0.015), (160.0, 11.0, 0.03), asphalt)
    for k in range(-12, 13):
        G.box((k * 4.5, 5.5, 0.035), (2.4, 0.25, 0.01), line_w)
    G.box((0.0, -0.2, 0.05), (160.0, 0.5, 0.10), trim)
    G.build()

    # Main 3-storey J High School building (y = -28)
    B = Batch("jh_building")
    Y0, W, H = -28.0, 68.0, 26.0
    B.box((0.0, Y0 - 10.0, H * 0.5), (W, 20.0, H), wall_conc)
    # Brick center entrance bay & roof parapet
    B.box((0.0, Y0 - 0.8, H * 0.5), (18.0, 2.5, H + 1.5), brick)
    B.box((0.0, Y0, H + 0.5), (W + 1.2, 2.0, 1.0), dark_conc)
    # Rooftop fence rails
    for x in range(-32, 34, 4):
        B.box((x, Y0 + 0.4, H + 1.8), (0.18, 0.18, 1.8), metal)
    B.box((0.0, Y0 + 0.4, H + 2.6), (W, 0.18, 0.18), metal)

    # 3 rows of Korean classroom windows
    for rz in (5.2, 12.8, 20.4):
        for k in range(-6, 7):
            wx = k * 5.0
            if abs(wx) < 8.5 and rz < 14.0:
                continue
            B.box((wx, Y0 + 0.15, rz), (3.8, 0.3, 4.2), frame)
            B.box((wx, Y0 + 0.26, rz), (3.3, 0.15, 3.7), glass)
            B.box((wx, Y0 + 0.30, rz), (0.14, 0.15, 3.7), frame)

    # School entrance canopy & doors
    B.box((0.0, Y0 + 2.4, 8.6), (16.0, 5.2, 0.8), dark_conc)
    for sx in (-6.5, 6.5):
        B.box((sx, Y0 + 4.2, 4.2), (1.0, 1.0, 8.4), trim)
    B.box((0.0, Y0 + 0.4, 3.8), (9.0, 0.3, 7.6), frame)
    B.box((0.0, Y0 + 0.5, 3.6), (7.6, 0.15, 7.0), glass)

    # Flanking urban courtyard buildings closing the horizon completely
    B.box((-48.0, -18.0, 12.0), (24.0, 22.0, 24.0), brick)
    B.box((48.0, -18.0, 13.0), (24.0, 22.0, 26.0), dark_conc)
    B.box((-54.0, 4.0, 8.0), (14.0, 26.0, 16.0), wall_conc)
    B.box((54.0, 4.0, 8.0), (14.0, 26.0, 16.0), brick)

    # J High front courtyard low wall & gate pillars (at y = -11.5, leaving central 22-stud gate open)
    for side in (-1, 1):
        B.box((side * 24.0, -11.5, 1.6), (24.0, 0.9, 3.2), brick)
        B.box((side * 24.0, -11.5, 3.35), (24.4, 1.2, 0.3), trim)
        # Gate pillar + sign backing
        B.box((side * 11.5, -11.5, 2.8), (1.8, 1.8, 5.6), dark_conc)
        # Courtyard streetlamps
        B.box((side * 16.0, -9.5, 4.5), (0.3, 0.3, 9.0), metal)
        B.box((side * 16.0, -9.5, 9.2), (1.2, 0.8, 0.5), lamp_glow)

    # Overhead J HIGH SCHOOL sign arch across entrance canopy
    B.box((0.0, Y0 + 4.8, 10.6), (18.5, 0.6, 2.6), frame)
    B.build()

    K.text("J HIGH SCHOOL", (0.0, Y0 + 5.2, 10.6), 1.55, "#f4f4f0", emit=0.25)

    # Opposite-street Korean storefronts & urban buildings (y = +26) closing +Y horizon
    OPP = Batch("jh_opp_row")
    for ox, oy, ow, od, oh, m in (
        (-42.0, 26.0, 26.0, 16.0, 18.0, brick),
        (-14.0, 28.0, 24.0, 16.0, 15.0, wall_conc),
        (14.0, 27.0, 26.0, 16.0, 20.0, dark_conc),
        (42.0, 26.0, 26.0, 16.0, 16.0, brick),
    ):
        OPP.box((ox, oy, oh * 0.5), (ow, od, oh), m)
        for wz in (4.5, 10.5):
            for kx in (-7.0, 0.0, 7.0):
                OPP.box((ox + kx, oy - od * 0.5 - 0.1, wz), (3.4, 0.2, 3.0), glass)
    OPP.build()

    # Trees flanking the courtyard
    for tx, ty in ((-22.0, -15.0), (22.0, -15.0), (-30.0, -6.0), (30.0, -6.0)):
        K._round_tree(Batch(f"jh_tree_{int(tx)}"), tx, ty, 1.25, mat("jh_leaf", "#3a6b3c", 0.82),
                      mat("jh_trunk", "#4b3629", 0.88), rng)

    # Moody late-afternoon Lookism key-art lighting
    sun(elev=26, az=-38, color="#ffdcb8", energy=2.9, angle=2.2)
    point((0.0, -8.0, 7.0), "#dbeafe", energy=220.0, radius=4.0)
