"""Render a list of registered cameras with one case build."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from unrender.pipeline.common import argv
from unrender.review.inspect.scene import parser
from unrender.review.inspect.views import run_views


if __name__ == "__main__":
    p = parser(__doc__)
    p.add_argument('--views', type=Path, help='JSON array of camera names or view records')
    p.add_argument('--names', nargs='+', help='camera names, or names to select from --views')
    run_views(p.parse_args(argv()))
