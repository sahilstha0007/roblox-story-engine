# Character Engine Quality Constraints

The bar for `bounce/characters/` (R6 + R15 PBR characters). These are enforced by `--check` tests and by
inspecting renders, not by prose. Never lower a threshold or skip a shot to make a check pass; fix the cause.

## Non-negotiables

- Universal PBR is the default on both R6 and R15. Manhwa/cel shading stays optional legacy only.
- Legacy avatars (`avatar.json`, including `prashna_r15`) stay loadable; `rbx_import.py` and `blender_render.py`
  keep working.
- No measured claim without the command and its output. No "done" without looking at the rendered images.

## Cloth quality (main focus)

Measured on the template-space maps from `clothing.synthesize_maps` (before the 2K atlas warp):

| Gate | Threshold | Baseline (2026-12-25) |
|---|---|---|
| Cloth normal-map xy deviation std | ≥ 0.04 | 0.0036 |
| Roughness std | ≥ 0.03 | 0.012 |
| Albedo high-frequency detail std | ≥ 0.015 | 0.0039 |
| AO floor | ≥ 0.45 | 0.42+ |
| Atlas resolution | 2048×1024 | OK |

Every tiled fabric preset used by outfits (`cotton`, `denim`, `leather`, `satin`, `fur`, `canvas`) must pass
the normal/roughness/albedo gates, with a direction that matches the material (plain weave, diagonal twill,
directional satin, grain, pile, duck canvas).

Construction visible in the shirt macro shot: weave, collar/placket, buttons, pocket, seam/topstitch, cuff/hem.
The `macro` shot must frame the chest placket/pocket area and use raking key light so the weave reads at 100%.

## Rig + character gates

- R6: 6 body parts, 20 attachment points, shirt/pants atlas mapped to the 585×559 template panels.
- R15 base: 15 parts, 20 attachments, `manhwa_look.py` untouched and optional.
- Hero R15 (Stage 3 target): 7.5–8 heads proportions, 20–30k verts, 5 fingers per hand, 9 readable
  expressions, 4–6 hair styles, 1080×1920 hero sheet (front, 3/4, side, back, face, cloth macro), 3 scene
  presets (studio, street_day, rooftop_dusk).
- Hero sheet inspection: no clipping/floating parts, hair covers scalp, shoes grounded, face readable at
  close-up, PBR roughness plausible, no pure black/white traps.

## Process gates

- Lookdev loop per milestone: grey/blockout pass → base materials → neutral light rig → beauty light → screenshot
  → gap list → iterate, changing one major variable per pass.
- QA verdict (SHIP / SHIP WITH NOTES / NO-SHIP) with screenshots before committing a milestone.
- `python -m bounce.characters.render check` must pass before push. Module `--check` tests must include the
  numeric gates above.
