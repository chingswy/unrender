"""Camera-side architectural sections for the 360° room-envelope inspection."""
import math
from contextlib import contextmanager

import bpy
import numpy as np
from unrender.pipeline.render import visible_objects
from mathutils import Vector

ELEVATION = 40
# Oversized backing boards and plaster are cut on the near side. The finished
# door, threshold, skirting, cap, walnut lining, opal and picture stay in place.
DOOR_WALL = {'Far plaster', 'Near plaster', 'Door reveal backing'}
BED_WALL = {'Far bed wall', 'Near bed wall', 'Under panel', 'Light-box backing'}
OPEN = {'Ceiling', 'U return', 'V return', 'Exterior plaster skin',
        'Ceiling light backing', 'Backing board'}


@contextmanager
def section_geometry(scene):
    """Retain plaster around the jambs and fixtures when the near wall opens.

    Each piece is a clipped copy of a rectangular plaster slab. All section
    cuts follow the actual fitting bounds in the envelope's local metres.
    """
    pieces = []

    def limits(name, axis):
        corners = [scene.objects[name].matrix_world @ Vector(v)
                   for v in scene.objects[name].bound_box]
        return min(v[axis] for v in corners), max(v[axis] for v in corners)

    def keep(name, span=(None, None), height=(None, None)):
        original = scene.objects[name]
        part = original.copy()
        part.data = original.data.copy()
        part.name = name + ' / section'
        part['section_of'] = name
        original.users_collection[0].objects.link(part)
        pieces.append(part)
        horizontal = 0 if name in DOOR_WALL else 1
        for axis, (low, high) in [(horizontal, span), (2, height)]:
            for v in part.data.vertices:
                if low is not None:
                    v.co[axis] = max(low, v.co[axis])
                if high is not None:
                    v.co[axis] = min(high, v.co[axis])
        part.data.update()

    door_l, door_r = limits('Door lintel', 0)
    keep('Far plaster', (None, .20))
    keep('Far plaster', (door_l-.09, None))
    keep('Near plaster', (None, door_r+.09))

    cap = limits('Lining cap', 2)[1]
    opal_r = limits('Over panel', 1)[1]
    keep('Far bed wall', height=(cap, None))
    keep('Under panel', height=(cap, None))
    keep('Near bed wall', (None, opal_r+.09), (cap, None))

    left, right = limits('Mitred black frame', 1)
    bottom, top = limits('Mitred black frame', 2)
    surround = .08
    keep('Near bed wall', (left-surround, right+surround), (cap, bottom))
    keep('Near bed wall', (left-surround, left), (bottom, top))
    keep('Near bed wall', (right, right+surround), (bottom, top))
    keep('Near bed wall', (left-surround, right+surround), (top, top+surround))
    bpy.context.view_layer.update()
    try:
        yield
    finally:
        for obj in pieces:
            mesh = obj.data
            bpy.data.objects.remove(obj, do_unlink=True)
            bpy.data.meshes.remove(mesh)


def visible(obj, x, y):
    name = obj.get('section_of', obj.name)
    reverse = (name in BED_WALL and x < 0) or (name in DOOR_WALL and y < 0)
    return reverse if 'section_of' in obj else not reverse


def layout(scene, resolution):
    meshes = [o for o in visible_objects(scene) if o.type == 'MESH']
    # Match the shared turntable's rig pivot and initial azimuth.
    corners = np.array([list(o.matrix_world @ Vector(v)) for o in meshes for v in o.bound_box])
    center = (corners.min(axis=0) + corners.max(axis=0)) / 2
    start = np.array(scene.camera.matrix_world.translation) - center
    azimuth = math.atan2(start[0], -start[1])
    elev = math.radians(ELEVATION)
    graph = bpy.context.evaluated_depsgraph_get()
    vertices = {}
    for obj in meshes:
        ev = obj.evaluated_get(graph)
        vertices[obj] = np.array([list(ev.matrix_world @ v.co) for v in ev.data.vertices]) - center
    extents = []
    for i in range(72):
        az = azimuth + i*math.tau/72
        x, y = math.sin(az), -math.cos(az)
        v = np.concatenate([pts for obj, pts in vertices.items() if visible(obj, x, y)])
        right = v[:, 0]*math.cos(az) + v[:, 1]*math.sin(az)
        up = v[:, 2]*math.cos(elev) - (v[:, 0]*x + v[:, 1]*y)*math.sin(elev)
        extents.append(float(max(np.abs(right).max(), np.abs(up).max())))
    scale = 2*max(extents)/.91
    margins = [round(resolution*(.5 - extent/scale), 2) for extent in extents]
    return dict(resolution=resolution, frames=72, elevation_deg=ELEVATION,
                ortho_scale_m=scale, minimum_px=min(margins), per_frame_px=margins)


@contextmanager
def orbit(scene, resolution):
    with section_geometry(scene):
        framing = layout(scene, resolution)
        walls = [obj for obj in scene.objects if obj.name in BED_WALL | DOOR_WALL or 'section_of' in obj]
        # A narrow technical outline makes the flush leaf and its millimetre
        # reveal legible in the material view at the full-room scale.
        details = bpy.data.collections.new('Joinery outlines')
        scene.collection.children.link(details)
        for name in ('Flush door leaf', 'Door threshold', 'Continuous skirting', 'Lining cap',
                     'Light-box rim stile', 'Light-box rim rail', 'Ceiling bezel rail', 'Ceiling bezel stile'):
            details.objects.link(scene.objects[name])

        def cut(view, *_):
            cam = view.camera
            # The shared renderer advances the rig before each still, independently
            # for all three passes. Read that angle directly at this render.
            az = cam.parent.rotation_euler.z
            cam.data.type = 'ORTHO'
            cam.data.ortho_scale = framing['ortho_scale_m']
            for obj in walls:
                obj.hide_render = not visible(obj, math.sin(az), -math.cos(az))
            layer = view.view_layers[0]
            override = layer.material_override
            rgb = override is None
            wire = override is not None and override.name == 'tt_wire'
            view.render.use_freestyle = rgb or wire
            lines = layer.freestyle_settings.linesets['cage edges']
            lines.select_by_collection = rgb
            if lines.collection != details:
                lines.collection = details
            lines.linestyle.alpha = .90 if rgb else 1
            lines.linestyle.thickness = (1.6 if rgb else 2.1)*resolution/1000
            bpy.context.view_layer.update()

        bpy.app.handlers.render_init.append(cut)
        try:
            yield
        finally:
            bpy.app.handlers.render_init.remove(cut)
            for obj in walls:
                obj.hide_render = False
            lines = scene.view_layers[0].freestyle_settings.linesets.get('cage edges')
            if lines and lines.collection == details:
                lines.select_by_collection = False
                lines.collection = None
            scene.collection.children.unlink(details)
            bpy.data.collections.remove(details)
