"""Strip positions and speed-bar stations picked on the rectified road."""
import numpy as np
from mathutils import Matrix
from unrender.geometry import decals
from scene.layout import read, START, END

# Centre, lateral drift per metre, width in the measured approach.
STRIPES=[(-2.387,.00506,.142),(1.659,-.00482,.136),(5.635,-.01085,.125),(9.528,-.02173,.155)]
BARS=[
    [(4.91,6.15),(7.01,8.24),(9.11,10.25),(11.12,12.22),(12.98,14.14),
     (14.92,16.12),(16.79,18.02),(18.60,20.04),(20.54,21.77),(22.41,23.75),(24.39,25.69),(26.52,27.82)],
    [(5.97,7.06),(8.06,9.17),(10.08,11.22),(12.01,13.18),(13.86,15.06),
     (15.75,17.02),(17.65,18.98),(19.44,20.85),(21.29,22.68),(23.11,24.70),(24.99,26.52),(26.69,27.99)]]

def centre(index,y):
    x,s,_=STRIPES[index]
    return x+s*min(30.,max(5.,y))

def band(index,ys,width,offset=0):
    left=[(centre(index,y)+offset-width/2,y) for y in ys]
    right=[(centre(index,y)+offset+width/2,y) for y in reversed(ys)]
    return right+left

def build(ctx):
    col=ctx.group('Markings','Roadway')
    prior=read('scene/data/registration.json')['camera_start']
    current=read('scene/cameras.json')['photo']
    # Rotate the entire road survey about the optical centre as one rigid plane.
    plane=Matrix(current['camera_to_world']) @ Matrix(prior['camera_to_world']).inverted()
    objs=[]
    for i,(_,_,width) in enumerate(STRIPES):
        material=ctx.mats['shoulder' if i==3 else 'white']
        objs.append(decals.outlines(col,'Lane %d'%i,[band(i,[START,5,30,END],width)],material))
    for x in (-5.6,-9.6,-13.6,-17.6):
        objs.append(decals.dashes(col,'Opposing lane',END-START,.12,END-START,0,ctx.mats['white'],origin=(x,START,0)))
    for i,measured in enumerate(BARS):
        lead,last=measured[0][0],measured[-1][0]
        before=np.arange(lead-1.95,START,-1.95)[::-1]
        after=np.arange(last+1.95,END-1.14,1.95)
        intervals=[(y,y+1.14) for y in before]+measured+[(y,y+1.14) for y in after]
        offset=.305 if i==0 else -.251
        loops=[band(i,[a,b],.270,offset) for a,b in intervals]
        objs.append(decals.outlines(col,'Speed bars',loops,ctx.mats['white'],origin=(0,0,.0002)))
    for key in ('jin','shen'):
        reg=read('scene/data/'+key+'-placement.json')
        objs.append(decals.outlines(col,reg['character'],reg['loops'],ctx.mats['white'],origin=reg['origin']))
    for obj in objs:
        obj.matrix_world=plane @ Matrix.Translation(obj.location)
    return objs
