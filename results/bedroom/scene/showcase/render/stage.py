"""Build the bedroom for the showcase film: the registered photo view widened to 16:9.

The 16:9 frame keeps the registered horizontal field of view and the optical centre, so it is
the middle band of the 4:3 photo camera. Shots add entities, styles and motion on top.
"""
from project_paths import INPUT_ROOT, ROOT

import bpy
from unrender.pipeline import common

WIDE = (1920, 1080)


def build(layer='dirt', samples=16, size=WIDE, camera='photo'):
    """Return (scene, case module) with the room built up to `layer` and a 16:9 raster."""
    scene, specs, module = common.build_case(ROOT, camera, samples=samples, upto=layer)
    r = scene.render
    r.resolution_x, r.resolution_y = size
    r.resolution_percentage = 100
    cam = scene.camera.data
    cam.sensor_fit = 'HORIZONTAL'
    # Registered optical centre is the image centre, so no shift is needed for the band.
    cam.shift_x = cam.shift_y = 0
    r.use_persistent_data = True
    bpy.context.view_layer.update()
    return scene, module

