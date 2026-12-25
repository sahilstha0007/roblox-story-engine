"""A picture of your characters, so you can pick who is in a video.

    python tools/cast_picture.py              every character  -> cast_lineup.png (in the main folder)
    python tools/cast_picture.py sam mia      just these       -> cast_lineup.png
"""
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
names = sys.argv[1:]
cmd = [sys.executable, os.path.join(ROOT, "bounce", "tools", "thumb.py"), "lineup", "--res", "2400"]
if names:
    cmd += ["--only", ",".join(n.lower() for n in names)]
subprocess.run(cmd, check=True)
src = os.path.join(ROOT, "bounce", "out", "thumbs", "lineup.png")
dst = os.path.join(ROOT, "cast_lineup.png")
shutil.copy(src, dst)
print("picture saved ->", dst)
