---
name: fetch-items
description: Find and download Roblox catalog items (hair, hats, face/neck/back accessories) into the character item library, and fit them properly onto R6 or R15 characters so hair and hats clear the head and body. Use when the user wants a Roblox item, hair, hat, glasses or accessory from the catalog, wants to search Roblox items, or says their fetched hair/accessory clips, sinks into the head or pokes through the body.
---

# Fetch and fit Roblox items

Two steps: **fetch** a catalog item into the library (`assets/characters/items/<id>/`), then **fit** it onto a
character. Everything is plain commands; run them yourself and only ask the user for a key when a new download needs one.

## 1. Search (no key needed)

```
python -m bounce.characters.render search "curly brown hair"
```

Roblox rate-limits searches quickly (HTTP 429). If that happens, wait a minute, or ask the user for a direct
catalog link / item id instead. `info` shows the name, type and whether it is already in the library:

```
python -m bounce.characters.fetch info <id or catalog url>
```

## 2. Fetch (needs a free Roblox API key in `keys.env`)

```
python -m bounce.characters.fetch <id or https://www.roblox.com/catalog/...> [--force]
```

- Writes `assets/characters/items/<id>/item.json` plus `texture.png` (if the mesh has one) and `thumb.png`
  (best-effort catalog image).
- Needs `ROBLOX_API_KEY` in `keys.env` with the `legacy-asset:manage` permission (steps: `CHARACTERS.md`,
  "Using Roblox items"). If it is missing, the command stops with `NeedKey` and the setup steps; tell the user
  where to paste the key, never ask for their password or cookie.
- Item kinds and the attachment each snaps to: hair/hat -> `HairAttachment`/`HatAttachment` (head top),
  face/neck/back/front/waist/shoulder -> the matching torso attachment. The model's own Attachment wins.
- Without an API key, a fetched item can still be tested from a local `item.json` + texture folder or an
  inline `item` dict in a character spec.

## 3. Fit (always run after fetching)

```
python -m bounce.characters.fit <avatar_dir> [--margin 0.02]          refit all accessories in avatar.json
python -m bounce.characters.fit --item <id|path> --rig R6|R15         inspect one fitted item
```

What fit does, in order:
1. Re-anchors a canonical (R6 part-local) item to the target rig's attachment point (R15 moves it onto the
   R15 head/torso local offset).
2. Pushes every vertex inside the head ellipsoid (head bbox + margin) or inside the body volume (R6 boxes,
   R15 part ellipsoids + margin) to the nearest exit that is clear of **all** volumes at once, so long hair,
   ponytails and back items stop sinking into the skull or poking through the torso and arms.
3. Rebuilds smooth normals. Glasses/lenses are skipped (they sit in front of the face on purpose).
4. Idempotent: running it twice does not move vertices again. `--margin` controls how far clear of the surface
   items sit (default 0.02 studs; raise to ~0.04 for thick hair).

## 4. Use the item in a character

In a character spec JSON (`bounce.characters.render build spec.json`):

```
"accessories": [{"type": "item", "id": 119537025570923}, {"type": "hair", "style": "curtain"}]
```

or a bare catalog id `119537025570923`. `build_r6` copies the texture into the avatar folder, applies the
tint/material preset (or the texture with alpha), and fits the item automatically onto the rig. Optional
per-item fields: `color` (tint hex), `preset` (PBR material preset for untextured items), `margin`,
`head_clear`, `body_clear`.

For an existing avatar, run `fit <avatar_dir>` after editing its accessories. Then render and look at the
result before saying it is done:

```
python -m bounce.characters.render render <avatar_dir> --sheet hero --scene studio --out <sheet.png>
```

Look at the face close-up and front shots for gaps, bangs covering the eyes, hair through the shoulders, or
hat brim clipping the face. Raise `--margin` or switch the attachment if an item still clips.

## Checks (no network, no Blender)

```
python -m bounce.characters.fetch --check
python -m bounce.characters.fit --check
```

## Limits to tell the user plainly

- Untextured items render with a flat PBR preset (hair/leather/canvas), not hand-painted detail.
- Meshes built from many separate rigid pieces (layered anime hair) can stretch where the fit pushes a shell
  vertex; check the render and lower `--margin` if it distorts.
- Roblox catalog search is rate-limited; direct catalog URLs/ids are always more reliable.
