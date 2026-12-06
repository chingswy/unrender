import math
from mathutils import Matrix

from unrender.pipeline import common, outdoor
from scene.layout import P

FPS=24
FRAMES=6*FPS
SPEED=14.0


def straighten(rig,start,speed,first,frames):
    """The lorry starts slightly oblique and straightens within its lane."""
    heading=rig['initial_heading']
    level=rig.rotation_euler.to_matrix() @ Matrix.Rotation(-heading,3,'Z')
    duration=1.25
    x,y=start.x,start.y
    def angle(t):
        return heading*(1-min(max(t/duration,0.),1.))**2
    for frame in range(first-2,first+frames+2):
        t=(frame-first)/FPS
        if frame<=first:
            x=start.x-speed*t*math.sin(heading)
            y=start.y+speed*t*math.cos(heading)
        else:
            middle=angle(t-.5/FPS)
            x-=speed/FPS*math.sin(middle)
            y+=speed/FPS*math.cos(middle)
        rig.location=(x,y,start.z+P['bank']*(x-start.x)+P['grade']*(y-start.y))
        rig.rotation_euler=(level @ Matrix.Rotation(angle(t),3,'Z')).to_euler()
        rig.keyframe_insert(data_path='location',frame=frame)
        rig.keyframe_insert(data_path='rotation_euler',frame=frame)


def setup(scene, frames=FRAMES):
    if scene.get('phone_exposure'):
        from scene.phone import VIDEO_SECONDS
        scene.render.motion_blur_shutter = VIDEO_SECONDS * FPS
        if scene.get('drive_exposure'):
            scene.frame_set(scene.frame_start)
            return
        scene['drive_exposure'] = True
    scene.render.use_persistent_data=True
    scene.render.fps=FPS
    first=1
    moving=[o for o in scene.objects if 'speed_m_s' in o]
    for rig,speed in [(scene.camera,SPEED)]+[(o,o['speed_m_s']) for o in moving]:
        start=rig.location.copy()
        outdoor.constant_travel(scene,rig,speed,frames,first=first)
        for f in (first-2,first+frames+1):
            distance=(f-first)*speed/FPS
            rig.location.z=start.z+distance*P['grade']
            rig.keyframe_insert(data_path='location',index=2,frame=f)
            for tyre in rig.children:
                if 'tyre_radius' in tyre:
                    tyre.rotation_euler.x=-distance/tyre['tyre_radius']
                    tyre.keyframe_insert(data_path='rotation_euler',index=0,frame=f)
        if 'initial_heading' in rig:
            straighten(rig,start,speed,first,frames)
        common.linear_keys(rig)
        for tyre in rig.children:
            if 'tyre_radius' in tyre:
                common.linear_keys(tyre)
    scene.frame_set(first)
