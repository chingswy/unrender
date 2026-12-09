"""Configure a Blender scene for seeded Cycles sampling and PNG or scene-linear EXR output."""
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import bpy


def visible_objects(scene, collection=None):
    """Objects linked through a render-enabled branch of the primary view layer."""
    names = {collection} if isinstance(collection, str) else set(collection or ())
    objects = set()

    def visit(layer, selected):
        if layer.exclude or layer.collection.hide_render:
            return
        selected = selected or layer.collection.name in names
        if selected:
            objects.update(obj for obj in layer.collection.objects if not obj.hide_render)
        for child in layer.children:
            visit(child, selected)

    visit(scene.view_layers[0].layer_collection, collection is None)
    return objects


def gpu(scene):
    """Use the Metal GPU when present, else CPU."""
    prefs = bpy.context.preferences.addons['cycles'].preferences
    scene.cycles.device = 'CPU'
    try:
        prefs.compute_device_type = 'METAL'
        prefs.refresh_devices()
        metal = [d for d in prefs.devices if d.type == 'METAL']
        for d in prefs.devices:
            d.use = d in metal
        if metal:
            scene.cycles.device = 'GPU'
    except (TypeError, RuntimeError):
        pass


def cycles(scene, samples=128, seed=0, denoise=True, view_transform='AgX'):
    """Comparable renders: fixed seed, sample count and view transform."""
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = samples
    scene.cycles.seed = seed
    scene.cycles.use_denoising = denoise
    scene.view_settings.view_transform = view_transform
    gpu(scene)


def independent_frames(scene, *, seed=None):
    """Start a fresh render session for each still and keep the Cycles seed fixed.

    Rebuilding the session avoids stale shaders on Metal when geometry or lights
    change between frames. Omit seed to use the scene's existing sampling pattern.
    """
    scene.render.use_persistent_data = False
    scene.cycles.use_animated_seed = False
    if seed is not None:
        scene.cycles.seed = seed


def guided_oidn(scene, *, quality='HIGH', store_passes=False, enabled=True):
    """Configure OIDN with accurately prefiltered albedo and normal guides."""
    settings = scene.cycles
    settings.use_denoising = enabled
    settings.denoiser = 'OPENIMAGEDENOISE'
    settings.denoising_input_passes = 'RGB_ALBEDO_NORMAL'
    settings.denoising_prefilter = 'ACCURATE'
    settings.denoising_quality = quality
    if store_passes:
        scene.view_layers[0].cycles.denoising_store_passes = True


def output(scene, path, linear=False):
    """PNG for display, or 32-bit scene-linear EXR when camera effects develop it later."""
    settings = scene.render.image_settings
    if linear:
        settings.file_format, settings.color_depth = 'OPEN_EXR', '32'
        settings.color_mode = 'RGB'
    else:
        settings.file_format, settings.color_mode, settings.color_depth = 'PNG', 'RGB', '8'
    scene.render.filepath = str(path)


def clay(scene, grey=0.6, *, material=None):
    """Override every material with a neutral grey for L1/L2 renders."""
    mat = material or bpy.data.materials.get('unrender clay') or bpy.data.materials.new('unrender clay')
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes['Principled BSDF']
    bsdf.inputs['Base Color'].default_value = (grey, grey, grey, 1)
    bsdf.inputs['Roughness'].default_value = 0.6
    scene.view_layers[0].material_override = mat


def still(scene, path):
    """Render the active camera to a PNG or 32-bit linear EXR, preserving film alpha."""
    path = Path(path).resolve()
    if path.suffix.lower() not in ('.png', '.exr'):
        raise ValueError(f'Expected a .png or .exr output: {path}')
    path.parent.mkdir(parents=True, exist_ok=True)
    output(scene, path, linear=path.suffix.lower() == '.exr')
    if scene.render.film_transparent:
        scene.render.image_settings.color_mode = 'RGBA'
    bpy.ops.render.render(write_still=True, scene=scene.name)
    return path


def animation(scene, path):
    """Encode the configured inclusive frame range at the scene fps into H.264 MP4."""
    path = Path(path).resolve()
    if path.suffix.lower() != '.mp4':
        raise ValueError('A camera move requires an .mp4 output')
    path.parent.mkdir(parents=True, exist_ok=True)
    r = scene.render
    width = r.resolution_x * r.resolution_percentage // 100
    height = r.resolution_y * r.resolution_percentage // 100
    # 4:4:4 H.264 also encodes odd dimensions without resampling the camera raster.
    pixel_format = 'yuv444p' if width % 2 or height % 2 else 'yuv420p'
    first, subframe = scene.frame_current, scene.frame_subframe
    previous_path = r.filepath
    try:
        with TemporaryDirectory(dir=path.parent) as stage:
            folder = Path(stage)
            for index, frame in enumerate(range(scene.frame_start, scene.frame_end + 1)):
                scene.frame_set(frame)
                still(scene, folder / f'{index:06d}.png')
            movie = folder / 'motion.mp4'
            subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-framerate', str(r.fps/r.fps_base),
                            '-i', str(folder/'%06d.png'), '-c:v', 'libx264', '-crf', '17',
                            '-pix_fmt', pixel_format, '-movflags', '+faststart', str(movie)], check=True)
            movie.replace(path)
    finally:
        scene.frame_set(first, subframe=subframe)
        r.filepath = previous_path
    return path
