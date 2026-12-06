"""Render a window specified in native top-left pixels. Use --scale native for 1:1 pixels."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from unrender.pipeline.common import argv
from unrender.review.inspect.scene import parser
from unrender.review.inspect.views import run_crop


if __name__ == "__main__":
    p = parser(__doc__)
    p.add_argument('--box', type=int, nargs=4, required=True, metavar=('LEFT', 'TOP', 'RIGHT', 'BOTTOM'))
    run_crop(p.parse_args(argv()))
