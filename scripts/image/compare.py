"""Compare a reference and a render: grid.jpg, overlay.jpg, diff.jpg, metrics.json (IoU, MSE, MAE on 0..1).

The render is resized to the reference. Grid labels are reference pixels.
Masks are black/white images or RGBA PNGs (alpha). Without masks the overlay is a 50% blend.
"""

import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from unrender.review.image.compare import compare
from unrender.core.io import alignment_report, read_json
from unrender.core.resolution import size_arguments


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('reference', type=Path)
    p.add_argument('render', type=Path)
    p.add_argument('--out', type=Path, required=True, help='output folder')
    p.add_argument('--ref-mask', type=Path)
    p.add_argument('--render-mask', type=Path, help='default: render alpha, if any')
    p.add_argument('--step', type=int, help='grid step in reference pixels; default ~1/20 of the long side')
    size = size_arguments(p)
    size.add_argument('--width', type=int, help='width of each output panel')
    size.add_argument("--native", action="store_true", help="compare at reference resolution")
    p.add_argument('--box', '--crop', type=int, nargs=4, help='native half-open crop for panels and metrics')
    p.add_argument('--marks', type=read_json, default=[], help='JSON list of named point/box annotations')
    a = p.parse_args()
    with alignment_report(a.out / "metrics.json") as notes:
        print(json.dumps(compare(**vars(a), notes=notes)))


if __name__ == "__main__":
    main()
