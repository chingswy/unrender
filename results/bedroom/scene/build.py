"""Build the measured room, or a registered furniture elevation, from an empty scene."""
from contextlib import contextmanager, nullcontext
from importlib import import_module
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scene.paths import SHARED_ROOT
sys.path.insert(1, str(SHARED_ROOT))

import bpy
from scene import lights, materials, phone_lens
from unrender.structures.assembly import Parts
from scene.blocks import PASS_IDS, PLACEMENT
from scene.shots import envelope_cutaway, walk_in
from unrender.camera import intrinsics as camera
from unrender.pipeline import render
from unrender.pipeline import indoor
from unrender.review.inspect import light_basis, passes

CAMERAS = camera.load(ROOT / 'scene/cameras.json')
# The shared runner builds one Blender scene per process. Reset these on every build.
groups = {}
sources = {}
duvet_crinkle = True
relight = False


def _scope(entity):
    return {entity, 'picture'} if entity == 'envelope' else {entity}


def _lighting(scene, entity, orbit=False):
    """Fit the room sources or the camera-relative studio rig to the visible assembly."""
    global sources
    for obj in list(scene.objects):
        if obj.type == 'LIGHT' and obj.get('bedroom_rig'):
            data = obj.data
            bpy.data.objects.remove(obj, do_unlink=True)
            bpy.data.lights.remove(data)
    for name, group in groups.items():
        group.collection.hide_render = bool(entity and name not in _scope(entity))
        if name == 'desk':
            for obj in group.objects:
                if obj.get('desktop_item'):
                    obj.hide_render = entity == 'desk' and not orbit

    scene.render.film_transparent = bool(entity)
    background = scene.world.node_tree.nodes['Background']
    background.inputs[0].default_value = (.7, .7, .7, 1)
    background.inputs[1].default_value = .65
    layer = scene['bedroom_layer']
    if layer in ('wire', 'clay', 'base'):
        lights.neutral(scene, entity)
        sources = {}
    else:
        visible = {name: g for name, g in groups.items() if not g.collection.hide_render}
        sources = lights.setup(scene, visible, entity, relight)
        lights.set_powers(scene, sources)
    for obj in scene.objects:
        if obj.type == 'LIGHT':
            obj['bedroom_rig'] = True
    scene['bedroom_phone'] = not entity and layer == 'camera'
    if scene['bedroom_phone']:
        phone_lens.configure(scene.camera, CAMERAS[scene.camera.name])
    bpy.context.view_layer.update()


def build(scene, *, upto=None):
    global groups
    spec = CAMERAS[scene.camera.name]
    entity = spec.get('entity')
    layer = upto or ('dirt' if entity else 'camera')
    scene['bedroom_layer'] = layer
    scene['bedroom_camera'] = spec['name']
    scene['bedroom_raster'] = (scene.render.resolution_x, scene.render.resolution_y,
                               scene.render.resolution_percentage)
    groups = {}
    for name in PLACEMENT:
        if entity and name not in _scope(entity):
            continue
        x, y, yaw = PLACEMENT[name]
        group = groups[name] = Parts(name, location=(x, y, 0), yaw_degrees=yaw,
                                     pass_index=PASS_IDS[name], parent_collection=scene.collection)
        import_module('scene.entities.' + name).build(group)
    bpy.context.view_layer.update()
    scene.cycles.use_denoising = scene.cycles.samples >= 3
    scene.cycles.max_bounces = 3 if layer in ('wire', 'clay', 'base') else 8
    scene.world = bpy.data.worlds.new('Neutral studio')
    if layer in ('wire', 'clay'):
        render.clay(scene, .53)
    else:
        materials.apply(groups, duvet_crinkle=duvet_crinkle, layer=layer)
        if layer == 'base':
            scene.view_settings.view_transform = 'Standard'
    _lighting(scene, entity)


def light_sources(scene):
    return sources or light_basis.light_sources(scene)


@contextmanager
def view(scene, spec):
    """Batch elevations use their own isolation, lens and camera-relative lights."""
    initial = CAMERAS[scene['bedroom_camera']]
    if spec['name'] == initial['name']:
        yield
        return
    entity = spec.get('entity')
    needed = _scope(entity) if entity else set(PLACEMENT)
    if not needed.issubset(groups):
        raise ValueError('Start a mixed-assembly batch with the photo camera to build the full room')
    try:
        _lighting(scene, entity)
        yield
    finally:
        scene.camera = scene.objects[initial['name']]
        (scene.render.resolution_x, scene.render.resolution_y,
         scene.render.resolution_percentage) = scene['bedroom_raster']
        _lighting(scene, initial.get('entity'))


def render_still(scene, out):
    out = Path(out).resolve()
    if scene['bedroom_layer'] == 'wire':
        with passes.override(scene, 'wire'):
            render.clay(scene, .53, material=scene.view_layers[0].material_override)
            return render.still(scene, out)
    if scene['bedroom_phone'] or out.suffix.lower() == '.exr':
        if out.suffix.lower() not in ('.png', '.exr'):
            raise ValueError('A still requires a PNG or EXR destination')
        view = scene.view_settings
        exposure, mapping = view.exposure, view.use_curve_mapping
        try:
            view.exposure, view.use_curve_mapping = 0, False
            raw = render.still(scene, out.with_suffix('.exr'))
        finally:
            view.exposure, view.use_curve_mapping = exposure, mapping
        if raw != out:
            phone_lens.develop(raw, out)
        return out
    return render.still(scene, out)


@contextmanager
def cutaway(scene, collection, resolution):
    """Select the studio rig and camera heading before the shared orbit fits its bounds."""
    if not isinstance(collection, str):
        yield
        return
    if collection not in groups:
        raise ValueError(f'Assembly {collection!r} is absent from this build')
    cam = scene.camera
    name = collection + '_front'
    if name in CAMERAS and cam.name != name:
        scene.camera = scene.objects.get(name) or camera.add(CAMERAS[name], scene.collection)
    envelope = collection == 'envelope'
    hidden = []
    try:
        if envelope:
            for name in envelope_cutaway.OPEN:
                obj = scene.objects[name]
                hidden.append((obj, obj.hide_render))
                obj.hide_render = True
        bpy.context.view_layer.update()
        _lighting(scene, collection, orbit=True)
        scene.render.use_persistent_data = True
        with envelope_cutaway.orbit(scene, resolution) if envelope else nullcontext():
            yield {'elevation': envelope_cutaway.ELEVATION if envelope else 12,
                   'collections': _scope(collection)}
    finally:
        for obj, old in hidden:
            obj.hide_render = old
        scene.camera = cam


setup_walk = walk_in.setup_walk
render_walk = walk_in.render_walk


def indoor_arguments(parser):
    parser.add_argument('--flat-duvet', action='store_true')
    parser.add_argument('--relight', action='store_true')


def indoor_defaults(args):
    global duvet_crinkle, relight
    duvet_crinkle, relight = not args.flat_duvet, args.relight
    if args.camera == 'walk' and not args.turntable:
        args.walk, args.camera = True, 'photo'
    front = f'{args.turntable}_front'
    return indoor.Defaults(camera=front if front in CAMERAS else 'photo', samples=8,
                           panel_size=1000, wire=.8*(args.res or 1000)/700,
                           upto='dirt' if args.turntable else None)


if __name__ == '__main__':
    indoor.main()
