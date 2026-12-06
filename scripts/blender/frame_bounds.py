"""Measure signed projected frame margins for evaluated vertices."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from unrender.pipeline.common import argv
from unrender.review.inspect.scene import parser
from unrender.review.inspect.bounds import run


if __name__ == "__main__":
    p = parser(__doc__)
    p.add_argument('--collection')
    p.add_argument('--names', nargs='+', help='registered cameras to measure')
    p.add_argument('--poses', type=Path, help='optional JSON array of 4x4 camera-to-world matrices')
    p.add_argument('--fit-margin-px', type=float, help='also propose an ortho pose and scale with this padding')
    run(p.parse_args(argv()))
