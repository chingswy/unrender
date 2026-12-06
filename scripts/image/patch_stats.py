"""Measure sRGB/luma levels and colour error in named regions."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from unrender.review.image.patches import patch_stats
from unrender.core.io import alignment_report, read_json, write_json
from unrender.core.resolution import size_arguments


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("reference")
    p.add_argument("render")
    p.add_argument("--regions", type=Path, required=True, help="JSON name to box or {box,mask}. Mask paths are relative to this file")
    p.add_argument("--out", required=True)
    size_arguments(p, native=True)
    a = p.parse_args()
    regions = read_json(a.regions)
    for spec in regions.values():
        if isinstance(spec, dict) and "mask" in spec:
            spec["mask"] = a.regions.parent / spec["mask"]
    with alignment_report(a.out) as notes:
        write_json(a.out, patch_stats(a.reference, a.render, regions, short_edge=a.short_edge, notes=notes))


if __name__ == "__main__":
    main()
