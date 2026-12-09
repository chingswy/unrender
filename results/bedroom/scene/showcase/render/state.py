"""Furniture edits shared by the bedroom showcase shots, in film order."""
import math
from dataclasses import dataclass

import bpy

import lantern


@dataclass
class Furnishings:
    lounge: object
    rack_root: object
    rest_yaw: float
    rest_x: float
    lamp: object = None

    def set_swivel(self, degrees):
        # The assembly origin is the measured five-way socket (2.0234, 1.2639).
        self.lounge.rotation_euler.z = self.rest_yaw + math.radians(degrees)

    def set_rack(self, metres):
        self.rack_root.location.x = self.rest_x - metres


def furnish(scene, groups, *, swivel=0.0, rack=0.0, lamp=False):
    """Apply the edits to a freshly built room; return absolute-pose handles."""
    lounge, rack_root = groups['lounge'].root, groups['rack'].root
    state = Furnishings(lounge, rack_root, lounge.rotation_euler.z, rack_root.location.x)
    state.set_swivel(swivel)
    state.set_rack(rack)
    bpy.context.view_layer.update()
    if lamp:
        state.lamp = lantern.Lantern(scene)
        state.lamp.reveal(1)
        state.lamp.set_light(0)
        bpy.context.view_layer.update()
    return state
