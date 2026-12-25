"""Verify an exported bounce .blend: dump face-node images per frame and render
    test frames at preview size (no handler involved, like a render farm would).

    blender -b <seg.blend> --python bounce/render/verify_blend.py -- <outdir> <1,40,...>
"""
import os
import sys

import bpy

argv = sys.argv[sys.argv.index("--") + 1:]
outdir = os.path.abspath(argv[0])
want = [int(x) for x in argv[1].split(",")]
os.makedirs(outdir, exist_ok=True)
scene = bpy.context.scene
scene.render.resolution_x, scene.render.resolution_y = 540, 960
scene.render.resolution_percentage = 100
try:
    scene.eevee.taa_render_samples = 8
except Exception:
    pass
face_nodes = {}
for mat in bpy.data.materials:
    if not mat.node_tree:
        continue
    for n in mat.node_tree.nodes:
        if n.type == "TEX_IMAGE":
            face_nodes.setdefault(mat.name, []).append(n)
for f in want:
    scene.frame_set(f)
    imgs = {m: [(n.image.name if n.image else None) for n in nodes] for m, nodes in sorted(face_nodes.items())}
    print("VERIFY_FRAME", f, imgs, flush=True)
    scene.render.filepath = os.path.join(outdir, "frame_%04d.png" % f)
    bpy.ops.render.render(write_still=True)
    print("VERIFY_RENDERED", f, scene.render.filepath, flush=True)
print("VERIFY_DONE", flush=True)
