"""Orbit the far tower's upper portal, leaving its continuous cables in view."""
import math
import bpy
from mathutils import Vector
from scene.layout import P, cable_x, grade
from unrender.pipeline.common import linear_keys


def setup(scene):
    if scene.get('phone_exposure'):
        bpy.data.collections['Windscreen'].hide_render = True
        scene.camera.data.dof.use_dof = False
        scene.render.use_motion_blur = False
        scene['phone_exposure'] = False
    y=P['near']+P['length']
    x=cable_x('right',y)
    focus=Vector((x-.7,y,grade(x,y)+P['far_height']-.65))
    # Inspect the installed bearing with the entering and leaving jackets in place.
    # A neutral world also keeps the photo-specific shoreline out of this orbit.
    bpy.data.collections['Environment'].hide_render=True
    studio=bpy.data.worlds.new('Saddle inspection daylight')
    studio.use_nodes=True
    studio.node_tree.nodes['Background'].inputs['Color'].default_value=(.64,.68,.72,1)
    scene.world=studio
    scene.render.use_persistent_data=True
    cam=scene.camera
    cam.data.lens=45
    cam.rotation_mode='QUATERNION'
    scene.render.resolution_x=1000
    scene.render.resolution_y=1000
    scene.render.fps=24
    scene.frame_start,scene.frame_end=1,72
    last=None
    for frame in range(1,73):
        angle=math.radians(-28)+(frame-1)*math.tau/72
        cam.location=focus+Vector((13*math.sin(angle),-13*math.cos(angle),7.8))
        rot=(focus-cam.location).to_track_quat('-Z','Y')
        if last is not None: rot.make_compatible(last)
        last=rot.copy()
        cam.rotation_quaternion=rot
        cam.keyframe_insert(data_path='location',frame=frame)
        cam.keyframe_insert(data_path='rotation_quaternion',frame=frame)
    linear_keys(cam)
    scene.frame_set(1)
