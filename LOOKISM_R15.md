# Lookism cast — R15 conversion

Date: 2026-12-17. Converted all 16 Lookism R6 characters to R15 format.

## Research: heights (official Lookism wiki)

| character | height (cm) | build/notes |
|---|---|---|
| mira | 165 | petite, navy skirt, white blouse |
| mrs_park | ~160 | short & wide, beige cardigan, floral dress |
| daniel (original body) | 170 (post-diet) / 179 (post-Gun) | shortest boy, glasses, white shirt |
| daniel_new (second body) | 182 | tall, clean-cut, black suit |
| hyeji | ~168 | bully girl, long black hair, red tie |
| mae | ~168 | blonde, red tie, navy skirt |
| beom | ~175 | glasses, music student |
| soojin | ~168 | black bow, navy skirt |
| johan | 187 | pastel pink hair, white shirt, chest pockets |
| james | 186-188 | swept-back blonde, tailored black suit |
| jake | 194 | tallest, messy fringe, black suit |
| goo | 191 | blonde, glasses, floral dark shirt, no scars |
| zack | 185 | muscular, spiky black hair, white open shirt |
| logan | 188 | flabby-yet-buff, blonde slicked hair, jacket |
| vasco | 187 | heavily muscled, tattoos on arms/chest, beard, scar over right eye |
| gun | 192-193 | lean muscular, scars (brow, chest, back), arm tattoos, black sclera |

## Scars / distinct marks

- Gun Park: diagonal scar through left brow (from Goo), cross scar on left pectoral (from Goo), horizontal scar across chest (from Eli Jang), scar from Jerry Kwon, diagonal marks on back, full-sleeve arm tattoos (roses, tiger, eye-in-triangle, lettering). Black eyes with white irises.
- Vasco: Japanese-style tattoos on both arms and chest (cover middle-school bullying scars), beard/mustache, scar crossing right eye (from Gangdong fights).
- Goo Kim: no scars or tattoos (contrast with Gun).
- Daniel (original body): chubby pre-diet (123kg -> 73kg), now lean.

## Aesthetics (distinct per character)

Each character has a different combination of: height/build, skin tone, hair (color/style/accessory), outfit (style/color), shoes, and face. No two share the same hair+face+outfit. See tools/lookism_cast_specs.py for full specs.

## What was built

- 16 new R15 avatars under assets/avatars_classic/<name>_r15, using prashna_r15 as mesh/texture template.
- Per-character body proportions (height/build/depth/head scale) baked into mesh verts, centers and pivots (tools/lookism_r15_convert.py).
- Per-character textures: limb_skin.png (skin color), limb_dress.png (outfit color), limb_shoes.png (shoe color), limb_head.png (skin + face patch), plus hair accessory copied from R6.
- Verified assembly renders for daniel_r15, gun_r15, mira_r15.

## Limits

- Outfits are solid colors (no per-region painting like the R6 cast). Future work: adapt lookism_cast_paint.py for R15 per-limb UVs.
- Faces are pasted as square patches on limb_head.png (not UV-integrated).
- Hair meshes reused from R6 (high-detail Roblox accessory meshes).

## Reconciled spec pass (19 Dec 2026)

- Per-character spec files: `avatars_r15/<id>.json` (16 named) + `avatars_r15/students.json`
  (8 generic variants mapped to bundled cast -- no new meshes, per engine rule).
  Generator: `tools/lookism_r15_specs.py`. Each file carries: id/display name/age,
  engine build (preset, mesh factors, skin, shoes, hair, outfit_spec), the requested
  Roblox `HumanoidDescription` scales as Studio-only documentation, face style,
  accessories by slot, clothing, marks, animation style, voice profile, personality,
  canonical flags, rule-wins conflicts, and TODOs (no invented catalog IDs).
- Rule wins over the request's Roblox fields: engine R15 = meshes in
  `assets/avatars_r15/<id>_r15/` built by `tools/r15_cast.py` from
  `tools/r15_male.py` / `r15_female.py`. Bundled ids `ben/remy/jax/mom/mia` were not
  overwritten (`daniel`, `daniel_new`, `logan`, `zack`, `mrs_park`, `mira`).
  Per-character animation clips and voices do not exist in this engine (clip-level
  narration, generic locomotion) -- recorded as staging/voice notes only.
- New painted marks (tools/lookism_r15_paint.py): Daniel cheek bruise + scraped
  knuckles, Gun brow scar + chest cross/horizontal scars, Vasco right-eye scar.
  Rebuilt all 17 with `python3 tools/r15_cast.py all`; QA:
  `python3 tools/r15_qa.py --only manhwa_lineup,manhwa_faces` ->
  `bounce/out/qa/r15_lineup_manhwa.png`, `bounce/out/qa/manhwa_face_closeup_grid.png`.
- Roblox Studio unlocks (only if porting specs to a real place): aggregate requested
  HeightScale 0.80-1.02, WidthScale 0.85-1.00, HeadScale 0.95-1.00,
  BodyTypeScale 0.2-0.9, ProportionScale 0.2-0.9. Widen HeightScale min to <=0.80
  (0.75 for margin) and WidthScale min to <=0.85 in Game Settings > Avatar /
  Avatar Settings > Body > Build > Custom Build. Head/BodyType/Proportion need no unlock.
- Open decisions flagged in the spec files: Mae gender (engine female vs canon-sheet boy),
  James era (DG pink build vs current black-suit), Daniel_new shoe colour.