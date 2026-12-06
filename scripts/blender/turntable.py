"""Orbit a code-built subject and write RGB, normal and authored-edge passes."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from unrender.pipeline.common import argv
from unrender.review.inspect.scene import parser
from unrender.shots.turntable import run


if __name__ == "__main__":
    p = parser(__doc__, embedded=Path(sys.argv[0]).name == 'turntable.py')
    p.add_argument('--collection', nargs='+', metavar='NAME', help='isolate a named assembly')
    p.add_argument('--frames', type=int, default=72)
    p.add_argument('--fps', type=int, default=24)
    p.add_argument('--res', type=int, default=1000)
    p.add_argument('--engine', choices=('eevee', 'cycles'), default='eevee')
    p.add_argument('--lens', type=float, default=50)
    p.add_argument('--elevation', type=float, help='degrees, default is the registered camera elevation')
    p.add_argument('--passes', default='rgb,normal,wire')
    p.add_argument('--wire', type=float, default=1, help='line width in pixels')
    run(p.parse_args(argv()))
