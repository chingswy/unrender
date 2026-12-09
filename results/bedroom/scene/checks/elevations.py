"""Render the four published furniture elevations with their measured display margins."""
import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scene import build
from unrender.pipeline import common
from unrender.review.inspect.views import render_views

ASSEMBLIES = ('bed', 'cabinet', 'lounge', 'office', 'desk', 'rack')


def elevations(entity, out, samples, long_edge):
    names = [f'{entity}_{side}' for side in ('front', 'back', 'left', 'right')]
    scene, specs, module = common.build_case(ROOT, names[0], samples=samples, upto='dirt', module=build)
    for name in names:
        spec = specs[name]
        w, h = spec['resolution']
        if name in ('bed_front', 'bed_back'):
            padded = w + 2*round(.075*w)
            spec['ortho_scale'] *= padded/w
            w = padded
        spec['resolution'] = [round(size*long_edge/max(w,h)) for size in (w,h)]
        # The first camera already exists in the shared build.
        if name == names[0]:
            scene.camera.data.ortho_scale = spec['ortho_scale']
    render_views(scene, specs, names, out, scale='native', module=module)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('entity', choices=ASSEMBLIES)
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--samples', type=int, default=24)
    p.add_argument('--long-edge', type=int, default=1000)
    a = p.parse_args(common.argv())
    elevations(a.entity, a.out, a.samples, a.long_edge)
