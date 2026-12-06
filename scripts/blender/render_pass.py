"""Render a diagnostic pass of a code-built scene."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from unrender.pipeline.common import argv
from unrender.review.inspect.scene import parser
from unrender.review.inspect.passes import PASSES, run


if __name__ == "__main__":
    p = parser(__doc__)
    p.add_argument('kind', choices=PASSES)
    p.add_argument('--collection', nargs='+', metavar='NAME', help='foreground of mask or antialiased coverage pass, occluded by the complete scene')
    p.add_argument('--labels', type=Path, help='optional collection-to-integer JSON for the ids pass')
    run(p.parse_args(argv()))
