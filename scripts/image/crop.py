"""Crop one native box, or export named matching reference/render crop pairs."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from unrender.review.image.crop import crop_image, crop_regions
from unrender.core.io import read_json


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source", type=Path)
    p.add_argument("output", type=Path)
    boxes = p.add_mutually_exclusive_group(required=True)
    boxes.add_argument("--box", nargs=4, type=int, metavar=("LEFT", "TOP", "RIGHT", "BOTTOM"),
                       help="upright pixels, origin top-left, right and bottom exclusive")
    boxes.add_argument("--regions", type=read_json, help="JSON mapping names to native boxes")
    p.add_argument("--render", type=Path, help="registered render for --regions")
    a = p.parse_args()
    if (a.regions is None) != (a.render is None):
        p.error("--regions and --render must be supplied together")
    if a.regions is None:
        crop_image(a.source, a.box, a.output)
    else:
        crop_regions(a.source, a.render, a.regions, a.output)


if __name__ == "__main__":
    main()
