#!/usr/bin/env python3
"""Retarget Mixamo/FBX/Blender humanoid animations onto R15_JOINTS inside assets/r15_actions.blend."""
import argparse
import math
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import settings

MIXAMO_TO_R15 = {
    "Hips": "LowerTorso",
    "Spine": "LowerTorso",
    "Spine1": "UpperTorso",
    "Spine2": "UpperTorso",
    "Head": "Head",
    "LeftArm": "LeftUpperArm",
    "LeftForeArm": "LeftLowerArm",
    "LeftHand": "LeftHand",
    "RightArm": "RightUpperArm",
    "RightForeArm": "RightLowerArm",
    "RightHand": "RightHand",
    "LeftUpLeg": "LeftUpperLeg",
    "LeftLeg": "LeftLowerLeg",
    "LeftFoot": "LeftFoot",
    "RightUpLeg": "RightUpperLeg",
    "RightLeg": "RightLowerLeg",
    "RightFoot": "RightFoot",
}

BLENDER_SCRIPT = '''
import json, math, os, sys
import bpy

argv = sys.argv[sys.argv.index("--") + 1:]
in_path, act_name, out_blend, make_sample = argv[0], argv[1], argv[2], argv[3] == "1"

bpy.ops.wm.read_factory_settings(use_empty=True)
if os.path.exists(out_blend):
    with bpy.data.libraries.load(out_blend, link=False) as (df, dt):
        dt.actions = df.actions

if make_sample:
    act = bpy.data.actions.new(act_name)
    # Martial taunt pose curves mapped cleanly to R15 joint names
    curves = {
        "UpperTorso":   {0: (1, 0.08), 12: (2, -0.22), 24: (2, 0.18), 36: (1, 0.0)},
        "RightUpperArm":{0: (0, 1.35), 12: (0, 1.65), 24: (0, 1.25), 36: (0, 0.25)},
        "RightLowerArm":{0: (0, 0.85), 12: (0, 1.15), 24: (0, 0.65), 36: (0, 0.30)},
        "LeftUpperArm": {0: (0, 0.65), 12: (0, 0.85), 24: (0, 0.55), 36: (0, 0.20)},
        "LeftLowerArm": {0: (0, 0.90), 12: (0, 1.05), 24: (0, 0.80), 36: (0, 0.30)},
    }
    for bname, keys in curves.items():
        for fr, (axis, val) in keys.items():
            fc = act.fcurves.find(f'pose.bones["{bname}"].rotation_euler', index=axis)
            if fc is None:
                fc = act.fcurves.new(f'pose.bones["{bname}"].rotation_euler', index=axis)
            fc.keyframe_points.insert(fr, val)
    act.use_fake_user = True
else:
    ext = os.path.splitext(in_path)[1].lower()
    if ext == ".fbx":
        bpy.ops.import_scene.fbx(filepath=in_path)
    elif ext == ".blend":
        with bpy.data.libraries.load(in_path, link=False) as (df, dt):
            dt.actions = df.actions
    src_act = next((a for a in bpy.data.actions if a.name != act_name), None)
    if src_act is None:
        raise RuntimeError("No source action found in " + in_path)
    new_act = bpy.data.actions.new(act_name)
    mapping = %s
    for fc in src_act.fcurves:
        dp = fc.data_path
        if 'pose.bones["' not in dp:
            continue
        sb = dp.split('pose.bones["')[1].split('"]')[0].replace("mixamorig:", "")
        tb = mapping.get(sb)
        if not tb:
            continue
        new_fc = new_act.fcurves.new(f'pose.bones["{tb}"].rotation_euler', index=fc.array_index)
        for kp in fc.keyframe_points:
            new_fc.keyframe_points.insert(kp.co.x, kp.co.y)
    new_act.use_fake_user = True

os.makedirs(os.path.dirname(out_blend), exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=out_blend)
print("SAVED_ACTION", act_name, "->", out_blend)
''' % repr(MIXAMO_TO_R15)


def main():
    ap = argparse.ArgumentParser(description="Retarget FBX/Blend humanoid animations to R15_JOINTS.")
    ap.add_argument("--in", dest="inp", default="")
    ap.add_argument("--name", required=True)
    ap.add_argument("--out", default=os.path.join(ROOT, "assets", "r15_actions.blend"))
    ap.add_argument("--make-sample", action="store_true", help="Create a sample R15 action curve for testing")
    args = ap.parse_args()

    tmp_py = "/tmp/_retarget_r15.py"
    with open(tmp_py, "w") as f:
        f.write(BLENDER_SCRIPT)
    proc = subprocess.run([
        settings.blender_exe(), "-b", "--python", tmp_py, "--",
        args.inp or "none", args.name, os.path.abspath(args.out), "1" if args.make_sample else "0",
    ])
    if not os.path.exists(args.out):
        sys.exit(proc.returncode or 1)


if __name__ == "__main__":
    main()
