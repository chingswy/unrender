"""Two distant passenger cars, independently scaled to the surveyed rear silhouette."""
import math
import bpy
from unrender.geometry.solids import collection_instance
from .mesh import Batch


def build(ctx):
    a,coll,m=ctx
    g=Batch(a)
    for i,car in enumerate(a['cars'],1):
        x,y,w,h=car['x'],car['rear'],car['width'],car['height']
        ground=x*a['crossfall']
        length=4.45 if i==1 else 4.80

        def shell(name,mat,stations):
            rings=[]
            for u,half,low,high in stations:
                z0,z1=ground+h*low,ground+h*high
                d=half*w
                ring=[(-d*.82,z0),(-d,z0+.05),(-d,z1-.075),(-d*.83,z1),
                      (d*.83,z1),(d,z1-.075),(d,z0+.05),(d*.82,z0)]
                rings.append([(x+dx,y+length*u,z) for dx,z in ring])
            g.loft(f'Car {i} {name}',mat,rings)
        shell('body shell','panel upper',[(0,.421,.23,.59),(.042,.487,.20,.635),(.25,.50,.20,.66),
              (.72,.50,.20,.62),(.96,.47,.21,.55),(1,.40,.23,.49)])
        shell('glazed cabin','smoked glass',[(.13,.39,.60,.65),(.29,.365,.60,.96),
              (.56,.369,.60,.99),(.77,.43,.58,.64)])
        shell('roof','panel middle',[(.30,.325,.943,.967),(.37,.343,.947,1),(.53,.344,.958,1),(.58,.330,.95,.971)])
        for sign in (-1,1):
            for u in (.205,.78):
                cy=y+length*u
                g.rod(f'Car {i} tyres','rubber',(x+sign*w*.37,cy,ground+.294),(x+sign*w*.482,cy,ground+.294),.294,24)
                g.rod(f'Car {i} hubs','metal',(x+sign*w*.481,cy,ground+.294),(x+sign*w*.487,cy,ground+.294),.176,20)
            g.box(f'Car {i} red lamps','red',*sorted((x+sign*w*.245,x+sign*w*.42)),
                  y-.008,y+.011,ground+h*.455,ground+h*.545)
        g.box(f'Car {i} tail plate','panel middle',x-.19,x+.19,y-.011,y,ground+.40*h,ground+.48*h)
    return g.finish(coll,m)


def traffic(layout,coll,mats):
    from lights import emitter
    # The bright hatchback rear and its neighbour overlap in the photograph.
    # Reuse the existing surveyed proxy for the previously missing middle pair.
    extra={**layout,'cars':[{'x':-3.3,'rear':368.,'width':1.77,'height':1.48}]}
    new=build((extra,coll,mats))
    for obj in new:
        obj.name=obj.name.replace('Car 1','Middle traffic car').replace('.001','')
        if 'body shell' in obj.name or ' roof' in obj.name:
            obj.data.materials[0]=mats['car 2']
    # A second, narrow box silhouette at (391, 530) rises above the hatchback.
    # Its matching lane and projected width set its station to about 400 m.
    original=layout['truck']
    shift=Batch(layout).shift
    station=400.
    translation = (shift(station)-shift(original['rear']), station-original['rear'], 0.)
    collection_instance(coll, bpy.data.collections['truck'], 'Downstream box truck', translation)
    for i in (1,2):
        mat=mats[f'car {i}'].node_tree.nodes.get('Principled BSDF')
        mat.inputs['Base Color'].default_value=(.79,.71,.62,1) if i==1 else (.70,.62,.59,1)
        mat.inputs['Metallic'].default_value=.17
    # Hot inner filaments and lightly tinted covers are separate apertures.
    g=Batch(layout)
    mats['brake filament']=emitter('Traffic / hot brake filaments',(1,.12,.135),42.)
    for car,label in zip([*layout['cars'],*extra['cars']],('Car 1','Car 2','Middle traffic car')):
        x,y,w,h=(car[k] for k in ('x','rear','width','height'))
        floor=x*layout['crossfall']
        belt=.04*h
        bpy.data.objects[label+' red lamps'].location.z+=belt
        for side in (-1,1):
            center=x+side*w*.34
            g.box('Tail / bright inner aperture','brake filament',center-.052*w,center+.052*w,
                  y-.020,y-.012,floor+belt+h*.485,floor+belt+h*.549)
    g.finish(coll,mats)
    # The original white-centred truck lamps share the same observed brightening.
    bulb=mats['rear bulb'].node_tree.nodes['Emission']
    bulb.inputs['Color'].default_value=(1,.31,.30,1)
    bulb.inputs['Strength'].default_value=40
    truck_red=emitter('Truck / rear red cover',(1,.026,.033),13.)
    bpy.data.objects['Rear red optics'].data.materials[0]=truck_red
    mats['red'].node_tree.nodes['Emission'].inputs['Color'].default_value=(1,.005,.011,1)
    mats['red'].node_tree.nodes['Emission'].inputs['Strength'].default_value=26
    for label,car in zip(("Car 1","Car 2","Middle traffic car"), [*layout['cars'], *extra['cars']]):
        x,y,w,h = (car[k] for k in ("x","rear","width","height"))
        g=Batch(layout)
        base=x*layout["crossfall"]
        g.box(label+" / dark lower bumper","rubber",x-w*.407,x+w*.407,y-.018,y+.05,
              base+.215*h,base+.304*h)
        g.finish(bpy.data.collections["cars"],{"rubber":bpy.data.materials["rubber"]})
