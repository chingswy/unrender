"""Render clay, foreground coverage, authored object IDs, camera Z-pass distance (metres), or control edges."""
from contextlib import contextmanager

import bpy
from unrender.pipeline import render
from unrender.shots import wire
from unrender.pipeline.common import from_args
from .scene import meshes, read

PASSES = ('clay', 'mask', 'coverage', 'ids', 'depth', 'wire')


@contextmanager
def opaque_coverage(scene, members):
    """Antialiased 0–1 coverage for opaque geometry, including bevelled curves.

    One shader reads each object's index. Objects sharing a mesh can have different
    labels and keep their original materials. Other surfaces remain occluders.
    """
    layer = scene.view_layers[0]
    saved = (layer.material_override, scene.world, scene.render.film_transparent,
             scene.view_settings.view_transform, scene.view_settings.look,
             scene.view_settings.exposure, scene.view_settings.gamma, scene.view_settings.use_curve_mapping,
             scene.render.use_compositing, scene.cycles.use_denoising, scene.render.dither_intensity)
    indices = {obj: obj.pass_index for obj in scene.objects}
    background = bpy.data.worlds.new('Coverage background')
    background.use_nodes = True
    background.node_tree.nodes['Background'].inputs['Strength'].default_value = 0
    mask = bpy.data.materials.new('Opaque coverage override')
    mask.use_nodes = True
    tree = mask.node_tree
    emission = tree.nodes.new('ShaderNodeEmission')
    info = tree.nodes.new('ShaderNodeObjectInfo')
    tree.links.new(info.outputs['Object Index'], emission.inputs['Color'])
    tree.links.new(emission.outputs[0], tree.nodes['Material Output'].inputs['Surface'])
    try:
        for obj in indices:
            obj.pass_index = int(obj in members)
        layer.material_override, scene.world = mask, background
        scene.render.film_transparent = scene.render.use_compositing = False
        scene.view_settings.view_transform, scene.view_settings.look = 'Raw', 'None'
        scene.view_settings.exposure, scene.view_settings.gamma = 0, 1
        scene.view_settings.use_curve_mapping = scene.cycles.use_denoising = False
        scene.render.dither_intensity = 0
        yield
    finally:
        (layer.material_override, scene.world, scene.render.film_transparent,
         scene.view_settings.view_transform, scene.view_settings.look,
         scene.view_settings.exposure, scene.view_settings.gamma, scene.view_settings.use_curve_mapping,
         scene.render.use_compositing, scene.cycles.use_denoising, scene.render.dither_intensity) = saved
        for obj, index in indices.items():
            obj.pass_index = index
        bpy.data.materials.remove(mask)
        bpy.data.worlds.remove(background)



@contextmanager
def override(scene, kind, collection=None, ids=None):
    if kind == 'rgb':
        yield
        return
    if kind == 'coverage':
        with opaque_coverage(scene, render.visible_objects(scene, collection)):
            yield
        return
    if kind not in PASSES:
        raise ValueError(f'Unknown pass: {kind}')
    layer = scene.view_layers[0]
    view = scene.view_settings
    original = (scene.compositing_node_group, layer.material_override, layer.use_pass_object_index,
                layer.use_pass_z, scene.render.film_transparent, scene.render.use_freestyle,
                layer.use_freestyle, view.view_transform, view.look, view.exposure, view.gamma,
                view.use_curve_mapping, scene.render.dither_intensity, scene.render.use_compositing)
    labels = {}
    tree = cages = strokes = clay = None
    try:
        scene.compositing_node_group = None
        scene.render.use_compositing = True
        scene.render.use_freestyle = False
        if kind in ('clay', 'wire'):
            clay = bpy.data.materials.new('Inspection clay')
            render.clay(scene, material=clay)
            if kind == 'wire':
                cages, strokes = wire.configure(scene, mark_all=True)
                tree = scene.compositing_node_group
        else:
            tree = bpy.data.node_groups.new('Inspection pass', 'CompositorNodeTree')
            scene.compositing_node_group = tree
            tree.interface.new_socket(name='Image', in_out='OUTPUT', socket_type='NodeSocketColor')
            source = tree.nodes.new('CompositorNodeRLayers')
            source.layer = layer.name
            if kind == 'mask' and collection is None:
                scene.render.film_transparent = True
                socket = source.outputs['Alpha']
            elif kind == 'depth':
                layer.use_pass_z = True
                socket = source.outputs['Depth']
            else:
                if ids is not None:
                    assigned = {}
                    for name, index in ids.items():
                        if type(index) is not int or not 1 <= index <= 32767:
                            raise ValueError('Collection IDs must be integers from 1 through 32767')
                        for obj in meshes(scene, name):
                            if obj in assigned and assigned[obj] != index:
                                raise ValueError(f'Conflicting collection IDs for {obj.name}')
                            assigned[obj] = index
                    for obj in scene.objects:
                        labels[obj] = obj.pass_index
                        obj.pass_index = assigned.get(obj, 0)
                layer.use_pass_object_index = True
                socket = source.outputs['Object Index']
                if kind == 'mask':
                    members = set(meshes(scene, collection))
                    for obj in scene.objects:
                        labels[obj] = obj.pass_index
                        obj.pass_index = int(obj in members)
            tree.links.new(socket, tree.nodes.new('NodeGroupOutput').inputs['Image'])
            view.view_transform, view.look, view.exposure, view.gamma = 'Raw', 'None', 0, 1
            view.use_curve_mapping = False
            scene.render.dither_intensity = 0
        yield
    finally:
        (scene.compositing_node_group, layer.material_override, layer.use_pass_object_index,
         layer.use_pass_z, scene.render.film_transparent, scene.render.use_freestyle,
         layer.use_freestyle, view.view_transform, view.look, view.exposure, view.gamma,
         view.use_curve_mapping, scene.render.dither_intensity, scene.render.use_compositing) = original
        for obj, index in labels.items():
            obj.pass_index = index
        if strokes is not None:
            scene.view_layers.remove(strokes)
            for obj in list(cages.objects):
                mesh = obj.data
                bpy.data.objects.remove(obj, do_unlink=True)
                bpy.data.meshes.remove(mesh)
            bpy.data.collections.remove(cages)
        if tree is not None:
            bpy.data.node_groups.remove(tree)
        if clay is not None:
            bpy.data.materials.remove(clay)


def render_pass(scene, path, kind, collection=None, ids=None):
    if (collection and kind not in ('mask', 'coverage')) or (ids is not None and kind != 'ids'):
        raise ValueError('Use collections with mask or coverage, or collection IDs with ids')
    if kind in ('ids', 'depth') and path.suffix.lower() != '.exr':
        raise ValueError(f'{kind} requires a scene-linear .exr output')
    with override(scene, kind, collection, ids):
        return render.still(scene, path)


def run(a):
    scene, _, _ = from_args(a)
    return render_pass(scene, a.out, a.kind, a.collection, read(a.labels) if a.labels else None)
