"""Register the phone lens and develop linear Cycles exposures in the case Python."""
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import bpy
from unrender.pipeline import render

SCENE = Path(__file__).resolve().parent



def setup(scene):
    # Keep the registered field of view while expressing the lens in physical mm.
    lens = scene.camera.data
    sensor_width = lens.sensor_width * 5.96 / lens.lens
    lens.lens = 5.96
    lens.sensor_width = sensor_width
    lens.dof.focus_distance = 1.23
    lens.dof.aperture_fstop = 1.6
    # The surveyed shore already carries the phone's focus falloff.
    lens.dof.use_dof = False
    scene.render.use_motion_blur = False
    scene['develop_phone'] = True


def post(source, out, *options):
    subprocess.run([os.environ['PYTHON'], str(SCENE / 'post.py'),
                    str(source), str(out), *map(str, options)], check=True)


def linear_exposure(scene, path):
    path = Path(path).resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    render.output(scene, path, linear=True)
    settings = scene.render.image_settings
    settings.color_depth, settings.exr_codec = '16', 'ZIP'
    bpy.ops.render.render(write_still=True, scene=scene.name)
    return path


def still(scene, out):
    if not scene.get('develop_phone'):
        return render.still(scene, out)
    out = Path(out).resolve()
    if out.suffix.lower() == '.exr':
        return linear_exposure(scene, out)
    if out.suffix.lower() not in ('.png', '.jpg'):
        raise ValueError('A phone still requires a PNG, JPEG or EXR path')
    out.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=out.parent) as work:
        raw = linear_exposure(scene, Path(work) / 'linear.exr')
        post(raw, out, '--frame', scene.frame_current - scene.frame_start)
    return out


def video(scene, out):
    if not scene.get('develop_phone'):
        return render.animation(scene, out)
    out = Path(out).resolve()
    if out.suffix.lower() != '.mp4':
        raise ValueError('A phone shot requires an MP4 path')
    frame, subframe = scene.frame_current, scene.frame_subframe
    previous_path = scene.render.filepath
    out.parent.mkdir(parents=True, exist_ok=True)
    try:
        with TemporaryDirectory(dir=out.parent) as work:
            folder = Path(work)
            for i, f in enumerate(range(scene.frame_start, scene.frame_end + 1)):
                scene.frame_set(f)
                still(scene, folder / f'{i:06d}.png')
            post(folder, out, '--encode-frames', scene.frame_end - scene.frame_start + 1,
                 '--fps', scene.render.fps / scene.render.fps_base)
    finally:
        scene.frame_set(frame, subframe=subframe)
        scene.render.filepath = previous_path
    return out


def studio_capture(scene, _depsgraph=None):
    """Save Render Result as linear RGBA before the stock turntable encodes its RGB pass."""
    png = Path(scene.render.filepath)
    settings = scene.render.image_settings
    saved = settings.file_format, settings.color_mode, settings.color_depth
    try:
        raw = png.with_suffix('.exr')
        settings.file_format, settings.color_mode, settings.color_depth = 'OPEN_EXR', 'RGBA', '16'
        bpy.data.images['Render Result'].save_render(str(raw), scene=scene)
    finally:
        settings.file_format, settings.color_mode, settings.color_depth = saved


def studio_still(scene, out):
    out = Path(out).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=out.parent) as work:
        raw = render.still(scene, Path(work)/'studio.exr')
        post(raw, out, '--studio-ev', scene.view_settings.exposure)
    return out
