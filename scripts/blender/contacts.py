"""Measure world-XY support gaps and directed ray hits."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from unrender.pipeline.common import argv
from unrender.review.inspect.scene import parser
from unrender.review.inspect.contacts import run


if __name__ == "__main__":
    p = parser(__doc__)
    p.add_argument('--subject')
    p.add_argument('--support')
    p.add_argument('--xy', '--samples-xy', type=Path, help='JSON array of world [x,y] coordinates in metres')
    p.add_argument('--tolerance-m', type=float, default=0)
    p.add_argument('--cell-area-m2', type=float, help='area represented by each equal-area XY sample')
    p.add_argument('--rays', type=Path, help='JSON array of {origin_m, direction, optional max_m}')
    p.add_argument('--collection', help='limit ray hits to this collection')
    run(p.parse_args(argv()))
