"""Build a closed Z-up room in metres and render a still, camera walk, or cutaway turntable."""
from dataclasses import dataclass
import sys

from . import common
from unrender.pipeline import render
from unrender.geometry.solids import Batch


def closed_room(collection, size, thickness, material):
    """Six separate slabs enclosing the box from (0,0,0) to size, with thickness outside it."""
    x, y, z = size
    t = thickness
    if min(x, y, z, t) <= 0:
        raise ValueError('Room dimensions and wall thickness must be positive')
    batch = Batch()
    for name, limits in [('Floor', (0,x,0,y,-t,0)), ('Ceiling', (0,x,0,y,z,z+t)),
                         ('West', (-t,0,0,y,0,z)), ('East', (x,x+t,0,y,0,z)),
                         ('South', (-t,x+t,-t,0,0,z)), ('North', (-t,x+t,y,y+t,0,z))]:
        batch.box(name, 'surface', *limits)
    return batch.finish(collection, {'surface': material})


def walk_path(scene, poses, fps, first=0):
    """Key camera-to-world matrices at consecutive frames with linear interpolation."""
    camera = scene.camera
    camera.rotation_mode = 'QUATERNION'
    previous = None
    for frame, pose in enumerate(poses, first):
        camera.matrix_world = pose
        rotation = camera.rotation_quaternion.copy()
        if previous is not None:
            rotation.make_compatible(previous)
            camera.rotation_quaternion = rotation
        previous = rotation
        camera.keyframe_insert(data_path='location', frame=frame)
        camera.keyframe_insert(data_path='rotation_quaternion', frame=frame)
    if previous is None:
        raise ValueError('The walk needs at least one pose')
    common.linear_keys(camera)
    scene.render.fps = fps
    scene.frame_start, scene.frame_end = first, frame
    scene.frame_set(first)


@dataclass
class Defaults:
    camera: str = 'photo'
    samples: int = 16
    panel_size: int = 1000
    wire: float = 1.
    upto: str | None = None


def main(module=None):
    """A case may implement indoor_arguments(parser) and indoor_defaults(args)."""
    module = module or sys.modules['__main__']
    p = common.parser(__doc__)
    p.set_defaults(camera=None, samples=None)
    group = p.add_mutually_exclusive_group()
    group.add_argument('--walk', action='store_true')
    group.add_argument('--turntable', metavar='COLLECTION')
    p.add_argument('--frames', type=int, help='number of orbit frames (default 72)')
    p.add_argument('--res', type=int, help='still, walk or square orbit panel width in pixels')
    if hasattr(module, 'indoor_arguments'):
        module.indoor_arguments(p)
    a = p.parse_args(common.argv())
    defaults = module.indoor_defaults(a) if hasattr(module, 'indoor_defaults') else Defaults()
    a.camera = a.camera or defaults.camera
    a.upto = a.upto or defaults.upto
    a.samples = defaults.samples if a.samples is None else a.samples
    if a.frames is not None and not a.turntable:
        p.error('--frames requires --turntable')
    if a.res is not None and a.res < 2:
        p.error('--res requires at least two pixels')
    scene = common.entry(module, a)
    if a.walk:
        module.setup_walk(scene)
    if a.res is not None and not a.turntable:
        r = scene.render
        height = a.res * r.resolution_y / r.resolution_x
        r.resolution_y = 2 * round(height / 2) if a.walk else round(height)
        r.resolution_x, r.resolution_percentage = a.res, 100
    if a.walk:
        return getattr(module, 'render_walk', render.animation)(scene, a.out)
    if a.turntable:
        from unrender.shots.turntable import orbit_output
        return orbit_output(scene, a.out, a.turntable, module, samples=a.samples,
                            frames=72 if a.frames is None else a.frames,
                            res=a.res or defaults.panel_size, wire=defaults.wire)
    return common.still(module, scene, a.out)
