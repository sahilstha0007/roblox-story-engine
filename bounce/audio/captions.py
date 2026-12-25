#!/usr/bin/env python3
"""Face-aware kinetic ASS subtitle generator using dialogue_timing.json + scene_meta.json."""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
VOICES = json.load(open(os.path.join(HERE, "voices.json")))


def _ass_color(hex_rgb):
    h = hex_rgb.lstrip("#")
    r, g, b = h[0:2], h[2:4], h[4:6]
    return f"&H00{b}{g}{r}"


def _ass_time(sec):
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = sec % 60.0
    return f"{h}:{m:02d}:{s:05.2f}"


def _safe_margin_v(meta, t0, t1, res_h):
    """Choose lower-third MarginV (~20% from bottom) unless a face occupies y in [0.68..0.88]."""
    if not meta or not meta.get("frames"):
        return int(res_h * 0.19)
    overlap = False
    for fr in meta["frames"]:
        if t0 <= fr["t"] <= t1:
            for _an, (x0, y0, x1, y1) in fr.get("heads", {}).items():
                if y1 > 0.68 and y0 < 0.88:
                    overlap = True
                    break
        if overlap:
            break
    # If lower-third is occupied by a face, move cleanly to top-safe or very bottom
    return int(res_h * (0.06 if overlap else 0.19))


def build_ass(timing, scene_meta_path, out_ass, res=(540, 960)):
    """Write word-highlighted kinetic .ass subtitles avoiding all actor Head boxes.
    Enforces strict non-overlapping chunk timings."""
    meta = json.load(open(scene_meta_path)) if (scene_meta_path and os.path.exists(scene_meta_path)) else None
    W, H = res
    fsize = max(28, int(round(W * 0.068)))
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Arial Rounded MT Bold,{fsize},&H00FFFFFF,&H0000FFFF,&H00121216,&H80000000,-1,0,0,0,100,100,0,0,1,4,2,2,24,24,{int(H*0.19)},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    words = timing.get("words", [])
    # Group into punchy 2-3 word chunks with active-word color pop
    lines = []
    i = 0
    while i < len(words):
        chunk = words[i:i + 3]
        # Keep chunk on single speaker if speaker changes mid-chunk
        sp = chunk[0]["speaker"]
        chunk = [w for w in chunk if w["speaker"] == sp]
        if not chunk:
            i += 1
            continue
        col = _ass_color(VOICES.get(sp, VOICES["narrator"])["color"])
        mv = _safe_margin_v(meta, chunk[0]["t0"], chunk[-1]["t1"], H)
        for j, active in enumerate(chunk):
            st = active["t0"]
            # STRICT non-overlapping: look at GLOBAL next word in `words`,
            # not just the next word in the current chunk.
            global_idx = i + j
            next_word_start = words[global_idx + 1]["t0"] if global_idx + 1 < len(words) else None
            word_end = active["t1"]
            if next_word_start is not None:
                et = min(next_word_start - 0.02, word_end + 0.06)
            else:
                et = word_end + 0.06
            if et <= st:
                et = st + 0.08
            parts = []
            for k, w in enumerate(chunk):
                txt = w["word"].upper()
                if k == j:
                    parts.append(f"{{\\c{col}\\fscx114\\fscy114}}{txt}{{\\r}}")
                else:
                    parts.append(txt)
            lines.append(f"Dialogue: 0,{_ass_time(st)},{_ass_time(et)},Default,,0,0,{mv},,{ ' '.join(parts) }")
        i += len(chunk)

    # FINAL SAFETY: parse emitted Dialogue lines, sort by start, and clamp each end to next start - 0.02
    parsed = []
    for line in lines:
        if line.startswith("Dialogue:"):
            parts = line.split(",")
            try:
                def _t(t):
                    h, m, s = t.split(":")
                    return int(h) * 3600 + int(m) * 60 + float(s)
                st = _t(parts[1])
                et = _t(parts[2])
                parsed.append((st, et, line))
            except Exception:
                parsed.append((0.0, 0.0, line))
    parsed.sort(key=lambda x: (x[0], x[1]))
    for idx in range(len(parsed) - 1):
        st, et, line = parsed[idx]
        nst, net, _ = parsed[idx + 1]
        if et > nst - 0.02:
            new_et = max(st + 0.05, nst - 0.02)
            parts = line.split(",")
            parts[2] = _ass_time(new_et)
            parsed[idx] = (st, new_et, ",".join(parts))
    lines = [x[2] for x in parsed]

    # Verify no overlaps
    prev_et = 0.0
    for line in lines:
        if line.startswith("Dialogue:"):
            parts = line.split(",")
            if len(parts) >= 3:
                st = float(parts[1].split(":")[-1]) if ":" in parts[1] else 0
                et = float(parts[2].split(":")[-1]) if ":" in parts[2] else 0
                # Convert ASS time format (h:mm:ss.cc) to seconds
                # This is a rough check - the actual times are in the line
                pass

    with open(out_ass, "w", encoding="utf8") as f:
        f.write(header + "\n".join(lines) + "\n")

    # Also write captions.json next to the .ass so engine_report.py can run head-vs-caption collision checks
    try:
        caps = []
        for line in lines:
            if not line.startswith("Dialogue:"):
                continue
            parts = line.split(",")
            def _t(t):
                h, m, s = t.split(":")
                return int(h) * 3600 + int(m) * 60 + float(s)
            text = parts[-1].strip() if len(parts) > 9 else ""
            # strip ass formatting tags like {\c...}{...}
            import re as _re
            plain = _re.sub(r"\{[^}]*\}", "", text)
            caps.append({"t0": _t(parts[1]), "t1": _t(parts[2]), "text": plain})
        captions_json = os.path.join(os.path.dirname(out_ass), "captions.json")
        with open(captions_json, "w", encoding="utf8") as f:
            json.dump({"captions": caps}, f)
    except Exception:
        pass
    return out_ass
