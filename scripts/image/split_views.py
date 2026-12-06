"""Split a row of views horizontally into files, left to right."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from unrender.review.image.split_views import split_views


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source", type=Path)
    p.add_argument("--outputs", type=Path, nargs="+", required=True, help="output paths, left to right")
    p.add_argument("--cuts", type=int, nargs="+", metavar="X", help="inner cut x coordinates; default splits evenly")
    p.add_argument("--size", type=int, nargs=2, metavar=("WIDTH", "HEIGHT"), help="resize each view; default keeps size")
    a = p.parse_args()
    split_views(a.source, a.outputs, cuts=a.cuts, size=a.size)


if __name__ == "__main__":
    main()
