"""Check the 192 measured walk poses, including the registered exposure at frame 48."""
import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scene import build
import bpy
from mathutils import Matrix
from scene.shots.walk_in import FRAMES, PHOTO_FRAME, poses
from unrender.pipeline import common
from unrender.review.inspect.scene import meshes, write
from unrender.review.inspect.walk_clearance import walk_clearance


def check(out):
    scene, specs, _ = common.build_case(ROOT, module=build, upto='clay')
    path = list(poses(specs['photo']))
    measured = walk_clearance(meshes(scene), meshes(scene, 'envelope'), path,
                              scene.camera.data.view_frame(scene=scene),
                              bpy.context.evaluated_depsgraph_get(), max_m=12)
    photo = Matrix(specs['photo']['camera_to_world'])
    measured['photo_frame'] = PHOTO_FRAME
    measured['photo_eye_error_m'] = (photo.translation - path[PHOTO_FRAME].translation).length
    measured['photo_axis_error_rad'] = photo.to_quaternion().rotation_difference(
        path[PHOTO_FRAME].to_quaternion()).angle
    write(out, measured)
    if (len(path) != FRAMES or measured['rays_without_enclosure']
            or measured['continuous_lower_bound_m'] < .32
            or max(measured['photo_eye_error_m'], measured['photo_axis_error_rad']) > 1e-5):
        raise ValueError(f'Walk outside the measured room or registered pose. See {out}')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out', type=Path, required=True)
    check(p.parse_args(common.argv()).out)
