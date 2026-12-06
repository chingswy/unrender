import math
from scene.layout import START, END, grade, Batch, ground_batch
from unrender.geometry.solids import repeat


def ring(x,y,z,r,along=1):
    return [(x+r*math.cos(i*math.pi/6),y+r*along*math.sin(i*math.pi/6),z) for i in range(12)]


def build(ctx):
    grouped=[(Batch(),ground_batch()) for _ in range(2)]
    for x,inward,phase in ((10.80,-1,39.0),(-18.15,1,39.0)):
        for y in repeat(phase,44.8,START,END):
            b,feet=grouped[int(x<0 or abs(y-phase)>.001)]
            z=grade(x,y)+.15
            feet.box('Pole footing','concrete',x-.20,x+.20,y-.19,y+.19,.15,.252)
            b.loft('Tapered pole','steel',[ring(x,y,z+dz,r) for dz,r in
                   ((.101,.149),(.19,.146),(.25,.105),(4.21,.079),(7.41,.054),(7.59,.048))])
            for s in (-1,1):
                b.box('Pole flange bolts','steel',x+s*.161-.014,x+s*.161+.014,y-.015,y+.015,z+.102,z+.124)
            b.rod('Lamp outreach','steel',(x,y,z+7.51),(x+inward*.19,y,z+7.65),.046,10)
            b.rod('Lamp outreach','steel',(x+inward*.19,y,z+7.65),(x+inward*.61,y,z+7.66),.039,10)
            end=x+inward*.713
            # Cast housing and underside lens have a flattened oval plan.
            b.loft('Luminaire','dark',[ring(end,y,z+dz,r,.35) for dz,r in
                   ((7.601,.222),(7.621,.299),(7.684,.306),(7.72,.192))])
            b.loft('Luminaire diffuser','white',[ring(end,y,z+dz,r,.345) for dz,r in ((7.595,.20),(7.603,.222))])
            zc=z+4.52
            b.rod('Horn clamp','steel',(x,y,zc-.10),(x,y,zc+.10),.096,12)
            b.rod('Horn bracket','steel',(x,y,zc),(x+inward*.09,y-.18,zc),.036,8)
            head=(x+inward*.11,y-.17)
            # The speaker fires towards the approaching driver.
            b.loft('Flared pole horn','steel',[[(head[0]+r*math.cos(i*math.pi/8),head[1]-d,
                             zc+.035*d+r*math.sin(i*math.pi/8)) for i in range(16)]
                             for d,r in ((0,.072),(.10,.08),(.20,.145),(.32,.185))])
            b.rod('Horn mouth','dark',(head[0],head[1]-.322,zc+.011),(head[0],head[1]-.327,zc+.011),.155,16)
    objects=[]
    for name,(parts,feet) in zip(('Lamp','Lamps'),grouped):
        col=ctx.group(name,'Fixtures')
        objects+=feet.finish(col,ctx.mats)+parts.finish(col,ctx.mats)
    return objects
