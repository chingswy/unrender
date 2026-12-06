"""Fit the phone response on registered median RGB chips."""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from unrender.camera.develop.response import fit_response_files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path, help="Scene-linear RGB EXR")
    parser.add_argument("reference", type=Path, help="Registered sRGB or ICC-tagged reference photo")
    parser.add_argument(
        "--chips",
        type=Path,
        required=True,
        help="JSON list of name, half-open working-grid xyxy box, fit/holdout split",
    )
    parser.add_argument("--initial", type=Path, required=True, help="Initial development profile JSON")
    parser.add_argument("--metrics", type=Path, required=True, help="Per-chip and holdout metrics JSON")
    parser.add_argument("--out", type=Path, required=True, help="Fitted development profile JSON")
    parser.add_argument("--depth", type=Path, help="Optional registered depth EXR for a dual-exposure lens")
    grid = parser.add_mutually_exclusive_group()
    grid.add_argument(
        "--short-edge",
        type=int,
        default=1000,
        help="Maximum working short edge in pixels (default 1000; smaller inputs keep their size)",
    )
    grid.add_argument(
        "--source-size",
        dest="short_edge",
        action="store_const",
        const=None,
        help="Use the input EXR grid for a requested source-resolution comparison",
    )
    args = parser.parse_args()
    fit_response_files(
        args.raw,
        args.reference,
        args.chips,
        args.initial,
        args.out,
        args.metrics,
        args.depth,
        short_edge=args.short_edge,
    )


if __name__ == "__main__":
    main()
