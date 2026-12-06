"""December lakeshore daylight, registered by the shadows on the shaft and rail."""
import math
from mathutils import Vector
from scene.layout import RAIL_X, LAKE_Y, UP

# Slopes in pier coordinates. The rail intercepts the right edge of the cap
# and the recessed face picks up the front lip. Two receivers constrain azimuth.
SUN_DIRECTION = tuple(-1.13*RAIL_X - .45*LAKE_Y + UP)
SUN_POWER = 4.28164
SKY_POWER = 1.56999
EXPOSURE_EV = .02027


def apply(scene):
    sun = next(o for o in scene.objects if o.type == 'LIGHT' and o.data.type == 'SUN')
    sun.rotation_euler = (-Vector(SUN_DIRECTION)).to_track_quat('-Z','Y').to_euler()
    sun.data.angle = math.radians(1.05)
    sun.data.energy = SUN_POWER
    sun.data.color = (1.0,.971,.916)
    fill = scene.world.node_tree.nodes['Sky fill']
    fill.inputs['Color'].default_value = (.43,.49,.62,1)
    fill.inputs['Strength'].default_value = SKY_POWER
    scene.view_settings.exposure = EXPOSURE_EV


def light_sources(scene):
    sun = next(o.data for o in scene.objects if o.type == 'LIGHT' and o.data.type == 'SUN')
    fill = scene.world.node_tree.nodes['Sky fill'].inputs['Strength']
    return {'fill': (fill, fill.default_value), 'sun': (sun, sun.energy)}
