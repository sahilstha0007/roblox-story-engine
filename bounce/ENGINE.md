# Bounce engine — how to work in it (for animators, critics and the camera/look team)

Folder: `bounce/`. The style to hit is in `STYLE.md` (read it first). This file is for people changing the engine
itself; to make videos you only need `STORY_PIPELINE.md` and `plan.json`.

## Layout
| path | what | owner |
|---|---|---|
| `core/ease.py` | easing curves + named presets | instructor (main session) |
| `core/anim.py` | Actor / Channel / Camera / Scene, spring follow, bake | instructor |
| `moves/<move>.py` | one move family per file (walk, jump, fall, sit, act) | that move's animator |
| `moves/basic.py` | first-draft moves (legacy reference; do not import in new work) | nobody |
| `camera/shots.py` | camera helpers that key `Camera` channels | camera animator |
| `render/blender_render.py`, `render/sets.py` | Blender renderer, sets, lighting, effects | look team |
| `scenes/*.py` | scene scripts (`build()` returns `anim.Scene`) | whoever made it |
| `tools/` | post (captions, sheets, mp4), plot_curves, compare | instructor |
| `out/<scene>/` | renders | whoever ran it |

**Only edit files you own.** If you need a core change (new channel, new ease, spring behaviour), describe
it exactly in your final report; the instructor applies it. You may add new scenes and new files under your
own name.

## Model in one paragraph
Time is in **seconds** (1 reference frame `F = 1/30`). An `Actor` has channels (`root.x/y/z/yaw/ground`,
`torso.pitch/roll/twist`, `head.nod/turn/tilt`, `larm|rarm|lleg|rleg.swing/raise/twist`; shorthand
`arms.swing` = both, `arms.raise: (left, right)`). Degrees: swing forward +, raise sideways outward +,
pitch = lean forward +, nod = look down +, turn = look left +, roll/tilt = toward own right +. `root.z` with
`root.ground=1` (default) is the height of the lowest body point above the floor (so a lying body rests on the
floor automatically; negative z sinks into the floor = crouch). Yaw 0 faces +y, which is toward a camera with
az=0. Forward vector = (-sin yaw, cos yaw).

**Keys are targets; springs make the bounce.** `a.move(t, dur, {pose}, ease="smooth")` adds a hold key at t
and a target key at t+dur. Every channel then chases its keyed value through a damped spring
(`a.spring[group or channel] = (period_s, zeta)` or `None` to follow keys exactly; defaults in
`anim.SPRING_DEFAULT`: period 5 fr, zeta 0.4–0.55). So: key fast travels (1.5–3 fr, ease "smooth", "out" or
"linear") and let the spring overshoot and settle. Do NOT also use the old keyed-bounce presets ("pop",
"snap", "wobble") on sprung channels, or you get a double bounce. Use them only on channels whose spring you
set to None. Explicit anticipation = an extra small key in the opposite direction before the travel.
Per-group extra lag: `a.lag["head"] = F` (default head/arms +1 fr). Additive procedural loops:
`@a.layer def fn(actor, t): return {"lleg.swing": ...}` (layers are not sprung, they add after the spring).
Faces: `a.face(t, "shock")` (names in `assets/generated/faces/`: angry blank blushing cry dizzy evil furious
grin happy joy love neutral pain sad scream shock smug sob sus talk teary terror worried).

Camera: `S.cam = anim.Camera(tx, ty, tz, dist, az, el, roll, fov, sx, sy)`; `cam.move(t, dur, ease="cam", dist=..)`
(ease "cam" = exponential ease-out like the reference); `cam.follow(actor, lag)`; layers `anim.drift(...)`,
`anim.shake(...)`; cuts `S.cut(t, **camera init)` returns a new Camera used from t.
Captions: `S.caption(t0, t1, "text", "title"|"sub")`. Effects: `S.effect(t, "dust", pos=(x,y,0))`.
Props: `S.props.append(dict(kind="box", pos=(x,y,z_bottom), size=(sx,sy,sz), color="#hex"))`.

## Running
    cd <this project folder>
    python bounce/run.py bounce/scenes/<scene>.py --fps 30 --sheet-only --out bounce/out/<yourname>_<n>
      -> bake.json, curves.png (every animated channel at 30 fps), frames/NNNN.png, sheet_NN.jpg (1 s each)
    python bounce/run.py bounce/scenes/<scene>.py --curves            # curves only, no render (instant)
    python bounce/tools/compare.py <ref id> <ref f0> <ref f1> bounce/out/<dir>/frames <our f0> <out.jpg>
      -> reference frames on top, ours below, same timing (render at --fps 30 for 1:1)
About 25 s per 100 frames at 540x960. Render at **30 fps** while tuning (frame-for-frame with the
reference); the final deliverable is 24 fps. Look at the sheets and the curves image every iteration (Read
the .jpg/.png). Keep iterations small: change, render, look, compare.

## Core additions (round 1 requests)
- `root.pivot` channel (0..1, default 0): 1 = torso pitch/roll/twist pivots at the hips (bottom centre) instead
  of the torso centre, so leans and tilts no longer slide the feet. Key it like any channel. The pivot point is
  `a.pivot_z` (torso-local height: -1 hips, default; -3 feet, for falls).
- `a.nospring(channels_or_groups, t0, t1)`: inside the window the channel follows its keys exactly (hard stops,
  hand-built drops), blending in over 1.5 fr on entry; on exit the spring resumes with the key velocity.
- Spring classes by name: `a.spring[part] = "light" | "std" | "pop" | "heavy"` or `(period_s, zeta, kick)`.
- Stable public helpers: `anim.euler_matrix`, `anim.mat_mul`, `anim.mat_vec`, `anim.PARTS`, `anim.lowest_point`.
- `a.show(t, False)` at t=0 now works.
- Rule for lying bodies (ground contact lifts the whole body to the lowest point of ANY part): while face-down,
  no positive leg/arm swing and no positive head nod; land limb keys 1 fr early because arms lag +1 fr.

## Camera: use camera/shots.py (camera animator, round 1)
Prefer `from camera import shots` helpers over raw `cam.move`: `shots.shot(S, t, subject, ...)` (opens at full
speed, x0.85-0.88/fr decay into a constant drift; returns the new camera), `shots.punch`, `shots.shout`,
`shots.kick`, `shots.whip`, `shots.fly`, `shots.shake`, `shots.dutch`, `shots.handheld`, `shots.crash`,
`shots.counter`, `shots.frame`. `cam.move(ease="cam")` stops dead on the key, which the reference never does.
`anim.shake` (decaying sine with roll) is DEPRECATED: the reference scream shake is random per 1-2 fr, no roll,
no decay -> `shots.shake`. Zoom is mostly lens: dolly share ~0.15 for shot moves, 0 for punches, 0.6 for kicks.
- `a.spring_at(t, channels_or_groups, spec)`: switch the spring spec from time t on (class name, tuple or None),
  e.g. a thrown point `(10*F, 0.4)`, an angry wobble `(10.5*F, 0.05)`, then back to `"std"`.
- `a.pitch_legs = 1.0` (default 0): legs counter-swing the sprung torso.pitch (applied after springs, before
  layers) so pitching the torso doesn't lift planted feet. Don't combine with your own leg compensation.
- `a.world(t)`: final posed state (loc, yaw, joint eulers) after springs, layers, pivot and ground contact.
  `a.bounds(t)`: world box of the posed body {min, max, head (centre), top (head top incl. hair)} for framing
  sitting/lying/jumping bodies. Call `S.prepare()` first.
- Events: moves call `a.event(t, "land"|"impact"|"contact"|"sit"|"stop"|..., **data)`; cameras/effects read
  `S.events(name)`. Every move function should record its key moment.
- `a.set_pivot(t, value)`: switch root.pivot at t with no body jump (shifts later root x/y keys). 1 = hips,
  3 = feet (default pivot_z -1), 0 = torso centre. Prefer this over keying root.pivot directly. Do not change
  `a.pivot_z` per actor. `a.nospring` accepts "arms"/"legs" too.
