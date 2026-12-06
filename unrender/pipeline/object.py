"""Object-stage entry point and studio supports. Positions and sizes are in world metres, powers in W."""
import sys

import bpy
from mathutils import Vector
from . import common


def studio_ground(scene, size, z=0, material=None):
    half = size/2
    data = bpy.data.meshes.new('Studio ground')
    data.from_pydata([(-half, -half, 0), (half, -half, 0), (half, half, 0), (-half, half, 0)],
                     [], [(0, 1, 2, 3)])
    data.update()
    floor = bpy.data.objects.new('Studio ground', data)
    scene.collection.objects.link(floor)
    floor.location.z = z
    if material:
        floor.data.materials.append(material)
    return floor


def area_light(scene, name, location, target, watts, size, color=(1, 1, 1)):
    data = bpy.data.lights.new(name, 'AREA')
    data.energy, data.color = watts, color
    if isinstance(size, (int, float)):
        data.shape, data.size = 'DISK', size
    else:
        data.shape = 'RECTANGLE'
        data.size, data.size_y = size
    obj = bpy.data.objects.new(name, data)
    scene.collection.objects.link(obj)
    obj.location = location
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat('-Z', 'Y').to_euler()
    return obj


def main(module=None):
    module = module or sys.modules['__main__']
    p = common.parser(__doc__)
    p.add_argument('--turntable', metavar='COLLECTION', help='write orbit passes to a directory or deliver a combined .mp4')
    p.add_argument('--frames', type=int, help='number of orbit frames (default 72)')
    a = p.parse_args(common.argv())
    if a.frames is not None and not a.turntable:
        p.error('--frames requires --turntable')
    scene = common.entry(module, a)
    if a.turntable:
        from unrender.shots.turntable import orbit_output
        return orbit_output(scene, a.out, a.turntable, module, samples=a.samples,
                            frames=72 if a.frames is None else a.frames)
    return common.still(module, scene, a.out)
