"""Draw a native pixel grid and named points/boxes on an upright image crop."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from unrender.review.image.grid import grid
from unrender.core.io import read_json, save_image
from unrender.core.resolution import size_arguments


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("photo")
    p.add_argument("--box", type=int, nargs=4, metavar=("X0", "Y0", "X1", "Y1"))
    p.add_argument("--step", type=int, required=True, help="tick spacing in native pixels")
    size = size_arguments(p)
    size.add_argument("--scale", type=float)
    p.add_argument("--marks", type=read_json, default=[], help='JSON list of {label, point:[x,y]} or {label, box:[l,t,r,b]}')
    p.add_argument("--out", required=True)
    a = p.parse_args()
    save_image(a.out, grid(a.photo, a.step, a.scale, box=a.box, marks=a.marks, short_edge=a.short_edge))


if __name__ == "__main__":
    main()
