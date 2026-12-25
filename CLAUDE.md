# Roblox Story Engine: read this first

This folder makes vertical "In this town..." Roblox-style story Shorts (about 30-150 s): blocky characters in real
Roblox clothing, bouncy animation, a cut every second or two, one-word captions and a narrator. Blender draws the
pictures; Python does everything else. It all runs on the user's own computer, free, except Claude itself.

## Who you are talking to

Most people using this folder are beginners: often young, often new to coding and to the terminal. So:

- Talk like a friendly, patient teacher. Short sentences. Plain words. No jargon (say "the program that draws the
  video", not "the renderer"; say "a window where you type commands", not "a shell").
- One step at a time. Say what you are doing and why in one line, then do it.
- Do the work for them. Never tell them to type a command you could run yourself. Only ask them to do what you
  can't: click an installer, sign in to a website, approve a permission, paste their own key into keys.env.
- Never ask them to paste a password, key or cookie into the chat. Keys go in `keys.env` only.
- When something fails, don't dump the error on them. Explain in one sentence, fix it, and carry on.
- Celebrate when the video is done and tell them exactly where the file is.

## Skills (use them)

| when the user... | use skill |
|---|---|
| is new, says "set me up", "get started", "install", "does it work?", or anything fails because something is missing | `setup` |
| wants a video, has an idea or a script, says "make a video" | `make-town-video` |
| wants ideas, a script, a hook or a title | `town-story-scripts` |
| wants a new character, different clothes, their own avatar | `new-character` |
| wants a Roblox catalog item, hair, hat or accessory, or fetched items clip/sink into the head or poke through the body | `fetch-items` |

If `settings.json` does not exist yet, the user has not been set up: start with the `setup` skill before anything else.

### Engineering skills (`.opencode/skills/`, commands in `.opencode/commands/`)

Installed from `addyosmani/agent-skills`, `karpathy/autoresearch` and `anthropics/claude-cookbooks`. When the task
matches one, load it with the `skill` tool before acting; follow its workflow fully.

| when the work is... | skill | command |
|---|---|---|
| a feature or behaviour change with no spec yet | `spec-driven-development` → `planning-and-task-breakdown` → `incremental-implementation` → `test-driven-development` | `/spec` `/plan` `/build` `/test` |
| a bug, failing test or unexpected behaviour | `debugging-and-error-recovery` | |
| reviewing changes | `code-review-and-quality` (+ `security-and-hardening`, `performance-optimization`) | `/review` |
| simplifying / refactoring | `code-simplification` | `/code-simplify` |
| defining the quality bar once | `constraint-driven-development` | `/constraints` |
| shipping or releasing | `shipping-and-launch`, `git-workflow-and-versioning` | `/ship` |
| web/UI work, web perf or accessibility audits | `frontend-ui-engineering`, `performance-optimization`, `accessibility-engineering` | `/webperf` `/a11y` |
| ambiguous request worth clarifying first | `interview-me`, `idea-refine` | |
| auditing a notebook | `cookbook-audit` | |
| autonomous LLM pretraining experiments (needs a single NVIDIA CUDA GPU; this laptop has none) | `autoresearch` | |
| brand-styled documents, financial ratio analysis or financial models | `applying-brand-guidelines`, `analyzing-financial-statements`, `creating-financial-models` | |

GSD workflow skills (`gsd-*`) are installed globally too; use them for multi-phase milestone planning when asked.

## The commands (you run these)

```
python setup_check.py [--fix]                        is everything installed? (--fix installs what's missing)
python make_video.py demo                            the built-in test video
python make_video.py cast                            who can be in a video (picture: assets/cast_lineup.jpg)
python make_video.py new <name> --text "script..."   start a video
python make_video.py voice <name> --target <sec>     narration (free voice by default) + word timings
python make_video.py scriptcheck <name> --seconds 60  checks the script before staging (ViewGum: pace, beats, endings)
python make_video.py check <name>                    finds staging problems: fix every one
python make_video.py preview <name>                  quick low-res render + contact sheets to look at
python make_video.py final <name>                    full 1080x1920 -> bounce/clips/<name>/out.mp4
python new_character.py ...                          make a character (see CHARACTERS.md)
```

## Rules for every video (the house style)

Full rules: **bounce/STORY_PIPELINE.md**. Read it before staging a video. The main ones:

- **Hook:** the rule is visible and something big moves in the first second.
- **Places:** every line plays in the place it names; backgrounds have extras (`life`); no shot over 3 s.
- **The picture shows what the line says:** every object, place and action a line names is on screen. `check`
  enforces it.
- **No overlaps, no back-of-head shots, nothing blocked or tiny.** `check` reports all of it.
- If the user gives their own script, use it word for word unless they ask for changes.
- You cannot hear the audio. Say so, and ask the user to listen to the voice and music.

## Map

| path | what |
|---|---|
| `make_video.py` | the one command |
| `setup_check.py` | checks and installs everything |
| `settings.json` / `keys.env` | the user's choices (voice etc.) / their private keys (never print these) |
| `audio_tools/make_voice.py` | voices: edge (free, default), kokoro (free, offline), elevenlabs (key) |
| `new_character.py`, `CHARACTERS.md` | making characters |
| `bounce/STORY_PIPELINE.md` | all staging rules, sets, verbs, props, checks |
| `bounce/tools/plan_story.py` | plan.json format (docstring) -> animated segments |
| `bounce/render/`, `bounce/render/setlib/` | sets (built-in and saved) |
| `examples/demo/` | the smallest complete example (script.txt + plan.json) |
| `assets/` | characters, set models, sounds, textures, fonts |

## R15, Manhwa Look & v2 Studio Pipeline (`assets/avatars_r15/`)

- **17 R15 Avatars (`assets/avatars_r15/`)**: `prashna_r15` + 16 Lookism avatars (`daniel_r15`, `daniel_new_r15`, `logan_r15`, `mrs_park_r15`, `zack_r15`, `mira_r15`, `vasco_r15`, `hyeji_r15`, `mae_r15`, `beom_r15`, `soojin_r15`, `gun_r15`, `james_r15`, `johan_r15`, `jake_r15`, `goo_r15`), cleanly isolated from `assets/avatars_classic/` (R6).
- **Build & QA**:
  - `python3 tools/r15_cast.py all [--render]` — rebuilds body geometry (`r15_rig.py`), 3D garment shells (`r15_clothes.py`), sculpted ribbon hair (`r15_hair_styles.py`), and `1024x1024` Manhwa face/expression packs (`lookism_r15_paint.py`).
  - `python3 tools/r15_qa.py --only manhwa_lineup,manhwa_faces,manhwa_turn,manhwa_action,r6` — generates `bounce/out/qa/r15_lineup_manhwa.png`, `manhwa_face_closeup_grid.png`, `manhwa_turnaround_male_female.png`, `manhwa_action_qa.png`, and `r6_smoke_ben.png`.
- **v2 Studio & Render Flags (`bounce/render/blender_render.py`, `bounce/core/`)**:
  - `--style roblox_clean|lookism_dramatic|manhwa_cel|cinematic_warm`, `--tod morning|noon|golden|dusk|night_neon`, `--outlines auto|on|off`, `--shutter <float>` (default `0.18`).
  - `bounce/core/director.py` (`shot_wide`, `shot_closeup`, `shot_ots`, `shot_two_shot`, `shot_dutch`, `whip_pan`, `dramatic_zoom`, `cam_trauma`), `actor.look_at(...)`, `bounce/moves/combat.py` (`martial_stance`, `jab_cross`, `uppercut`, `roundhouse_kick`, `dodge_slip`, `stagger_back`, `knockback_slide`, `clash_exchange`), `bounce/moves/social.py`, `bounce/render/vfx.py` (3D emotes, strike smear arcs, 1–2f impact frames), `bounce/render/props.py`, `bounce/render/setlib/alleyway_night.py`, `bounce/audio/` (multi-voice TTS + WAV lip sync + SFX mixer + face-aware `.ass` captions), `bounce/core/episode.py` (per-shot SHA-256 caching), and `tools/retarget_action.py` (`assets/r15_actions.blend`).
- **Sets & Corridors**: `basantapur` (`y in [-4, 4], x in [-30, 30]`, `az = -34..-20` for `+X` runs), `j_high` (main building at `Y = -28`, shoot from `+Y` looking `-Y` with `az ≈ 0`), `alleyway_night` (corridor `y in [-2.5, 2.5]`).
