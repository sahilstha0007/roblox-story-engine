# The bounce style — replication bible (v1, 2026-11-17)

Reverse-engineered from three Potemer Roblox Shorts (Shower Curtain, Family Groceries, Forsaken Slap — 85M
views), 967 frames at 30 fps plus 60 fps checks. Sources: `analysis/motion_*.md`, `analysis/camera_look.md`,
`analysis/curves.md`. Frame counts are **30 fps frames (fr)**; the engine works in seconds, so 1 fr = 1/30 s.
This file is the single source of truth: the engine defaults (`core/anim.py`, `moves/`, `camera/`) implement it,
and every tuning round updates it.

## 1. The one idea

**Pose to pose, very fast, landing on a spring.** Each body part snaps to its next key pose in 1.5–3 fr,
flies 7–20 % past it, swings back once, and is still 3–6 fr later. Then it holds (nearly dead still) until the
next pose, about every 9–10 fr. It is *not* slow ease-in/ease-out. The life comes from three things together:
speed contrast (dead hold, then a 2-frame snap), the spring landing, and overlap (face, then body, then head,
then arms, each about 1 fr later).

The engine models this literally: keys set **targets** that travel fast, and every channel chases its target
through a damped spring (`Actor.spring`). Overshoot, settle and most of the overlap come out of the spring.

## 2. Timing table (defaults)

| phase | value | notes |
|---|---|---|
| anticipation | usually none; 5–20 % of the move over 1–2 fr | big deliberate actions (jump, strike, raising both arms) 25–45 %, 2–3 fr, extreme held 1 fr |
| reaction anticipation | a 1-fr **face swap** 1 fr before the body moves | no body wind-up on reactions |
| travel | limbs 1.5–3 fr (35–100 °/fr); body pop 2 fr; 180° turn 3 fr; strike 150° in 1.5 fr | starts at full speed |
| overshoot | arms 12–20 %; body 15–27 % on lively pops; head up to 1.5–2× the torso; neutral moves 3–8 % | an arm ending straight down (gravity) is only ~3 % |
| overshoot peak | 0.5–1.5 fr after the target arrives | |
| settle | one undershoot (2–5 %, sometimes none), still 3–6 fr after the peak | |
| hold | 3–7 fr nearly dead (drift ≤ 0.02 stud/fr, ±1–2°), next pose every ~9–10 fr | dead bodies: exactly zero motion |
| lags | face → body 1 fr; torso → head +1 fr; torso → arms +1 fr; 2nd arm +0.5–1 fr; carried prop +1.5–2 fr | head arrives last and overshoots most |

**Spring defaults** (period, damping) — period 5 fr with ζ 0.45 gives 15 % overshoot, peak +1.5 fr, still +5 fr:

| group | period | ζ |
|---|---|---|
| torso, root.z | 5 fr | 0.50 |
| head | 5 fr | 0.40 |
| arms | 5 fr | 0.45 (gestures that "throw": 10 fr, 0.4; angry insistent point: 10.5 fr, 0.05 = sustained wobble) |
| legs | 5 fr | 0.55 |
| root.yaw | 5 fr | 0.55 |
| root.x/y | none (positions follow keys; vehicles: 6-fr ease-out stop, no overshoot) | |
| pivoting props, hanging bags | 10–17 fr | 0.6 / pendulum, decay 0.45 per half swing |

**Measured spring classes** (`analysis/curves.md`: 12 moves tracked on the 60 fps originals, one model fits
all within 0.07 RMS: a spring chasing a target that first steps to −antic, then to 1, with a launch-velocity
"kick" at release). Engine names: `a.spring[part] = "light" | "pop" | "heavy" | "std"`.

| class | freq | ζ | kick | result (fast key) | use for |
|---|---|---|---|---|---|
| light | 6.5 Hz | 0.70 | 1.0 | 5–11 % overshoot, still in 0.12–0.17 s | small / secondary moves, bodies hitting the floor (8 %), legs flopping (12 %) |
| std | 6 Hz (5 fr) | 0.45 | 0 | 15 %, peak +1.5 fr, still +5 fr | default limb pose changes |
| pop | 3.2 Hz | 0.55 | 1.8 | ~47 % overshoot, −5 % rebound, 0.37 s | pop-ups into frame (49 %), thrown gestures, drop into a sit |
| heavy | 2.2 Hz | 1.28 | 4.55 | ~50 % overshoot sinking back slowly, no rebound, 0.63 s | big wind-up moves (pillar/leg shooting up 46 %) |

Moves take 0.08–0.16 s regardless of distance (speed does not scale with size), so all timings are absolute.
The slap video animates characters on 2s (30 fps) while its camera moves at 60 fps.

## 3. Move recipes

**Walk (brisk / carrying):** cycle 10 fr (one step per 5 fr). Legs ±25–35° at contact, stiff (R6). Torso leans
5–10° forward. Body bob 0.07–0.1 stud, lowest 0.5 fr after contact, highest at passing (feet lift 0.2–0.3).
Arms swing opposite the legs when free; when carrying, locked forward with no swing, load bobs 1 fr behind.
Turn into the walk: 90° yaw in 1.5–4 fr, feet lead the body by 1.5–2 fr. Hurt stagger: same 10–11 fr cycle,
torso 10–15° forward, head bowed 20–30°, bob 0.2–0.3. Scurry: 5-fr cycle, lean 10°.

**Stop:** weight carries forward: torso pitches past upright, springs back with one wobble (the body spring
does it if the walk lean is released in 2 fr).

**Jump:** crouch 2 fr (root down 0.8 stud, torso 35° forward, arms tucked), hold the crouch 1 fr; take off
2–2.5 fr (torso unrolls first, head 1 fr later, arms lead the body by 1 fr and reach overhead 1 fr before the
apex). Air 5–6 fr for a ~4-stud hop (0.6–0.8 stud clearance, apex hang 1.5–2.5 fr). Air pose: arms in a V
(120–150°), legs scissor (front 45–60° forward, back 70° tucked), torso leaning 10–20° **back**, limbs still
drifting. Landing: sink 1–1.3 stud in 1.5–2 fr, hold 0.5–1 fr, rise 3–6 fr, overshoot 7–27 %, one wobble,
still 5 fr after the peak. The landing crouch doubles as the next move's anticipation. Small excited hop:
no crouch, up 1.5 fr (0.5 stud), apex 0.5–1 fr, down 1.5 fr, arms out 90° peaking 0.5–1 fr after the body.

**Fall / death / collapse:** about 5 fr from upright to the floor, a hard stop (0–5 % rebound), no spring on
the body. Legs hang in the air about 5 fr after the body lands, then flop down in 1.5–2 fr (the two legs
0.5–1 fr apart). Death: 2.5-fr slump (0.5 stud), then a 1.5-fr ease-out drop (decelerating, not
accelerating), 4.5 % rebound, then zero motion. Impact lines for 2 fr.

**Collapse to sit:** legs shoot forward and the root drops ~1 stud in 1.5 fr; the head whips down 35–45°
1 fr after the butt lands, rebounds (overshoot ~25 %), still in 3.5 fr. Sitting idle sways ±0.25 stud on a
20–25 fr cycle.

**Hit reaction:** head snaps back 50–60° on contact +1 fr; torso recoils 30–35° in 2 fr, returns in 2 fr and
overshoots forward 10–15° into a new hurt pose; arms fling 1 fr then go to the face; legs splay ~50° for 2 fr.

**Strike (slap):** wind-up arm ~60° back, torso twist 20° away, 0.3–0.5 stud crouch, 2–3 fr + 1 fr hold; swing
~150° in 1.5 fr (one smear frame); follow-through 20–30° past and hold extended 10+ fr; body lunges 30°
forward then springs up (+16 %).

**Shock:** face swap at t0; t0..+1.5 fr body sinks 0.2 stud and arms swing down/out 30–40° (the only real
anticipation); hands to head in 2.5 fr with 8–10 % overshoot; body bounce +0.03 / −0.15 stud, still +7.5 fr.

**Loops:** trapezoid waves, not sines: each half = 2 fr travel + 2–3 fr hold with a 1-fr 10–20 % bounce.
Scrub period 8 fr with the arms in anti-phase; aggressive swat 5 fr (square wave); tantrum torso roll ±15° on
11 fr. Carry bob 13 → 10 fr, deepening 0.5 → 0.7.

**Weight:** every load change dips the body 0.06–0.1 stud in 1–1.5 fr, recovers in 2–3 fr. Lift up fast (2 fr),
sag slow (6–7 fr).

## 4. Camera

The camera does **not** bounce on normal moves; the characters do. It never stops.
- Every shot starts already moving at full speed and **eases out exponentially**: velocity × 0.85 per frame
  (0.80–0.89), i.e. `cam = lerp(cam, target, 0.15)` per 30 fps frame. Total move 15–90 % zoom or a dolly.
- Then **constant drift**: push or pull 0.2–0.5 %/fr (6–15 %/s), optional roll creep 0.13–0.25 °/fr.
- Beat punch: +8–15 % over 6–10 fr (bell: 3 fr in, 6 fr out, peak ~2.3 %/fr on frame 4), no return; a pure lens
  zoom (near and far scale equally). Shout: +25 % in 3 fr (+11, +8, +3 %), optionally after a −15 % pull-back
  over 4 fr that starts at full speed (−5, −3, −4, −3 %). Impact kick: back ~20 % (about 60 % dolly) plus a drop
  of ~7 % of frame height plus 3–6° roll in 1–2 fr, then a critically damped return (0.85/fr) recovering ~65 %
  over 10 fr, no overshoot. Shot-opening moves are ~85 % lens (dolly share 0.15).
- Whip: the outgoing shot accelerates over its last 3 fr (0.25, 0.70, 1.0 × 0.38 frame heights per frame), the
  cut sits on the fastest frame, the new shot lands with one 0.33 step and stops dead. Fly-through between
  characters: S-curve over 11 fr arcing over a head; the reference lingers ~5 fr circling behind it.
- Shake only on screams: random each 1–2 fr, about ±1–2 % of width (frame-to-frame jumps 3–9 px at 270 wide),
  no roll, no decay. Dutch: snap to 7–9° in 1–2 fr and
  hold, or creep 0.2 °/fr.
- Lens: vertical FOV 50° default; 70–80° low-angle hero / foreground shots; 30–35° flat group wides.
  Heights: chest 2–3 studs level (default), ground 0.3–1 stud looking up 15–45°, high = head + 2 looking down
  25–35°. Character size: wide 15–30 % of frame height, medium 45–60 %, close 70–100 %.
- Shots 0.5–1.8 s (median 1.1 s), hard cuts, no fades. Cut on the action: start mid-anticipation, end
  mid-move or 5–10 fr after a settle.

## 5. Look

Roblox Studio **Future** lighting. Hard-ish sun (1–2° angle), soft penumbra, blue-violet shadow fill;
bloom (threshold 0.9, intensity 0.3 by day, 0.6+ at night); daytime saturation 1.1×, night 1.4–1.6× with
+0.2 contrast; pastel interiors overexposed +0.7 EV. DOF: wides off, mediums f/4, night/close f/1.4–2 with
background blur 8–12 px at 540 wide. Distance haze from ~60 studs by day. **No motion blur.** Sets are full
(skybox, houses, trees, props): no dead sky.

## 6. Text and effects

Title: white semibold (Builder Sans-like), 3 px black stroke at 540, ~5.5 % of width, centred **20 % from
the top**, on screen the whole video, no animation. Speaker line `Name: two words` at 0.65× directly under,
hard switch 0–5 fr before the camera lands on that character (15–35 fr before their showcase action).
Faces: hard 1-frame swaps, 1 fr before the body moves. Sparkles: white 4-point stars, hold 2–4 fr. Impact
lines 2 fr. Shock flash: 1 full white frame, half-life 3 fr.

## 7. The engine implementation (how to make a clip in this style)

Everything above is implemented and tuned in `bounce/` (guide: `ENGINE.md`). A clip is one scene script:

```python
S = anim.Scene("my_clip", duration=10, set_name="baseplate")      # baseplate | baseplate_night | driveway
red = S.actor("red", avatar="red", x=-11, y=0, yaw=-90)              # any avatar in assets/avatars/
t = W.walk(red, 0.15, -4, 0, scene=S)                                # moves return their end time
t = J.jump(red, t + 0.2, dx=5, scene=S)
C.shot(S, 0.0, red, size="wide", height="high", az=35, move="push", amount=0.45)
C.on(S, "impact", C.punch, 0.14)                                     # camera beats hook onto move events
S.caption(0, 10, "Your title here", "title")
```
Render: `python bounce/run.py <scene> --fps 24 --res 1080x1920 --quality final` (preview: `--fps 30 --sheet-only`).

| family | module | functions | validated against | round |
|---|---|---|---|---|
| walking | `moves/walk.py` | walk (walk/carry/stagger/scurry/run), turn, stop, release | Mom walk-off 6B f200-213, turn wQ f179-190, stagger wQ f17-28 | 2 |
| jumping | `moves/jump.py` | jump, land, hop, tantrum_hops, pop_up | camo jump wQ f1-20, kid hop 6B f82-95, pop-up 6B f53-61 | 2 |
| falling/hits | `moves/fall.py` | trip_fall, fall_back, death_drop, hit_react, collapse_sit, get_up, cancel | trip 6B f140-150, slap reaction + collapse wQ, death drop wQ f314-316 | 2 |
| sitting/holds | `moves/sit.py` | sit (floor/box), stand_up, sit_idle, hold, attitude | collapse wQ f38-49, stand-up wQ f160-171 | 2 |
| acting | `moves/act.py` | pose (≈20 named), point, wave, shock, slap, lift, weight, loop, nod, look | Mom arm swaps 6B f178-194, shock 6B f373-381, scrub/swat 0I | 1 |
| camera | `camera/shots.py` | shot, punch, shout, kick, slap, jolt, whip, fly, shake, dutch, handheld, ots, on, check | per-frame zoom curves of 6B S1, wQ S3, wQ f117-130 | 2 |
| look | `render/*.py`, `tools/post.py` | sets, lighting presets, DOF, haze, effects, captions | night/driveway/floor side-by-sides | 1 |

Rules every new move must follow: keys are targets (1.5-3 fr travel), springs make the bounce; record the key
moment with `a.event(t, name)`; faces swap 1 fr before the body; living characters never hold exactly still,
dead ones exactly still; call `walk.release` before jump/fall/sit and `fall.cancel` before other moves after a fall.

Known gaps: R6 has no knees, so crouches sink the feet slightly; slap has no smear frame; the fly-through is not
render-verified; no bathroom/interior set; acting and look had one critique-free round only (critics stopped for
budget). Per-family details, numbers and remaining differences: `analysis/notes_*.md` and `analysis/critique_*_r1.md`.
