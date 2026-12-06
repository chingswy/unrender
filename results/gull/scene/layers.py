"""Construction views of the lake, surface materials and modeling cages."""
import bpy


def hide_dense_groom(collection):
    for obj in collection.objects:
        if (obj.type == 'CURVES' or obj.get('feather_count') or
                (obj.type == 'MESH' and not obj.data.polygons)):
            obj.hide_render = True


def diffuse(scene, base_only):
    """Show pigments under diffuse illumination up to the reflection stage."""
    for mat in bpy.data.materials:
        if not mat.node_tree:
            continue
        for node in mat.node_tree.nodes:
            if node.type != 'BSDF_PRINCIPLED':
                continue
            for name in ('Metallic', 'Coat Weight', 'Transmission Weight', 'Specular IOR Level'):
                socket = node.inputs[name]
                for link in list(socket.links):
                    mat.node_tree.links.remove(link)
                socket.default_value = 0
    if base_only:
        for obj in scene.objects:
            if obj.type == 'LIGHT':
                obj.data.energy = 0
        fill = scene.world.node_tree.nodes['Sky fill']
        fill.inputs['Color'].default_value = (1, 1, 1, 1)
        fill.inputs['Strength'].default_value = .95


def wireframe(scene):
    from unrender.shots import wire
    hide_dense_groom(bpy.data.collections['Gull'])
    keep = {obj for name in ('Gull', 'Post', 'Rail bay', 'Reed clump', 'Lake')
                for obj in bpy.data.collections[name].all_objects
                if obj.type == 'MESH' and not obj.hide_render}
    # Dense groom, off-frame promenade copies and instanced trees stay out of
    # the Freestyle calculation. The beauty layer still provides the setting.
    hidden = [obj for obj in scene.objects if obj not in keep and not obj.hide_render and
              (obj.type in ('MESH', 'CURVES') or obj.instance_type == 'COLLECTION')]
    try:
        for obj in hidden:
            obj.hide_render = True
        wire.configure(scene, mark_all=True)
    finally:
        for obj in hidden:
            obj.hide_render = False


def clay_lighting(scene):
    """Keep plaster, water geometry and the distant ridge readable on grey."""
    from scene import lights
    lights.apply(scene)
    world = bpy.data.worlds.new('Construction backdrop')
    world.use_nodes = True
    bg = world.node_tree.nodes['Background']
    bg.inputs['Color'].default_value = (.39, .39, .39, 1)
    bg.inputs['Strength'].default_value = .90
    scene.world = world
    sun = next(o for o in scene.objects if o.type == 'LIGHT' and o.data.type == 'SUN')
    sun.data.color = (1, 1, 1)
    sun.data.energy = 2.6


def studio_wire(scene, groups):
    """Draw the visible quad cages with physical ink strips in the EEVEE depth buffer."""
    from unrender.shots.turntable import emission_material, clay_color
    fill = emission_material('Cage surface', clay_color)
    ink = bpy.data.materials.new('Cage ink')
    ink.use_nodes = True
    emit = ink.node_tree.nodes.new('ShaderNodeEmission')
    emit.inputs['Color'].default_value = (.018, .018, .023, 1)
    ink.node_tree.links.new(emit.outputs[0], ink.node_tree.nodes['Material Output'].inputs['Surface'])
    if isinstance(groups, str):
        groups = [groups]
    if 'Gull' in groups:
        hide_dense_groom(bpy.data.collections['Gull'])
    thickness_m = .00036 if 'Gull' in groups else .0027
    objects = {o for group in groups for o in bpy.data.collections[group].all_objects
               if o.type == 'MESH' and not o.hide_render and o.data.polygons}
    for mesh in {o.data for o in objects}:
        mesh.materials.clear()
        mesh.materials.append(fill)
        mesh.materials.append(ink)
        mesh.polygons.foreach_set('material_index', [0]*len(mesh.polygons))
    for obj in objects:
        for modifier in obj.modifiers:
            if modifier.type == 'SUBSURF':
                modifier.show_render = False
        lines = obj.modifiers.new('Authored cage edges', 'WIREFRAME')
        lines.use_replace = False
        lines.use_boundary = True
        lines.use_even_offset = False
        lines.thickness = thickness_m/max(abs(v) for v in obj.matrix_world.to_scale())
        lines.material_offset = 1
        lines.offset = 1
    scene.view_settings.exposure = 0
    scene.view_settings.view_transform = 'Standard'
