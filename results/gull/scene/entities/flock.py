"""Low swimming gulls with a continuous back, breast, neck, cheek and bill."""
import json
import math
import numpy as np
from unrender.geometry import creature
from unrender.placement import vegetation
from scene.layout import REG, PHOTO
from scene.entities.reeds import water_xy
from scene.lake.demo_common import principled


def build(ctx):
    mat=ctx.materials
    # Spine runs from the crossed primaries through the belly to the bill.
    stations=[(-.204,.061,.006,.005),(-.181,.059,.035,.010),
              (-.137,.053,.071,.030),(-.085,.035,.115,.088),
              (-.025,.027,.136,.113),(.034,.027,.127,.112),
              (.074,.045,.092,.087),(.088,.076,.062,.074),
              (.099,.099,.069,.069),(.122,.103,.059,.056),
              (.139,.098,.041,.034),(.145,.095,.022,.017),
              (.163,.092,.016,.012),(.177,.091,.004,.006)]
    bird=creature.shell(None,'Swimming gull',
        [creature.Section((0,y,z),w,h) for y,z,w,h in stations],
        sides=12,levels=1,material=mat['flock'])
    for material in [principled('Swimming gull mantle',(.49,.53,.55)),
                     mat['primary'],mat['bill']]:
        bird.data.materials.append(material)
    for face in bird.data.polygons:
        _,y,z=face.center
        if y<-.145: face.material_index=2
        elif y<.037 and z>.056: face.material_index=1
        elif y>.144: face.material_index=3
    water=ctx.scene.objects['Water surface']
    birds=[]
    for i,(u,v) in enumerate(json.loads((REG/'flock.json').read_text())):
        # Each measured bright mark supplies a small independent footprint.
        # Size is inferred from its observed width at the registered distance.
        center=water_xy(u,v)
        polygon=[center+np.array([dx,dy]) for dx,dy in
                 [(-.004,-.006),(.004,-.006),(.004,.006),(-.004,.006)]]
        yaw=(1 if i%3 else -1)*(.47+.9*((i*17)%23)/23)
        # The near marks average 8–13 pixels across. Their projected width
        # constrains scale more reliably than the brighter subpixel cores.
        expected=np.interp(v,[711,760,810,855],[3.3,6.2,9.0,11.2])
        proj_width=.375*abs(math.sin(yaw))+.09*(1-abs(math.sin(yaw)))
        gain=float(np.clip(expected*center[1]/PHOTO['fx']/proj_width,.44,1.35))
        obj,=vegetation.scatter_surface(ctx['Flock'],[bird],water,polygon,count=1,
                        heading=(yaw,yaw),scale=(gain,gain),seed=820+i)
        obj.name=f'Swimming gull {i+1:02d}'
        birds.append(obj)
    # The scene binds all of these roots together to the triangulated waves.
    return birds
