"""Encode frames and sound into MP4."""
import datetime as dt
import glob
import math
import os
import re
import subprocess
import sys

import numpy as np

def cmd_encode(args):
    pattern = os.path.join(args.frames, "%06d.png")
    base = ["ffmpeg", "-y", "-framerate", str(args.fps), "-i", pattern]
    if args.wav:
        base += ["-i", args.wav]
    v = ["-c:v", "libx264", "-preset", "veryfast", "-crf", str(args.crf), "-pix_fmt", "yuv420p"]
    a = ["-c:a", "aac", "-b:a", "320k", "-shortest"] if args.wav else []
    subprocess.run(base + v + a + [args.out], check=True)
    if args.preview:
        subprocess.run(base + ["-vf", f"scale={args.preview}:{args.preview}"] + v[:4] + ["-crf", "26",
                       "-pix_fmt", "yuv420p"] + a + [args.out.replace(".mp4", f"_{args.preview}.mp4")],
                       check=True)
    print("Encoded", args.out)


# ----------------------------------------------------------------------------
