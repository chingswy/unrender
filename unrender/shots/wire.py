"""Wireframe layer for a scene: authored edges drawn by Freestyle over the full clay render.

Usage inside build.py, after the clay scene is set up with scene.camera:
    sys.path.insert(0, <project root>); from unrender.shots import wire; wire.configure(scene)

Freestyle works in object space: its cost grows with the edges it tests, not with pixels,
so far geometry that collapses into a few pixels (a long corridor, a vanishing point)
can stall it for hours. The stroke layer therefore only keeps faces of at least one
pixel at the render camera. The model and the clay layer are unchanged.
"""
from unrender.pipeline.render import visible_objects

import bmesh
import bpy


def projected_cage(mesh, object_to_camera, focal_px, ortho=False):
    """Keep authored polygons whose area implies a side of at least one output pixel."""
    bm = bmesh.new()
    try:
        bm.from_mesh(mesh)
        # Camera-space area includes the instance's scale, including nonuniform scale.
        # Squaring sqrt(area) * focal_px / distance >= 1 avoids a division at the eye.
        bm.transform(object_to_camera)
        focal_sq = focal_px * focal_px
        discard = [face for face in bm.faces
                   if all(vertex.co.z >= 0 for vertex in face.verts)
                   or face.calc_area() * focal_sq < (1 if ortho else face.calc_center_median().length_squared)]
        if len(discard) == len(bm.faces):
            return None
        bmesh.ops.delete(bm, geom=discard, context='FACES')
        cage = bpy.data.meshes.new(mesh.name + ' / projected cage')
        bm.to_mesh(cage)
        return cage
    finally:
        bm.free()


def configure(scene, *, mark_all=False):
    beauty = scene.view_layers[0]
    graph = bpy.context.evaluated_depsgraph_get()
    visible = visible_objects(scene)
    instances = []
    for item in graph.object_instances:
        obj = item.object.original
        owner = item.parent.original if item.is_instance and item.parent else obj
        if obj.type == 'MESH' and not obj.hide_render and owner in visible:
            instances.append((obj, item.matrix_world.copy()))
    camera = scene.camera
    world_to_camera = camera.matrix_world.inverted()
    width = scene.render.resolution_x * scene.render.resolution_percentage // 100
    ortho = camera.data.type == 'ORTHO'
    focal_px = width / camera.data.ortho_scale if ortho else width * camera.data.lens / camera.data.sensor_width
    cages = bpy.data.collections.new('Pixel-sized authored faces')
    scene.collection.children.link(cages)
    face_count = 0
    for obj, transform in instances:
        cage = projected_cage(obj.data, world_to_camera @ transform, focal_px, ortho)
        if cage is None:
            continue
        if mark_all:
            marks = cage.attributes.get('freestyle_edge') or cage.attributes.new('freestyle_edge', 'BOOLEAN', 'EDGE')
            marks.data.foreach_set('value', [True] * len(cage.edges))
            cage.update()
        proxy = bpy.data.objects.new(obj.name + ' / cage', cage)
        cages.objects.link(proxy)
        proxy.matrix_world = camera.matrix_world
        face_count += len(cage.polygons)
    print(f'Stroke layer: {face_count:,} polygons across {len(cages.objects)} mesh instances', flush=True)

    # Full-scene shading and occlusion stay in the beauty layer. Only the
    # stroke layer uses the smaller mesh set, through the same photo camera.
    beauty.layer_collection.children[cages.name].exclude = True
    beauty.use_freestyle = False
    strokes = scene.view_layers.new('Authored edges')
    strokes.samples = 1
    for child in strokes.layer_collection.children:
        child.exclude = child.collection != cages
    strokes.freestyle_settings.as_render_pass = True
    strokes.freestyle_settings.use_culling = True
    lines = strokes.freestyle_settings.linesets.new('Visible authored edges')
    for kind in ('silhouette', 'border', 'crease', 'ridge_valley', 'suggestive_contour',
                 'material_boundary', 'contour', 'external_contour'):
        setattr(lines, 'select_' + kind, False)
    lines.select_edge_mark = True
    lines.select_by_visibility = True
    lines.visibility = 'VISIBLE'
    lines.linestyle = bpy.data.linestyles.new('Authored cage')
    lines.linestyle.color = (.025, .025, .028)
    lines.linestyle.thickness = 1.1
    scene.render.use_freestyle = True

    tree = bpy.data.node_groups.new('Wire over clay', 'CompositorNodeTree')
    scene.compositing_node_group = tree
    tree.interface.new_socket(name='Image', in_out='OUTPUT', socket_type='NodeSocketColor')
    clay = tree.nodes.new('CompositorNodeRLayers')
    clay.layer = beauty.name
    ink = tree.nodes.new('CompositorNodeRLayers')
    ink.layer = strokes.name
    over = tree.nodes.new('CompositorNodeAlphaOver')
    tree.links.new(clay.outputs['Image'], over.inputs['Background'])
    tree.links.new(ink.outputs['Freestyle'], over.inputs['Foreground'])
    tree.links.new(over.outputs[0], tree.nodes.new('NodeGroupOutput').inputs['Image'])
    beauty.update()
    return cages, strokes
