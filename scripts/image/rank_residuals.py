"""Rank label IDs by total visible residual and locate their strongest detail windows."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from unrender.review.image.residuals import rank_residuals
from unrender.core.io import alignment_report, read_json, write_json
from unrender.core.resolution import size_arguments


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("reference")
    p.add_argument("render")
    p.add_argument("--labels", required=True, help="integer ID image on the working grid")
    p.add_argument("--names", type=read_json, help="JSON ID to name, or names in ID order")
    p.add_argument("--window", type=int, nargs=2, required=True, metavar=("WIDTH","HEIGHT"))
    p.add_argument("--sigma-px", type=float, default=3)
    p.add_argument("--threshold", type=float, default=12, help="minimum smoothed RMS in 8-bit levels")
    p.add_argument("--out", required=True)
    size_arguments(p, native=True)
    a = p.parse_args()
    with alignment_report(a.out) as notes:
        write_json(a.out, rank_residuals(a.reference, a.render, a.labels, window_px=a.window, names=a.names,
                                         sigma_px=a.sigma_px, threshold=a.threshold, short_edge=a.short_edge, notes=notes))


if __name__ == "__main__":
    main()
