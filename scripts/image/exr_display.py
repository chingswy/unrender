"""Convert scene-linear EXR to 8-bit display sRGB with exposure in stops."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from unrender.core.exr import exr_display
from unrender.core.io import save_image
from unrender.core.resolution import size_arguments


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("exr")
    p.add_argument("--ev", type=float, default=0)
    p.add_argument("--out", required=True)
    size_arguments(p, native=True)
    a = p.parse_args()
    save_image(a.out, exr_display(a.exr, ev=a.ev, short_edge=a.short_edge))


if __name__ == "__main__":
    main()
