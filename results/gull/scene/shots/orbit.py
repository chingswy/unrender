"""A twenty-second, level orbit of the bird from the photographed camera pose."""
import math
from mathutils import Matrix, Vector
from unrender.pipeline.common import linear_keys
from scene.layout import CENTER, ORIGIN

def sampling(scene):
    scene.render.use_persistent_data=True
    if scene.get('develop_phone'):
        # Keep sampling detailed plumage while letting quiet sky finish early.
        scene.cycles.use_adaptive_sampling=True
        scene.cycles.adaptive_min_samples=4
        scene.cycles.adaptive_threshold=.055

def setup(scene):
    sampling(scene)
    camera=scene.camera
    start=camera.matrix_world.copy()
    pivot=Vector(ORIGIN)+Vector((0,0,.155))
    frames=scene.render.fps*20
    scene.frame_start,scene.frame_end=1,frames
    cap=Vector(CENTER)
    def cap_bearing(pose):
        local=pose.inverted()@cap
        return math.atan2(local.x,-local.z)
    start_bearing=cap_bearing(start)
    last=None
    for frame in range(1,frames+2):
        angle=math.tau*(frame-1)/frames
        pose=Matrix.Translation(pivot)@Matrix.Rotation(angle,4,'Z')@Matrix.Translation(-pivot)@start
        # Hold the exact subject-centred circle and lead the lateral framing toward
        # the cap as it swings away from the bird on the return half of the shot.
        lead=.34*(cap_bearing(pose)-start_bearing)
        pose=pose@Matrix.Rotation(-lead,4,'Y')
        camera.location=pose.translation
        euler=pose.to_euler('XYZ',last) if last is not None else pose.to_euler('XYZ')
        camera.rotation_euler=euler
        camera.keyframe_insert(data_path='location',frame=frame)
        camera.keyframe_insert(data_path='rotation_euler',frame=frame)
        last=euler
    linear_keys(camera)
    scene.frame_set(1)


def water_loop(scene):
    """Lock the registered camera for one full, seamless wave period."""
    from scene.lake.demo_common import PERIOD
    sampling(scene)
    scene.frame_start,scene.frame_end=1,PERIOD
    scene.frame_set(1)
