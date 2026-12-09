"""Photographed room emitters and a separate shared rig for isolated studio views."""
import json
from pathlib import Path

import bpy
from mathutils import Vector

CONFIG=Path(__file__).with_name('light_fit.json')
ROOM=('panel','ceiling','key','return','cross','desk wash','aisle wash')
STUDIO=('sky','softbox','strip')


def area(scene,name,location,target,power,dimensions,color):
    data=bpy.data.lights.new(name,'AREA')
    data.shape='RECTANGLE'
    data.size,data.size_y=dimensions
    data.color=color
    data.energy=power
    obj=bpy.data.objects.new(name,data)
    scene.collection.objects.link(obj)
    obj.location=location
    obj.rotation_euler=(Vector(target)-Vector(location)).to_track_quat('-Z','Y').to_euler()
    return data


def setup(scene,groups,entity,relight=False):
    world=scene.world
    bg=world.node_tree.nodes['Background']
    bg.inputs[1].default_value=0
    def emission(material):
        return bpy.data.materials[material].node_tree.nodes['Principled BSDF'].inputs['Emission Strength']

    if entity:
        if entity=='envelope':
            # The two practical emitters travel with the architectural cutaway.
            room=json.loads(CONFIG.read_text())['room']['powers']
            emission('Blue opal diffuser').default_value=room['panel']
            emission('Frosted ceiling field').default_value=3.2*room['ceiling']
        objs=[o for g in groups.values() for o in g.objects if not o.hide_render]
        corners=[o.matrix_world@Vector(corner) for o in objs for corner in o.bound_box]
        lo=Vector(min(p[i] for p in corners) for i in range(3))
        hi=Vector(max(p[i] for p in corners) for i in range(3))
        center=(lo+hi)/2
        scale=max(hi-lo)
        frame=scene.camera.matrix_world.to_quaternion()
        bg.inputs[0].default_value=(1,1,1,1)
        sources={'sky':(bg.inputs[1],.60)}
        for name,offset,power,width,height in [('softbox',(-.85,.95,1.35),200,1.25,1.65),
                                                ('strip',(1.05,.50,-.25),84,.62,1.30)]:
            pos=center+frame@Vector(offset)*scale
            data=area(scene,name,pos,center,power*scale**2,(width*scale,height*scale),(1,.98,.96))
            sources[name]=(data,data.energy)
        return sources

    sources={'panel':(emission('Blue opal diffuser'),1), 'ceiling':(emission('Frosted ceiling field'),3.2)}
    keypos=(.82,3.23,1.92) if relight else (2.82,2.18,2.32)
    for name,pos,target,power,size,color in [
        ('key',keypos,(1.04,.24,.72),125,(1.45,1.22),(1,.97,.945)),
        ('return',(1.76,.81,2.43),(1.42,-.05,.79),90,(1.34,.92),(.98,.98,1)),
        ('cross',(.79,3.13,1.73),(.60,.08,-.59),136,(1.25,.80),(.975,.985,1)),
        ('desk wash',(.74,.59,2.40),(.70,.59,.10),90,(.84,.84),(.96,.98,1)),
        ('aisle wash',(.30,2.91,1.95) if relight else (2.08,1.85,2.455),(1.70,1.62,.10),125,(1.65,1.52),(1,.98,.97))]:
        obj=area(scene,name,pos,target,power,size,color)
        if name.endswith('wash') or name=='return':
            obj.spread=2.18
        if name=='cross':
            obj.spread=1.85
        sources[name]=(obj,power)
    return sources


def set_powers(scene,sources,only=None):
    rig='room' if 'panel' in sources else 'studio'
    fit=json.loads(CONFIG.read_text())[rig]
    for key,(control,power) in sources.items():
        value=power*(float(key==only) if only is not None else fit['powers'][key])
        if isinstance(control,bpy.types.Light):
            control.energy=value
        else:
            control.default_value=value
    # A linear RGB white point followed by scalar exposure, both before sRGB.
    view=scene.view_settings
    view.view_transform='Standard'
    view.look='None'
    view.exposure=0 if only else fit['exposure']
    view.use_curve_mapping=not only
    if view.use_curve_mapping:
        view.curve_mapping.white_level=tuple(1/c for c in fit['balance'])
        view.curve_mapping.update()


def neutral(scene, entity):
    from unrender.pipeline.object import area_light
    from scene.blocks import PLACEMENT

    if entity:
        x, y, _ = PLACEMENT[entity]
        rig = [('Studio key', (x+1,y-2,3), (x,y,.45), 125, 2.1)]
    else:
        rig = [('Large camera-side softbox', (2.15,2.68,2.31), (1.0,.9,.38), 86, 1.48),
               ('Ceiling fill', (1.25,.88,2.37), (1.18,.88,.15), 28, 1.3),
               ('Bed wall fill', (.08,1.10,1.60), (2.15,1.10,1.60), 63, .68)]
    for name, position, target, power, size in rig:
        area_light(scene,name,position,target,power,size).visible_glossy = False
