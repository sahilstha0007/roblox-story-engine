# BGM tracks

`bounce/audio/bgm.py` loads a track by name from this folder
(`assets/bgm/<track>.wav|.mp3|.ogg|.flac`), loops it to episode length, ducks it
−14 dB under dialogue, and hard-drops 0.25 s of silence before every
`impact_frame` beat.

Drop royalty-free mood tracks here (WAV preferred, any common format works —
ffmpeg resamples to 48 kHz stereo):

| File | Mood | Used by |
|---|---|---|
| `tense.wav` | low drone / ticking tension | standoff + dialogue episodes |
| `fight.wav` | driving percussive loop | combat episodes (hits hard on punch frames) |
| `chill_kathmandu.wav` | lazy sarangi/flute groove | Basantapur slice-of-life |
| `emotional.wav` | soft piano/string bed | story/emotional beats |

Set the track in `episodes/*.json` via `"bgm": "tense"` (extension optional).
If the named file is missing, `bgm.py` falls back to a built-in procedural
112 bpm marimba loop — episodes never fail, but they also never sound scored.
Keep tracks loopable (match start/end energy) and dialogue-friendly
(no vocals, minimal highs above 6 kHz).
