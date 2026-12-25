# Camera + 3D-bug rules (from snx-style-skills, MIT)

Measured from the 20 most-viewed Roblox-look "In this town" shorts (1,448 shots).
Numbers: `snx_style_measurements.json`. Use these as a checklist in `check` / `preview`.

## Camera (every shot)
1. The camera never stops: 0 locked-off shots; even calm shots creep 1-2%.
2. Default move is a slow straight **dolly-in** (real push, not FOV zoom): 80% of shots push in.
   Median push +16.6% per shot, about +12.7% per second.
3. Linear speed: same at start, middle and end (no ease-in/out).
4. Slow **dutch roll** rides on the push: ~1 shot in 3 rolls 2-5 deg at ~3.3 deg/s.
5. Shots are short: median **1.40 s** (most 0.8-2.0 s, max ~3.4 s), ~40 cuts a minute.
   Cut on the narration word while the camera is still moving.
6. Big moves only on story beats: crash push (+40% to +290%) on the shock word / key prop;
   whips ~9% of shots; orbits for time passing; crane-down reveals; shake only on impacts.
7. Normal lens, eye level, no depth-of-field blur. Vertical FOV ~70 (wide/ground 80-90, faces 45-55).
   Framing mix: MS 25%, WS 15%, CU 10%, FS 9%, MCU 8%, inserts ~10%; eye level 58%, low 17%, high 11%.

## 3D-bug checklist (before any final render, and again on rendered frames)
- Camera check passes: not inside a mesh, not behind a fence/railing/wall line, no foreground blocking,
  subject framed (not half-cut at edge); ray from camera to subject must hit the subject.
- Intersections: check players/props against architecture and each other (arms, legs, hair, hats, held props);
  anything more than a hair inside something on screen is a bug. Fix and re-check. No allow-listing your way to zero.
- Look at every shot: first, middle and last frame at full size - missing/half-cut subject, tall prop in the
  middle of the frame, floating or sinking objects, wrong face.
- Faces: check by looking at the image, never by file name (e.g. an "angry" face is not a sleeping face).
- Readable props: every clock, sign, calendar and screen matches the script.
- Textures: big surfaces fit the object; no glossy checkerboard where a soft blanket should be.
- After the final render, open first/middle/last frame of every shot before sending; re-render only bad shots.

Source: Stupi9/snx-style-skills - `snx-style-camera-movement` and `snx-style-3d-bugs-check` (MIT).
