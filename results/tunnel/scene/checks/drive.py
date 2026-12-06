"""Check the actual keyed camera poses against the static tunnel and its surveyed fittings."""
import argparse
import json
from pathlib import Path
import sys

import bpy
import numpy as np

CASE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(next(p for p in CASE.parents if (p/'unrender').is_dir())))

from unrender.pipeline import common
from unrender.review.inspect.scene import meshes, write
from unrender.review.inspect.walk_clearance import walk_clearance


def check():
    scene, specs, module = common.build_case(CASE, 'photo', samples=1)
    module.setup_drive(scene)
    poses = []
    for frame in range(scene.frame_start, scene.frame_end+1):
        scene.frame_set(frame)
        poses.append(scene.camera.matrix_world.copy())
    fit = json.loads((CASE/'scene/data/windshield-fit.json').read_text())
    step = fit['speed_m_s']/scene.render.fps
    expected = np.array(specs['photo']['camera_to_world'])
    for i, pose in enumerate(poses):
        m = expected.copy()
        m[1, 3] += i*step
        np.testing.assert_allclose(np.asarray(pose), m, rtol=0, atol=.00001)
    pane = scene.objects['Windshield | interior pane']
    headlamps = [o for o in scene.objects if o.name.startswith('Camera vehicle / low beam')]
    assert len(poses) == 72 and scene.render.fps == 24
    assert len(headlamps) == 4 and all(o.parent == scene.camera.parent for o in headlamps)
    assert pane.parent == scene.camera
    assert abs(scene.render.motion_blur_shutter/scene.render.fps-fit['exposure_s']) < 1e-7
    assert scene.render.motion_blur_position == 'CENTER'
    static = [obj for obj in meshes(scene) if obj != pane]
    stats = walk_clearance(static, meshes(scene, 'tunnel'), poses, scene.camera.data.view_frame(scene=scene),
                           bpy.context.evaluated_depsgraph_get(), grid=(9, 7), max_m=3500)
    assert stats['continuous_lower_bound_m'] > 0
    return stats


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    write(parser.parse_args(common.argv()).out, check())
