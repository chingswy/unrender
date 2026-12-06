"""Orient a photo using EXIF and convert its embedded ICC profile to sRGB."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from unrender.core.reference import reference_rgb
from unrender.core.io import save_image
from unrender.core.resolution import size_arguments


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("photo")
    p.add_argument("--untagged-space", default="sRGB", help="sRGB or an ICC profile file")
    p.add_argument("--out", required=True)
    size_arguments(p, native=True)
    a = p.parse_args()
    save_image(a.out, reference_rgb(a.photo, untagged_space=a.untagged_space, short_edge=a.short_edge))


if __name__ == "__main__":
    main()
