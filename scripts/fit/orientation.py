"""Fit a world-to-camera rotation to labelled parallel segments."""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from unrender.camera.orientation import fit_orientation_files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lines", type=Path, help="JSON mapping world axes x/y/z to lists of xyxy segments")
    parser.add_argument(
        "--intrinsics", type=Path, required=True, help="3×3 camera intrinsic matrix JSON (pixels)"
    )
    parser.add_argument(
        "--initial", type=Path, required=True, help="3×3 initial world-to-camera rotation JSON"
    )
    parser.add_argument("--out", type=Path, required=True, help="Fitted matrix and per-line residuals JSON")
    args = parser.parse_args()
    fit_orientation_files(args.lines, args.intrinsics, args.initial, args.out)


if __name__ == "__main__":
    main()
