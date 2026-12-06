"""Render one linear EXR per independent light, world or emission control, plus dark and combined references."""
from pathlib import Path
import re

import bpy
from unrender.pipeline import render
from unrender.pipeline.common import from_args
from .scene import write


def light_sources(scene):
    """Return {label: (Light or scalar node socket, nominal power)} as in bedroom lights.setup."""
    sources = {}
    visible = render.visible_objects(scene)
    for obj in scene.objects:
        if obj.type == 'LIGHT' and obj in visible:
            sources[obj.data.name] = (obj.data, obj.data.energy)
    if scene.world and scene.world.use_nodes:
        for node in scene.world.node_tree.nodes:
            if node.type == 'BACKGROUND':
                strength = node.inputs['Strength']
                if not strength.is_linked:
                    sources['World ' + node.name] = (strength, strength.default_value)
    return sources


def render_basis(scene, sources, out):
    """Render at each nominal power. Subtract dark from each basis if uncontrolled emitters contribute."""
    if not sources:
        raise ValueError('No adjustable light sources in scene')
    out = Path(out)
    fields = {key: 'energy' if isinstance(ctrl, bpy.types.Light) else 'default_value'
              for key, (ctrl, _) in sources.items()}
    previous = {k: getattr(ctrl, fields[k]) for k, (ctrl, _) in sources.items()}
    denoise, composite = scene.cycles.use_denoising, scene.render.use_compositing
    manifest = {}
    try:
        scene.cycles.use_denoising = scene.render.use_compositing = False
        render.still(scene, out/'combined.exr')
        for k, (ctrl, _) in sources.items():
            setattr(ctrl, fields[k], 0)
        render.still(scene, out/'dark.exr')
        for i, (key, (ctrl, power)) in enumerate(sources.items()):
            stem = re.sub(r'[^\w.-]+', '_', key)
            filename = f'{i:02d}_{stem}.exr'
            setattr(ctrl, fields[key], power)
            render.still(scene, out/filename)
            manifest[key] = dict(file=filename, nominal_power=power, combined_power=previous[key])
            setattr(ctrl, fields[key], 0)
    finally:
        for key, value in previous.items():
            setattr(sources[key][0], fields[key], value)
        scene.cycles.use_denoising, scene.render.use_compositing = denoise, composite
    return write(out/'basis.json', dict(dark='dark.exr', combined='combined.exr', sources=manifest))


def run(a):
    scene, _, module = from_args(a)
    return render_basis(scene, getattr(module, 'light_sources', light_sources)(scene), a.out)
