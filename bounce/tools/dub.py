"""Dub a finished clip into another language without restaging it.

    python bounce/tools/dub.py <dst_clip_dir> [max_pause=0.22]

<dst>/beats_<lang>.json = {"source": "<src clip name>", "lang": "es", "signs": {"3 DAYS": "3 DÍAS", ...},
                           "beats": ["one translated line per source beat", ...]}
<dst>/audio/vo_raw.(mp3|wav) = the translated narration (same voice as the source).

Writes into <dst>:
  audio/vo.wav       tightened voice (same tidy/speed rules as vo_prep.py)
  captions.json      the spoken words + their times (faster-whisper word timestamps; story_render shows these)
  timings.json       the SOURCE words, each source beat's word times stretched onto that beat's span in the new
                     voice, so every "wN" action in the staging still lands inside the right beat
  plan.json          the source plan with translated signs; story.py stub
  audio/music.wav    the source clip's music, reused (looped from its music_raw if the dub runs longer)
"""
import difflib
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import wave

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
B = os.path.dirname(HERE)
ROOT = os.path.dirname(B)
sys.path.insert(0, os.path.join(ROOT, "audio_tools"))
sys.path.insert(0, HERE)
import narrate as N  # noqa: E402

dst = os.path.abspath(sys.argv[1])
maxp = float(sys.argv[2]) if len(sys.argv) > 2 else 0.22
cfg_path = glob.glob(os.path.join(dst, "beats_*.json"))[0]
cfg = json.load(open(cfg_path, encoding="utf8"))
lang = cfg["lang"]
src = os.path.join(B, "clips", cfg["source"])
A = os.path.join(dst, "audio")
SR = N.SR


def read(path, sr):
    tmp = os.path.join(A, "_tmp.wav")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", path, "-ar", str(sr), "-ac", "1", tmp], check=True)
    f = wave.open(tmp)
    a = np.frombuffer(f.readframes(f.getnframes()), np.int16).astype(np.float32) / 32768
    f.close()
    return a


def write(path, a, sr):
    w = wave.open(path, "w")
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
    w.writeframes((np.clip(a, -1, 1) * 32767).astype(np.int16).tobytes()); w.close()


def norm(w):
    w = w.lower()
    for a, b in zip("áéíóúüñ", "aeiouun"):
        w = w.replace(a, b)
    return re.sub(r"[^a-z0-9]", "", w)


# ---------------------------------------------------------------- 1. voice: tidy pauses, keep the natural pace
src_tm = json.load(open(os.path.join(src, "timings.json")))
raw = glob.glob(os.path.join(A, "vo_raw.*"))[0]
a = N.tidy(read(raw, SR), SR, maxp)
d0 = len(a) / SR
target = float(os.environ.get("DUB_TARGET", src_tm["duration"]))
speed = min(1.25, max(1.0, d0 / target))
tight = os.path.join(A, "_tight.wav")
write(tight, a, SR)
vo = os.path.join(A, "vo.wav")
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", tight, "-filter:a", "atempo=%.4f" % speed, "-ar", "48000",
                "-ac", "1", vo], check=True)
dur = len(read(vo, SR)) / SR
print("voice %.1fs raw-tidied -> %.1fs (speed %.3f)" % (d0, dur, speed))

# ---------------------------------------------------------------- 2. align the spoken words (faster-whisper)
from faster_whisper import WhisperModel  # noqa: E402

pcm = read(vo, 16000)
model = WhisperModel("small", device="cpu", compute_type="int8")
segs, _ = model.transcribe(pcm, language=lang, word_timestamps=True, beam_size=5,
                           initial_prompt=" ".join(cfg["beats"])[:800])
heard = [(w.word.strip(), w.start, w.end) for s in segs for w in s.words]
toks = " ".join(cfg["beats"]).split()
T = [None] * len(toks)
sm = difflib.SequenceMatcher(None, [norm(t) for t in toks], [norm(h[0]) for h in heard], autojunk=False)
for i, j, n in sm.get_matching_blocks():
    for k in range(n):
        T[i + k] = [heard[j + k][1], heard[j + k][2]]
miss = sum(1 for x in T if x is None)
T = N.fill(T, toks, dur)
json.dump(dict(words=toks, times=[[round(s, 3), round(e, 3)] for s, e in T], duration=round(dur, 3)),
          open(os.path.join(dst, "captions.json"), "w", encoding="utf8"), ensure_ascii=False, indent=0)
print("aligned %d/%d spoken words (%d filled by weight)" % (len(toks) - miss, len(toks), miss))

# ---------------------------------------------------------------- 3. stretch the source staging onto the new beats
plan = json.load(open(os.path.join(src, "plan.json"), encoding="utf8"))
beats = plan["beats"]
assert len(beats) == len(cfg["beats"]), "need one translated line per source beat (%d)" % len(beats)
sw, st = src_tm["words"], src_tm["times"]
k, src_start, src_idx = 0, [], []          # source beat word ranges (same walk as plan_story._time_beats)
for b in beats:
    n = len(b["text"].split())
    src_idx.append((k, k + n))
    src_start.append(0.0 if not src_start else st[k][0])
    k += n
assert k == len(sw), "source timings do not match the source plan words"
k, new_start = 0, []
for i, line in enumerate(cfg["beats"]):
    new_start.append(0.0 if i == 0 else T[k][0])
    k += len(line.split())
src_start.append(src_tm["duration"]); new_start.append(dur)
words, times = [], []
for i, (w0, w1) in enumerate(src_idx):
    e0, e1, s0, s1 = src_start[i], src_start[i + 1], new_start[i], new_start[i + 1]
    f = (s1 - s0) / max(1e-6, e1 - e0)
    for j in range(w0, w1):
        words.append(sw[j])
        times.append([round(s0 + (st[j][0] - e0) * f, 3), round(s0 + (st[j][1] - e0) * f, 3)])
json.dump(dict(words=words, times=times, duration=round(dur, 3)), open(os.path.join(dst, "timings.json"), "w"),
          indent=0)
long = [(i, round(new_start[i + 1] - new_start[i], 2), round(src_start[i + 1] - src_start[i], 2))
        for i in range(len(beats)) if (new_start[i + 1] - new_start[i]) > 1.35 * (src_start[i + 1] - src_start[i])]
for i, n, o in long:
    print("beat %2d runs %.2fs (was %.2fs): check its shots stay under 3 s" % (i, n, o))

# ---------------------------------------------------------------- 4. plan (translated signs), story stub, music
for b in beats:
    for sg in b.get("signs", []):
        sg["text"] = cfg["signs"].get(sg["text"], sg["text"])
json.dump(plan, open(os.path.join(dst, "plan.json"), "w", encoding="utf8"), ensure_ascii=False, indent=1)
shutil.copy(os.path.join(src, "story.py"), os.path.join(dst, "story.py"))
music = os.path.join(src, "audio", "music.wav")
mlen = wave.open(music).getnframes() / wave.open(music).getframerate()
if mlen >= dur + 1.0:
    shutil.copy(music, os.path.join(A, "music.wav"))
else:                                       # same track, just looped longer (never regenerated)
    mraw = (glob.glob(os.path.join(src, "audio", "music_raw.*")) or [music])[0]
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-stream_loop", "-1", "-i", mraw, "-t", "%.2f" % (dur + 2),
                    "-ar", "48000", "-ac", "2", os.path.join(A, "music.wav")], check=True)
print("music reused from", cfg["source"], "(%.0fs track, voice %.1fs)" % (mlen, dur))
print("ready:", dst)
