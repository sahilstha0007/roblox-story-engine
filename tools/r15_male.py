#!/usr/bin/env python3
"""Male R15 character builder and tuner (masculine V-taper presets, sculpted hair & 3D outfits)."""
import argparse
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))

from lookism_r15_paint import assign_planar_uvs, paint_character
from r15_rig import build_r15_avatar

MALE_PRESETS = {
    "chubby":         dict(width=1.08, depth=1.12, head_scale=1.04, shoulder=0.96, waist=1.08, hip_scale=1.04, thigh_scale=1.00, arm_bulk=1.02, leg_bulk=1.04, belly=0.30, jaw_style="chubby"),
    "heavy_bulky":    dict(width=1.20, depth=1.16, head_scale=1.03, shoulder=1.16, waist=1.04, hip_scale=0.92, thigh_scale=0.94, arm_bulk=1.18, leg_bulk=1.08, belly=0.14, jaw_style="square"),
    "muscular_tall":  dict(width=1.15, depth=1.07, head_scale=1.02, shoulder=1.24, waist=0.90, hip_scale=0.86, thigh_scale=0.90, arm_bulk=1.16, leg_bulk=1.02, belly=0.0,  jaw_style="square"),
    "model_athletic": dict(width=1.04, depth=0.99, head_scale=1.02, shoulder=1.16, waist=0.88, hip_scale=0.85, thigh_scale=0.88, arm_bulk=1.04, leg_bulk=0.96, belly=0.0,  jaw_style="v_jaw"),
    "slim_nerd":      dict(width=0.96, depth=0.96, head_scale=1.04, shoulder=1.02, waist=0.92, hip_scale=0.92, thigh_scale=0.92, arm_bulk=0.94, leg_bulk=0.94, belly=0.0,  jaw_style="v_jaw"),
}

MALE_CAST = {
    # User-spec pass (19 Dec 2026): designs follow the supplied character specs;
    # canon divergences are flagged in avatars_r15/<id>.json, not hidden.
    "daniel": dict(
        preset="chubby", height=0.89, width=1.12, waist=1.14, shoulder=0.92, belly=0.42, head_scale=1.06,
        skin="#E8B58C", shoes="#F2F0EB",
        hair_style="messy_bowl", hair_color="#1D1B1A",
        outfit_spec=dict(collar=True, shoes_3d=True),
    ),
    "daniel_new": dict(
        preset="model_athletic", height=1.05, width=0.98, shoulder=1.22, waist=0.84,
        skin="#EBC19C", shoes="#F2F0EB",
        hair_style="two_block", hair_color="#15161B",
        outfit_spec=dict(top_style="blazer", jacket_color="#252936", collar=True, neckwear="tie", neckwear_color="#14151C", long_sleeves=True, shoes_3d=True),
    ),
    "logan": dict(
        preset="heavy_bulky", height=1.02, belly=0.22, shoulder=1.20,
        skin="#E3AE84", shoes="#F2F0EB",
        hair_style="spiky_undercut", hair_color="#2B2118",
        outfit_spec=dict(collar=True, shoes_3d=True),
    ),
    "zack": dict(
        preset="model_athletic", height=1.04, width=1.08, shoulder=1.18, arm_bulk=1.12, jaw_style="square",
        skin="#E5B089", shoes="#1A1C22",
        hair_style="spiky_undercut", hair_color="#15161B",
        outfit_spec=dict(top_style="open_jacket", jacket_color="#1D202A", lapel_color="#ECEBE8", collar=False, long_sleeves=True, shoes_3d=True),
    ),
    "vasco": dict(
        preset="muscular_tall", height=1.10, width=1.24, shoulder=1.28, arm_bulk=1.24,
        skin="#D9A074", shoes="#1A1A1E",
        hair_style="spiky_undercut", hair_color="#19171B",
        outfit_spec=dict(top_style="bomber", jacket_color="#282C38", collar=False, long_sleeves=True, rolled_sleeves=True, shoes_3d=True),
    ),
    "mae": dict(
        preset="slim_nerd", height=0.97, width=0.94, shoulder=0.99,
        skin="#F0C8A8", shoes="#1B1C22",
        hair_style="tidy_part", hair_color="#16161A",
        outfit_spec=dict(collar=True, shoes_3d=True),
    ),
    "beom": dict(
        preset="slim_nerd", height=0.96, width=0.94, shoulder=0.99,
        skin="#F0C29F", shoes="#1B1C22",
        hair_style="tidy_part", hair_color="#3E2A20",
        outfit_spec=dict(top_style="blazer", jacket_color="#1D253C", collar=True, neckwear="tie", neckwear_color="#1D2847", headphones=True, shoes_3d=True),
    ),
    "gun": dict(
        preset="muscular_tall", height=1.08, width=1.18, shoulder=1.26, waist=0.86,
        skin="#E9B98F", shoes="#15161B",
        hair_style="slick_back", hair_color="#14151A",
        outfit_spec=dict(top_style="open_jacket", jacket_color="#17181E", collar=False, long_sleeves=True, shoes_3d=True),
    ),
    "james": dict(
        preset="model_athletic", height=1.05, width=1.00,
        skin="#EBC19C", shoes="#15161B",
        hair_style="tidy_part", hair_color="#14151A",
        outfit_spec=dict(top_style="blazer", jacket_color="#15161C", collar=True, neckwear="tie", neckwear_color="#101116", long_sleeves=True, shoes_3d=True),
    ),
    "johan": dict(
        preset="model_athletic", height=1.01, width=0.94,
        skin="#F2C4A2", shoes="#1C1C22",
        hair_style="pink_curtain", hair_color="#F0A3BC",
        outfit_spec=dict(collar=True, shoes_3d=True),
    ),
    "jake": dict(
        preset="muscular_tall", height=1.02, width=1.14,
        skin="#E3AE85", shoes="#181920",
        hair_style="slick_back", hair_color="#1A1718",
        outfit_spec=dict(top_style="open_jacket", jacket_color="#1D202A", collar=False, long_sleeves=True, shoes_3d=True),
    ),
    "goo": dict(
        preset="model_athletic", height=1.03, width=1.02,
        skin="#EBC09A", shoes="#191A20",
        hair_style="slick_back", hair_color="#14151A",
        outfit_spec=dict(collar=True, collar_color="#262220", shoes_3d=True),
    ),
}


def _paint_male(base_id, d, outdir, skin, shoes, r6dir):
    assign_planar_uvs(d)
    paint_character(base_id, outdir, skin, shoes, r6dir)


def build_male(name, preset="model_athletic", source_r6=None, **overrides):
    cfg = dict(MALE_PRESETS[preset])
    if name in MALE_CAST:
        spec = dict(MALE_CAST[name])
        preset = spec.pop("preset")
        cfg = dict(MALE_PRESETS[preset])
        cfg.update(spec)
    cfg.update({k: v for k, v in overrides.items() if v is not None})
    return build_r15_avatar(name, is_female=False, preset=preset, source_r6=source_r6, paint_fn=_paint_male, **cfg)


def main():
    ap = argparse.ArgumentParser(description="Build or tune male R15 characters.")
    ap.add_argument("target", nargs="?", default="all", help="Character name or 'all'")
    ap.add_argument("--preset", default="model_athletic", choices=sorted(MALE_PRESETS))
    ap.add_argument("--source-r6", default=None)
    ap.add_argument("--height", type=float, default=None)
    ap.add_argument("--width", type=float, default=None)
    ap.add_argument("--depth", type=float, default=None)
    ap.add_argument("--head-scale", type=float, default=None)
    ap.add_argument("--shoulder", type=float, default=None)
    ap.add_argument("--waist", type=float, default=None)
    ap.add_argument("--hip-scale", type=float, default=None)
    ap.add_argument("--thigh-scale", type=float, default=None)
    ap.add_argument("--arm-bulk", type=float, default=None)
    ap.add_argument("--leg-bulk", type=float, default=None)
    ap.add_argument("--belly", type=float, default=None)
    ap.add_argument("--skin", default=None)
    ap.add_argument("--shoes", default=None)
    args = ap.parse_args()

    names = list(MALE_CAST) if args.target == "all" else [args.target]
    ov = {k: getattr(args, k) for k in (
        "height", "width", "depth", "head_scale", "shoulder", "waist",
        "hip_scale", "thigh_scale", "arm_bulk", "leg_bulk", "belly", "skin", "shoes"
    )}
    for n in names:
        out = build_male(n, preset=args.preset, source_r6=args.source_r6, **ov)
        print(f"built male R15: {os.path.basename(out)}")


if __name__ == "__main__":
    main()
