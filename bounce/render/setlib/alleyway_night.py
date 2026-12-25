"""alleyway_night: Lookism wet urban alleyway with neon signs, vending machine, fence, and overhead lines."""
from sets import Batch, mat, emit_mat, _brick_mat, plane, sun, point


def build(rng, lk):
    # Wet reflective alley asphalt
    wet = mat("al_wet_asphalt", "#191b22", rough=0.22, spec=0.75)
    brick = _brick_mat("al_brick", "#4a2520", "#341915", "#5a4d48", scale=1.8)
    dark_conc = mat("al_conc", "#2a2d36", 0.72)
    metal = mat("al_metal", "#3f4654", 0.45, spec=0.6)
    neon_pink = emit_mat("al_neon_pink", "#ff2e88", 5.5)
    neon_cyan = emit_mat("al_neon_cyan", "#00e5ff", 5.0)
    neon_amber = emit_mat("al_neon_amber", "#fbbf24", 4.5)
    vend_glow = emit_mat("al_vend_scr", "#38bdf8", 3.5)

    plane("al_ground", -200, -200, 200, 200, 0.0, wet)

    B = Batch("al_walls")
    # Back alley wall + upper brick tenements (y = -8.5 .. -24; y > +4 left completely clear for 9:16 cameras!)
    B.box((-18.0, -14.0, 10.0), (24.0, 11.0, 20.0), brick)
    B.box((16.0, -14.0, 12.0), (28.0, 11.0, 24.0), dark_conc)
    # Alley dead-end / side return walls enclosing horizon
    B.box((-32.0, -4.0, 9.0), (10.0, 24.0, 18.0), dark_conc)
    B.box((32.0, -4.0, 9.0), (10.0, 24.0, 18.0), brick)
    B.box((0.0, -24.0, 13.0), (68.0, 8.0, 26.0), dark_conc)

    # Glowing neon signboards mounted on back buildings
    B.box((-14.0, -8.35, 6.8), (5.2, 0.3, 1.8), neon_pink)
    B.box((-2.0, -8.35, 8.4), (3.6, 0.3, 4.2), neon_cyan)
    B.box((11.0, -8.35, 6.4), (4.8, 0.3, 1.5), neon_amber)

    # Glowing vending machine tucked against back wall (x = 4.5, y = -7.2)
    B.box((4.5, -7.2, 2.3), (2.4, 1.6, 4.6), dark_conc)
    B.box((4.5, -6.38, 2.7), (1.7, 0.12, 2.2), vend_glow)

    # Chain-link fence posts & rails along x = -11..-3, y = -8.0
    for fx in range(-11, -2, 2):
        B.box((fx, -8.0, 2.2), (0.16, 0.16, 4.4), metal)
    B.box((-7.0, -8.0, 4.3), (8.2, 0.14, 0.14), metal)
    B.box((-7.0, -8.0, 2.2), (8.2, 0.12, 0.12), metal)

    # Overhead power lines & utility poles
    for px in (-20.0, 20.0):
        B.box((px, -8.2, 6.5), (0.4, 0.4, 13.0), metal)
    for pz in (10.5, 11.4):
        B.box((0.0, -8.2, pz), (40.0, 0.06, 0.06), metal)

    B.build()

    # Moody moonlight + neon pink/cyan rim lights
    sun(elev=42, az=32, color="#8fa8ff", energy=2.0, angle=2.5)
    point((-12.0, -6.0, 5.5), "#ff2e88", energy=320.0, radius=1.0)
    point((4.5, -5.0, 4.0), "#00e5ff", energy=280.0, radius=1.0)
    point((0.0, 5.0, 6.5), "#cbd5e1", energy=160.0, radius=3.5)
