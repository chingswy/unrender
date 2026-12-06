"""Stitch build-up images, a scene video and an optional final RGB turntable page.

  python3 scripts/video/buildup.py --out buildup.mp4 \
      --step design/source.jpg "Input photo" --step rounds/.../wire.png "Wireframe" ... \
      [--video rounds/.../drive.mp4 "Novel view: driving"] \
      [--turntables chair/rgb.mp4 rack/rgb "Chair and rack"] [--hold 2] [--wipe 0.5]

Each image shows for --hold seconds in total, the last --wipe of them being a diagonal wipe from the
bottom-right to the top-left into the next item. A short label sits at the top left.
Frames are letterboxed to the first image's aspect at --width. Turntables must each contain one
complete loop of the same frame count and rate, on transparent or solid backgrounds. Give 2–3
RGB videos or folders of ordered PNG/JPEG frames, followed by the page label. Frame folders
use the video inputs' rate, or --fps when all inputs are folders. For RGB | normal | wire
strips from scripts/blender/turntable.py, add --rgb-panel to select the left square in each strip.
"""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from unrender.review.image.buildup import buildup
from unrender.core.resolution import size_arguments


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", required=True)
    p.add_argument("--step", dest="steps", nargs=2, action="append", required=True, metavar=("IMAGE", "LABEL"))
    p.add_argument("--video", nargs=2, metavar=("VIDEO", "LABEL"))
    p.add_argument("--turntables", nargs="+", metavar="ITEM",
                   help="2 or 3 RGB video paths or frame folders, followed by one page label")
    p.add_argument("--rgb-panel", action="store_true",
                   help="take the left RGB panel of each three-pass turntable strip")
    p.add_argument("--hold", type=float, default=2.0, help="seconds per image, including its wipe")
    p.add_argument("--wipe", type=float, default=0.5)
    p.add_argument("--fps", type=int, default=30)
    size = size_arguments(p)
    size.add_argument("--width", type=int)
    a = p.parse_args()
    try:
        print(buildup(**vars(a)))
    except ValueError as error:
        p.error(str(error))


if __name__ == "__main__":
    main()
