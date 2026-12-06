"""The side of the promenade outside the photograph, in local pier coordinates."""
import math
import random
from mathutils import Vector
from unrender.placement import vegetation
from unrender.core.objects import mesh_object
from unrender.geometry.solids import Batch
from scene.layout import post_xyz
from scene.lake.demo_common import principled


def specimen(species, seed, mats):
    """A linked whole-tree mesh with woody forks and clusters of individual leaf sprays."""
    rng=random.Random(seed)
    verts,faces,slots=[],[],[]

    def face(points,slot):
        start=len(verts)
        verts.extend(points)
        faces.append(tuple(range(start,len(verts))))
        slots.append(slot)

    def stem(a,b,r0,r1):
        axis=(b-a).normalized()
        side=axis.cross(Vector((.61,.29,.88))).normalized()
        perp=axis.cross(side)
        circle=[math.cos(k*math.tau/6)*side+math.sin(k*math.tau/6)*perp for k in range(6)]
        for k,n in enumerate(circle):
            m=circle[(k+1)%6]
            face((a+r0*n,a+r0*m,b+r1*m,b+r1*n),0)

    def leaves(c,r,slot):
        # Small cupped spray groups keep holes through the canopy and break the outline.
        for _ in range(76):
            theta=rng.random()*math.tau
            vz=rng.uniform(-1,1)
            rad=r*rng.random()**.32
            planar=rad*math.sqrt(1-vz*vz)
            pt=c+Vector((planar*math.cos(theta),planar*math.sin(theta),rad*vz*.78))
            yaw=rng.uniform(0,math.tau)
            length=rng.uniform(.075,.19)*r
            a=Vector((math.cos(yaw),math.sin(yaw),rng.uniform(-.9,.55)))*length
            cross=Vector((-math.sin(yaw),math.cos(yaw),rng.uniform(-.24,.36)))*length*.72
            mid=pt+Vector((0,0,length*.22))
            shade=slot if rng.random()<.83 else rng.randint(1,3)
            face((pt-a,mid+cross,pt+a,mid-cross),shade)

    narrow=species=='Poplar'
    cedar=species=='Cedar'
    h=8.0
    top=Vector((rng.uniform(-.25,.25),rng.uniform(-.25,.25),h))
    base=Vector((0,0,-.05))
    stem(base,top,.16 if narrow else .22,.025)
    for j in range(53 if cedar else 43):
        t=(j+.5)/ (53 if cedar else 43)
        z=(.19+.75*t) if cedar else (.28+.63*t)
        root=base.lerp(top,z)
        ang=j*2.39996+rng.uniform(-.4,.4)
        if cedar:
            radius=(1-t)**.75*2.75+.14
            rise=.14
        elif narrow:
            radius=.23+1.16*math.sin(math.pi*(.10+.87*t))**.7
            rise=1.08
        else:
            radius=.35+2.64*math.sin(math.pi*(.16+.79*t))**.73
            rise=.96
        radius*=rng.uniform(.77,1.13)
        d=Vector((math.cos(ang),math.sin(ang),0))
        fork=root+d*radius*.52+Vector((0,0,rise*.45))
        stem(root,fork,.071*(1-.65*t),.025)
        for k in range(4):
            angle=ang+(k-1.5)*.43+rng.uniform(-.21,.21)
            branch=Vector((math.cos(angle),math.sin(angle),0))
            end=fork+branch*radius*rng.uniform(.35,.77)+Vector((0,0,rise*rng.uniform(.46,.95)))
            stem(fork,end,.027,.006)
            size=(.28+.51*radius) if cedar else (.46+.37*radius)
            leaves(end,size*rng.uniform(.73,1.0),rng.choices([1,2,3],[.36,.48,.16])[0])
    ob=mesh_object(None,species,verts,faces)
    for m in mats:ob.data.materials.append(m)
    ob.data.polygons.foreach_set('material_index',slots)
    return ob


def build(ctx,height):
    col=ctx['Bank']
    bark=principled('Park tree bark',(.079,.055,.032),.95)
    stock=[]
    for i,(name,colors) in enumerate([
        ('Plane',[(.036,.077,.021),(.076,.143,.039),(.147,.214,.057)]),
        ('Poplar',[(.058,.10,.025),(.098,.157,.041),(.176,.229,.079)]),
        ('Cedar',[(.022,.053,.031),(.046,.083,.050),(.078,.117,.060)])]):
        mats=[bark]+[principled(name+' foliage '+str(k),color,.88) for k,color in enumerate(colors)]
        stock.append(specimen(name,419+i,mats))
    # Spacing and height are in metres. The foreground stays open to the lawn.
    for i,(y,x0,x1,count,lo,hi) in enumerate([
            (-13,-48,62,12,4.8,8.1),(-28,-100,112,24,6.5,12.2),
            (-49,-149,154,39,6.2,13.1),(-78,-196,200,51,7.4,14.5),
            (-129,-244,249,91,8.2,15.7)]):
        # Irregular clearings allow glimpses through to the park buildings.
        path=[]
        for j in range(23):
            x=x0+(x1-x0)*j/22
            dy=y+math.sin(x*.12+i)*2.5
            path.append(post_xyz((x,dy,height(x,dy)-.18)))
        length=sum((Vector(b)-Vector(a)).length for a,b in zip(path,path[1:]))
        vegetation.clump(col,stock,waterline=path,density=count/length,
                         height=(lo,hi),clumping=.10,radius=2.9,seed=915+i)
    m={'wall':principled('Park limewash',(.52,.49,.424)),
       'roof':principled('Grey tile roofs',(.065,.071,.073)),
       'pane':principled('Recessed park windows',(.087,.125,.142),.34)}
    houses=Batch(transform=post_xyz)
    rng=random.Random(1991)
    for i in range(21):
        x=-169+i*16.5+rng.uniform(-3,3)
        y=rng.uniform(-112,-64)
        z=height(x,y)-.18
        w=rng.uniform(4.3,8); d=rng.uniform(2.6,4.1); h=rng.uniform(3.8,7.3)
        houses.box('Park buildings','wall',x-w,x+w,y-d,y+d,z,z+h)
        eaves=z+h
        houses.loft('Tile pitched roofs','roof',[[(xx,y-d-.38,eaves-.14),(xx,y+d+.38,eaves-.14),
                      (xx,y+d+.38,eaves+.06),(xx,y,eaves+1.4),(xx,y-d-.38,eaves+.06)]
                      for xx in (x-w-.39,x+w+.39)])
        for floor in range(2 if h>5.4 else 1):
            for j in range(4):
                xx=x-w+.9+j*(2*w-1.9)/4
                zz=z+1.0+floor*2.77
                houses.box('Park windows','pane',xx,xx+1.1,y+d-.03,y+d+.025,zz,zz+1.45)
    houses.finish(col,m)


def park_walk(ctx,height):
    """A crushed-stone footpath with timber benches looking over the lake."""
    mats={'gravel':principled('Compacted buff grit',(.29,.25,.18),.96),
          'timber':principled('Oiled bench planks',(.17,.086,.034),.58),
          'legs':principled('Bench castings',(.045,.058,.053),.57)}
    ground=ctx['Bank'].objects['Inland ground']
    def bed(x,y):
        point=post_xyz((x,y,height(x,y)+5))
        hit,p,_,_=ground.ray_cast(point,(0,0,-1))
        return p.z-post_xyz((0,0,0))[2] if hit else height(x,y)
    b=Batch(transform=post_xyz)
    rings=[]
    for x in range(-158,159,2):
        y=-9.6-2.3*math.sin(x*.063)-1.3*math.cos(x*.112)
        rings.append([(x,y+dy,bed(x,y+dy)+dz) for dy,dz in
                      [(-.86,.003),(.86,.003),(.82,.019),(-.82,.019)]])
    b.loft('Park footpath','gravel',rings)
    for x in (-39,-16,7,30,62):
        y=-9.6-2.3*math.sin(x*.063)-1.3*math.cos(x*.112)-1.28
        z=bed(x,y)
        for xx in (x-.69,x+.69):
            for dy in (-.19,.19):
                b.box('Bench feet','legs',xx-.036,xx+.036,y+dy-.039,y+dy+.039,z-.05,z+.43)
            b.rod('Back rest supports','legs',(xx,y-.17,z+.40),(xx,y-.29,z+.88),.025,7)
        for j in range(4):
            dy=-.18+j*.108
            b.box('Bench seats','timber',x-.92,x+.92,y+dy-.044,y+dy+.044,z+.423,z+.459)
        for j in (0,1):
            b.box('Back rest','timber',x-.92,x+.92,y-.31-j*.028,y-.269-j*.028,z+.614+j*.14,z+.714+j*.14)
    b.finish(ctx['Bank'],mats)
