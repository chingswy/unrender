"""Measure both moving cameras against the evaluated bridge, traffic and fixtures."""
from pathlib import Path
import sys

CASE = Path(__file__).resolve().parents[2]
SHARED = next(p for p in (CASE, *CASE.parents) if (p/'unrender').is_dir())
sys.path[:0] = [str(CASE), str(SHARED)]

import bpy
from scene.shots import drive, summit
from unrender.pipeline.common import argv, build_case
from unrender.review.inspect.scene import write
from unrender.review.inspect.walk_clearance import rigid_path_clearance
from unrender.pipeline.render import visible_objects


def measure(kind):
    scene, _, _ = build_case(CASE, 'photo', samples=1, upto='dirt')
    if kind == 'drive':
        drive.setup(scene, frames=20 * drive.FPS)
    else:
        summit.setup(scene)
    subjects = sorted((o for o in visible_objects(scene) if o.type in {'MESH', 'CURVE'}),
                      key=lambda ob: ob.name)
    traffic = set(bpy.data.collections['Traffic'].all_objects)
    # Centre translation <=13.4 m/s. Tyre spin adds <=13.4 m/s, the brief
    # truck yaw adds <0.4 m/s at its extremities, and grade adds <0.1 m/s.
    bounds = {o: 30. if kind == 'drive' and o in traffic else 0. for o in subjects}
    result = rigid_path_clearance(scene, subjects, speed_limits=bounds, closed=(kind == 'summit'))
    if result['continuous_lower_bound_m'] <= 0:
        raise ValueError(f'{kind} has no positive between-frame clearance bound')
    return result


if __name__ == '__main__':
    output, = argv()
    write(output, {shot: measure(shot) for shot in ('drive', 'summit')})
