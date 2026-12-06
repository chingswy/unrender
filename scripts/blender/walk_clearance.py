"""Measure eye clearance and enclosure coverage through the walk."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from unrender.pipeline.common import argv
from unrender.review.inspect.scene import parser
from unrender.review.inspect.walk_clearance import run


if __name__ == "__main__":
    p = parser(__doc__)
    p.add_argument('--poses', type=Path, required=True, help='JSON array of 4x4 camera-to-world matrices')
    p.add_argument('--enclosure', required=True, help='collection containing the enclosure')
    p.add_argument('--grid', type=int, nargs=2, default=(33, 25), metavar=('NX', 'NY'))
    p.add_argument('--max-m', type=float, default=1e30)
    run(p.parse_args(argv()))
