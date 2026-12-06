"""Drive the phone and windshield along the first 24.42 m of surveyed pavement."""
import json
from pathlib import Path
from contextlib import contextmanager
from tempfile import TemporaryDirectory

import bpy
from unrender.pipeline.outdoor import constant_travel

from entities import windshield
from entities.mesh import START, END
from delivery import depth_output, post
from . import film

FRAME_COUNT = 72
SIZE = (1008, 756)


def setup(scene):
    if scene.camera.name != 'photo' or not scene['phone_exposure']:
        raise ValueError('The drive needs the registered phone and windshield')
    fit = json.loads((windshield.DATA/'windshield-fit.json').read_text())
    speed = fit['speed_m_s']
    if scene.frame_end - scene.frame_start + 1 != FRAME_COUNT:
        rig = scene.camera.parent
        rig.animation_data_clear()
        rig.location.y = 0
        constant_travel(scene, rig, speed, FRAME_COUNT, first=windshield.PHOTO_FRAME)
    distance = (FRAME_COUNT-1)*speed / scene.render.fps
    half_shutter = .5*speed*fit['exposure_s']
    if not START < -half_shutter < distance + half_shutter < END:
        raise ValueError('Drive exceeds the modeled pavement')
    # The linked wall-bounce sources and moving unlinked headlights must add linearly.
    scene.cycles.use_light_tree = False
    scene.render.resolution_x, scene.render.resolution_y = SIZE
    scene.render.resolution_percentage = 100
    scene.view_layers[0].use_pass_z = True


GUARD = 96


@contextmanager
def exposure_setup(scene, frames, scratch, coefficients=None):
    """Keep the original focal length and pixel pitch when exposing outside the sensor."""
    r = scene.render
    c = scene.cycles
    camera = scene.camera.data
    width, height, percent, sensor = r.resolution_x, r.resolution_y, r.resolution_percentage, camera.sensor_width
    old_filter, old_threshold = c.filter_width, c.adaptive_threshold
    values = coefficients if coefficients is not None else film.sample_path(scene, frames, scratch)
    c.filter_width, c.adaptive_threshold = 1.5, .005
    apply_light, restore_film = film.use_probe(scene, restore=True)
    # Keep an integral, symmetric border also when rendering an individual scaled frame.
    w, h = width*percent//100, height*percent//100
    border = max(1, round(GUARD*percent/100))
    try:
        camera.sensor_width = sensor*(w+2*border)/w
        r.resolution_x, r.resolution_y, r.resolution_percentage = w+2*border, h+2*border, 100
        def pose(frame):
            scene.frame_set(frame)
            apply_light(values[frame])
        yield pose, border
    finally:
        r.resolution_x, r.resolution_y, r.resolution_percentage = width, height, percent
        camera.sensor_width = sensor
        c.filter_width, c.adaptive_threshold = old_filter, old_threshold
        restore_film()


def render_frames(scene, frames, folder, scratch, coefficients=None):
    """Develop each same-exposure RGB/Z pair, then discard the two transient passes."""
    scene.render.use_persistent_data = True
    folder.mkdir(parents=True, exist_ok=True)
    with exposure_setup(scene, frames, scratch, coefficients) as (pose, guard):
        fmt = scene.render.image_settings
        fmt.file_format, fmt.color_mode, fmt.color_depth, fmt.exr_codec = 'OPEN_EXR', 'RGB', '16', 'ZIP'
        original_tree = scene.compositing_node_group
        node = depth_output(scene, scratch/'depth.exr')
        try:
            for frame in frames:
                pose(frame)
                scene.render.filepath = str(scratch/'linear.exr')
                bpy.ops.render.render(write_still=True)
                i = frame-scene.frame_start+1
                png = folder/f'{i:04d}.png'
                pending = png.with_suffix('.partial.png')
                post(scratch/'linear.exr', pending, '--depth', scratch/'depth.exr', '--guard', guard)
                pending.replace(png)
                (scratch/'linear.exr').unlink()
                (scratch/'depth.exr').unlink()
        finally:
            if original_tree is None:
                bpy.data.node_groups.remove(scene.compositing_node_group)
            else:
                original_tree.nodes.remove(node)


def render(scene, out):
    out = Path(out).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    frames = range(scene.frame_start, scene.frame_end+1)
    with TemporaryDirectory(dir=out.parent) as tmp:
        scratch = Path(tmp)
        folder = scratch/'frames'
        render_frames(scene, frames, folder, scratch)
        post(folder,out,'--encode-only',len(frames),'--fps',scene.render.fps)
    write_manifest(scene,out.parent,frames)


def write_manifest(scene, destination, frames):
    speed = json.loads((windshield.DATA/'windshield-fit.json').read_text())['speed_m_s']
    camera = scene.camera
    manifest = dict(frames=len(frames), fps=scene.render.fps, size=list(SIZE), samples=scene.cycles.samples,
                    light_tree=scene.cycles.use_light_tree, film_probe_samples=4096, film_probe_size=[32,24], adaptive_threshold=.005,
                    filter_width_px=1.5, optical_guard_px=GUARD, denoised=scene.cycles.use_denoising, engine=scene.render.engine, device=scene.cycles.device,
                    speed_m_s=speed, first_y_m=0, final_y_m=camera.matrix_world.translation.y,
                    camera_height_m=camera.matrix_world.translation.z, lens_mm=camera.data.lens,
                    f_stop=camera.data.dof.aperture_fstop, focus_m=camera.data.dof.focus_distance,
                    shutter_s=scene.render.motion_blur_shutter/scene.render.fps,
                    pane_parent=bpy.data.objects['Windshield | interior pane'].parent.name, static_traffic=True)
    (destination/'shot.json').write_text(json.dumps(manifest, indent=2)+'\n')
