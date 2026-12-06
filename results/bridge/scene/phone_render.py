"""Render scene-linear phone exposures and dispatch the external development environment."""
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import bpy
from unrender.pipeline import render
from scene import phone
from scene.shots import drive


def post(source, out, *options):
    subprocess.run([os.environ['PYTHON'], str(Path(__file__).with_name('post.py')),
                    str(source), str(out), *map(str, options)], check=True)


def linear_exposure(scene, path):
    path = Path(path).resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    render.output(scene, path, linear=True)
    settings = scene.render.image_settings
    settings.color_depth, settings.exr_codec = '16', 'ZIP'
    bpy.ops.render.render(write_still=True, scene=scene.name)
    return path


def still(scene, out, *, crop=None):
    out = Path(out).resolve()
    if not scene.get('drive_exposure'):
        drive.setup(scene)
        scene.render.motion_blur_shutter = phone.STILL_SECONDS * scene.render.fps
    if out.suffix.lower() == '.exr':
        return linear_exposure(scene, out)
    if out.suffix.lower() != '.png':
        raise ValueError('A phone still requires PNG or EXR output')
    scratch = Path(out).resolve().parent
    scratch.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=scratch) as work:
        raw = linear_exposure(scene, Path(work)/'linear.exr')
        window = ['--crop', *crop] if crop is not None else []
        post(raw, out, '--frame', scene.frame_current - scene.frame_start, *window)
    return out


def drive_video(scene, out):
    if not scene.get('phone_exposure'):
        return render.animation(scene, out)
    scratch = Path(out).resolve().parent
    scratch.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=scratch) as work:
        folder = Path(work)
        for index, frame in enumerate(range(scene.frame_start, scene.frame_end+1)):
            scene.frame_set(frame)
            still(scene, folder/f'{index:06d}.png')
        post(folder, out, '--encode-frames', scene.frame_end-scene.frame_start+1,
             '--fps', scene.render.fps / scene.render.fps_base)
    return out
