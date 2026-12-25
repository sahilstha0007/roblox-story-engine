#!/usr/bin/env python3
"""Female R15 character builder and tuner (proportions, sculpted hair, 3D skirts & outfits)."""
import argparse
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))

from lookism_r15_paint import assign_planar_uvs, paint_character
from r15_rig import build_r15_avatar

FEMALE_PRESETS = {
    "petite":   dict(width=0.96, depth=0.96, head_scale=1.00, shoulder=1.00, waist=1.00, hip_scale=0.95, thigh_scale=0.95, arm_bulk=0.96, leg_bulk=0.98, belly=0.0, jaw_style="soft_fem"),
    "slim":     dict(width=1.00, depth=1.00, head_scale=1.00, shoulder=1.00, waist=1.00, hip_scale=0.97, thigh_scale=0.97, arm_bulk=0.98, leg_bulk=1.00, belly=0.0, jaw_style="soft_fem"),
    "athletic": dict(width=1.02, depth=1.00, head_scale=1.00, shoulder=1.04, waist=0.98, hip_scale=0.97, thigh_scale=0.98, arm_bulk=1.02, leg_bulk=1.02, belly=0.0, jaw_style="soft_fem"),
    "mature":   dict(width=1.08, depth=1.10, head_scale=1.00, shoulder=1.02, waist=1.06, hip_scale=0.98, thigh_scale=0.96, arm_bulk=1.02, leg_bulk=1.02, belly=0.14, jaw_style="soft_fem"),
}

FEMALE_CAST = {
    # User-spec pass (19 Dec 2026). Mae moved to MALE_CAST as a slim boy per spec.
    "mira": dict(
        preset="petite", height=0.92, skin="#F3C6A5", shoes="#F2F0EB", extra_arm_offset=0.04,
        hair_style="long_soft_wavy", hair_color="#171820",
        outfit_spec=dict(collar=True, neckwear="bow", neckwear_color="#9B1D2C", skirt=True, skirt_color="#1C2542", long_sleeves=True, shoes_3d=True),
    ),
    "hyeji": dict(
        preset="slim", height=0.93, skin="#F5CBA9", shoes="#1C1C22", extra_arm_offset=0.04,
        hair_style="hime_cut", hair_color="#22191B",
        outfit_spec=dict(collar=True, neckwear="tie", neckwear_color="#9B1D2C", skirt=True, skirt_color="#2A3248", shoes_3d=True),
    ),
    "soojin": dict(
        preset="slim", height=0.93, skin="#F4C8A8", shoes="#1C1C22", extra_arm_offset=0.04,
        hair_style="long_soft_wavy", hair_color="#171820",
        outfit_spec=dict(collar=True, neckwear="bow", neckwear_color="#1E2A48", skirt=True, skirt_color="#1C2542", shoes_3d=True),
    ),
    "mrs_park": dict(
        preset="mature", height=0.88, waist=1.10, belly=0.20, skin="#E7B58E", shoes="#F2F0EB", extra_arm_offset=0.04,
        hair_style="mature_bob", hair_color="#1D1B1A",
        outfit_spec=dict(top_style="cardigan", jacket_color="#C9B18C", collar=False, skirt=False, long_sleeves=True, shoes_3d=True),
    ),
}


def _paint_female(base_id, d, outdir, skin, shoes, r6dir):
    assign_planar_uvs(d)
    paint_character(base_id, outdir, skin, shoes, r6dir)


def build_female(name, preset="slim", source_r6=None, **overrides):
    cfg = dict(FEMALE_PRESETS[preset])
    if name in FEMALE_CAST:
        spec = dict(FEMALE_CAST[name])
        preset = spec.pop("preset")
        cfg = dict(FEMALE_PRESETS[preset])
        cfg.update(spec)
    cfg.update({k: v for k, v in overrides.items() if v is not None})
    return build_r15_avatar(name, is_female=True, preset=preset, source_r6=source_r6, paint_fn=_paint_female, **cfg)


def main():
    ap = argparse.ArgumentParser(description="Build or tune female R15 characters.")
    ap.add_argument("target", nargs="?", default="all", help="Character name or 'all'")
    ap.add_argument("--preset", default="slim", choices=sorted(FEMALE_PRESETS))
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

    names = list(FEMALE_CAST) if args.target == "all" else [args.target]
    ov = {k: getattr(args, k) for k in (
        "height", "width", "depth", "head_scale", "shoulder", "waist",
        "hip_scale", "thigh_scale", "arm_bulk", "leg_bulk", "belly", "skin", "shoes"
    )}
    for n in names:
        out = build_female(n, preset=args.preset, source_r6=args.source_r6, **ov)
        print(f"built female R15: {os.path.basename(out)}")


if __name__ == "__main__":
    main()
