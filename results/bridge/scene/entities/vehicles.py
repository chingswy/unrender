"""Registered fleet, with independent tyre spin and banked chassis motion."""
import bpy
from mathutils import Matrix

from scene.entities import truck_bed, vehicle_body
from scene.layout import Batch, read

FLEET=[
    ('Sedan','sedan',-.30,41.7,4.72,1.78,1.38,13.3),
    ('SUV','suv',3.14,36.08,4.60,1.74,1.47,13.0),
    ('Truck','truck',6.74,28.96,4.88,1.96,1.99,12.6),
    ('Far 01','sedan',3.39,72.3,4.65,1.82,1.30,13.1),
    ('Far 02','sedan',3.15,100.8,4.65,1.82,1.32,13.1),
    ('Far 03','suv',2.48,132.0,4.56,1.75,1.30,13.4)]


def build(ctx):
    pose=Matrix(read('scene/cameras.json')['photo']['camera_to_world']) @ Matrix(
        read('scene/data/registration.json')['camera_start']['camera_to_world']).inverted()
    objects=[]
    for name,kind,x,contact_y,L,w,h,speed in FLEET:
        truck=kind=='truck'
        simple=name.startswith('Far')
        r=.34 if truck else (.323 if kind=='suv' else .304)
        wb=L*(.63 if truck else .61)
        col=ctx.group(name,'Traffic')
        parts=[vehicle_body.shell(col,ctx.mats,kind,L,w,h,wb,r,truck,simple)]
        parts.extend(vehicle_body.canopy(col,ctx.mats,kind,L,w,h,truck,simple))
        b=Batch()
        b.box('Chassis','dark',-w*.31,w*.31,-L*.45,L*.435,.52 if truck else r*.58,.82 if truck else r*1.39)
        if truck:
            parts.extend(truck_bed.build(ctx,col,b,L,w,h,wb,r))
        if not simple:
            vehicle_body.trim(b,kind,L,w,h,truck)
            parts.extend(vehicle_body.stamp_trim(col,ctx.mats,parts[0],kind,L,w,h))
        parts+=b.finish(col,ctx.mats)
        rig=bpy.data.objects.new(name+' wheelbase centre',None)
        col.objects.link(rig)
        rig['speed_m_s']=speed
        rig.matrix_world=pose @ Matrix.Translation((x,contact_y+wb/2,0))
        if truck:
            # Small heading difference puts the cab left of the tailboard in the photo.
            from math import radians
            rig['initial_heading']=radians(3.2)
            rig.matrix_world=rig.matrix_world @ Matrix.Rotation(rig['initial_heading'],4,'Z')
        for obj in parts:
            obj.parent=rig
        vehicle_body.wheels(col,ctx.mats,rig,wb,w,r,truck,simple)
        objects.extend(col.all_objects)
    return objects
