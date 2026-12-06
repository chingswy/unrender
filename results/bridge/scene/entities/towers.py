import numpy as np
from scene.entities.cables import centreline
from scene.layout import P, cable_x, collection, grade, rect, Batch


def build(ctx):
    objects=[];piers=Batch()
    for n in (0,1):
        y=P['near']+n*P['length']
        left,right=(cable_x(s,y) for s in ('left','right'))
        h=P['far_height'] if n else P['near_height']
        base=grade((left+right)/2,y)
        col=ctx.group('Tower' if n else 'Tower station 0','Suspension')
        crown=collection('Tower summit' if n else 'Near summit',col)
        b=Batch();top=Batch()
        for side,x,sign in (('left',left,-1),('right',right,1)):
            foot=x+sign*1.5
            cx=x-sign
            levels=[(foot,0,5.9,10.0),(x-.65*sign,h*.48,5.2,7.0),(cx,h-2.02,4.9,5.7)]
            b.loft('Tapered tower leg','tower',[rect(px,y,base+z,w,d) for px,z,w,d in levels])
            piers.box('Lower tower piers','tower',foot-2.95,foot+2.95,y-5.,y+5.,-58,base)
            # Split the crown around the cable channel, keeping the fitted cable
            # centreline exposed over the top of the steel bearing.
            top.box('Saddle foundation','tower',cx-2.45,cx+2.45,y-2.85,y+2.85,base+h-2.02,base+h-1.72)
            for a,bx in ((cx-2.45,x-.55),(x+.55,cx+2.45)):
                top.loft('Concrete saddle cheeks','tower',[
                    rect((a+bx)/2,y,base+h+z,bx-a-inset,depth)
                    for z,inset,depth in ((-1.72,0,5.7),(1.94,0,5.7),(2.10,.15,5.55))])
            axis=np.concatenate([centreline(side,n-1),centreline(side,n)[1:]])
            for dx in (-P['pair_pitch']/2,P['pair_pitch']/2):
                rings=[]
                for d in (-2.78,-2.15,-1,0,1,2.15,2.78):
                    yy=y+d
                    xx=dx+np.interp(yy,axis[:,1],axis[:,0])
                    zz=np.interp(yy,axis[:,1],axis[:,2])
                    low=base+h-1.72
                    # Concave bearing groove touches the underside of a 0.145 m jacket.
                    section=[(-.159,low),(.159,low),(.159,zz-.038),(.128,zz-.069),
                             (.079,zz-.122),(0,zz-.145),(-.079,zz-.122),(-.128,zz-.069),(-.159,zz-.038)]
                    rings.append([(xx+u,yy,z) for u,z in reversed(section)])
                top.loft('Cast steel cable saddle','steel',rings)
        for f,thick in ((.495,4.8),(.902,5.6)):
            z=base+h*f
            part=top if f>.8 else b
            # Slightly deepen the beam at the column faces and chamfer both arrises.
            rings=[]
            for t,haunch in ((0,.85),(.095,.66),(.19,0),(.81,0),(.905,.66),(1,.85)):
                x=left+t*(right-left)
                half=2.59
                section=[(-half+.16,z-thick/2-haunch),(half-.16,z-thick/2-haunch),
                         (half,z-thick/2-haunch+.16),(half,z+thick/2-.14),
                         (half-.14,z+thick/2),(-half+.14,z+thick/2),(-half,z+thick/2-.14),
                         (-half,z-thick/2-haunch+.16)]
                rings.append([(x,y+u,v) for u,v in section])
            part.loft('Haunched crosshead','tower',rings)
        objects+=b.finish(col,ctx.mats)+top.finish(crown,ctx.mats)
    return objects+piers.finish(ctx.group('Lower piers','Suspension'),ctx.mats)
