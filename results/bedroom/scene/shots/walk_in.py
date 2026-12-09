"""Eight-second handheld move from the return walls to the standing desk."""
import math
import tempfile
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

from scene import phone_lens
from unrender.camera import intrinsics as camera
from unrender.pipeline import render
from unrender.pipeline import indoor

FRAMES = 192
FPS = 24
PHOTO_FRAME = 48


def poses(spec):
    photo = Matrix(spec['camera_to_world'])
    stations = [(0, Vector((3.64, 3.46, 1.18))),
                (PHOTO_FRAME, photo.translation),
                (112, Vector((2.24, 2.03, 1.32))),
                (160, Vector((1.61, 1.59, 1.41))),
                (FRAMES-1, Vector((1.18, 1.37, 1.43)))]
    # Hermite tangents are velocities per frame, shared at the joins.
    tangents = []
    for i in range(len(stations)):
        a, p = stations[max(0, i-1)]
        b, q = stations[min(len(stations)-1, i+1)]
        tangents.append((q-p)/(b-a))
    segment = 0
    for frame in range(FRAMES):
        if frame > stations[segment+1][0]:
            segment += 1
        a, p = stations[segment]
        b, q = stations[segment+1]
        t = (frame-a)/(b-a)
        eye = p*(2*t**3-3*t**2+1) + q*(3*t**2-2*t**3)
        eye += (b-a)*(t*(1-t)**2*tangents[segment] + (t**3-t**2)*tangents[segment+1])
        phase = 2*math.pi*(frame-PHOTO_FRAME)*1.40/FPS
        sway = .012*math.sin(phase/2)
        eye += Vector((sway*.70, -sway*.71, .010*math.sin(phase)))
        progress = (frame-PHOTO_FRAME)/(FRAMES-1-PHOTO_FRAME)
        yaw = math.radians(28*progress + .18*math.sin(phase/2))
        # Lower the gaze as the desk comes within arm's reach.
        near = max(0., (frame-80)/(FRAMES-1-80))
        desk_tilt = 15*near**2*(3-2*near)
        pitch = math.radians(-11*progress - desk_tilt + .12*math.sin(phase))
        roll = math.radians(.32*math.sin(phase/2))
        pose = (Matrix.Rotation(yaw, 4, 'Z') @ photo.to_quaternion().to_matrix().to_4x4()
                @ Matrix.Rotation(pitch, 4, 'X') @ Matrix.Rotation(roll, 4, 'Z'))
        pose.translation = eye
        yield pose


def setup_walk(scene):
    spec = camera.load(Path(__file__).resolve().parents[1] / 'cameras.json')['photo']
    indoor.walk_path(scene, poses(spec), FPS)
    scene.render.resolution_x, scene.render.resolution_y = 1000, 750
    scene.render.resolution_percentage = 100
    scene.render.use_persistent_data = True
    scene.render.use_motion_blur = scene['bedroom_phone']
    scene.render.motion_blur_shutter = FPS/228


def render_walk(scene, out):
    if not scene['bedroom_phone']:
        return render.animation(scene, out)
    out = Path(out).resolve()
    if out.suffix.lower() != '.mp4':
        raise ValueError('The walk requires an MP4 destination')
    out.parent.mkdir(parents=True, exist_ok=True)
    scene.view_settings.use_curve_mapping = False
    scene.view_settings.exposure = 0
    with tempfile.TemporaryDirectory(dir=out.parent) as staging:
        for frame in range(scene.frame_start, scene.frame_end+1):
            scene.frame_set(frame)
            render.still(scene, Path(staging) / f'{frame:04}.exr')
        phone_lens.develop(staging, out)
    return out
