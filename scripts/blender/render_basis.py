"""Render dark, combined and individual scene-linear light responses."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from unrender.pipeline.common import argv
from unrender.review.inspect.scene import parser
from unrender.review.inspect.light_basis import run


if __name__ == "__main__":
    p = parser(__doc__)
    run(p.parse_args(argv()))
