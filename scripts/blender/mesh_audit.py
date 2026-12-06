"""Audit authored and evaluated meshes."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from unrender.pipeline.common import argv
from unrender.review.inspect.scene import parser
from unrender.review.inspect.mesh_audit import run


if __name__ == "__main__":
    p = parser(__doc__)
    p.add_argument('--collection')
    p.add_argument('--objects', nargs='+')
    p.add_argument('--intersections', action='store_true')
    run(p.parse_args(argv()))
