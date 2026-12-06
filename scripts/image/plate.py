"""Make a labelled plate from one row of registered images, adding further rows with --row."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from unrender.review.image.plate import plate
from unrender.core.io import alignment_report, save_image
from unrender.core.resolution import size_arguments


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("images", nargs="+", help="first row, normally reference then render")
    p.add_argument("--row", nargs="+", action="append", default=[])
    p.add_argument("--labels", nargs="+", help="column headings")
    p.add_argument("--crop", type=int, nargs=4)
    size = size_arguments(p)
    size.add_argument("--panel-long-edge", type=int)
    p.add_argument("--zoom", type=float, help="magnification subject to panel size cap")
    p.add_argument("--out", required=True)
    a = p.parse_args()
    labels = a.labels or (["Reference", "Render"] if len(a.images) == 2 else [Path(i).stem for i in a.images])
    with alignment_report(a.out) as notes:
        save_image(a.out, plate([a.images, *a.row], labels=labels, crop=a.crop, panel_long_edge=a.panel_long_edge, zoom=a.zoom, short_edge=a.short_edge, notes=notes))


if __name__ == "__main__":
    main()
