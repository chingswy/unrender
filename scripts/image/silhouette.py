"""Measure silhouette IoU and signed pixel landmarks, optionally export coloured contours."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from unrender.review.image.silhouette import measure, per_id, contour_overlay
from unrender.core.io import alignment_report, save_image, write_json
from unrender.core.resolution import size_arguments


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("reference")
    p.add_argument("render")
    ids = p.add_mutually_exclusive_group()
    ids.add_argument("--label", type=int)
    ids.add_argument("--per-id", action="store_true", help="measure all integer IDs")
    p.add_argument("--overlay", help="contour overlay path for binary masks or one --label")
    p.add_argument("--background", help="optional reference RGB for the contour overlay")
    p.add_argument("--out", required=True)
    size_arguments(p, native=True)
    a = p.parse_args()
    if a.overlay and a.per_id:
        p.error("choose a single --label for a contour overlay")
    with alignment_report(a.out) as notes:
        if a.overlay:
            save_image(a.overlay, contour_overlay(a.reference, a.render, label=a.label, background=a.background, short_edge=a.short_edge, notes=notes))
        if a.per_id:
            data = per_id(a.reference, a.render, short_edge=a.short_edge, notes=notes)
        else:
            data = measure(a.reference, a.render, label=a.label, short_edge=a.short_edge, notes=notes)
        write_json(a.out, data)


if __name__ == "__main__":
    main()
