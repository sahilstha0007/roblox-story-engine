#!/usr/bin/env python3
"""Automated Visual QA Suite for R15 avatars, expressions, Basantapur clip, and R6 regression."""
import argparse
import json
import math
import os
import subprocess
import sys
from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "bounce", "core"), os.path.join(ROOT, "bounce", "moves")]

import anim
import act
import combat
import social
import settings

QA_DIR = os.path.join(ROOT, "bounce", "out", "qa")


def _render_scene(name, S, res="640x640", samples=12, fps=24, frame=1, tod=None, style=None):
    out_dir = os.path.join(QA_DIR, f"_tmp_{name}")
    os.makedirs(out_dir, exist_ok=True)
    bake_path = os.path.join(out_dir, "scene.json")
    baked = S.bake(fps=fps)
    with open(bake_path, "w") as f:
        json.dump(baked, f)
    cmd = [
        settings.blender_exe(), "-b",
        "--python", os.path.join(ROOT, "bounce", "render", "blender_render.py"),
        "--", bake_path, out_dir,
        "--res", res, "--samples", str(samples),
        "--frames", f"{frame}-{frame}",
        "--shutter", "0", "--dof", "-1", "--quality", "preview",
    ]
    if tod:
        cmd.extend(["--tod", tod])
    if style:
        cmd.extend(["--style", style])
    proc = subprocess.run(cmd)
    png = os.path.join(out_dir, f"{frame:04d}.png")
    if not os.path.exists(png):
        raise RuntimeError(f"QA render failed for {name}: exit={proc.returncode}")
    return png


def check_turnaround():
    """Check A: prashna_r15 4-angle turnaround (Front, Left 3/4, Back, Right 3/4) on gridded baseplate."""
    angles = [("Front", 0.0), ("Left 3/4", -90.0), ("Back", 180.0), ("Right 3/4", 90.0)]
    panels = []
    for label, yaw in angles:
        S = anim.Scene(f"qa_turn_{label}", duration=0.05, set_name="baseplate")
        S.actor("prashna", avatar="prashna_r15", x=0.0, y=0.0, yaw=yaw)
        S.cam = anim.Camera(tx=0.0, ty=0.0, tz=2.55, dist=8.2, az=0.0, el=8.0, fov=42.0)
        png = _render_scene(f"turn_{yaw}", S, res="480x640", samples=12)
        panels.append((label, Image.open(png).convert("RGBA")))

    sheet = Image.new("RGBA", (480 * 4, 640), (20, 22, 26, 255))
    draw = ImageDraw.Draw(sheet)
    for i, (label, im) in enumerate(panels):
        sheet.paste(im, (i * 480, 0))
        draw.text((i * 480 + 14, 12), label, fill=(255, 240, 120, 255))
    out = os.path.join(QA_DIR, "prashna_turnaround.png")
    sheet.save(out)
    print("WROTE", out)


def check_expressions():
    """Check C: 8-expression close-up grid on prashna_r15's 3D head."""
    exprs = ["neutral", "blink", "happy", "smirk", "angry", "shocked", "sad", "talking_a"]
    panels = []
    for ex in exprs:
        S = anim.Scene(f"qa_ex_{ex}", duration=0.05, set_name="baseplate")
        a = S.actor("prashna", avatar="prashna_r15", x=0.0, y=0.0, yaw=0.0)
        if ex != "neutral":
            a.face(0.0, ex)
        S.cam = anim.Camera(tx=0.0, ty=0.0, tz=4.32, dist=3.2, az=0.0, el=2.0, fov=36.0)
        png = _render_scene(f"ex_{ex}", S, res="360x360", samples=10)
        panels.append((ex, Image.open(png).convert("RGBA")))

    sheet = Image.new("RGBA", (360 * 4, 360 * 2), (20, 22, 26, 255))
    draw = ImageDraw.Draw(sheet)
    for i, (ex, im) in enumerate(panels):
        x, y = (i % 4) * 360, (i // 4) * 360
        sheet.paste(im, (x, y))
        draw.text((x + 12, y + 10), ex, fill=(255, 240, 120, 255))
    out = os.path.join(QA_DIR, "prashna_expressions.png")
    sheet.save(out)
    print("WROTE", out)


def check_lineup17():
    """Check B: Full 17-character R15 lineup via thumb.py."""
    names = [
        "prashna_r15", "daniel_r15", "daniel_new_r15", "logan_r15", "mrs_park_r15",
        "zack_r15", "mira_r15", "vasco_r15", "hyeji_r15", "mae_r15", "beom_r15",
        "soojin_r15", "gun_r15", "james_r15", "johan_r15", "jake_r15", "goo_r15",
    ]
    subprocess.run([
        sys.executable, os.path.join(ROOT, "bounce", "tools", "thumb.py"),
        "lineup", "--only", ",".join(names), "--res", "1400", "--samples", "24", "--engine", "eevee",
    ], cwd=ROOT, check=True)
    src = os.path.join(ROOT, "bounce", "out", "thumbs", "lineup.png")
    dst = os.path.join(QA_DIR, "r15_lineup_all17.png")
    Image.open(src).save(dst)
    print("WROTE", dst)


def check_clip_strip():
    """Check D: 6-panel keyframe contact sheet from bounce/clips/prashna_basantapur/frames."""
    frames_dir = os.path.join(ROOT, "bounce", "clips", "prashna_basantapur", "frames")
    times = [0.4, 1.2, 2.2, 3.2, 4.0, 4.8]
    fps = 30
    panels = []
    for t in times:
        fn = max(1, min(150, int(round(t * fps))))
        p = os.path.join(frames_dir, f"{fn:04d}.png")
        if os.path.exists(p):
            panels.append((f"t={t:.1f}s (f{fn})", Image.open(p).convert("RGBA")))
    if not panels:
        print("WARN: no frames found for qa_strip.png")
        return
    w, h = panels[0][1].size
    sheet = Image.new("RGBA", (w * 3, h * 2), (20, 22, 26, 255))
    draw = ImageDraw.Draw(sheet)
    for i, (lbl, im) in enumerate(panels):
        x, y = (i % 3) * w, (i // 3) * h
        sheet.paste(im, (x, y))
        draw.text((x + 14, y + 12), lbl, fill=(255, 240, 120, 255))
    out = os.path.join(ROOT, "bounce", "clips", "prashna_basantapur", "qa_strip.png")
    sheet.save(out)
    print("WROTE", out)


def check_showdown_strip():
    """QA Check 1: 8-panel keyframe strip extracted from lookism_showdown/out.mp4 (all 5 shots + impact flash + captions)."""
    cdir = os.path.join(ROOT, "bounce", "clips", "lookism_showdown")
    mp4 = os.path.join(cdir, "out.mp4")
    sjson = os.path.join(cdir, "scene.json")
    if not os.path.exists(mp4):
        raise FileNotFoundError(f"Missing showdown clip: {mp4}")

    t_imp = 5.98
    if os.path.exists(sjson):
        ev = json.load(open(sjson)).get("events", [])
        imps = [e["t"] for e in ev if e.get("kind") == "impact_frame"]
        if imps:
            t_imp = float(imps[0])

    samples = [
        ("Shot1 Point+Cap", 0.60),
        ("Shot1 Shove+!", 1.55),
        ("Shot2 OTS+Smirk", 3.20),
        ("Shot3 Dutch+Slip", 5.18),
        ("Shot3 ImpactFlash", t_imp),
        ("Shot3 UppercutArc", min(7.35, t_imp + 0.09)),
        ("Shot4 Knockback", 8.15),
        ("Shot5 HeroLook", 11.10),
    ]
    tmp = os.path.join(QA_DIR, "_tmp_showdown")
    os.makedirs(tmp, exist_ok=True)
    panels = []
    for i, (lbl, t) in enumerate(samples):
        p = os.path.join(tmp, f"p{i}.png")
        subprocess.run(["ffmpeg", "-y", "-ss", f"{t:.3f}", "-i", mp4, "-vframes", "1", p],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        panels.append((f"{lbl} ({t:.2f}s)", Image.open(p).convert("RGBA")))

    w, h = panels[0][1].size
    sheet = Image.new("RGBA", (w * 4, h * 2), (20, 22, 26, 255))
    draw = ImageDraw.Draw(sheet)
    for i, (lbl, im) in enumerate(panels):
        x, y = (i % 4) * w, (i // 4) * h
        sheet.paste(im, (x, y))
        draw.rectangle((x + 6, y + 6, x + 230, y + 26), fill=(0, 0, 0, 175))
        draw.text((x + 12, y + 10), lbl, fill=(255, 240, 120, 255))
    out = os.path.join(cdir, "qa_strip.png")
    sheet.save(out)
    print("WROTE", out)


def check_tod_and_alley():
    """QA Check 2: alleyway_night (night_neon) + basantapur (golden vs dusk lanterns & Fresnel rim)."""
    specs = []
    # Panel 1: alleyway_night
    S1 = anim.Scene("qa_alley", duration=0.5, set_name="alleyway_night")
    d = S1.actor("daniel", avatar="daniel_new_r15", x=-1.4, y=0.0, yaw=-90.0)
    g = S1.actor("gun", avatar="gun_r15", x=1.8, y=0.0, yaw=90.0)
    combat.martial_stance(d, 0.0, 0.5, style="boxing")
    combat.martial_stance(g, 0.0, 0.5, style="brawler")
    S1.cam = anim.Camera(tx=0.2, ty=0.0, tz=2.7, dist=9.0, az=-24.0, el=8.0, fov=44.0)
    specs.append(("alleyway_night / night_neon", "alley_neon", S1, "night_neon", "lookism_dramatic", 9))

    # Panel 2: basantapur golden
    S2 = anim.Scene("qa_bas_gold", duration=0.2, set_name="basantapur")
    p2 = S2.actor("prashna", avatar="prashna_r15", x=0.0, y=0.0, yaw=-90.0)
    act.idle_breathe(p2, 0.0, 0.2)
    S2.cam = anim.Camera(tx=0.0, ty=0.0, tz=2.6, dist=9.2, az=-32.0, el=8.0, fov=44.0)
    specs.append(("basantapur / golden", "bas_golden", S2, "golden", "cinematic_warm", 2))

    # Panel 3: basantapur dusk
    S3 = anim.Scene("qa_bas_dusk", duration=0.2, set_name="basantapur")
    p3 = S3.actor("prashna", avatar="prashna_r15", x=0.0, y=0.0, yaw=-90.0)
    act.idle_breathe(p3, 0.0, 0.2)
    S3.cam = anim.Camera(tx=0.0, ty=0.0, tz=2.6, dist=9.2, az=-32.0, el=8.0, fov=44.0)
    specs.append(("basantapur / dusk", "bas_dusk", S3, "dusk", "lookism_dramatic", 2))

    panels = []
    for lbl, name, S, tod, style, fr in specs:
        png = _render_scene(name, S, res="450x800", samples=10, fps=24, frame=fr, tod=tod, style=style)
        panels.append((lbl, Image.open(png).convert("RGBA")))

    sheet = Image.new("RGBA", (450 * 3, 800), (16, 18, 22, 255))
    draw = ImageDraw.Draw(sheet)
    for i, (lbl, im) in enumerate(panels):
        sheet.paste(im, (i * 450, 0))
        draw.rectangle((i * 450 + 8, 8, i * 450 + 260, 28), fill=(0, 0, 0, 180))
        draw.text((i * 450 + 14, 12), lbl, fill=(255, 240, 120, 255))
    out = os.path.join(QA_DIR, "tod_and_alley.png")
    sheet.save(out)
    print("WROTE", out)


def check_combat_and_props():
    """QA Check 3: Props (smartphone, backpack, boba_cup, wooden_stick) + R15 combat poses."""
    specs = []

    # 1. smartphone
    Sa = anim.Scene("qa_p_phone", duration=0.8, set_name="baseplate")
    aa = Sa.actor("mira", avatar="mira_r15", x=0.0, y=0.0, yaw=0.0)
    social.phone_scroll(aa, 0.0, 0.8)
    Sa.cam = anim.Camera(tx=0.0, ty=0.0, tz=2.7, dist=7.6, az=-30.0, el=10.0, fov=40.0)
    specs.append(("prop: smartphone", "p_phone", Sa, 12))

    # 2. backpack (angled 3/4 back so pack & straps show clearly)
    Sb = anim.Scene("qa_p_pack", duration=0.2, set_name="baseplate")
    ab = Sb.actor("daniel", avatar="daniel_r15", x=0.0, y=0.0, yaw=0.0)
    ab.hold_prop("backpack", hand="back", t0=0.0, t1=0.2)
    act.idle_breathe(ab, 0.0, 0.2)
    Sb.cam = anim.Camera(tx=0.0, ty=0.0, tz=2.6, dist=7.8, az=-135.0, el=12.0, fov=42.0)
    specs.append(("prop: backpack", "p_pack", Sb, 2))

    # 3. boba_cup
    Sc = anim.Scene("qa_p_boba", duration=0.6, set_name="baseplate")
    ac = Sc.actor("prashna", avatar="prashna_r15", x=0.0, y=0.0, yaw=0.0)
    ac.hold_prop("boba_cup", hand="right", t0=0.0, t1=0.6)
    ac.move(0.0, 0.12, {"rarm.swing": 55, "rarm.raise": 8}, ease="out")
    Sc.cam = anim.Camera(tx=0.0, ty=0.0, tz=2.7, dist=7.6, az=28.0, el=10.0, fov=40.0)
    specs.append(("prop: boba_cup", "p_boba", Sc, 10))

    # 4. wooden_stick (Goo cane/stick)
    Sd = anim.Scene("qa_p_stick", duration=0.6, set_name="baseplate")
    ad = Sd.actor("goo", avatar="goo_r15", x=0.0, y=0.0, yaw=0.0)
    ad.hold_prop("wooden_stick", hand="right", t0=0.0, t1=0.6)
    ad.move(0.0, 0.12, {"rarm.swing": 38, "rarm.raise": 10}, ease="out")
    Sd.cam = anim.Camera(tx=0.0, ty=0.0, tz=2.6, dist=8.2, az=34.0, el=10.0, fov=42.0)
    specs.append(("prop: wooden_stick", "p_stick", Sd, 10))

    # 5. martial_stance
    Se = anim.Scene("qa_c_stance", duration=0.5, set_name="baseplate")
    ae = Se.actor("zack", avatar="zack_r15", x=0.0, y=0.0, yaw=0.0)
    combat.martial_stance(ae, 0.0, 0.5, style="boxing")
    Se.cam = anim.Camera(tx=0.0, ty=0.0, tz=2.6, dist=8.2, az=-32.0, el=10.0, fov=42.0)
    specs.append(("combat: martial_stance", "c_stance", Se, 8))

    # 6. uppercut peak (t=0.26 -> frame 8 @ 30fps)
    Sf = anim.Scene("qa_c_upper", duration=0.6, set_name="baseplate")
    af = Sf.actor("daniel_new", avatar="daniel_new_r15", x=0.0, y=0.0, yaw=0.0)
    combat.uppercut(af, 0.0, hand="right", heavy=True, scene=Sf)
    Sf.cam = anim.Camera(tx=0.0, ty=0.0, tz=2.7, dist=8.4, az=-36.0, el=10.0, fov=42.0)
    specs.append(("combat: uppercut", "c_upper", Sf, 9))

    # 7. roundhouse_kick peak (t=0.22 -> frame 8 @ 30fps)
    Sg = anim.Scene("qa_c_kick", duration=0.6, set_name="baseplate")
    ag = Sg.actor("james", avatar="james_r15", x=0.0, y=0.0, yaw=0.0)
    combat.roundhouse_kick(ag, 0.0, leg="right", scene=Sg)
    Sg.cam = anim.Camera(tx=0.0, ty=0.0, tz=2.6, dist=8.6, az=-40.0, el=10.0, fov=42.0)
    specs.append(("combat: roundhouse_kick", "c_kick", Sg, 8))

    # 8. dodge_slip + martial_taunt check? Let's test dodge_slip at peak (frame 5)
    Sh = anim.Scene("qa_c_slip", duration=0.6, set_name="baseplate")
    ah = Sh.actor("johan", avatar="johan_r15", x=0.0, y=0.0, yaw=0.0)
    combat.dodge_slip(ah, 0.0, side="left", scene=Sh)
    Sh.cam = anim.Camera(tx=0.0, ty=0.0, tz=2.6, dist=8.2, az=-28.0, el=10.0, fov=42.0)
    specs.append(("combat: dodge_slip", "c_slip", Sh, 5))

    panels = []
    for lbl, name, S, fr in specs:
        png = _render_scene(name, S, res="480x640", samples=10, fps=30, frame=fr)
        panels.append((lbl, Image.open(png).convert("RGBA")))

    sheet = Image.new("RGBA", (480 * 4, 640 * 2), (20, 22, 26, 255))
    draw = ImageDraw.Draw(sheet)
    for i, (lbl, im) in enumerate(panels):
        x, y = (i % 4) * 480, (i // 4) * 640
        sheet.paste(im, (x, y))
        draw.rectangle((x + 6, y + 6, x + 210, y + 26), fill=(0, 0, 0, 175))
        draw.text((x + 12, y + 10), lbl, fill=(255, 240, 120, 255))
    out = os.path.join(QA_DIR, "combat_and_props.png")
    sheet.save(out)
    print("WROTE", out)


def check_action_smoke():
    """Verify assets/r15_actions.blend ('martial_taunt') loads and renders on an R15 actor."""
    S = anim.Scene("qa_action_blend", duration=0.4, set_name="baseplate")
    a = S.actor("gun", avatar="gun_r15", x=0.0, y=0.0, yaw=0.0)
    a.action(0.0, "martial_taunt", blend=0.1)
    S.cam = anim.Camera(tx=0.0, ty=0.0, tz=2.6, dist=8.2, az=-25.0, el=10.0, fov=42.0)
    png = _render_scene("action_taunt", S, res="480x640", samples=8, fps=24, frame=5)
    out = os.path.join(QA_DIR, "action_smoke_taunt.png")
    Image.open(png).save(out)
    print("WROTE", out)


def check_r6_regression():
    """Smoke test a classic R6 avatar (ben) on baseplate."""
    S = anim.Scene("qa_r6_ben", duration=0.05, set_name="baseplate")
    a = S.actor("ben", avatar="ben", x=0.0, y=0.0, yaw=0.0)
    act.pose(a, 0.0, "wave")
    S.cam = anim.Camera(tx=0.0, ty=0.0, tz=2.5, dist=8.0, az=25.0, el=10.0, fov=44.0)
    png = _render_scene("r6_ben", S, res="480x640", samples=10)
    out = os.path.join(QA_DIR, "r6_smoke_ben.png")
    Image.open(png).save(out)
    print("WROTE", out)


def check_manhwa_lineup():
    """Manhwa QA 1: Full 17-character R15 lineup verifying V-taper silhouettes, 3D shells, hair & Z=0."""
    names = [
        "daniel_r15", "daniel_new_r15", "logan_r15", "zack_r15", "vasco_r15", "gun_r15",
        "goo_r15", "james_r15", "johan_r15", "jake_r15", "beom_r15",
        "mira_r15", "soojin_r15", "hyeji_r15", "mae_r15", "mrs_park_r15", "prashna_r15",
    ]
    subprocess.run([
        sys.executable, os.path.join(ROOT, "bounce", "tools", "thumb.py"),
        "lineup", "--only", ",".join(names), "--res", "1600", "--samples", "8", "--engine", "eevee",
    ], cwd=ROOT, check=True)
    src = os.path.join(ROOT, "bounce", "out", "thumbs", "lineup.png")
    dst = os.path.join(QA_DIR, "r15_lineup_manhwa.png")
    im = Image.open(src).convert("RGBA")
    bg = Image.new("RGBA", im.size, (32, 35, 44, 255))
    bg.paste(im, (0, 0), im)
    bg.save(dst)
    print("WROTE", dst)


def check_manhwa_faces():
    """Manhwa QA 2: Tight portrait close-ups of 8 hero Lookism R15 faces in ONE multi-frame Blender pass."""
    heroes = [
        ("gun_r15", "gun (UI eyes)"),
        ("daniel_new_r15", "daniel_new"),
        ("daniel_r15", "daniel (OG)"),
        ("james_r15", "james (pink)"),
        ("goo_r15", "goo (tinted)"),
        ("vasco_r15", "vasco (goatee)"),
        ("jake_r15", "jake (scar)"),
        ("mira_r15", "mira"),
    ]
    out_dir = os.path.join(QA_DIR, "_tmp_mf_batch")
    os.makedirs(out_dir, exist_ok=True)
    S = anim.Scene("qa_mf_batch", duration=float(len(heroes)), set_name="baseplate")
    S.cam = anim.Camera(tx=0.0, ty=0.0, tz=4.1, dist=3.2, az=-14.0, el=3.0, fov=36.0)
    eye_zs = []
    for i, (av, _) in enumerate(heroes):
        S.actor(f"h{i}", avatar=av, x=0.0, y=0.0, yaw=0.0)
        mp = os.path.join(ROOT, "assets", "avatars_r15", av, "rig_meta.json")
        eye_zs.append(float(json.load(open(mp)).get("eye_height", 4.1)) if os.path.exists(mp) else 4.1)

    baked = S.bake(fps=1)
    baked["frames"] = baked["frames"][:len(heroes)]
    for i in range(len(heroes)):
        tz = eye_zs[i] + 0.04
        az = math.radians(-14.0)
        el = math.radians(3.0)
        dist = 3.2
        pos = (-dist * math.sin(az) * math.cos(el), math.cos(az) * math.cos(el) * dist, tz + dist * math.sin(el))
        baked["frames"][i]["cut"] = i
        baked["frames"][i]["cam"] = dict(pos=pos, target=(0.0, 0.0, tz), roll=0.0, fov=36.0, sx=0.0, sy=0.0)
        for j in range(len(heroes)):
            act_d = baked["frames"][i]["actors"][f"h{j}"]
            act_d["loc"] = [0.0, 0.0, 0.0] if j == i else [220.0 + j * 15.0, 220.0, 0.0]
            act_d["vis"] = (j == i)
    bake_path = os.path.join(out_dir, "scene.json")
    json.dump(baked, open(bake_path, "w"))
    subprocess.run([
        settings.blender_exe(), "-b", "--python", os.path.join(ROOT, "bounce", "render", "blender_render.py"),
        "--", bake_path, out_dir, "--res", "360x420", "--samples", "8",
        "--frames", f"1-{len(heroes)}", "--shutter", "0", "--dof", "-1",
        "--tod", "golden", "--style", "manhwa_cel", "--quality", "preview",
    ])
    sheet = Image.new("RGBA", (360 * 4, 420 * 2), (22, 24, 30, 255))
    draw = ImageDraw.Draw(sheet)
    for i, (_, lbl) in enumerate(heroes):
        png = os.path.join(out_dir, f"{i + 1:04d}.png")
        im = Image.open(png).convert("RGBA")
        x, y = (i % 4) * 360, (i // 4) * 420
        sheet.paste(im, (x, y))
        draw.rectangle((x + 6, y + 6, x + 175, y + 26), fill=(0, 0, 0, 185))
        draw.text((x + 12, y + 10), lbl, fill=(255, 240, 120, 255))
    out = os.path.join(QA_DIR, "manhwa_face_closeup_grid.png")
    sheet.save(out)
    print("WROTE", out)


def check_manhwa_turnaround():
    """Manhwa QA 3: 4-angle turnarounds (Front, Left 3/4, Back, Right 3/4) in ONE multi-frame Blender pass."""
    chars = ["gun_r15", "daniel_new_r15", "mira_r15", "prashna_r15"]
    angles = [("Front", 0.0), ("Left 3/4", -90.0), ("Back", 180.0), ("Right 3/4", 90.0)]
    cw, ch = 360, 480
    out_dir = os.path.join(QA_DIR, "_tmp_mt_batch")
    os.makedirs(out_dir, exist_ok=True)
    S = anim.Scene("qa_mt_batch", duration=float(len(chars) * 4), set_name="baseplate")
    S.cam = anim.Camera(tx=0.0, ty=0.0, tz=2.65, dist=8.8, az=0.0, el=8.0, fov=42.0)
    for r, av in enumerate(chars):
        S.actor(f"c{r}", avatar=av, x=0.0, y=0.0, yaw=0.0)
    baked = S.bake(fps=1)
    total = len(chars) * 4
    baked["frames"] = baked["frames"][:total]
    for r, av in enumerate(chars):
        for c, (_, yaw) in enumerate(angles):
            fi = r * 4 + c
            fr = baked["frames"][fi]
            el = math.radians(8.0)
            dist = 8.8
            fr["cut"] = fi
            fr["cam"] = dict(pos=(0.0, dist * math.cos(el), 2.65 + dist * math.sin(el)),
                             target=(0.0, 0.0, 2.65), roll=0.0, fov=42.0, sx=0.0, sy=0.0)
            for rr in range(len(chars)):
                act_d = fr["actors"][f"c{rr}"]
                act_d["loc"] = [0.0, 0.0, 0.0] if rr == r else [220.0 + rr * 15.0, 220.0, 0.0]
                act_d["vis"] = (rr == r)
            fr["actors"][f"c{r}"]["yaw"] = math.radians(yaw)
    bake_path = os.path.join(out_dir, "scene.json")
    json.dump(baked, open(bake_path, "w"))
    subprocess.run([
        settings.blender_exe(), "-b", "--python", os.path.join(ROOT, "bounce", "render", "blender_render.py"),
        "--", bake_path, out_dir, "--res", f"{cw}x{ch}", "--samples", "8",
        "--frames", f"1-{total}", "--shutter", "0", "--dof", "-1",
        "--tod", "golden", "--style", "manhwa_cel", "--quality", "preview",
    ])
    sheet = Image.new("RGBA", (cw * 4, ch * len(chars)), (22, 24, 30, 255))
    draw = ImageDraw.Draw(sheet)
    for r, av in enumerate(chars):
        for c, (albl, _) in enumerate(angles):
            fi = r * 4 + c + 1
            im = Image.open(os.path.join(out_dir, f"{fi:04d}.png")).convert("RGBA")
            x, y = c * cw, r * ch
            sheet.paste(im, (x, y))
            draw.rectangle((x + 6, y + 6, x + 210, y + 26), fill=(0, 0, 0, 185))
            draw.text((x + 12, y + 10), f"{av} | {albl}", fill=(255, 240, 120, 255))
    out = os.path.join(QA_DIR, "manhwa_turnaround_male_female.png")
    sheet.save(out)
    print("WROTE", out)


def check_manhwa_action_qa():
    """Manhwa QA 4: 8-panel action strip proving 3D clothes, hair, and cel outlines animate cleanly during combat & sprints."""
    import walk
    import director as dir_mod
    cw, ch = 360, 640
    panels = []

    # 1-4: Lookism showdown animated combat keyframes (j_high, manhwa_cel)
    S1 = anim.Scene("qa_act_show", duration=7.5, set_name="j_high")
    D = dir_mod.Director(S1)
    S1.director = D
    daniel = S1.actor("daniel", avatar="daniel_new_r15", x=-1.9, y=-1.5, yaw=-90.0)
    logan = S1.actor("logan", avatar="logan_r15", x=2.1, y=-1.5, yaw=90.0)
    mira = S1.actor("mira", avatar="mira_r15", x=0.1, y=-4.6, yaw=0.0)
    D.shot_two_shot(0.0, 2.4, daniel, logan, angle="side_34", dist=12.4, push=-0.25)
    social.point_accuse(logan, 0.20, 1.30, target=daniel, scene=S1)
    social.shove(logan, daniel, 1.35, scene=S1)
    D.shot_ots(2.4, 4.8, speaker=daniel, listener=logan, shoulder="right", dist_back=3.0, push=-0.20)
    daniel.look_at(2.4, 4.8, logan, weight=1.0, blend=0.12)
    daniel.face(2.45, "smirk")
    combat.martial_stance(daniel, 2.75, 4.8, style="boxing", scene=S1)
    D.shot_dutch(4.8, 7.4, daniel, tilt_deg=11.0, zoom_delta=-0.45, az=-62.0, dist=9.5)
    combat.jab_cross(logan, 5.00, hand="right", target=daniel, scene=S1)
    combat.dodge_slip(daniel, 5.06, side="left", scene=S1)
    combat.clash_exchange(daniel, logan, 5.75, move="uppercut", outcome="hit", scene=S1, director=D)

    baked1 = S1.bake(fps=30)
    pick1 = [("TwoShot Point", 18), ("OTS Guard", 96), ("Dodge Slip", 156), ("Uppercut Arc", 180)]
    baked1["frames"] = [baked1["frames"][fr - 1] for _, fr in pick1]
    for k, frd in enumerate(baked1["frames"]):
        frd["cut"] = k
    od1 = os.path.join(QA_DIR, "_tmp_act_show")
    os.makedirs(od1, exist_ok=True)
    bp1 = os.path.join(od1, "scene.json")
    json.dump(baked1, open(bp1, "w"))
    subprocess.run([
        settings.blender_exe(), "-b", "--python", os.path.join(ROOT, "bounce", "render", "blender_render.py"),
        "--", bp1, od1, "--res", f"{cw}x{ch}", "--samples", "6",
        "--frames", f"1-{len(pick1)}", "--shutter", "0", "--dof", "-1",
        "--tod", "golden", "--style", "manhwa_cel", "--quality", "preview",
    ])
    for k, (lbl, _) in enumerate(pick1):
        panels.append((lbl, Image.open(os.path.join(od1, f"{k + 1:04d}.png")).convert("RGBA")))

    # 5-8: Prashna Basantapur sprint + stop + turn + wave (basantapur, lookism_dramatic)
    S2 = anim.Scene("qa_act_bas", duration=5.0, set_name="basantapur")
    p = S2.actor("prashna", avatar="prashna_r15", x=-28.0, y=0.0, yaw=-90.0)
    t_stop = walk.walk(p, 0.0, 26.0, 0.0, scene=S2, gait="run")
    t_turn = walk.turn(p, t_stop + 0.08, yaw=-18.0)
    act.wave(p, t_turn + 0.04, side="r", n=3, face="happy", scene=S2)
    act.idle_breathe(p, t_turn + 0.04, 5.0, scene=S2)
    S2.cam = anim.Camera(tx=0.0, ty=0.4, tz=2.3, dist=8.8, az=-24.0, el=9.0, fov=44.0)
    S2.cam.follow(p, lag=0.02, axes="xy")

    baked2 = S2.bake(fps=30)
    pick2 = [("Sprint Stride L", 24), ("Sprint Stride R", 42), ("Skid & Turn", 98), ("Hero Wave", 132)]
    baked2["frames"] = [baked2["frames"][fr - 1] for _, fr in pick2]
    for k, frd in enumerate(baked2["frames"]):
        frd["cut"] = k
    od2 = os.path.join(QA_DIR, "_tmp_act_bas")
    os.makedirs(od2, exist_ok=True)
    bp2 = os.path.join(od2, "scene.json")
    json.dump(baked2, open(bp2, "w"))
    subprocess.run([
        settings.blender_exe(), "-b", "--python", os.path.join(ROOT, "bounce", "render", "blender_render.py"),
        "--", bp2, od2, "--res", f"{cw}x{ch}", "--samples", "6",
        "--frames", f"1-{len(pick2)}", "--shutter", "0", "--dof", "-1",
        "--tod", "golden", "--style", "lookism_dramatic", "--quality", "preview",
    ])
    for k, (lbl, _) in enumerate(pick2):
        panels.append((lbl, Image.open(os.path.join(od2, f"{k + 1:04d}.png")).convert("RGBA")))

    sheet = Image.new("RGBA", (cw * 4, ch * 2), (20, 22, 28, 255))
    draw = ImageDraw.Draw(sheet)
    for i, (lbl, im) in enumerate(panels):
        x, y = (i % 4) * cw, (i // 4) * ch
        sheet.paste(im, (x, y))
        draw.rectangle((x + 6, y + 6, x + 210, y + 26), fill=(0, 0, 0, 185))
        draw.text((x + 12, y + 10), lbl, fill=(255, 240, 120, 255))
    out = os.path.join(QA_DIR, "manhwa_action_qa.png")
    sheet.save(out)
    print("WROTE", out)


def main():
    os.makedirs(QA_DIR, exist_ok=True)
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="all",
                    help="Comma list: turnaround,expr,lineup,strip,showdown,tod,combat,action,r6,manhwa_lineup,manhwa_faces,manhwa_turn,manhwa_action or all")
    args = ap.parse_args()
    all_keys = {"turnaround", "expr", "lineup", "strip", "showdown", "tod", "combat", "action", "r6",
                "manhwa_lineup", "manhwa_faces", "manhwa_turn", "manhwa_action"}
    sel = set(args.only.split(",")) if args.only != "all" else all_keys
    if "turnaround" in sel:
        check_turnaround()
    if "expr" in sel:
        check_expressions()
    if "lineup" in sel:
        check_lineup17()
    if "strip" in sel:
        check_clip_strip()
    if "showdown" in sel:
        check_showdown_strip()
    if "tod" in sel:
        check_tod_and_alley()
    if "combat" in sel:
        check_combat_and_props()
    if "action" in sel:
        check_action_smoke()
    if "r6" in sel:
        check_r6_regression()
    if "manhwa_lineup" in sel:
        check_manhwa_lineup()
    if "manhwa_faces" in sel:
        check_manhwa_faces()
    if "manhwa_turn" in sel:
        check_manhwa_turnaround()
    if "manhwa_action" in sel:
        check_manhwa_action_qa()
    print("QA_DONE")


if __name__ == "__main__":
    main()
