"""Build an empty Z-up Blender scene from a case, pixel camera specs and an optional last layer."""
import argparse
import importlib
import sys
from pathlib import Path

import bpy
from unrender.camera import intrinsics as camera
from unrender.pipeline import render

LAYERS = ('wire', 'clay', 'base', 'light', 'gloss', 'dirt', 'camera')


def argv():
    return sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []


def parser(description=None):
    p = argparse.ArgumentParser(description=description)
    p.add_argument('--camera', default='photo')
    p.add_argument('--out', required=True, type=Path)
    p.add_argument('--samples', type=int, default=16)
    p.add_argument('--scale', help='percentage between working and native size; '
                                   'default caps the short edge at 1000 px. Use native for 1:1')
    p.add_argument('--upto', choices=LAYERS, help='last layer built by the case')
    return p


def case_module(root):
    root = Path(root).resolve()
    path = root / 'scene' / 'build.py'
    if not path.is_file():
        raise FileNotFoundError(path)
    sys.path.insert(0, str(root))
    module = importlib.import_module('scene.build')
    if Path(module.__file__).resolve() != path:
        raise ValueError(f'Another case already owns the scene package. Start Blender at {root}.')
    return module


def select_camera(scene, specs, name, scale):
    if name not in specs:
        raise ValueError(f'Unknown camera {name!r}. Available: {", ".join(specs)}')
    spec = specs[name]
    obj = scene.objects.get(name)
    if obj is None:
        obj = camera.add(spec, scene.collection)
    if obj.type != 'CAMERA':
        raise ValueError(f'Camera name {name!r} is also used by a scene object')
    size = camera.render_size(spec['resolution'], scale)
    camera.use(scene, obj, dict(spec, resolution=size), scale=100)
    scene.render.use_border = scene.render.use_crop_to_border = False
    bpy.context.view_layer.update()
    return obj


def build_case(root, name='photo', *, samples=16, scale=None, upto=None, module=None):
    """Return (scene, named specs, case module). A case may accept build(scene, *, upto)."""
    if samples < 1:
        raise ValueError('Samples must be positive')
    if upto is not None and upto not in LAYERS:
        raise ValueError(f'Unknown layer {upto}')
    module = module or case_module(root)
    specs = camera.load(Path(root) / 'scene' / 'cameras.json')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    render.cycles(scene, samples)
    select_camera(scene, specs, name, scale)
    if upto is None:
        module.build(scene)
    else:
        module.build(scene, upto=upto)
    bpy.context.view_layer.update()
    return scene, specs, module


def from_args(a):
    return build_case(a.case, a.camera, samples=a.samples, scale=a.scale, upto=a.upto)


def entry(module, args):
    """Used by a case entry point after it parses its scene-type options."""
    root = Path(module.__file__).resolve().parents[1]
    scene, _, _ = build_case(root, args.camera, samples=args.samples, scale=args.scale,
                             upto=args.upto, module=module)
    return scene


def still(module, scene, out):
    # A camera-layer case can develop its own sensor EXR here.
    return getattr(module, 'render_still', render.still)(scene, out)


def linear_keys(obj):
    action = obj.animation_data.action
    slot = obj.animation_data.action_slot
    for layer in action.layers:
        for strip in layer.strips:
            bag = strip.channelbag(slot)
            if bag:
                for curve in bag.fcurves:
                    for key in curve.keyframe_points:
                        key.interpolation = 'LINEAR'
