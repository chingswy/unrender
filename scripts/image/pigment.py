"""Make a mirrored scalar variation map from a rectified display swatch or linear RGB EXR."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from unrender.look.pigment import pigment_image
from unrender.core.io import save_image


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("swatch")
    p.add_argument("--mask", help="valid pixels in the native swatch")
    p.add_argument("--sigma-px", type=float, required=True)
    p.add_argument("--strength", type=float, default=1)
    p.add_argument("--out", required=True)
    a = p.parse_args()
    save_image(a.out, pigment_image(a.swatch, a.sigma_px, a.strength, valid=a.mask))


if __name__ == "__main__":
    main()
