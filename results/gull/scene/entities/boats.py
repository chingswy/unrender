"""Three low open fishing skiffs at the measured offshore marks."""
import math
from unrender.geometry import quad
from unrender.geometry.solids import Batch
from scene.layout import PHOTO
from scene.entities.reeds import water_xy


def build(ctx):
    hulls=[]
    for i,(u,v,w) in enumerate([(662.1,698.8,38),(703.0,699.1,35),(799.9,697.1,41)],1):
        x,y=water_xy(u,v)
        half=w*y/PHOTO['fx']/2
        # Ordered around the complete shell section: keel, outer chine, sheer,
        # inwale and inside bottom. The broad middle tapers at bow and stern.
        rings=[]
        for t,beam,rise in [(-1,.10,.27),(-.88,.49,.07),(-.45,.68,.0),
                            (.28,.70,0),(.76,.46,.05),(1,.035,.34)]:
            rings.append([(half*t,side*beam,h*(1.72 if i==1 else 1)+rise) for side,h in
                          [(-.47,-.14),(.47,-.14),(.82,-.02),(1,.23),(.93,.25),
                           (.77,.025),(.40,-.055),(-.4,-.055),(-.77,.025),(-.93,.25),(-1,.23),(-.82,-.02)]])
        obj=quad.skin(ctx['Boats'],f'Skiff {i}',rings,levels=0,material=ctx.materials['hull'])
        obj.data.polygons.foreach_set('use_smooth',[False]*len(obj.data.polygons))
        obj.location=(x,y,0)
        b=Batch()
        for t in (-.38,.18):
            b.box('Thwarts','masonry',t*half-.085,t*half+.085,-.56,.56,.10,.15)
        poles=[(-.45,.90),(.28,1.08)] if i==2 else [(-.52,.79)]
        for t,height in poles:
            b.rod('Mooring staff','hull',(t*half,.13,.055),(t*half+.09,.13,height),.042,8)
        for part in b.finish(ctx['Boats'],ctx.materials):
            part.parent=obj
        hulls.append(obj)
    return hulls
