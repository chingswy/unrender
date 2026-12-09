"""Visible furniture at the photo camera, with the room and picture as occluders."""
import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scene import build
from unrender.pipeline import common
from unrender.review.inspect.passes import render_pass


def furniture_mask(out, scale):
    scene, _, _ = common.build_case(ROOT, 'photo', samples=1, scale=scale, upto='clay', module=build)
    furniture = [g.collection.name for g in build.groups.values() if g.index > 2]
    render_pass(scene, out, 'mask', collection=furniture)



if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--scale')
    a = p.parse_args(common.argv())
    furniture_mask(a.out, a.scale)
