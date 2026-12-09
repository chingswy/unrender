"""Cut and hang the overshirt with its continuous back towards the room."""
from math import atan2, cos, exp, pi, sin, tau

from mathutils import Vector
from mathutils.bvhtree import BVHTree


def ease(a):
    a=max(0,min(1,a))
    return a*a*(3-2*a)


def mix(a,b,f):
    return a+(b-a)*f


def section(t,u):
    """Horizontal back and two open front panels, in the garment's hanging frame."""
    neck=ease((t-.815)/.185)
    gap=.24+.77*neck
    angle=-pi/2+gap+u*(tau-2*gap)-1.57*neck
    x=cos(angle)
    y=sin(angle)
    # The back stands a few centimetres off the fronts. Broad bias folds run
    # across the whole panel, including the side seams.
    side=.080+.006*sin(pi*t)
    center=.071+.016*t
    width=mix(side,.031,ease((t-.735)/.265))
    s=mix(center,.094,neck)+width*x
    s+=.048*max(0,-x)*sin(pi*t)**.65
    relief=.008*sin(pi*t+.8*pi*x)*sin(2.4*pi*t+.6*x)+.010*sin(1.45*pi*x+.9*t)+.0045*cos(2.1*pi*x-1.5*t)
    depth=.103+.006*cos(3*t)+relief
    d=depth+.021*y/(.35+.65*abs(y))+.009*x
    d=mix(d,.50*s+.026*y,neck)
    hem=.489+.016*(x+1)/2+.105*ease((x-.15)/.80)+.006*cos(4*angle)
    crown=1.267+(.50*s-.050)*1.62-.003*cos(angle)**2
    z=mix(hem,1.266,t)+neck*(crown-1.266)
    z-=.022*abs(x)*sin(pi*t)
    return Vector((s,d,z))


def shoulder(pattern,grid,n,top):
    """Turn the last neck course over the wood and close the shoulder seam."""
    prev=[grid[i,top] for i in range(n+1)]
    pins=[]
    for factor in (.72,.65,.61):
        now=[]
        for k in prev[::2]:
            p=pattern.verts[k].lerp(Vector((.099,.055,1.267)),1-factor)
            p.z+=.0018
            now.append(pattern.vertex(p))
        for k in range(0,len(prev)-1,4):
            if len(prev)==n+1 and 36<=k<64:
                continue
            a,b,c,d,e=prev[k:k+5]
            f,g,h=now[k//2:k//2+3]
            for face in ([a,b,g,f],[b,c,d,g],[d,e,h,g]):
                pattern.face(face,'Shoulder saddle')
        pins+=now
        prev=now
    pole=pattern.vertex((.098,.054,1.270))
    pins.append(pole)
    for i in range(0,len(prev)-1,2):
        pattern.face([pole,prev[i],prev[i+1],prev[i+2]],'Shoulder saddle')
    return [k for k in pins if abs(pattern.verts[k].y-.50*pattern.verts[k].x)<.013]


def collar(pattern,grid,top):
    """The upper back neckline turns out into a soft pointed collar leaf."""
    shirt=BVHTree.FromPolygons(pattern.verts,pattern.faces)
    arc=list(range(36,65))
    prev=[grid[i,top] for i in arc]
    for t in (.06,.15,.26,.40,.58,.77,.95,1):
        now=[]
        for i in arc:
            u=(i-36)/28
            p=pattern.verts[grid[i,top]].copy()
            # Wide on the dropped side of the shoulder, short where the
            # turned stand rests on the peg.
            p.x=mix(p.x,.072*(1-u)-.009,t)-(.008+.043*u)*sin(pi*t)
            p.x-=.074*u*sin(pi*t)**.78*(1-t)**2
            p.y=mix(p.y,.135+.008*(1-u),1-exp(-4.2*t))
            p.z=mix(p.z,1.115-.066*u,t)+(.004+.020*u*(1-t))*sin(pi*t)
            hit=shirt.ray_cast(Vector((p.x,.35,p.z)),Vector((0,-1,0)),.6)[0]
            if hit is not None:
                p.y=max(p.y,hit.y+.005*ease(t/.18))
            now.append(pattern.vertex(p))
        for j in range(len(arc)-1):
            face=[prev[j],prev[j+1],now[j+1],now[j]]
            pattern.face(face,'Folded shirt collar',1,[(pattern.verts[k].x,pattern.verts[k].z) for k in face])
        prev=now


def sleeves(pattern,grid,holes,first,last):
    cuffs=[]
    for arm,(lo,hi) in enumerate(holes):
        border=([(i,first) for i in range(lo,hi)]+[(hi,j) for j in range(first,last)]+
                [(i,last) for i in range(hi,lo,-1)]+[(lo,j) for j in range(last,first,-1)])
        prev=[grid[k] for k in border]
        start=sum((pattern.verts[k] for k in prev),Vector())/len(prev)
        sign=1 if arm==0 else -1
        stations=[.016,.035,.06,.09,.125,.16,.20,.25,.31,.38,.45,.52,.59,.66,
                  .72,.77,.82,.85,.88,.897,.905,.919,.947,.983,1.]
        angles=[atan2((2*i-hi-lo)/(hi-lo),(2*j-last-first)/(last-first)) for i,j in border]
        for t in stations:
            # The sleeve heads turn away from the facing back. The inside sleeve
            # then slips behind it, with the buttoned sleeve falling to the outside.
            bend=min(1,t/.19)*pi/2
            out=Vector((sign,0,0))
            side=Vector((0,sign,0))
            down=Vector((0,0,-1))
            crown=start+out*(.057*sin(bend))+down*(.057*(1-cos(bend)))
            crown.y-=.004*ease(t/.20)
            end=Vector((.226,.051,.572) if arm==0 else (.053,.047,.557))
            drop=max(0,(t-.19)/.81)
            p=crown.lerp(end,drop)
            p.y-=(.041 if arm==1 else .053)*ease(drop/.19)*(1-drop)
            if arm==1:
                p.y-=.013*sin(pi*drop)**2
                p.x+=.025*ease((drop-.20)/.27)*(1-drop)
            p.x-=sign*.022*ease(drop/.33)*(1-.60*drop)
            p.z+=.005*sin(t*pi)
            axis=out*sin(bend)-down*cos(bend)
            tangent=out*cos(bend)+down*sin(bend)
            transition=ease(t/.16)
            now=[]
            for a,key in zip(angles,border):
                off=pattern.verts[grid[key]]-start
                cuff=ease((t-.82)/.09)
                width=(.035+.009*t)*(.97+.03*sin(4*t))
                depth=.0125+.003*sin(pi*t)
                folds=(.0023*cos(2*a-2*t)+.0009*sin(3*a+3*t))*(1-.7*cuff)
                welt=.0017*exp(-((t-.905)/.008)**2)
                v=p+tangent*off.dot(out)*(1-transition)
                v+=axis*mix(off.z,(width+welt)*cos(a),transition)
                v+=side*mix(off.dot(side),(depth+welt)*sin(a)+folds,transition)
                v.z+=.003*cos(a+.4)*transition*t
                now.append(pattern.vertex(v))
            for i in range(len(prev)):
                k=(i+1)%len(prev)
                pattern.face([prev[i],prev[k],now[k],now[i]],'Right sleeve' if arm==0 else 'Left sleeve',
                             1 if t>=.905 else 0,
                             [(col*.20/len(prev),pattern.verts[v].z) for col,v in
                              zip((i,i+1,i+1,i),(prev[i],prev[k],now[k],now[i]))])
            prev=now
        cuffs.append(prev)
    return cuffs


def draft_shirt(pattern):
    n=64
    rows=[0,.007,.018,.055,.095,.145,.20,.26,.32,.38,.44,.50,.56,.61,.65,
          .68,.696,.699,.702,.720,.750,.780,.809,.837,.865,.894,.920,.945,.967,.984,1.]
    holes=[(14,20),(44,50)]
    first,last=rows.index(.750),rows.index(.809)
    grid={(i,j):pattern.vertex(section(t,i/n)) for j,t in enumerate(rows) for i in range(n+1)}
    for j,t in enumerate(rows[:-1]):
        for i in range(n):
            if first<=j<last and any(lo<=i<hi for lo,hi in holes):
                continue
            piece='Back panel' if n//4<=i<3*n//4 else ('Left front' if i<n//4 else 'Right front')
            # Fell the yoke against the continuous back. Its narrow doubled edge
            # casts a seam shadow even with the view-layer material overridden.
            near=n//4<=i<3*n//4
            face=[grid[i,j],grid[i+1,j],grid[i+1,j+1],grid[i,j+1]]
            pattern.face(face,piece,2 if near and .696<=t<.702 else 0,
                         [(col*.38/n,pattern.verts[k].z) for col,k in zip((i,i+1,i+1,i),face)])
    for i in range(16,49):
        fade=min(1,(i-16)/3,(48-i)/3)
        pattern.verts[grid[i,rows.index(.699)]].y+=.0018*fade
    cuffs=sleeves(pattern,grid,holes,first,last)
    pins=shoulder(pattern,grid,n,len(rows)-1)
    collar(pattern,grid,len(rows)-1)
    leaf=pattern.pieces['Folded shirt collar']
    for i,v in enumerate(pattern.verts):
        pull=.53*max(0,.044-v.x) if i not in leaf else 0
        v.x+=(pull-.50*max(0,v.x-.132))*ease((v.z-.64)/.40)
        v.z-=.83*(max(0,v.x-.138)+max(0,.047-v.x))*ease((v.z-.85)/.20)
    # Rack coordinates. S follows the shoulder line and D points out from the back.
    pattern.verts=[Vector((.894*v.x+.448*v.y,.448*v.x-.894*v.y,v.z)) for v in pattern.verts]
    pattern.faces=[f[::-1] for f in pattern.faces]
    pattern.uv=[f[::-1] for f in pattern.uv]
    return pattern,pins,cuffs
