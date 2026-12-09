"""Drive daylight, the moonlit window and both bedroom practicals."""
import bpy
from mathutils import Vector


def _emission(name):
    mat = bpy.data.materials.get(name)
    return mat.node_tree.nodes['Principled BSDF'] if mat else None


def _moon_tint(shader):
    """Tint the opal texture itself as the pane goes from daylight to moonlight."""
    colour = shader.inputs['Emission Color']
    tree = shader.id_data
    tint = tree.nodes.new('ShaderNodeMixRGB')
    tint.label = 'Moonlit opal'
    tint.blend_type = 'MULTIPLY'
    tint.inputs[0].default_value = 0
    if colour.is_linked:
        tree.links.new(colour.links[0].from_socket, tint.inputs[1])
    else:
        tint.inputs[1].default_value = colour.default_value
    tint.inputs[2].default_value = (.07, .38, 1.0, 1)
    tree.links.new(tint.outputs[0], colour)
    return tint.inputs[0]


def bedside_light(scene, watts=0.0):
    obj = bpy.data.objects.get('Bedside glow')
    if obj is None:
        glass = [o for o in scene.objects if o.type == 'MESH' and o.data.materials
                 and any(m and m.name == 'Amber ribbed glass' for m in o.data.materials)]
        if not glass:
            return None
        pts = [g.matrix_world @ Vector(c) for g in glass for c in g.bound_box]
        centre = sum(pts, Vector())/len(pts)
        data = bpy.data.lights.new('Bedside glow', 'POINT')
        data.shadow_soft_size = .02
        data.color = (1, .62, .30)
        obj = bpy.data.objects.new('Bedside glow', data)
        obj.location = centre
        scene.collection.objects.link(obj)
    obj.data.energy = watts
    return obj


def window_light(scene):
    """A cool rectangular source just inside the measured opal diffuser."""
    obj = scene.objects.get('Moon through diffuser')
    if obj is None:
        data = bpy.data.lights.new('Moon through diffuser', 'AREA')
        data.shape, data.size, data.size_y = 'RECTANGLE', .70, 1.32
        data.color = (.50, .65, 1.0)
        obj = bpy.data.objects.new(data.name, data)
        obj.location = (.018, 1.12, 1.47)
        direction = (1, 0, 0)
        obj.rotation_euler = Vector(direction).to_track_quat('-Z', 'Y').to_euler()
        scene.collection.objects.link(obj)
    obj.data.energy = 0
    return obj.data


class Relight:
    """Capture the day state once; then blend toward night."""

    def __init__(self, scene, lantern):
        self.scene, self.floor_lamp = scene, lantern
        self.day = {}
        for o in scene.objects:
            if o.type == 'LIGHT' and o.name not in ('Lantern light', 'Bedside glow', 'Moon through diffuser'):
                self.day[o.name] = o.data.energy
        self.panel = _emission('Blue opal diffuser')
        self.ceiling = _emission('Frosted ceiling field')
        self.panel_day = self.panel.inputs['Emission Strength'].default_value
        self.moon_tint = _moon_tint(self.panel)
        self.ceiling_day = self.ceiling.inputs['Emission Strength'].default_value
        self.bedside_source = bedside_light(scene, 0)
        self.moonlight = window_light(scene)

    def daylight(self, amount, moon=.25, fill_watts=14.0):
        """Set the fitted daylight fraction without changing exposure or the practicals."""
        k = 1 - amount
        for name, e in self.day.items():
            obj = self.scene.objects.get(name)
            if obj:
                obj.data.energy = e*amount**2
        self.panel.inputs['Emission Strength'].default_value = self.panel_day*amount + moon*k
        self.moon_tint.default_value = k
        self.ceiling.inputs['Emission Strength'].default_value = self.ceiling_day*amount**2
        self.moonlight.energy = fill_watts*k

    def lantern(self, watts):
        if self.floor_lamp:
            self.floor_lamp.set_light(watts)

    def bedside(self, watts):
        if self.bedside_source:
            self.bedside_source.data.energy = watts
