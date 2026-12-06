"""Directional overcast weather, the visible-sky radiance gauge, and aerial perspective."""
from contextlib import contextmanager

import bpy
from unrender.environment import far, sky
from scene.layout import CASE, read

SUN = 0.1865365
FILL = 0.7569028
EXPOSURE = 0.0214797
AIR = (.151,.147,.164)
STUDIO_EXPOSURE = -0.1626546
EXTENSION_GAIN = 1.62333973
GROUND_COLOR = (.37977209, .31012770, .26645311)


def weather(scene, cfg, photo, *, fitted):
    if not fitted:
        scene.world = bpy.data.worlds.new('Construction daylight')
        scene.world.use_nodes = True
        scene.world.node_tree.nodes['Background'].inputs['Color'].default_value = (.7,.7,.7,1)
        sky.sun(scene, cfg['sun'], cfg['angle'], .7)
        return
    plate = CASE/'assets/sky/clouds.jpg'
    # The crop starts at the photo origin, so the full-frame principal point still applies.
    field = dict(photo, resolution=tuple(bpy.data.images.load(str(plate), check_existing=True).size))
    sky.world(scene, field, plate, CASE/'assets/sky/kloofendal-sky.jpg',
              tint=tuple(t*EXTENSION_GAIN for t in cfg['tint']), yaw=cfg['yaw'], ground_color=GROUND_COLOR,
              fill=FILL, fill_color=cfg['fill_color'], extension_peak=1.35,
              plate_mask=CASE/'assets/sky/coverage.png')
    sky.sun(scene, cfg['sun'], cfg['angle'], SUN)
    scene.view_settings.exposure = EXPOSURE


def atmosphere(ctx):
    beta = read('scene/data/environment.json')['haze']['beta']
    for key in ('tower','concrete','rod','jacket','red','steel','blade','asphalt','white','shoulder'):
        far.aerial_surface(ctx.mats[key], air=AIR, extinction=beta)
    far.aerial_surface(bpy.data.materials['Median enamel'], air=AIR, extinction=beta)


@contextmanager
def clear_studio():
    sockets = []
    for material in bpy.data.materials:
        if material.use_nodes and (n := material.node_tree.nodes.get('Air extinction per metre')):
            sockets.append((n.inputs[1], n.inputs[1].default_value))
    try:
        for socket, _ in sockets:
            socket.default_value = 0
        yield
    finally:
        for socket, coefficient in sockets:
            socket.default_value = coefficient


def evaluation_world(scene):
    """One camera-relative studio for all four elevation directions of every subject."""
    from mathutils import Vector
    world = bpy.data.worlds.get('Material study studio')
    if world is None:
        world = bpy.data.worlds.new('Material study studio')
        world.use_nodes = True
        t = world.node_tree
        bg = t.nodes.get('Background')
        # The bottom hemisphere is dark and the upper cyclorama is pale. A broad
        # luminous bank leaves a readable reflection in glass and coated paint.
        direction = t.nodes.new('ShaderNodeTexCoord').outputs['Generated']
        xyz = t.nodes.new('ShaderNodeSeparateXYZ')
        t.links.new(direction,xyz.inputs[0])
        ceiling = t.nodes.new('ShaderNodeMapRange')
        ceiling.interpolation_type = 'SMOOTHERSTEP'
        for k,v in [('From Min',-.29),('From Max',.32),('To Min',.12),('To Max',1.18)]:
            ceiling.inputs[k].default_value = v
        t.links.new(xyz.outputs['Z'],ceiling.inputs['Value'])
        axis = t.nodes.new('ShaderNodeVectorMath')
        axis.name = 'Softbox axis'
        axis.operation = 'DOT_PRODUCT'
        t.links.new(direction,axis.inputs[0])
        box = t.nodes.new('ShaderNodeMapRange')
        box.interpolation_type = 'SMOOTHERSTEP'
        for k,v in [('From Min',.80),('From Max',.954),('To Min',0),('To Max',3.65)]:
            box.inputs[k].default_value = v
        t.links.new(axis.outputs['Value'],box.inputs[0])
        add = t.nodes.new('ShaderNodeMath')
        add.operation = 'ADD'
        t.links.new(ceiling.outputs[0],add.inputs[0])
        t.links.new(box.outputs[0],add.inputs[1])
        t.links.new(add.outputs[0],bg.inputs['Color'])
    rotation = scene.camera.matrix_world.to_quaternion()
    world.node_tree.nodes['Softbox axis'].inputs[1].default_value = rotation @ Vector((-.58,.69,.44)).normalized()
    world.node_tree.nodes['Background'].inputs['Strength'].default_value = 1.
    return world
