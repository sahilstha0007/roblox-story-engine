#!/usr/bin/env python3
"""Ultimate R15 Lookism & Prashna cast builder, tuner, and renderer."""
import argparse
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))

from r15_male import MALE_CAST, MALE_PRESETS, build_male
from r15_female import FEMALE_CAST, FEMALE_PRESETS, build_female
from lookism_r15_paint import polish_prashna_faces_and_shells


def cmd_all():
    built = []
    for n in MALE_CAST:
        build_male(n)
        built.append(f"{n}_r15")
    for n in FEMALE_CAST:
        build_female(n)
        built.append(f"{n}_r15")
    polish_prashna_faces_and_shells()
    built.append("prashna_r15")
    print(f"BUILT {len(built)} R15 characters: {', '.join(built)}")
    return built


def cmd_render(names, res=1400, samples=24, engine="eevee"):
    only = ",".join(n if n.endswith("_r15") else f"{n}_r15" for n in names)
    cmd = [
        sys.executable,
        os.path.join(ROOT, "bounce", "tools", "thumb.py"),
        "lineup",
        "--only", only,
        "--res", str(res),
        "--samples", str(samples),
        "--engine", engine,
    ]
    subprocess.run(cmd, cwd=ROOT, check=True)


def main():
    ap = argparse.ArgumentParser(description="Ultimate R15 Lookism cast builder, tuner, and renderer.")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_all = sub.add_parser("all", help="Rebuild all 17 R15 characters (16 Lookism + prashna_r15)")
    p_all.add_argument("--render", action="store_true", help="Also render lineup.png after building")

    p_build = sub.add_parser("build", help="Build or tune a single R15 character")
    p_build.add_argument("name", help="Character id (e.g. daniel, gun, mira, or a new id)")
    p_build.add_argument("--gender", choices=["male", "female"], default=None)
    p_build.add_argument("--preset", default=None)
    p_build.add_argument("--source-r6", default=None)
    p_build.add_argument("--height", type=float, default=None)
    p_build.add_argument("--width", type=float, default=None)
    p_build.add_argument("--depth", type=float, default=None)
    p_build.add_argument("--head-scale", type=float, default=None)
    p_build.add_argument("--shoulder", type=float, default=None)
    p_build.add_argument("--waist", type=float, default=None)
    p_build.add_argument("--hip-scale", type=float, default=None)
    p_build.add_argument("--thigh-scale", type=float, default=None)
    p_build.add_argument("--arm-bulk", type=float, default=None)
    p_build.add_argument("--leg-bulk", type=float, default=None)
    p_build.add_argument("--belly", type=float, default=None)
    p_build.add_argument("--skin", default=None)
    p_build.add_argument("--shoes", default=None)
    p_build.add_argument("--render", action="store_true")

    p_ren = sub.add_parser("render", help="Render lineup.png for specified R15 characters (default: all 17)")
    p_ren.add_argument("names", nargs="*")
    p_ren.add_argument("--res", type=int, default=1400)
    p_ren.add_argument("--samples", type=int, default=24)

    args = ap.parse_args()
    if args.cmd == "all":
        built = cmd_all()
        if args.render:
            cmd_render(built)
    elif args.cmd == "build":
        if args.name in ("prashna", "prashna_r15"):
            polish_prashna_faces_and_shells()
            out = "prashna_r15"
        else:
            gender = args.gender or ("female" if args.name in FEMALE_CAST else "male")
            ov = {k: getattr(args, k) for k in (
                "height", "width", "depth", "head_scale", "shoulder", "waist",
                "hip_scale", "thigh_scale", "arm_bulk", "leg_bulk", "belly", "skin", "shoes"
            )}
            if gender == "female":
                preset = args.preset or ("slim" if args.name not in FEMALE_CAST else FEMALE_CAST[args.name]["preset"])
                out = build_female(args.name, preset=preset, source_r6=args.source_r6, **ov)
            else:
                preset = args.preset or ("model_athletic" if args.name not in MALE_CAST else MALE_CAST[args.name]["preset"])
                out = build_male(args.name, preset=preset, source_r6=args.source_r6, **ov)
        print(f"built {args.name} R15: {out}")
        if args.render:
            cmd_render([args.name])
    elif args.cmd == "render":
        targets = args.names or (list(MALE_CAST) + list(FEMALE_CAST) + ["prashna_r15"])
        cmd_render(targets, res=args.res, samples=args.samples)


if __name__ == "__main__":
    main()
