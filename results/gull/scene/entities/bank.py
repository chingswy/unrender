"""Stone promenade, raised verge and planted inland shore."""
import math
import random
import numpy as np
from mathutils import Matrix, Vector
from unrender.placement import vegetation
from unrender.core.objects import mesh_object
from unrender.geometry.solids import Batch
from scene.layout import BAY, FLOOR, post_xyz
from scene.lake.demo_common import principled


def shrub(seed,materials,*,distant=False):
    """A linked multi-stem willow with short sprays of paired lanceolate leaves."""
    rng=random.Random(seed)
    wood=Batch()
    leaves=vegetation.leaf_fan(None,'Willow spray',[
        (rng.uniform(.11,.19),rng.uniform(.025,.045),rng.uniform(.3,.75),rng.uniform(-.6,.6),i*2.4)
        for i in range(9)],steps=3)
    verts,faces,slots=[],[],[]
    def spray(point,yaw,tilt,gain):
        rot=Matrix.Rotation(yaw,3,'Z') @ Matrix.Rotation(tilt,3,'Y')
        offset=len(verts)
        verts.extend(Vector(point)+gain*(rot @ v.co) for v in leaves.data.vertices)
        faces.extend(tuple(offset+j for j in f.vertices) for f in leaves.data.polygons)
        slots.extend([rng.choice([1,1,1,2,2,3])]*len(leaves.data.polygons))
    for i in range(7 if distant else 11):
        a=i*2.4+rng.uniform(-.38,.38)
        radius=rng.uniform(.24,.59)
        h=rng.uniform(.68,1.15)
        p=Vector((.065*math.cos(a),.065*math.sin(a),-.035))
        shoulder=Vector((radius*.6*math.cos(a),radius*.6*math.sin(a),h*.55))
        wood.rod('Branches','bark',p,shoulder,.024,6)
        for j in range(3):
            b=a+(j-1.5)*.74
            end=shoulder+Vector((.29*math.cos(b),.29*math.sin(b),h*rng.uniform(.11,.61)))
            wood.rod('Branches','bark',shoulder,end,.009,6)
            for k in ((.72,1.0) if distant else (.26,.57,.82,1.0)):
                spray(shoulder.lerp(end,k),b+k*8,rng.uniform(.6,1.65),rng.uniform(1.1,2.1))
    points,polys=wood.parts['Branches','bark']
    offset=len(verts)
    verts.extend(points)
    faces.extend(tuple(offset+i for i in f) for f in polys)
    slots.extend([0]*len(polys))
    obj=mesh_object(None,'Willow stool',verts,faces)
    for m in materials:obj.data.materials.append(m)
    obj.data.polygons.foreach_set('material_index',slots)
    return obj


def build(ctx):
    b=Batch(transform=post_xyz)
    mats=dict(ctx.materials)
    mats.update({'joints':principled('Sand filled joints',(.16,.15,.127)),
                 'slate':principled('Pavement ash',(.32,.30,.27)),
                 'slate warm':principled('Pavement buff',(.37,.345,.29)),
                 'verge':principled('Verge turf',(.115,.143,.066)),
                 'scrub':principled('Meadow scrub',(.071,.095,.043)),
                 'meadow':principled('Meadow grass',(.101,.117,.050)),
                 'dry verge':principled('Overwintered grass',(.14,.135,.072))})
    stations=[(-420,.012)]
    for i in range(-22,23):
        x=i*BAY
        stations.extend([(x-.32,.012),(x-.25,.245),(x+.25,.245),(x+.32,.012)])
    stations.append((420,.012))
    for name,key,bottom,top,setback,rear in [
            ('Waterfront coping','paving',FLOOR-.13,FLOOR,0,-.31),
            ('Retaining face','masonry',-3.0,FLOOR-.13,.018,-3.64)]:
        b.loft(name,key,[[(x,rear,bottom),(x,edge-setback,bottom),(x,edge-setback,top),(x,rear,top)]
                         for x,edge in stations])
    b.box('Walk bedding','joints',-420,420,-3.65,-.31,FLOOR-.131,FLOOR-.008)
    rng=random.Random(174)
    for row in range(6):
        y=-.31-row*.55
        for i in range(-88,89):
            x=.98*(i+.5*(row%2))
            key=rng.choices(['paving','slate','slate warm'],[.70,.22,.08])[0]
            b.box('Staggered paving',key,x+.002,x+.977,y-.548,y-.002,FLOOR-.008,FLOOR-.0008)
    b.box('Distant walk west','paving',-420,-86.24,-3.61,-.31,FLOOR-.009,FLOOR-.0008)
    b.box('Distant walk east','paving',87.22,420,-3.61,-.31,FLOOR-.009,FLOOR-.0008)
    for i in range(-85,86):
        x=i*1.03
        b.loft('Kerbstones','slate',[[(d,-3.755,FLOOR-.05),(d,-3.605,FLOOR-.05),
                     (d,-3.605,FLOOR+.029),(d,-3.619,FLOOR+.043),(d,-3.755,FLOOR+.043)]
                     for d in (x+.002,x+1.028)])
    # Cross-section carries the walk into a gently rolling meadow, then falls
    # back to the water. The distant shoreline is visible between shrub groups.
    ys=[-3.755,-5,-9,-18,-36,-69,-104,-155,-192,-216]
    def height(x,y):
        depth=-y
        base=np.interp(depth,[-v for v in ys],[.036,.055,.13,.30,.73,1.6,2.35,1.2,-.26,-1.75])
        return FLOOR+base+min(1,max(0,(depth-5)/53))*(.8*math.sin(x/34)+.6*math.cos(x/23))
    xs=list(np.arange(-432,433,6))
    def grade(x,y):
        # Curved transitions from mown verge to longer grass follow the grade.
        ondulation=math.sin(.065*x+.043*y)+.4*math.cos(.18*x+.08*y)
        return y+min(4,max(0,(-y-4)*.14))*ondulation
    grid=[[(x,grade(x,y),height(x,grade(x,y))) for x in xs] for y in ys]
    palette=['verge','verge','meadow','dry verge','meadow','scrub','meadow','scrub','dry verge']
    verts=[p for row in grid for p in row]
    faces=[(j*len(xs)+i,(j+1)*len(xs)+i,(j+1)*len(xs)+i+1,j*len(xs)+i+1)
           for j in range(len(ys)-1) for i in range(len(xs)-1)]
    b.solid('Inland ground','verge',verts,faces)
    out=b.finish(ctx['Bank'],mats)
    canopy=[principled('Willow stems',(.095,.073,.045)),principled('Willow shade',(.055,.083,.034)),
            principled('Willow olive',(.105,.142,.064)),principled('Willow silver',(.17,.193,.108))]
    ground=next(o for o in out if o.name=='Inland ground')
    for key in palette:
        ground.data.materials.append(mats[key])
    for j,f in enumerate(ground.data.polygons):
        f.material_index=1+j//(len(xs)-1)
    grass=vegetation.leaf_fan(None,'Meadow tussock',[(rng.uniform(.5,1),rng.uniform(.027,.058),
              rng.uniform(.28,.86),rng.uniform(-.8,.8),j*2.4) for j in range(17)],steps=4,material=mats['dry verge'])
    for i,(x,y,width) in enumerate([(-8,-5.4,10),(4,-7.5,14),(14,-10.5,12),(-15,-12,9),
                                    (-26,-9,14),(29,-12,11),(-5,-17,16)]):
        poly=[post_xyz((x+dx*width,y+dy,0))[:2] for dx,dy in [(-.5,-1),(.42,-.7),(.5,.6),(-.41,1)]]
        tufts=vegetation.clump(ctx['Bank'],[grass],polygon=poly,density=3.2,height=(.12,.40),
                   clumping=.78,radius=.28,lean=.18,wind=(1,-.3),seed=257+i)
        for tuft in tufts:
            hit,point,_,_=ground.ray_cast((*tuft.location.xy,6),(0,0,-1))
            if hit:tuft.location.z=point.z-.01
        out+=tufts
    stock=[shrub(i,canopy) for i in (35,92,115)]
    far_stock=[shrub(i,canopy,distant=True) for i in (119,191)]
    for i,(x,y,width,count,low,high) in enumerate([
        (-15,-8,4,5,.55,1.25),(8,-12,4,4,1.15,2.25),(-2,-22,6,7,.65,1.6),
        (21,-20,8,6,1.1,2.8),(-33,-16,12,8,1.1,2.5),
        (0,-50,84,25,1.8,4.2),(-47,-75,56,17,1.8,3.7),(64,-66,65,18,1.25,3.2)]):
        line=[post_xyz((x+t*width,y+math.sin(t*5),height(x+t*width,y+math.sin(t*5))-.03))
              for t in (-.5,-.25,0,.25,.5)]
        length=sum(np.linalg.norm(q-p) for p,q in zip(line,line[1:]))
        out+=vegetation.clump(ctx['Bank'],stock if y>-40 else far_stock,waterline=line,density=count/length,
                             height=(low,high),clumping=.38,radius=.85,seed=750+i)
    if ctx.finished:
        from scene import materials
        from scene.entities import park
        for name in set(palette):
            materials.grass(mats[name])
        park.build(ctx,height)
        park.park_walk(ctx,height)
    return out
