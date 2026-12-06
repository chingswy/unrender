"""Decode a clip, measure adjacent-frame MAE and optionally check expectations or export a numbered sheet."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from unrender.review.image.video import review_video
from unrender.core.io import read_json, write_json
from unrender.core.resolution import size_arguments


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("clip")
    p.add_argument("--expect", type=read_json, help="JSON with fps, frames, width, height or codec")
    p.add_argument("--sheet")
    size = size_arguments(p)
    size.add_argument("--mae-width", type=int, help="explicit MAE raster width, e.g. 128 for archived thumbnail measurements")
    p.add_argument("--still-at", type=int, help="zero-based index")
    p.add_argument("--still-out")
    p.add_argument("--reference-still", help="compare the indexed decoded frame to this still")
    p.add_argument("--out", required=True)
    a = p.parse_args()
    result = review_video(a.clip, expected=a.expect, still_at=a.still_at, sheet=a.sheet,
                          still_out=a.still_out, reference_still=a.reference_still,
                          short_edge=a.short_edge, mae_width=a.mae_width)
    write_json(a.out, result)
    if not result["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
