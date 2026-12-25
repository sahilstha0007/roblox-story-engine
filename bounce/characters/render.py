"""Character engine CLI: build avatars, render sheets.

    python -m bounce.characters.render build <spec.json> [--out assets/characters/characters/<name>]
    python -m bounce.characters.render render <avatar_dir> --sheet hero|turnaround --scene studio --out sheet.png
    python -m bounce.characters.render fetch <catalog id|url> [--out DIR] [--force]   (needs ROBLOX_API_KEY)
    python -m bounce.characters.render search "keyword"          (catalog accessory search, no key)
    python -m bounce.characters.render fit <avatar_dir> [--margin 0.02]
    python -m bounce.characters.render list                      (presets, scenes, shots)
    python -m bounce.characters.render check                     (self-checks, no Blender, no network)

Sheets:
    hero        2 x 3 grid of 540x640 tiles -> 1080x1920
                (front, three_quarter, side, back, face close-up, cloth macro)
    turnaround  4 across: front, three_quarter, side, back
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from bounce.characters import materials as M, scenes as SC  # noqa: E402

HERO_SHOTS = ("front", "three_quarter", "side", "back", "face", "macro")
TURN_SHOTS = ("front", "three_quarter", "side", "back")


def _blender():
    try:
        import settings
        exe = settings.blender_exe()
        if exe:
            return exe
    except BaseException:
        pass
    return shutil.which("blender") or "blender"


def render_shots(avatar_dir, out_dir, scene="studio", shots=HERO_SHOTS, res=(540, 640), samples=0, pose="neutral", name=None):
    """Run Blender for the given shots; returns {shot: png path}."""
    os.makedirs(out_dir, exist_ok=True)
    script = os.path.join(ROOT, "bounce", "render", "character_render.py")
    cmd = [_blender(), "-b", "--factory-startup", "--python", script, "--",
           "--avatar", os.path.abspath(avatar_dir), "--out", os.path.abspath(out_dir),
           "--scene", scene, "--shots", ",".join(shots), "--res", "%dx%d" % res,
           "--pose", pose]
    if samples:
        cmd += ["--samples", str(samples)]
    if name:
        cmd += ["--name", name]
    env = dict(os.environ)
    env.setdefault("LIBGL_ALWAYS_SOFTWARE", "1")
    proc = subprocess.run(cmd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if proc.returncode != 0 or any(not os.path.exists(os.path.join(out_dir, s + ".png")) for s in shots):
        tail = "\n".join(line for line in proc.stdout.splitlines() if "RENDERED" in line or "Error" in line or "Traceback" in line or "error" in line)[-3000:]
        raise RuntimeError("Blender render failed (exit %s):\n%s" % (proc.returncode, tail or proc.stdout[-2000:]))
    return {s: os.path.join(out_dir, s + ".png") for s in shots}


def compose_sheet(paths, out_path, cols, rows, tile=None, bg="#14161A"):
    """Tile rendered shots into one PNG sheet."""
    from PIL import Image
    ims = [Image.open(p).convert("RGB") for p in paths]
    tw, th = tile or ims[0].size
    sheet = Image.new("RGB", (tw * cols, th * rows), bg)
    for i, im in enumerate(ims[:cols * rows]):
        if im.size != (tw, th):
            im = im.resize((tw, th), Image.LANCZOS)
        sheet.paste(im, ((i % cols) * tw, (i // cols) * th))
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    sheet.save(out_path)
    return out_path


def render_sheet(avatar_dir, out_png, sheet="hero", scene="studio", samples=0, pose="neutral", work_dir=None, tile=None):
    """Render + compose a sheet. hero -> 1080x1920 (2x3), turnaround -> 4 across."""
    if sheet == "hero":
        shots, cols, rows, res = HERO_SHOTS, 2, 3, tile or (540, 640)
    elif sheet == "turnaround":
        shots, cols, rows, res = TURN_SHOTS, 4, 1, tile or (480, 600)
    else:
        raise ValueError("unknown sheet %r (hero|turnaround)" % sheet)
    tmp = work_dir or tempfile.mkdtemp(prefix="char_sheet_")
    paths = render_shots(avatar_dir, tmp, scene=scene, shots=shots, res=res, samples=samples, pose=pose)
    return compose_sheet([paths[s] for s in shots], out_png, cols, rows)


def build_character(spec_path, out_dir=None):
    import json
    from bounce.characters import spec as S
    from bounce.characters import body
    spec = S.load(spec_path)
    out_dir = out_dir or os.path.join(ROOT, "assets", "characters", "characters", spec["name"])
    os.makedirs(out_dir, exist_ok=True)
    json.dump(spec, open(os.path.join(out_dir, "spec.json"), "w"), indent=2)
    if spec.get("rig", "R6").upper() == "R6":
        from bounce.characters import rig
        rig.build_r6(spec, out_dir)
    else:
        body.build_r15(spec, out_dir)
    return out_dir


def _check():
    from bounce.characters import clothing, rig, accessories, spec as S, body, scenes, fetch, fit
    M._check(); clothing._check(); rig._check(); fetch._check(); fit._check(); accessories._check()
    S._check(); scenes._check()
    body._check()
    print("ALL character engine checks OK")


def main():
    ap = argparse.ArgumentParser(description="Character engine CLI (see docstring)")
    sub = ap.add_subparsers(dest="cmd")
    b = sub.add_parser("build"); b.add_argument("spec"); b.add_argument("--out", default=None)
    r = sub.add_parser("render"); r.add_argument("avatar"); r.add_argument("--sheet", default="hero")
    r.add_argument("--scene", default="studio"); r.add_argument("--out", required=True)
    r.add_argument("--samples", type=int, default=0); r.add_argument("--pose", default="neutral")
    r.add_argument("--work", default=None)
    f = sub.add_parser("fetch"); f.add_argument("ref"); f.add_argument("--out", default=None); f.add_argument("--force", action="store_true")
    se = sub.add_parser("search"); se.add_argument("keyword")
    fi = sub.add_parser("fit"); fi.add_argument("avatar"); fi.add_argument("--margin", type=float, default=0.02)
    sub.add_parser("list")
    sub.add_parser("check")
    a = ap.parse_args()
    if a.cmd == "build":
        out = build_character(a.spec, a.out)
        print("built", out)
    elif a.cmd == "render":
        out = render_sheet(a.avatar, a.out, sheet=a.sheet, scene=a.scene, samples=a.samples, pose=a.pose, work_dir=a.work)
        print("sheet", out)
    elif a.cmd == "fetch":
        from bounce.characters import fetch
        fetch.main([a.ref] + (["--out", a.out] if a.out else []) + (["--force"] if a.force else []))
    elif a.cmd == "search":
        from bounce.characters import fetch
        fetch.main(["search", a.keyword])
    elif a.cmd == "fit":
        from bounce.characters import fit
        rig, n = fit.fit_avatar(a.avatar, margin=a.margin)
        print("fit %s: %d accessories adjusted" % (rig, n))
    elif a.cmd == "list":
        print("materials:", ", ".join(M.PRESETS))
        print("scenes:", ", ".join(SC.SCENES))
        print("shots:", ", ".join(SC.SHOTS))
    elif a.cmd == "check":
        _check()
    else:
        ap.print_help()


if __name__ == "__main__":
    main()
