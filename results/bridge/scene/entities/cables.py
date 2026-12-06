import numpy as np
from unrender.geometry import curves
from scene.layout import P, cable_x, grade

def centreline(side,index):
    a=P['near']+index*P['length']
    b=a+P['length']
    x0,x1=cable_x(side,a),cable_x(side,b)
    h0,h1=P['near_height'],P['far_height']
    if index != 0:
        # Return the jacket to an anchorage on the approach. The photograph
        # shows open sky through the far portal above the departing roadway.
        if index == -1:
            a,b=b-.42*P['length'],b
            h0,h1=1.0,P['near_height']
        else:
            b=a+.42*P['length']
            h0,h1=P['far_height'],1.0
        x0,x1=cable_x(side,a),cable_x(side,b)
        return curves.suspension((x0,a,h0+grade(x0,a)),(x1,b,h1+grade(x1,b)),
                                 sag=10,kind='parabola',segments=140)
    z0,z1=h0+grade(x0,a),h1+grade(x1,b)
    return curves.suspension((x0,a,z0),(x1,b,z1),sag=(h0+h1)/2-P['low'],kind='parabola',segments=320)

def build(ctx):
    col=ctx.group('Cables','Suspension')
    objects=[]
    for side in ('left','right'):
        parts=[centreline(side,i) for i in (-1,0,1)]
        axis=np.concatenate([parts[0],parts[1][1:],parts[2][1:]])
        for offset in (-P['pair_pitch']/2,P['pair_pitch']/2):
            objects.append(curves.tubes(col,side+' continuous main jacket',[axis+[offset,0,0]],
                           P['jacket_radius'],ctx.mats['jacket'],bevel_resolution=2))
    from scene.layout import ground_batch
    seats=ground_batch()
    for side in ('left','right'):
        for i,k in ((-1,0),(1,-1)):
            x,y,_=centreline(side,i)[k]
            seats.box('Side span anchorage','concrete',x-.51,x+.51,y-.95,y+.95,.21,1.24)
    return objects+seats.finish(col,ctx.mats)
