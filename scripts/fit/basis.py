"""Fit bounded light or parameter multipliers to registered reference chips."""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from unrender.light.basis import fit_basis_files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path, help="JSON views with reference and named linear basis EXRs")
    parser.add_argument(
        "--samples",
        type=Path,
        required=True,
        help="JSON list of name, working-grid box (xyxy), split and optional view",
    )
    parser.add_argument(
        "--bounds", type=Path, required=True, help="JSON lower/upper in basis order and optional anchor name"
    )
    parser.add_argument("--out", type=Path, required=True, help="Solution and split metrics JSON")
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
    fit_basis_files(args.manifest, args.samples, args.bounds, args.out, short_edge=args.short_edge)


if __name__ == "__main__":
    main()
