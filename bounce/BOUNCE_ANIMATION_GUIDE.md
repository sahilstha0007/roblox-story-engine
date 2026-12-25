# The Bounce Animation Style — Complete Guide

How to animate Roblox R6 characters with the snappy, bouncy, "alive" feel of the top Roblox skit Shorts, and how
our engine produces it automatically. Everything here was measured frame by frame from reference videos and then
rebuilt, rendered, critiqued and re-tuned until our renders matched the reference timing to within about a frame.

Read section 1 first: it is the whole style in one paragraph. Everything after it is the exact numbers.

Units used throughout:
- **fr** = one frame at **30 fps** (1 fr = 0.0333 s). The reference timings were measured at 30 fps (and checked
  on the 60 fps originals). If you animate at 60 fps, double every frame count. The final videos are rendered at
  **24 fps**; timings are kept in seconds, so they stay the same.
- **stud** = Roblox unit. An R6 character is 5 studs tall: legs 2, torso 2, head 1. Torso 2 wide x 1 deep,
  each arm and leg 1 x 1 x 2.
- Angles in degrees. Percentages of overshoot are a percentage of the move (a 100° move that overshoots 15 %
  reaches 115°).

---

## Contents
1. The style in one paragraph
2. How the style was learned (method)
3. The R6 rig: geometry, joints and how to pose it correctly
4. The motion core: springs, overshoot, settle, overlap, holds
5. Move recipes (walk, turn, stop, jump, hop, fall, hit, death, sit, stand, holds, gestures)
6. Camera: framing, angles, lenses, moves, zooms, cuts
7. Look: lighting, colour, depth of field, haze, sets
8. Text, faces and effects
9. The engine: how a clip is built and rendered
10. Doing it by hand in Roblox Studio (Moon Animator) or any animation tool
11. Lessons learned (mistakes that cost us time)
12. Known gaps

---

## 1. The style in one paragraph

**Pose to pose, very fast, landing on a spring.** A body part holds almost dead still, then snaps to its next pose
in **1.5–3 frames**, flies **7–20 % past it** (up to ~50 % on "pop" moves), swings back **once**, and is
completely still **3–6 frames later**. Then it holds again until the next pose, roughly every **9–10 frames**. It is
**not** slow ease-in/ease-out. The life comes from three things together: **speed contrast** (dead hold → 2-frame
snap), the **spring landing** (overshoot + one wobble), and **overlap** (face first, then body, then head, then arms,
each about one frame later; the head arrives last and overshoots most). The **camera never bounces**: it opens
every shot already moving, eases out, and keeps drifting slowly forever. The look is clean, bright Roblox "Future"
lighting with no motion blur, and a white semibold title at the top.

---

## 2. How the style was learned (method)

Three reference Shorts by one Roblox skit creator were studied: a shower gag (6.7 s), a family-groceries gag
(13.2 s), and a slap skit (12.4 s, the most-viewed, used as the main reference). Every frame was extracted at 30 fps
(967 frames) plus the 60 fps originals for fast moments.

Pipeline that produced this guide:
1. **Frame study.** Contact sheets (30 frames per sheet = one second) and per-frame camera motion (feature tracking
   between frames → pan, zoom %, roll per frame; cut detection from frame differences).
2. **Motion analysis by section.** Every pose change broken into phases: hold → anticipation (frames, size) →
   travel (frames) → overshoot (% and when it peaks) → settle (wobbles, frames to still). Plus lags between parts,
   loops, walks, falls.
3. **Curve fitting.** 12 clean moves tracked numerically (colour masks, template matching, camera motion removed),
   normalised 0 → 1, and one parametric model fitted to all of them (section 4.2). It fits every move within 0.07
   RMS.
4. **Camera and look analysis.** Per-shot framing, lens, height, move easing; lighting, colour, DOF, captions,
   effects; pixel colours sampled.
5. **Rebuild → render → compare → critique → fix.** Each move family was built, rendered at 30 fps, placed in a
   side-by-side strip against the matching reference frames (reference on top, ours below, same timing), scored by
   a separate critic (timing, snap, overshoot/settle, overlap, poses, weight, appeal), then fixed. All numbers below
   are the final tuned values.

---

## 3. The R6 rig: geometry, joints and posing correctly

### 3.1 Geometry (Roblox R6, studs)
| part | size (w x h x d) | centre (torso space) | joint pivot (torso space) |
|---|---|---|---|
| Torso | 2 x 2 x 1 | (0, 0, 0); 3 studs above the feet | — (root) |
| Head | ~1.2 cube visually | (0, 1.5, 0) | neck (0, 1, 0) |
| Right Arm | 1 x 2 x 1 | (1.5, 0, 0) | shoulder (1, 0.5, 0) |
| Left Arm | 1 x 2 x 1 | (-1.5, 0, 0) | shoulder (-1, 0.5, 0) |
| Right Leg | 1 x 2 x 1 | (0.5, -2, 0) | hip (0.5, -1, 0) |
| Left Leg | 1 x 2 x 1 | (-0.5, -2, 0) | hip (-0.5, -1, 0) |

These are exactly Roblox's Motor6D placements. Right Shoulder: C0 = (1, 0.5, 0) on the torso, C1 = (-0.5, 0.5, 0)
on the arm, so the shoulder pivot is the arm's **inner edge, 0.5 below the top of the torso**. There are no elbows
and no knees: every part is a rigid block.

### 3.2 Channels (what you animate)
| channel | meaning (+ direction) |
|---|---|
| root x, y | position on the floor |
| root z | height of the body's **lowest point** above the floor (automatic ground contact, 3.4) |
| root yaw | facing (turn left +) |
| torso pitch / roll / twist | lean forward + / lean to own right + / turn left + |
| head nod / turn / tilt | look down + / look left + / tilt to own right + |
| arm & leg swing | forward + (rotation about the side-to-side axis) |
| arm & leg raise | sideways outward + (rotation about the forward axis, hinging at the shoulder/hip pivot) |
| arm & leg twist | turn about the limb's **own long axis** |

### 3.3 Rotation order — the shoulder rule (important)
Limbs must rotate the way Roblox does: `Transform = CFrame.Angles(raise, twist, swing)` in the joint frame, i.e.
**swing first, then twist about the limb's own axis, then raise about the body's forward axis at the pivot**
(in Blender: euler mode "XZY" for arms and legs; torso and head use plain XYZ).

Why it matters: with any other order, "twist" turns a raised arm around the torso's vertical axis and the arm
visibly comes off the body.

**The overhead rule.** Never get an arm above the shoulder by raising it sideways past ~100°. With the shoulder
pivot at the arm's inner edge, a pure sideways raise of 135–150° swings the arm's root up over the top of the torso
and the arm looks like it grows out from behind the head. Roblox reaches high arms by **swinging forward and up**
(the classic R6 jump pose is a 180° forward swing) and then tilting out a little. Rule:

> overhead(out, fwd): **swing = 180 − fwd, raise = −out**
> (above the shoulder, a MORE NEGATIVE raise means further out)

| pose | swing | raise |
|---|---|---|
| wave arm (up, tilted out 25°, leaning 18° toward camera) | 162 | −25 |
| both arms up / ta-da | 168 | −45 |
| hands on head (beside the head) | 175 | +10 |
| flex | 160 | −42 |
| tantrum V | 170 | −60 ±15 |

The inner corner of the raised arm then tucks into the torso's top corner, exactly like Roblox Studio.

### 3.4 Ground contact and pivots
- **Automatic ground contact.** Every frame, the lowest corner of any part (torso, head, arms, legs) is kept on the
  floor at `root z`. A lying body rests on the floor by itself; a jump is just `root z > 0`; a crouch is a small
  negative `root z` (the soles sink slightly into the floor, since R6 has no knees).
- **Torso pivot.** By default R6 rotates the torso about its centre, which slides the feet when you lean. Use a
  **hip pivot** for leans, tilts, hits and sits (the hips stay put) and a **feet pivot** for falls (the body
  tips over its feet). Switch pivots only while the torso is upright, or compensate the root position at the switch
  (otherwise the body jumps).
- **Lying-body rule.** While face-down: no positive leg/arm swing and no positive head nod (they would dig into the
  floor and lift the whole body). Land limb keys 1 frame early, because arms lag 1 frame.
- **Planted feet.** When a standing character leans or pitches, counter-swing the legs by the torso pitch (legs
  swing = torso pitch) so planted feet do not lift or skate.

---

## 4. The motion core: springs, overshoot, settle, overlap, holds

### 4.1 The model
Keys set **targets**; every channel chases its target through a **damped spring**. The spring produces the
overshoot, the single wobble, and most of the overlap (softer springs arrive later).

```
x'' = w² (target − x) − 2 ζ w x'          w = 2π / period
on every target change:   x' += kick · w · Δtarget      (launch velocity; "thrown into the pose")
```
Simulated at 480 Hz (semi-implicit Euler), sampled at the render rate. Keys themselves travel fast (1.5–3 fr) with
a plain sine ease or linear; **do not** put bouncy eases on the keys as well, or you get a double bounce.

### 4.2 Spring classes (measured)
The curve-fitting pass found one model that fits every measured move: a spring chasing a target that first steps
to −anticipation for a moment, then to 1, with a launch kick at release.

| class | period | ζ | kick | what a 2-frame key produces | use for |
|---|---|---|---|---|---|
| **std** (default) | 5 fr (0.167 s) | 0.45 | 0 | 15 % overshoot, peak +1.5 fr after arrival, −3 % dip, still +5 fr | most limb and body pose changes |
| **light** | 0.154 s (6.5 Hz) | 0.70 | 1.0 | 5–11 % overshoot, still in 0.12–0.17 s | small/secondary moves, a body hitting the floor (8 %), legs flopping (12 %) |
| **pop** | 0.31 s (3.2 Hz) | 0.55 | 1.8 | ~47 % overshoot, −5 % rebound, still ~0.37 s | pop-ups into frame (49 %), thrown gestures, drop into a sit |
| **heavy** | 0.46 s (2.2 Hz) | 1.28 | 4.55 | ~55 % overshoot that sinks back slowly, no rebound, ~0.63 s | big wind-up moves (a leg/pillar shooting up 46 %) |

Default springs per body part:
| part | period | ζ |
|---|---|---|
| torso, root z | 5 fr | 0.50 |
| head | 5 fr | 0.40 (overshoots most) |
| arms | 5 fr | 0.45 |
| legs | 5 fr | 0.55 |
| root yaw (turns) | 5 fr (4 fr, 0.62 for snap turns) | 0.55 |
| root x, y | none (positions follow keys exactly) | — |
| thrown point / slap arm | 10 fr | 0.40 |
| angry insistent wobble | 10.5 fr | 0.05 (keeps wobbling ±10°) |
| hanging prop / bag | 10–17 fr | pendulum, each half-swing 0.45 of the last |

Moves take 0.08–0.16 s regardless of distance: **speed does not scale with the size of the move**, so all timings
are absolute.

### 4.3 What the springs look like, frame by frame (for hand-keying)
Progress in % of the move, one value per 30 fps frame, starting the frame the 2-frame key starts:

| class | frame 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 | 13 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| std | 0 | 11 | 54 | 102 | **115** | 106 | 98 | 97 | 99 | 100 | | | | |
| light | 0 | 28 | 79 | **105** | 105 | 101 | 100 | | | | | | | |
| pop | 0 | 27 | 89 | 136 | **147** | 137 | 121 | 107 | 98 | 95 | 95 | 96 | 98 | 100 |
| heavy | 0 | 37 | 108 | 148 | **155** | 150 | 142 | 135 | 128 | 123 | 119 | 115 | 112 | 110 → 100 by ~fr 25 |

If you key by hand (section 10), these are the keyframe values to copy.

### 4.4 Timing rules (defaults)
| phase | value | notes |
|---|---|---|
| anticipation | usually **none**; 5–20 % of the move over 1–2 fr | big deliberate actions (jump, strike, raising both arms, stand-up): 25–45 %, 2–3 fr, extreme held 1 fr |
| reaction anticipation | a **1-frame face swap, 1 fr before** the body moves | reactions get no body wind-up |
| travel | limbs 1.5–3 fr (35–100°/fr); body pop 2 fr; 180° turn 3 fr; strike 150–200° in 1.5–2 fr | starts at full speed |
| overshoot | arms 12–20 %; body 15–27 % on lively pops; head up to 1.5–2× the torso; neutral moves 3–8 % | an arm ending straight down (gravity) only ~3–4 % |
| overshoot peak | 0.5–1.5 fr after the target arrives | |
| settle | one undershoot (2–5 %, sometimes none), still 3–6 fr after the peak | |
| hold | 3–7 fr nearly dead, next pose about every 9–10 fr | |

### 4.5 Overlap (order and lag)
Face swap → body **+1 fr** → head **+1 fr** → arms **+1 fr** (the second arm another +0.5–1 fr; the arm going up
starts 0.5 fr after the arm going down). Carried props trail the hands by 1.5–2 fr. A second character reacting:
head +1 fr, gesture +4 fr. In our engine the head and arms get an explicit +1 fr lag on top of their springs.

On gestures the order reverses: the arm drives, the torso follows 1 fr later, the head 1.5–2 fr later.

### 4.6 Holds
- **Living characters never hold exactly still.** "Alive" hold: smooth drift of ±1–2° on torso roll, head
  tilt/nod/turn and arms, on long incommensurate periods (47 / 71 / 89 fr), faded in over 4 fr. Standing bodies do
  not travel (feet planted); seated ones drift ≤0.03 stud. **No breathing loop**: this style does not use one.
- **Dead bodies hold exactly still**: zero change frame to frame. The contrast sells the death.
- **Attitude**: characters settle into a stance with the whole body rolled ~10° about the hips, head rolled about
  the same, legs ±5° apart, flat-footed, arms hanging slightly out. Travel 2.5 fr, ~10 % overshoot, still ~5 fr
  later.

### 4.7 Loops are trapezoid waves, not sine waves
Each half: 2 fr travel → 2–3 fr hold at the extreme with a 1-frame 10–20 % bounce. Arms in anti-phase.
| loop | period | notes |
|---|---|---|
| scrub (torso or head) | 8 fr | arms offset 4 fr; shoulder swing ~45° peak-to-peak; head sways ±2–3° |
| swat / push away | 5 fr | square wave: 1-fr transitions, 2 fr out, 3 fr back; other arm counter-tilts 12–15° half a period later |
| tantrum | 11 fr (8 frantic) | torso roll ±15°, arms in a V pumping 10–20°, legs kick at the roll extremes |
| carry bob | 13 → 10 fr | dips deepen 0.5 → 0.7 stud as the load gets "heavier" |
| sitting sway | 22 fr (9 + 13 uneven halves) | torso roll ±5° about the hips (head ±0.25 stud), head counter-tilts 30 % 2 fr later |

A spring smooths a fast loop into a sine, so loops are added as exact (unsprung) wave layers on top of a sprung
base pose.

### 4.8 The 24 fps rule
The final render is 24 fps. Every cyclic step length must be a whole number of 24-fps frames, or the cycle hitches:
walk/carry/stagger step 5 fr@30 = 4 frames@24 (good), run 3.75 fr@30 = 3@24, scurry 2.5 fr@30 = 2@24. Snap foot
contacts onto the 1/24 s grid so the full-split contact pose is always rendered. Hard contacts (feet landing, legs
flopping) are placed on whole frames so the "thud" frame is actually seen.

---

## 5. Move recipes

All timings in 30 fps frames from the move's start. Faces swap 1 fr before the body moves.

### 5.1 Walking
| gait | step | cycle | legs at contact | lean | body bob | arms | notes |
|---|---|---|---|---|---|---|---|
| walk (brisk) | 5 fr | 10 fr | ±30° | 7° | 0.035 stud float at passing, lowest 0.5 fr after contact | swing ±30°, sprung per step (2-fr travel, 12–15 % overshoot), 1 fr behind the legs | head bob 3° trailing 1.25 fr; body roll −3° toward the stance leg |
| carry | 5 fr | 10 fr | ±25° | 6° | 0.035 | locked forward at 82° swing, no swing; load dips 6° 1 fr after the body's low point | |
| stagger (hurt) | 5 fr | 10 fr | ±30° | 11° | 0.12, limping (alternate steps 1.45× / 0.55×) | hands to face (swing 128, raise −25) | head bowed 25°, roll −6°, pain face |
| scurry | 2.5 fr | 5 fr | ±18° | 10° | 0.04 | ±22° around 22° forward | |
| run | 3.75 fr | 7.5 fr | ±42° | 20° | 0.14, delayed 1.2 fr (lowest mid-stance) | ±45° around 15° forward | |

Rules that make it look right:
- **Foot lock**: legs follow the distance travelled, not time. Speed = stride / step time (stride = 2 x 2 x
  sin(leg amplitude)), so the planted foot stays put to within 0.01 stud.
- **Double support**: the trailing foot stays planted for the first 15 % of each step and the rising hip lifts it in
  place (no toe scrape).
- **Footprints under the leaning hip** (not under the root), so the landing foot touches at 0.00–0.02 stud.
- **Body roll toward the stance leg** (−2 to −6°) with the leg raise counter-rotated, so the swing foot clears the
  planted foot by 0.06–0.15 stud.
- Accelerate over 2–4 fr, decelerate over 4–6 fr. Step count rounded so every walk starts and ends with the legs
  together.

### 5.2 Turning
- **Snap turn in place** (180° in ~3 fr): 1.5-fr mini crouch first (lead leg steps out 28°, body rolls 7° onto the
  planted leg, torso 8° / head 10° forward, 0.03 stud dip), then the yaw: keyed over 2 fr for 180° (scaled by
  sqrt(angle/180)) on a (4 fr, ζ 0.62) spring → ~3 fr visible, ~8 % overshoot. **Feet lead**: the legs counter-twist
  so the feet point the new way at once; the torso trails 0.7 fr, the head 0.8 fr more (twist capped at 40°).
  Mid-spin: outside arm flies out 16°, inside arm tucks −4°, head tilts 12° into the turn (never a symmetric
  T-pose on the face-on frame).
- **Turn into a walk**: 0.10 stud rise first (up-anticipation), 1-fr whip, translation starts 1 fr after the yaw
  starts, the walk lean only begins when the body starts moving.

### 5.3 Stopping (weight carries forward)
Starting 2 fr before arrival, the torso pitches a further 5–14° past the walk lean (walk 9, carry 6, stagger 5,
scurry 10, run 14) in 2 fr, then is released to upright in 2 fr: the torso spring overshoots back and wobbles once,
still ~5 fr later. The head nods 12° and is released 1 fr after the torso, so it whips last and overshoots most.
Free arms swing forward 22° then fall back; a 0.04 stud dip on the plant. Carry keeps the arms locked (the load dips
instead). Run and scurry stops kick up dust.

### 5.4 Big jump
| phase | frames | details |
|---|---|---|
| crouch | 0–2, hold 1 | root sinks 0.2 stud, torso 32° forward, head bowed 20°, forearms crossed in front of the chest (world swing 85°, raise −45°), legs splay +32/−28°; sideways jumps also roll the torso 20° away from travel; face "angry" |
| takeoff | 2 fr unroll | arms lead the torso by 1 fr (they reach overhead 1 fr before the apex); torso unrolls, head +1 fr |
| air | 5.5 fr, ~0.7 stud clearance | apex hang ~2.5 fr (arc flatter than a parabola: power 2.6); torso leans **back** 14° (sideways: roll 12° away from travel instead); head tipped back 12°; arms in a V (lead 130°, other 105°) — on forward/profile jumps use split-leap arms instead (lead up 150°, other back −45°) so no hand covers the face; legs scissor +50/−40°; limbs keep drifting ~10° through the hang (moving hold); face "joy" |
| landing | sink in 1.5 fr, hold 0.75, rise 4.5, settle 5 | root sinks 0.28 stud, torso 34°, head 22°, legs splay outward 20° (lowers the hips without sinking the feet); arms **snap down on the contact frame** (keyed 2.5 fr early); at the peak the pose stretches past upright (torso −6°, head −10°) while the feet stay planted (toe rise ≤0.035); one small dip; still ~5 fr after the peak |
| travel | — | horizontal travel happens between liftoff and contact only (3 % after contact): no foot slide |
| dust | on contact | 7 puffs spread 2.2 studs |

Chained jumps: stop in the landing crouch and use it as the next jump's anticipation.

### 5.5 Small hop, tantrum hops, pop-up
- **Excited hop** (no crouch): face "joy", up 1.5 fr to 0.5 stud, apex 0.75 fr, down 1.5 fr, arms out to ~90°
  peaking 0.5–1 fr after the body's apex (keyed 78°, the spring adds the rest), 0.1 stud landing dip.
- **Tantrum hops**: scream face and hunch first; each hop a 0.2 stud dip, then 0.5 / 0.42 / 0.55 stud high with 6 /
  5 / 6.5 fr air (not mirror copies), torso roll swings 18 → −12 → 15° through the air (crossing upright just after
  the apex), arms in an overhead V, legs frog-kick sideways, 3 fr on the ground between hops (the landing
  compression is the next dip).
- **Pop-up into frame**: rises ~1.7 studs in 2 fr, overshoots 28 %, **holds the apex 1 fr**, eases down over 5 fr;
  arms "ta-da" ~125° one frame after the apex.

### 5.6 Trip and fall (face-down)
| frames | what happens |
|---|---|
| 0 | face swap (shock); arms thrust out (visible 1 fr later) |
| 0–3 | visible lean, linear to 20° |
| 3–5 | drop (ease-in) → **impact at 5**, pivoting on the feet; legs stay in line with the body until 4 and are fully up (−74/−64°) on the impact frame |
| 5–7 | hard stop: 2° rebound only, no spring on the body; head plants 1 fr after the chest; impact strokes + dust beside the chest (±2.2 studs) |
| 5–10 | legs hang in the air ~5 fr |
| 10–13 | legs flop down one after the other (1 fr apart, contacts on whole frames), each holds on the floor 1.25 fr (a visible "thud"), then rests at −8° |
| rest | arms splayed forward beside the head (asymmetric), dead still or alive hold |

Fall onto the back: same timings mirrored, no slip.

### 5.7 Death drop
2.5-fr slump (0.2 stud down, torso 22°, head 32°), then a **1.5-fr decelerating drop** (not gravity: 60° → 20° →
10° per half frame, power 2.5) with a 20° twist, a 4° rebound, and then **exactly zero motion** from 2 fr after
contact.

### 5.8 Hit reaction (getting slapped)
Head snaps back on contact +1 fr (nod −38°, turn −32°, tilt −22°); torso recoils (pitch −18°, roll −24°, twist
−14°) in 2 fr, returns in 2 fr and overshoots forward into a 20° hunch that settles to a 14° hurt pose; the body
shoves 0.45 stud; legs splay ~35° for 2 fr; the flung arm stays below the head so the head snap reads, then the
hands go to the face. **Never freeze afterwards**: a 2-swing stagger (roll +7/−5/+3/0 at contact +11/16/21/26 fr)
then a 1.5° crying heave on a 4-fr period for ~2 s.

### 5.9 Collapse to sit (on the floor)
Legs shoot forward and the butt lands in 1.5 fr; the torso folds 30° on impact then unfolds past upright (−9°)
before resting at 6°; the head whips down 40° one frame after the butt lands, rebounds ~25 % past rest (−14°), still
by ~9 fr; a small 0.22 bounce. Then the sitting sway (4.5°, 22-fr cycle).

### 5.10 Sit down (on a box or the floor)
1. Turn the back to the seat if needed (180° in 3 fr, 0.35 stud dip, head tilt 22°), settle 1 fr.
2. Anticipation 2 fr + hold 1 fr: torso leans 22° about the hips (feet planted, legs plumb), arms reach 28°.
3. Drop over 2 fr: the left leg slides out along the floor (no spring, ease-in), the right leg 0.75 fr later, the
   body rolls 8° toward the first leg, the hips fall onto contact (seat height or floor). Seats taller than the hip
   (≥1.3 studs) are hopped onto instead (3 fr, apex 0.3).
4. Impact: torso folds 10 → 36° at landing +1 fr then unfolds past upright (−1°) at +3.5 fr; head whips down 42°
   arriving at landing +1 fr (no spring) and rebounds 10° past rest; arms fling out +22° (to ~60°) and settle at
   38°; legs open in a 32° V; butt bump ≤0.04 stud, never below the seat.
5. Seated pose: hunch 8°, head nod 9°, arms out 38° ("propped").

### 5.11 Stand up
- **Unroll (default, grounded)**: lean forward 36° over 3 fr with the arms forward 45°, hold 1 fr; the legs lead 1 fr
  early and swing from flat to under the body over 4 fr (no spring), so floor contact pushes the hips up; the torso
  unrolls over 5 fr and the spring overshoots ~7 % past upright (lean back ~3°); the feet never leave the floor.
- **Pop (comedy)**: 3 fr, with a 0.22 stud hop.
- From face-down (get up): push-up 3 fr (torso 90 → 60°, arms 62° = hands planted, head up), hold 1, pop up over
  3 fr with a 0.3 hop on the "pop" spring (overshoots back, settles ~0.35 s).

### 5.12 Gestures and acting
- **Pose snap**: face swap at t, body from t+1: torso first, arms/head +1 fr, the rising arm +0.5 fr more; 2 fr
  travel → +15 % overshoot ~1 fr after arrival, −3 % undershoot, still ~5 fr after the peak. When both arms swap
  up/down, the body dips 0.06 stud (1 fr down, 2 fr up).
- **Gravity stop** (arm ending hanging down): key 2 fr to 25 % short of the target, then 3 fr ease-out →
  ~3–4 % overshoot (a dropped bag).
- **Point**: 1.5-fr whip, +20–35 % overshoot (15 % keyed and held 1 fr, the spring adds the rest), slow 5-fr sink,
  final elevation 6°; head and torso follow 1.5 fr later.
- **Angry point**: same, then an undamped wobble ±10° on a 10.5-fr period (decay 0.97 per half cycle) until the cut.
- **Wave**: arm up by overhead(25, 18) = swing 162, raise −25, in 2 fr on the arm spring; rock the raise ±15° (2 fr
  travel + 2 fr hold, 8 fr per cycle) with ∓6° twist about the arm's own axis; head tilts toward the arm 1 fr later;
  arm drops back down the front (gravity stop).
- **Shock**: face swap at t; the body keys start 1 fr before t so the visible sink starts at t: sink ~0.22 stud
  bottoming at t+1.5–2 with the arms swung down/out ~45° (the only real anticipation); hands up to the head by
  t+1.5–4 (+10 %); body rebound +0.03 at t+3.5, dip 0.15 at t+5.5, still at t+7.5.
- **Slap**: wind-up 1.5 fr + hold 1.5 fr (arm 150° behind the side, torso twisted 20° away, 0.4 stud crouch); strike
  ~150–200° in 1–2 fr at hand-to-head height (elevation 104°) with a 26° lunge and a 0.5 stud slide; contact ~3 fr
  after the strike starts; follow-through 20–30° past the front, held 10+ fr; body springs up ~+0.07.
- **Weight**: lift up 2 fr, sag down 6.5 fr; every load change dips the body 0.06–0.12 stud.
- **Nod**: 2 fr down 12°, hold 3, 3 fr up, overshoot 25 % above the start.
- **Look**: head turns/nods in 3 fr (~15 % overshoot, still ~5 fr later), torso twists 25 % of the turn 1 fr later.
- Named poses: point, both_arms_up / ta-da, hands_on_head, hands_on_face, facepalm, shrug, arms_crossed, hips,
  think, flex, wave, hold_forward / carry, scrub, headscrub, cover, rest, neutral.

---

## 6. Camera: framing, angles, lenses, moves, zooms, cuts

### 6.1 The camera's rules
1. **The camera does not bounce. The characters do.** Normal camera moves never overshoot.
2. **It never stops.** Every shot opens at full speed, eases out, then drifts at a constant slow rate until the cut.
3. **Moves are motivated**: punch-ins land on reactions and new speakers; kicks on impacts.
4. **Never below the floor, never over the pole** (clamp camera height ≥0.3 stud, elevation within ±85°).

### 6.2 Framing
| size | body (or posed body box) as a fraction of frame height |
|---|---|
| wide | 0.25 (body centre 60 % from the top) |
| medium | 0.52 |
| close | 0.85 |
| extreme close | 1.45 (overfill is fine) |
- **Head placement**: the head top (including hair/hat) sits **30–41 % from the top** of the frame (medium 34 %,
  close 35 %), never inside the caption band (15–28 % from the top). The face lands ~45 % (medium) to ~53 % (close).
- **Aim at the face and place it with lens shift**, so every zoom scales about the face. If you aim at the frame
  centre, punch-ins push the head up into the caption.
- **Frame the posed body**, not a standing 5-stud assumption: a sitting body is ~3.4 studs, a lying one ~1 stud tall
  (frame lying bodies from above, sized by body length).
- Groups / two-shots span 85–95 % of the frame width.
- About 40 % of reference shots use a foreground occluder (a character's back or a prop) covering 20–50 % of the
  frame.

### 6.3 Heights, angles and lenses
| preset | camera height | pitch |
|---|---|---|
| chest (default) | 2.5 studs | level (−8 … +5°) |
| shoulder | 4 studs | −6 … +6° |
| ground (hero / POV) | 0.6 stud (0.3–1) | looking up 8–22° (15–35° with a skybox) |
| high | head + 1.5–2 studs | looking down 25–35° |
| top-down | above | 70–85° down, with a slow spin |
Lens (vertical FOV): **50°** default; **70–80°** low hero shots, POV through props, foreground framing; **30–35°**
flat side-on group wides.

### 6.4 Shot opening ease-out + drift (every shot)
- Starts at **full speed on frame 1** of the shot. Velocity × **0.85 per frame** (0.80–0.89) — the same as
  `camera = lerp(camera, target, 0.15)` each 30 fps frame. About 85 % of the move is done by frame 12.
  Measured example: 8.7, 7.7, 6.9, 6.2 %/fr zoom on consecutive frames.
- The move is mostly lens zoom (85 % FOV, 15 % dolly).
- Default amounts: push +30 %, pull −15 %, orbit 20° of azimuth. Total shot moves range 15–90 %.
- Then **constant drift**: push 0.35 %/fr, pull 0.30 %/fr, orbit 0.22 %/fr outward plus 0.45°/fr of azimuth;
  optional roll creep 0.13–0.25°/fr. Velocity = the larger of the ease-out and the drift (not the sum).

### 6.5 Beat moves
| move | numbers | when |
|---|---|---|
| **bell punch** | +8–15 % (default 12 %) over 10 fr, velocity profile 0.03, 0.08, 0.16, 0.21, 0.17, 0.14, 0.11, 0.08, 0.04, 0.01 × total (3 fr in, 6 fr out); pure lens zoom; never returns | reactions, a new speaker, a landing |
| **shout** | optional anticipation pull-back −15 % over 4 fr that starts at full speed (−5, −3, −4, −3 %), hold 1 fr, then +25 % in 3 fr (0.45, 0.40, 0.15 of the total) | a shout, a big reveal |
| **impact kick** | in 2 fr: knocked back 20 % (60 % of it dolly), camera drops ~7 % of frame height while still aiming at the face (the background slides down), 3–6° roll; returns ×0.82 per frame to 75 % recovered (~65 % by frame 11), no overshoot; the drop and roll are held | heavy landings, hits |
| **slap punch** | +14 % in 3 fr, back out over ~8 fr (0.26, 0.31, 0.20, 0.10, 0.06, 0.04, 0.02, 0.01) | a slap's contact |
| **jolt** | −3.9 % in 2 fr, then 30 % back over 4 fr | a spin/whip landing |
| **crash zoom** | accelerating push over 8–10 fr, +100–120 %, then cut or stop dead | a dramatic reveal |
| **counter** | push in 2.4 % for 0.13 s, then pull out 4.5 % and glide to rest | a big beat (camera anticipation) |
| **dutch** | snap to 7–9° in 1–2 fr and hold (no spring back), or creep 0.2°/fr | tension, chaos |
| **handheld float** | roll ±1° sine, 20–25 fr period, ±1 % bob | calm shots |
| **scream shake** | new random offset every 1–2 fr, horizontal 0.2–2.4 % of width, vertical ±1.1 %, flips 60 % of the time, no roll, no decay while the scream lasts (~17 fr); shake the caption too | screams and rage only |

### 6.6 Transitions
- **Hard cuts** are the norm, no fades. Shots last **0.5–1.8 s, median 1.1 s**, with an occasional 4–5 s continuous
  camera (orbit → travel → hero angle).
- **Cut on the action**: shots start mid-anticipation or mid-move and end mid-move, or 5–10 fr after a settle.
  Walks start 3–5 fr before their first shot.
- **Whip**: the outgoing shot accelerates over its last 3 frames (0.25, 0.70, 1.0 × 0.38 frame heights per frame),
  the cut sits on the fastest frame, the new shot lands with one 0.33 step and stops dead. Whip sideways, or down
  from a high camera; never up from a camera already looking up (all sky).
- **Fly-through** between two characters: ~11 fr: approach 4 fr at head height, wrap around the arriving
  character's head (radius ~2 studs, aim locked on that head, ≤40°/fr turning), release 2 fr into the arrival
  shot's drift. Switch the speaker caption when the head fills the frame.
- **Damped follow** for walks and jumps: the camera chases the subject's head by 0.15 per frame, height weighted
  0.35 outside a ±0.5 stud dead zone, with 12 % of the frame width of lead room in the direction of travel; it eases
  out when the subject stops (no dead stop).

---

## 7. Look: lighting, colour, depth of field, haze, sets

The reference look is Roblox Studio **"Future" lighting**: a hard-ish sun with a soft penumbra, blue-violet tinted
shadows, bloom on bright and emissive things, saturated plastic colours, clean and bright.

### 7.1 Lighting presets
| | day (baseplate, driveway) | night | interior (pastel) |
|---|---|---|---|
| sun | strength 2.75, elevation 52°, front-left, #fff1dc, angle 2° | 4.5, elevation 50°, front-right, #eef0ff, 2° | 1.8, elevation 60°, 6° |
| ambient (= shadow tint) | #a7aef0 × 0.62 (blue-violet) | #565cb0 × 0.36 (navy) | #f2e4ec × 0.9 |
| exposure | 0 | 0 | +0.7 EV (overexposed, lifted blacks) |
| bloom (intensity, threshold, size) | 0.3, 0.9, 0.55 | 0.6, 0.9, 0.6 | 0.4, 0.85 |
| grade | saturation 1.1, contrast +4 % | saturation 1.12, contrast +10 % | saturation 0.85, contrast −6 %, warm-pink lift |
| haze | #cfe6f4 from 60 studs (max 0.72) | #0f2029 from 30 studs (max 0.85), floor exempt | none |
| motion blur | **off** | off | off |

- The sun is kept **front-lit** so faces read. The camera sees a vivid sky, but the light the sky casts is near
  neutral, so faces in shadow never turn blue-grey.
- Grade in display (sRGB) space, so contrast pivots on mid-grey like Roblox's ColorCorrection.
- **Measured trap**: the night reference *looks* hugely saturated, but the floor pixel is the plain baseplate green
  fully lit (88, 196, 72) against a near-black sky (3, 12, 22). It is saturated colours against dark, not a heavy
  grade. A real 1.5× saturation grade ruins it. Night = strong key + dark sky + navy ambient + mild grade.

### 7.2 Depth of field
Focus on the camera target (the face) every frame. Background blur at 540 px wide, by how tall the framed area is:
| | wide (≥18 studs framed) | medium (~10) | close (≤5.5) |
|---|---|---|---|
| day | 0 px | 3 px | 6 px |
| night | 1.5 px | 6.5 px | 10 px |
| interior | 0 | 2 | 4 |

### 7.3 Sets (no dead sky, no empty floor)
- **Baseplate (day)**: the Roblox 2022 baseplate texture: plate #58bb47, inset rounded squares #5fc44c with a dark
  groove #17681a just inside the edge, a soft shade, a slight bump; **pitch 1.36 studs**, square ~half the pitch;
  anisotropic filtering so the grid stays crisp to the horizon. Sky: gradient #cfe9f6 (horizon) → #2a78e6 (top) with
  cumulus clouds. Dressing: stepped lavender pillar walls behind, a ring 24–60 studs out of voxel pines, small block
  houses with pyramid roofs, crate stacks, low walls, lamp posts; more pines to 220 studs; pastel towers far away.
  Keep a 22-stud radius around the action and a lane toward the camera clear.
- **Baseplate (night)**: the same floor, navy sky with large sparse grey 4-point stars, lavender pillars (92, 87,
  140), dark blocky pines that nearly vanish into the sky (15, 32, 39), pink neon gems whose lights tint the floor.
- **Driveway (suburban)**: brick house with a front gable and white 4-panel garage door, speckled lavender-grey
  concrete driveway (187, 177, 190), lawn, mulch beds and bushes, sidewalks, road with double yellow lines,
  neighbouring houses and far rows, street lamps, low-poly cone pines to 320 studs, cloud sky, pale cyan haze.
- **Interior (pastel)**: overexposed +0.7 EV, saturation 0.85, warm-pink cast.

---

## 8. Text, faces and effects

### 8.1 Captions
- **Title** (the skit's premise): white semibold sans (Builder Sans SemiBold look; on Windows, Segoe UI Variable
  Semibold Display, tracking −3.5 %), **3 px black stroke at 540 wide** (0.55 % of width) with all strokes drawn
  before the fills so neighbouring letters' outlines merge, faint soft shadow. Cap height ~22.5 px at 540 (~5.5 % of
  the width per line height), first baseline **20 % from the top**, wrap at ~70–72 % of the width. On screen the
  whole video, no animation.
- **Speaker line** (`Name: two words`): same style at ~0.65–0.7× size, directly under the title. Hard switch, no
  animation, 0–5 fr before the camera lands on that character (15–35 fr before their showcase action).
- **Spoken-word captions** (dialogue skits): Arial Bold style, white (screams red #e8303a), size scales with loudness
  (13 % of the width for a whisper up to 74 % for a shout), centred ~22 % from the top, pop in 0.78 → 1.0 scale
  over 3 fr (ease-out, no overshoot), hard cut out, shake with the camera on screams.
- Keep the caption band (15–28 % from the top) clear of faces.

### 8.2 Faces
Hard one-frame swaps, never blended, **1 fr before the body moves** (the face is the anticipation for reactions).
At a shock moment, swap once per frame for 3 frames. Typical: angry at a jump's crouch, joy in the air, shock at a
trip, pain on a stagger, scream on a tantrum, smug after a gag.

### 8.3 Effects
| effect | spec |
|---|---|
| dust puffs | ~7 soft off-white puffs, burst outward and rise, full size by 25 % of the life, shrink after 45 %, ~0.45 s; placed **beside** the body (±2.2 studs), never on it |
| impact strokes | 7 white radial strokes facing the camera, expanding, **2 frames** (or thin white arcs on the floor) |
| sparkles | white 4-point stars, pop in at full size, hold 2–4 fr, shrink out; 1–3 at a time; they bloom |
| flash | one full-screen white frame, fading with a half-life of 3 fr |
| rage backdrop | flat colour backdrop decaying pink-red → dark maroon over ~7 fr |
| finale impact frames | 6 single frames alternating lilac-white, magenta, black, dark purple, dark purple, magenta, with a white scribble outline of the figures |
| bubbles / water | iridescent rings drifting up (~1 s life), cyan streaks |

---

## 9. The engine: how a clip is built and rendered

The engine (folder `bounce/`) does all of the above automatically. It is pure Python for the animation, and
Blender 5.2 (EEVEE) for rendering, using real Roblox R6 avatar meshes.

### 9.1 Folder map
| path | what |
|---|---|
| `core/anim.py` | Actor / Channel / Camera / Scene, the spring model, ground contact, pivots, events, bake |
| `core/ease.py` | easing curves (sine, quad, expo camera ease, bell, Roblox Back/Elastic for A/B tests) |
| `moves/walk.py` | walk (walk, carry, stagger, scurry, run), turn, stop, release |
| `moves/jump.py` | jump, land, hop, tantrum_hops, pop_up |
| `moves/fall.py` | trip_fall, fall_back, death_drop, hit_react, collapse_sit, get_up, cancel |
| `moves/sit.py` | sit (floor/box), stand_up, sit_idle, hold (alive/dead), attitude |
| `moves/act.py` | pose (~20 named poses), point, wave, shock, slap, lift, weight, loop, nod, look, overhead |
| `camera/shots.py` | shot, punch, shout, kick, slap, jolt, crash, counter, dutch, handheld, shake, whip, fly, ots, on, check |
| `render/blender_render.py`, `render/sets.py` | Blender scene, sets, lighting presets, DOF, haze, effects |
| `tools/post.py` | captions, flash, contact sheets, MP4 encode |
| `tools/compare.py` | side-by-side strip: reference frames on top, ours below, same timing |
| `run.py` | one command: scene → bake → render → captions → MP4 |
| `STYLE.md`, `ENGINE.md` | short style bible and engine API guide |

### 9.2 A scene script
```python
S = anim.Scene("my_clip", duration=10, set_name="baseplate")      # baseplate | baseplate_night | driveway
hero = S.actor("hero", avatar="red", x=-11, y=0, yaw=-90)
friend = S.actor("friend", avatar="ben", x=9, y=7, yaw=200)

t = W.walk(hero, 0.15, -4, 0, scene=S)           # every move returns the time it ends
t = W.turn(hero, t + 3 * F, 0.0, scene=S)
W.release(hero, t + 2 * F)                       # hand the legs back before jump/fall/sit
t = J.hop(hero, t + 6 * F, scene=S)
t = J.jump(hero, t + 4 * F, dx=5, scene=S)
t = FL.trip_fall(hero, t + 2 * F, scene=S)
t = FL.get_up(hero, t + 22 * F, scene=S)
t = SI.sit(hero, t + 4 * F, seat=dict(h=1.2, yaw=0), scene=S)
A.wave(hero, t + 0.5)
A.shock(friend, 3.5)

C.shot(S, 0.0, hero, size="wide", height="high", az=35, move="push", amount=0.45)
C.shot(S, 0.55, hero, size="medium", height="ground", az=55, move="pull", amount=0.15, follow=True)
C.on(S, "impact", C.punch, 0.14)                 # camera beats hook onto events the moves record
S.caption(0, S.duration, "Your title here", "title")
C.check(S)                                       # warns: head in caption band, out of frame, sky, fast turns
```
Moves record their key moments as events (`impact`, `flop`, `hit`, `sit`, `dead`, `up`), so camera beats and
effects attach to the exact frame.

### 9.3 Commands
```
python bounce/run.py <scene.py> --fps 30 --sheet-only --out bounce/out/<name>     # tuning preview + sheets
python bounce/run.py <scene.py> --curves                                          # plot every channel, no render
python bounce/run.py <scene.py> --fps 24 --res 1080x1920 --samples 32 --quality final --out bounce/out/<name>
python bounce/tools/compare.py <ref id> <ref f0> <ref f1> <our frames dir> <our f0> <out.jpg>
```
Preview 540x960 ≈ 0.2 s/frame; final 1080x1920 ≈ 5 s/frame (EEVEE, 32 samples, raytracing, Standard view
transform, no motion blur).

### 9.4 Rules for writing new moves
- Keys are targets travelling 1.5–3 fr; the springs make the bounce.
- Record the key moment with an event.
- Faces swap 1 fr before the body.
- Living characters never hold exactly still; dead ones exactly still.
- Release planted feet before jumps/falls/sits; cancel a fall's leftover stagger before the next move.
- Cycle steps on the 24 fps grid; hard contacts on whole frames.
- Arms above the shoulder: overhead rule (3.3).

---

## 10. Doing it by hand in Roblox Studio (Moon Animator) or any animation tool

You do not need the engine to get this style. Translate the spring into keys:

1. **Animate at 30 fps** (or 60 with doubled counts). The slap reference animates characters "on 2s" at 60 fps
   (each pose held two 60 fps frames) while the camera moves every frame.
2. **Block pose to pose**: a new pose roughly every 9–10 frames, near-dead holds between.
3. **For each pose change, key the spring by hand** using the table in 4.3. For a normal (std) move from A to B
   starting at frame 0: frame 0 = A, frame 3 = B + 2 %, **frame 4 = B + 15 % of the move**, frame 6 = B − 2 %,
   frame 8–9 = B. Use Sine/Quad In-Out between these keys. For a "pop": frame 4 = +47 %, frame 9 = −5 %, frame 13 = B.
   For a "light" move: frame 3 = +5–10 %, frame 5 = B.
4. **Offset the parts**: face swap 1 frame before; torso keys at frame 0; head keys shifted +1 fr (and give the
   head the biggest overshoot); arms +1 fr; second arm +0.5–1 fr.
5. **Add anticipation only on big actions** (jump crouch, slap wind-up, stand-up lean): a key 25–45 % the other way,
   2–3 fr before the travel, held 1 fr.
6. **Loops as trapezoids**: travel 2 fr, hold 2–3 fr with a 1-frame 10–20 % bump at the extreme.
7. **Roblox easing styles**: if you prefer Moon Animator's built-in easing instead of hand keys, "Back Out" on the
   arrival key gives a single overshoot (~10 %); "Elastic Out" gives multiple wobbles (too many for this style: use
   at most one). The hand-keyed spring in step 3 is closer to the reference.
8. **Arms overhead**: rotate the shoulder forward/up (swing), then tilt out — never raise straight out sideways past
   ~100°.
9. **Camera**: in Studio, tween the camera with Quad/Exponential Out from full speed at the cut, then keep a slow
   constant push (0.2–0.5 % per frame); never let it stop. Punch-ins as listed in 6.5.
10. **Lighting**: Studio "Future" lighting, ColorCorrection saturation ~0.1, contrast ~0.04 by day; Bloom intensity
    ~0.3, threshold ~0.9; DepthOfField on mediums and closes, focused on the face; no motion blur.

---

## 11. Lessons learned (mistakes that cost us time)

- **Double bounce**: putting overshoot eases on the keys *and* a spring on the channel. Keys must be plain fast
  travels.
- **Detached arms**: rotation order and sideways raises past 100° (section 3.3).
- **Camera under the floor / flipped**: an impact kick on a ground-level camera pushed it below the floor and turned
  the picture upside down for 13 frames. Clamp height ≥0.3 stud and elevation within ±85°.
- **Heads in the caption**: aiming the camera at the frame centre and zooming about it pushes heads up. Aim at the
  face, place it with lens shift.
- **Framing a standing body that isn't standing**: sitting and lying bodies need their real posed box.
- **Foot skating**: legs must follow distance travelled; footprints go under the leaning hip; leans need a hip pivot
  or leg counter-swing; switch pivots only while upright.
- **Push-up frame in a fall**: if the legs swing up before impact, one frame shows the body propped on its hands.
  Keep the legs in line until 1 fr before impact, snap them up on the impact frame.
- **Frozen victims**: a hit reaction that holds perfectly still reads as dead. Living characters always drift.
- **Teleport drops**: a 1.45-stud drop in one frame. Spread it over 2 fr with the legs sliding out.
- **Floating stand-ups**: the body rose while the legs stuck out. The legs must lead and floor contact pushes the
  body up.
- **24 fps aliasing**: a 3.2-frame run step hitches every other step at 24 fps. Put steps on the grid.
- **Thuds between frames**: a leg landing between two rendered frames shows as jitter. Place contacts on whole
  frames.
- **Over-grading night scenes**: the punch is in the albedos and the dark sky, not in a saturation slider.
- **Dust on the body**: puffs spawned at the torso centre read as white blobs. Put them beside the body.

---

## 12. Known gaps
- R6 has no knees: crouches and landings sink the soles slightly into the floor (hidden by dust and pose).
- The slap has no smear frame yet.
- The camera fly-through is checked numerically but not yet in a final render.
- No bathroom/interior set; the driveway has no car or tall grass.
- Gestures and lighting had one critique round; walk, jump, fall, sit and camera had two.
