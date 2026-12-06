"""Encode registered frames with one shared palette and stationary dither."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from unrender.review.image.flicker import animation
from unrender.core.io import alignment_report
from unrender.core.resolution import size_arguments


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("frames", nargs="+")
    p.add_argument("--duration-ms", type=int, default=500)
    p.add_argument("--seed", type=int, default=0, help="palette seed")
    p.add_argument("--out", required=True)
    size_arguments(p, native=True)
    a = p.parse_args()
    with alignment_report(a.out) as notes:
        animation(a.frames, a.out, a.duration_ms, seed=a.seed, short_edge=a.short_edge, notes=notes)


if __name__ == "__main__":
    main()
