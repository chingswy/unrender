"""Drop-side platform, cab guard and tied tarpaulin for the cab-over truck."""
import math

import bpy
from scene.layout import Batch, rect
from unrender.geometry import quad
from unrender.core.objects import mesh_object


def cargo(ctx,col,L,w):
    # The covered load is supported by the floor. Settle a woven sheet over the
    # two bundles in local coordinates before placing the truck on its moving rig.
    blockers=bpy.data.collections.new('Load cloth colliders')
    col.children.link(blockers)
    for mid,length,width,height in [(-.296,1.70,w*.83,.34),(-.047,.83,w*.78,.29)]:
        y=L*mid
        obj=quad.skin(blockers,'Wrapped load',[
            rect(0,y,1.003,width*.91,length*.94),rect(0,y,1.018,width,length),
            rect(.014,y,1.0+height-.04,width*.97,length*.97),
            rect(.023,y,1.0+height,width*.88,length*.85)],levels=1,material=ctx.mats['dark'])
        obj.modifiers.new('Tarp support','COLLISION')
        obj.collision.thickness_outer=.003
    nx,ny=17,31
    pts=[(w*.91*(i/(nx-1)-.5),L*(-.488+.566*j/(ny-1)),
          1.39+.012*math.sin(.9*i+.35*j)+.01*math.cos(.3*i-.72*j))
         for j in range(ny) for i in range(nx)]
    faces=[(k,k+1,k+nx+1,k+nx) for j in range(ny-1) for i in range(nx-1) for k in [j*nx+i]]
    fabric=mesh_object(col,'Blue cargo tarpaulin',pts,faces,smooth=True)
    fabric.data.materials.append(ctx.mats['tarp'])
    pins=fabric.vertex_groups.new(name='Tied lower hem')
    # Model the tied hem in its seated position; the unsupported cloth relaxes between ties.
    for j in (1,9,20,29):
        for i in (0,nx-1):
            v=fabric.data.vertices[j*nx+i];v.co.z=1.19
            pins.add([v.index],1,'REPLACE')
    cloth=fabric.modifiers.new('Settle tarp over load','CLOTH')
    cloth.settings.quality=6
    cloth.settings.mass=.17
    cloth.settings.vertex_group_mass=pins.name
    cloth.settings.bending_stiffness=.45
    cloth.collision_settings.collection=blockers
    cloth.collision_settings.distance_min=.003
    cloth.point_cache.frame_start=1
    cloth.point_cache.frame_end=24
    scene=ctx.scene
    original=scene.frame_current
    for f in range(1,25):
        scene.frame_set(f)
        fabric.evaluated_get(bpy.context.evaluated_depsgraph_get())
    evaluated=fabric.evaluated_get(bpy.context.evaluated_depsgraph_get())
    settled=bpy.data.meshes.new_from_object(evaluated)
    fabric.modifiers.remove(cloth)
    fabric.data=settled
    for obj in blockers.objects:
        obj.modifiers.remove(obj.modifiers['Tarp support'])
    scene.frame_set(original)
    thick=fabric.modifiers.new('Woven hem thickness','SOLIDIFY');thick.thickness=.0018
    from unrender.geometry.shapes import bead
    lashings=[]
    for j in (1,9,20,29):
        for i,side in ((0,-1),(nx-1,1)):
            x,y,z=fabric.data.vertices[j*nx+i].co
            lashings.append(bead(col,'Tarp lashing',[(x,y,z),(side*w*.503,y+.035,1.182),
                               (side*w*.504,y+.078,.992)],.009,ctx.mats['dark'],sides=6))
    return [*blockers.objects,fabric,*lashings]


def build(ctx,col,b,L,w,h,wb,r):
    b.box('Flatbed steel floor','truck',-w*.497,w*.497,-L*.50,L*.139,.885,1.0)
    for s in (-1,1):
        x=s*w*.485
        b.box('Drop-side panels','truck',x-.028,x+.028,-L*.495,L*.136,1.,1.175)
        for zz in (.908,1.161):
            b.box('Drop-side folded rails','steel',x-.039,x+.039,-L*.50,L*.136,zz,zz+.036)
        for u in (-.485,-.32,-.12,.13):
            b.box('Side stiffeners','steel',x-.043,x+.043,L*u-.023,L*u+.023,.901,1.19)
        b.box('Frame longerons','dark',s*.57-.056,s*.57+.056,-L*.476,L*.42,.51,.82)
        b.box('Rear mudflaps','rubber',s*w*.402-.134,s*w*.402+.134,-wb/2-r-.061,-wb/2-r-.041,.113,.856)
        b.box('Rear light clusters','red',s*w*.38-.105,s*w*.38+.105,-L*.505,-L*.481,.68,.775)
    b.box('Drop tailgate','truck',-w*.47,w*.47,-L*.500,-L*.486,1.,1.177)
    for side in (-1,1):
        xx=side*w*.439
        b.box('Tailgate corner reflector','red',xx-.040,xx+.040,-L*.505,-L*.500,1.026,1.089)
        b.box('Tailgate end channel','steel',xx-.018,xx+.018,-L*.504,-L*.499,1.0,1.17)
    b.box('Tailboard top roll','steel',-w*.498,w*.498,-L*.504,-L*.489,1.168,1.198)
    b.box('Tailboard lower roll','steel',-w*.497,w*.497,-L*.503,-L*.490,.905,.934)
    b.box('Rear crossmember','dark',-w*.445,w*.445,-L*.498,-L*.466,.625,.799)
    b.box('Blank commercial plate','dark',-.224,.224,-L*.504,-L*.498,.658,.783)
    for y in (-wb/2,wb/2):
        b.rod('Axle housings','dark',(-w*.45,y,r),(w*.45,y,r),.089,12)
        b.loft('Differential casing','dark',[[(u,y+rr*math.cos(i*math.pi/8),r+rr*math.sin(i*math.pi/8))
               for i in range(16)] for u,rr in ((-.174,.080),(-.115,.139),(0,.164),(.115,.139),(.174,.080))])
        for side in (-1,1):
            x=side*.58
            b.prism_x('Leaf springs','dark',x-.057,x+.057,
                      [(y-.51,r+.118),(y-.29,r+.103),(y,r+.078),(y+.29,r+.103),
                       (y+.51,r+.118),(y+.46,r+.161),(y,r+.129),(y-.46,r+.161)])
    for side in (-1,1):
        x=side*w*.31
        b.loft('Underbed tool locker' if side>0 else 'Fuel tank','dark',[
            rect(x,-.31,z,width,depth) for z,width,depth in
            ((.355,.35,.84),(.389,.403,.93),(.67,.403,.93),(.71,.355,.85))])
        for y in (-.58,-.04):
            b.box('Carrier straps','steel',x-.205,x+.205,y-.016,y+.016,.351,.383)
    y=L*.122
    # Mandrel bent outer frame; two vertical divisions leave the rear glass visible.
    half=w*.464; rad=.115; ztop=h+.005
    nodes=[(-half,y,1.0),(-half,y,ztop-rad)]
    for i in range(1,6):
        a=math.pi-i*math.pi/10
        nodes.append((-half+rad+rad*math.cos(a),y,ztop-rad+rad*math.sin(a)))
    for i in range(6):
        a=math.pi/2-i*math.pi/10
        nodes.append((half-rad+rad*math.cos(a),y,ztop-rad+rad*math.sin(a)))
    nodes.append((half,y,1.0))
    from unrender.geometry.shapes import tube
    rack=tube(col,'Bent cab guard',nodes,.029,sides=12,material=ctx.mats['steel'])
    for x in (-half*.36,half*.36):
        b.rod('Rack uprights','steel',(x,y,1.0),(x,y,ztop),.022,10)
    for z in (1.32,1.62,ztop-.12):
        b.rod('Rack rails','steel',(-half,y,z),(half,y,z),.021,10)
    b.box('Radiator grille','dark',-w*.31,w*.31,L*.491,L*.505,.61,.847)
    for z in (.656,.728,.799):
        b.box('Grille bars','steel',-w*.30,w*.30,L*.505,L*.510,z,z+.021)
    return [rack,*cargo(ctx,col,L,w)]
