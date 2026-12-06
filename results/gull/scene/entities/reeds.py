"""Rooted strap-leaf fans on the four photographed shoals."""
import math
import random
import numpy as np
import bpy
from mathutils import Matrix, Vector
from unrender.placement import vegetation
from unrender.core.objects import mesh_object
from unrender.core.projection import project, rays
from unrender.geometry.solids import Batch
from scene.layout import PHOTO, RAIL_X, LAKE_Y
from scene.lake.demo_common import principled


def water_xy(x,y):
    direction=rays(PHOTO,[x,y])
    return direction[:2]*(-1.85/direction[2])


# U, waterline V, crown V on the upright working photo, including the
# previously occluded continuation. The two left bands have uneven crowns.
BANDS = [
    [(730,958,944),(754,964,921),(782,970,899),(820,979,889),(858,986,900),
     (891,990,909),(924,998,902),(949,1003,880),(978,1008,902),(1040,1020,894),(1290,1030,935)],
    [(-58,751,716),(2,743,716),(32,743,725),(54,739,731)],
    [(64,754,736),(79,755,727),(102,754,726),(124,753,723),(150,752,730),(168,747,738)],
    [(-102,848,768),(0,837,767),(33,832,774),(60,823,779),(95,814,777),(139,807,770),(163,802,784)]
]


def leaf_stock(materials):
    rng=random.Random(590)
    stock=[]
    for i in range(9):
        leaves=[]
        count=13+i%3*3
        for j in range(count):
            inner=j<count*.37
            h=rng.uniform(.77,1.13) if inner else rng.uniform(.49,.99)
            bend=rng.uniform(.045,.31) if inner else rng.uniform(.43,1.17)
            leaves.append((h,rng.uniform(.032,.058),bend,rng.uniform(-.64,.64),
                           2.39996*j+rng.uniform(-.3,.3)))
        obj=vegetation.leaf_fan(None,f'Reed fan {i+1}',leaves,steps=6,material=materials['reed'])
        for mat in ('reed shade','reed middle','reed light','straw'):
            obj.data.materials.append(materials[mat])
        # Face bands follow each leaf from its own root to its own tapered end.
        for j in range(count):
            light=rng.random()<.27
            dry=rng.random()<.20
            olive=rng.random()<.48
            for k in range(6):
                slot=1 if k<=1 else 4 if dry and k==5 else 3 if light and k>=4 else 2 if olive else 0
                for f in (0,1):
                    obj.data.polygons[(j*6+k)*2+f].material_index=slot
        stock.append(obj)
    return stock


def matted_roots(collection,sections,materials,band):
    """Old culms drape down the steep flanks of an emergent sedge tussock."""
    rng=random.Random(1805+band)
    # Each local spray contains narrow fresh leaves and arching overwintered
    # culms. Placing them down the bank face breaks up its exposed soil edge.
    stock=[]
    for i in range(4):
        stock.append(vegetation.leaf_fan(None,'Sedge litter spray',[
            (rng.uniform(.11,.27),rng.uniform(.009,.021),rng.uniform(.3,1.08),
             rng.uniform(-.7,.7),j*2.4+rng.uniform(-.4,.4)) for j in range(7)],steps=3))
    vertices,faces,slots=[],[],[]
    for left,right in zip(sections,sections[1:]):
        for k in range(1,9):
            k2=(k+1)%len(left)
            a,b,c,d=[Vector(p) for p in (left[k],right[k],right[k2],left[k2])]
            area=((b-a).cross(d-a).length+(c-b).cross(d-b).length)*.5
            for _ in range(round(area*190)):
                u,v=rng.random(),rng.random()
                p=a.lerp(b,u).lerp(d.lerp(c,u),v)
                if p.z<-.05:continue
                angle=rng.uniform(-math.pi,math.pi)
                # Arch some blades downhill, with exposed ends reaching the water.
                tilt=rng.uniform(1.15,2.65) if k in (1,2,7,8) else rng.uniform(.3,1.9)
                mat=Matrix.Rotation(angle,3,'Z')@Matrix.Rotation(tilt,3,'Y')
                gain=rng.uniform(.54,1.3)
                src=rng.choice(stock).data
                first=len(vertices)
                vertices.extend(p+gain*(mat@v.co) for v in src.vertices)
                faces.extend(tuple(first+i for i in f.vertices) for f in src.polygons)
                slot=rng.choices([0,1,2,3],[.42,.23,.28,.07] if band in (1,3) else [.30,.44,.20,.06])[0]
                slots.extend([slot]*len(src.polygons))
    obj=mesh_object(collection,f'Waterline sedge litter {band+1}',vertices,faces)
    for m in ('reed shade','reed','litter','straw'):obj.data.materials.append(materials[m])
    obj.data.polygons.foreach_set('material_index',slots)
    return obj


def build(ctx):
    materials=dict(ctx.materials)
    materials.update({'reed':principled('Reed olive',(.033,.068,.012)),
                      'reed middle':principled('Reed sage',(.056,.099,.024)),
                      'reed light':principled('Sun-facing leaf',(.12,.15,.038)),
                      'straw':principled('Dry reed tip',(.23,.16,.067)),
                      'litter':principled('Interwoven dry culms',(.064,.050,.032))})
    stock=leaf_stock(materials)
    old_stock=[]
    for source in stock:
        older=source.copy()
        older.data=source.data.copy()
        older.data.materials[0]=materials['litter']
        older.data.materials[2]=materials['reed shade']
        older.data.materials[3]=materials['reed middle']
        old_stock.append(older)
    soil=Batch()
    placed=[]
    roots_by_band=[]
    for band,landmarks in enumerate(BANDS):
        roots=np.array([water_xy(u,v) for u,v,_ in landmarks])
        heights=[(v-top)*p[1]/PHOTO['fx'] for (_,v,top),p in zip(landmarks,roots)]
        # Soil extends under the whole planted footprint. The footprint is
        # behind the traced front waterline, with a small exposed fringe.
        width=[.53,.90,.75,.82][band]
        side=np.array([0.,1.])
        # Use a normal in plan for the left strips which recede into depth.
        tangent=roots[-1]-roots[0]
        tangent/=np.linalg.norm(tangent)
        if abs(tangent[0])<.45:
            side=np.array([-tangent[1],tangent[0]])
            if side[0]>0:side=-side
        sections=[]
        band_plants=[]
        stations=[roots[0]-.55*tangent,*roots,roots[-1]+.55*tangent]
        for p in stations:
            sections.append([(*(p+side*w),z) for w,z in
                             [(-.75,-3.5),(width+.8,-3.5),(width+.55,-.15),
                              (width+.32,-.043),(-.23,-.043),(-.48,-.15)]])
        soil.loft(f'Submerged shoal {band+1}','soil',sections)
        for k,(p,q) in enumerate(zip(roots,roots[1:])):
            length=float(np.linalg.norm(q-p))
            h=(heights[k]+heights[k+1])*.5+.074
            polygon=[p,q,q+width*side,p+width*side]
            # The representative tuft fills this part of band one.
            density=200 if band==0 else 75
            local_stock=old_stock if (band==3 and k>1) or band==1 else stock
            objs=vegetation.clump(ctx['Reed stands'],local_stock,polygon=polygon,
                density=density,height=(h*.47,h),wind=(1,-.4),lean=.065,
                clumping=.42,radius=.09,seed=540+band*100+k,z=-.087)
            fringe=vegetation.clump(ctx['Reed stands'],stock,
                waterline=[(*p,-.087),(*q,-.087)],density=10 if band==0 else 6,
                height=(h*.34,h*.63),clumping=.6,radius=.13,seed=112+band*100+k)
            band_plants.extend(objs+fringe)
        # A saturated mat of rhizomes and old stems carries the living tips on
        # the more distant islets. Shape the cross-section between the traced
        # leading waterline and the back of the tussock, then seat its shoots.
        ridge=Batch()
        rings=[]
        for k,(p,q) in enumerate(zip(roots,roots[1:])):
            for t in np.linspace(0,1,8,endpoint=k==len(roots)-2):
                dist=k+t
                mid=(1-t)*p+t*q
                taper=min(1,.08+dist*1.7,.08+(len(roots)-1-dist)*1.7)
                h=((1-t)*heights[k]+t*heights[k+1])
                hummock=h*[.07,.43,.46,.53][band]*taper
                section=[]
                for frac,rise in [(-.09,-.2),(1.22,-.2),(1.05,.14),(.85,.76),
                                  (.65,.93),(.44,1),(.24,.83),(.065,.59),(-.035,.05)]:
                    breadth=width*(1.30 if band else 1)
                    width_offset=(.48+(frac-.48)*taper)*breadth
                    width_offset+=.055*math.sin(6.8*dist+frac*2)*taper
                    relief=hummock*(1+.045*math.sin(7.8*dist+frac*9))*rise
                    section.append((*(mid+side*width_offset),min(-.055,relief) if rise<0 else relief-.014))
                rings.append(section)
        ridge.loft(f'Rhizome mat {band+1}','litter' if band in (1,3) else 'reed shade',rings)
        bed,=ridge.finish(ctx['Reed stands'],materials)
        placed.append(bed)
        if band:placed.append(matted_roots(ctx['Reed stands'],rings,materials,band))
        roots_by_band.append((bed,band_plants,landmarks))
        placed.extend(band_plants)
    # Register one complete tuft at the surveyed representative location.
    center=np.array([1.991,6.708])
    for radius,height,density in [((.207,.138),(.32,.49),520),((.123,.09),(.50,.568),535)]:
        polygon=[center+radius[0]*math.cos(a)*RAIL_X[:2]+radius[1]*math.sin(a)*LAKE_Y[:2]
                 for a in np.arange(16)*math.tau/16]
        placed.extend(vegetation.clump(ctx['Reed clump'],stock,polygon=polygon,density=density,
                  height=height,lean=.055,wind=(1,-.4),clumping=.24,radius=.024,
                  z=-.087,seed=round(density)))
    # The orthographic studies constrain the axes of a complete, slightly
    # flattened tussock. Its root-to-tip height remains independently measured.
    fans=list(ctx['Reed clump'].objects)
    for fan in fans:
        fan.scale.x*=.72
        fan.scale.y*=.72
    bpy.context.view_layer.update()
    root=Vector((*center,-.087))
    basis=Matrix((Vector(RAIL_X),Vector(LAKE_Y),Vector((0,0,1)))).transposed().to_4x4()
    points=np.array([(fan.matrix_world@v.co)[:] for fan in fans for v in fan.data.vertices])
    extent_x=np.ptp(points@RAIL_X)
    extent_y=np.ptp(points@LAKE_Y)
    parent=bpy.data.objects.new('Tussock footprint',None)
    ctx['Reed clump'].objects.link(parent)
    parent.matrix_world=Matrix.Translation(root)@basis
    inverse=parent.matrix_world.inverted()
    for fan in fans:
        local=inverse@fan.matrix_world
        fan.parent=parent
        fan.matrix_basis=local
    parent.scale=(.80/extent_x,.58/extent_y,1)
    for band,(bed,shoots,marks) in enumerate(roots_by_band):
        rng=random.Random(225+band)
        for obj in shoots:
            x,y=obj.location.xy
            hit,surface,_,_=bed.ray_cast((x,y,2),(0,0,-1))
            if not hit:continue
            u,_=project(PHOTO,(x,y,0))
            top=np.interp(u,[m[0] for m in marks],[m[2] for m in marks])
            d=rays(PHOTO,(u,top))
            crown_z=1.85+y*d[2]/d[1]
            root=max(-.087,surface.z-.027)
            desired=max(.045,crown_z-root)*rng.uniform(.70,1.06)
            peak=max(v.co.z for v in obj.data.vertices)
            factor=desired/(obj.scale.z*peak)
            obj.scale.x*=max(.58,min(1.15,factor**.5))
            obj.scale.y*=max(.58,min(1.15,factor**.5))
            obj.scale.z*=factor
            obj.location.z=root
    return placed+soil.finish(ctx['Reed stands'],materials)
