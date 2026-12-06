"""Measure signed registration offsets and independent RGB 10–90% widths on the working pixel grid."""

import argparse
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from unrender.review.image.edges import edge_profiles
from unrender.core.io import alignment_report, read_json, write_json
from unrender.core.resolution import size_arguments


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("reference")
    p.add_argument("render")
    p.add_argument("--traces", type=read_json, required=True, help="JSON list of {name,xy:[x,y],normal:[dx,dy],mode:rise/fall/ridge}")
    p.add_argument("--offsets", type=float, nargs=3, required=True, metavar=("START","STOP","STEP"), help="inclusive pixel range")
    p.add_argument("--out", required=True)
    size_arguments(p, native=True)
    a = p.parse_args()
    start, stop, step = a.offsets
    if step <= 0 or stop <= start:
        p.error("offsets require STOP > START and STEP > 0")
    t = np.arange(start, stop + step*1e-7, step)
    with alignment_report(a.out) as notes:
        write_json(a.out, edge_profiles(a.reference, a.render, a.traces, offsets_px=t, short_edge=a.short_edge, notes=notes))


if __name__ == "__main__":
    main()
