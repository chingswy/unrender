"""Fit seeded sensor trials to measured edge spread and flat-patch noise."""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from unrender.camera.develop.sensor import fit_sensor_files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path, help="Scene-linear RGB EXR")
    parser.add_argument("reference", type=Path, help="Registered reference photo")
    parser.add_argument("--profile", type=Path, required=True, help="Development profile JSON")
    parser.add_argument(
        "--samples",
        type=Path,
        required=True,
        help="JSON object with edges, flats and candidate profile overrides",
    )
    parser.add_argument("--seed", type=int, required=True, help="Noise seed shared across trials")
    parser.add_argument(
        "--out", type=Path, required=True, help="Selected settings and split measurements JSON"
    )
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
    fit_sensor_files(
        args.raw,
        args.reference,
        args.profile,
        args.samples,
        args.seed,
        args.out,
        args.depth,
        short_edge=args.short_edge,
    )


if __name__ == "__main__":
    main()
