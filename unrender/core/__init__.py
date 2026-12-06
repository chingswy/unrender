"""Layer 0. Shared foundations: resolution profile, perspective frames, labels, mesh objects, image and JSON I/O.

resolution  working-grid size of a reference (WORKING_SHORT_EDGE)
projection  square-pixel perspective rays, project, unproject
objects     mesh_object: indexed faces -> a linked Blender mesh object
labels      mask_plane: integer ID planes and binary silhouettes
io          JSON jobs and measurements, review image output
exr         scene-linear EXR reading and display
reference   upright sRGB photographs and registered images

Imports nothing from the other layers.
"""
