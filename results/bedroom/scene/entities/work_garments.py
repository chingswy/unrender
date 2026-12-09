"""Sewn fronts, back, collar and hollow sleeves of the two hanging garments.

Pattern indices are shared at side, shoulder and armscye seams. Real garment
openings continue to the inner ply. The cloth solver works on the neutral
surface of the same pattern, so the two faces of the fabric move together.
"""
from pathlib import Path
from math import tanh, atan2, cos, exp, pi, sin, tau

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from unrender.geometry.garment import Pattern
from unrender.geometry.soft import seat_on_peg, settle
from scene.entities.work_forms import spin, swatch


def bell(value, center, width):
    return exp(-((value-center)/width)**2)


def smooth(x):
    x=max(0,min(1,x))
    return x*x*(3-2*x)


def stitch_tile():
    """A tileable pair of yarn legs in one stockinette stitch."""
    image=bpy.data.images.get('Cardigan / stitch height')
    if image:
        return image
    n=64
    v,u=np.mgrid[:n,:n].astype(float)/n
    height=np.zeros_like(u)
    for col in (-1,0,1):
        for row in (-1,0,1):
            for side in (-1,1):
                y=v-row-.50
                x=u-col-.5-side*(.16+.19*y)
                dist=(x/.13)**2+(y/.65)**4
                strand=np.exp(-dist*1.45)*(.94+.06*np.cos(22*np.pi*y+25*x))
                height=np.maximum(height,strand)
    pixels=np.ones((n,n,4),dtype='float32')
    pixels[:,:,:3]=height[:,:,None]
    image=bpy.data.images.new('Cardigan / stitch height',width=n,height=n)
    image.colorspace_settings.name='Non-Color'
    image.pixels.foreach_set(pixels.ravel())
    image.pack()
    return image


def fabric(name,color,knit):
    mat=swatch(name,color,.89 if knit else .80)
    nodes=mat.node_tree.nodes
    shader=nodes.get('Principled BSDF')
    shader.inputs['Sheen Weight'].default_value=.26 if knit else .18
    if nodes.get('Yarn relief'):
        return mat
    uv=nodes.new('ShaderNodeTexCoord')
    links=mat.node_tree.links
    if knit:
        yarn=nodes.new('ShaderNodeTexImage')
        yarn.image=stitch_tile()
        links.new(uv.outputs['UV'],yarn.inputs['Vector'])
        height=yarn.outputs['Color']
        dye=nodes.new('ShaderNodeValToRGB')
        for stop,scale in zip(dye.color_ramp.elements,(.50,1.18)):
            stop.color=(*(c*scale for c in color),1)
        links.new(height,dye.inputs[0])
        links.new(dye.outputs[0],shader.inputs['Base Color'])
    else:
        cotton=nodes.new('ShaderNodeTexImage')
        cotton.image=bpy.data.images.load(str(Path(__file__).resolve().parents[2]/'assets/surfaces/work_cotton_grain.jpg'),check_existing=True)
        cotton.image.colorspace_settings.name='Non-Color'
        scale=nodes.new('ShaderNodeVectorMath')
        scale.operation='MULTIPLY'
        scale.inputs[1].default_value=(.0033/0.048125,.0024/0.056,1)
        links.new(uv.outputs['UV'],scale.inputs[0])
        links.new(scale.outputs[0],cotton.inputs['Vector'])
        height=cotton.outputs['Color']
        dye=nodes.new('ShaderNodeValToRGB')
        for stop,factor in zip(dye.color_ramp.elements,(.73,1.18)):
            stop.color=(*(v*factor for v in color),1)
        links.new(height,dye.inputs[0])
        links.new(dye.outputs[0],shader.inputs['Base Color'])
        shader.inputs['Roughness'].default_value=.91
        shader.inputs['Specular IOR Level'].default_value=.24
    bump=nodes.new('ShaderNodeBump')
    bump.name='Yarn relief'
    bump.inputs['Strength'].default_value=.35 if knit else .16
    bump.inputs['Distance'].default_value=.00070 if knit else .00036
    links.new(height,bump.inputs['Height'])
    links.new(bump.outputs['Normal'],shader.inputs['Normal'])
    return mat


def cardigan_point(t,u):
    """The opening turns towards the shaft only at the peg. Lower down the two
    fronts overlap in projection and have different fall lengths and fold lines."""
    rx=.040+.007*sin(pi*t)
    ry=.057+.012*sin(pi*t)
    spread=smooth((t-.35)/.19)
    half=.27+.31*t+(.015+.025*t)*spread
    hem=.450+.112*(.5+.5*cos(tau*u+.4))+.041*sin(2*tau*u+.28)
    hem+=.117*smooth((u-.61)/.25)-.028*(1-smooth(u/.50))
    top=1.481
    neck=smooth((t-.80)/.20)
    a=-pi/2+half+.55*neck+u*(tau-2*(half+.55*neck))
    # The lower front rolls open towards the camera while the crown
    # keeps the slit around the supporting peg.
    turn=.64*(1-smooth((t-.56)/.155))*(1-spread)+.77*(1-smooth((t-.62)/.18))*spread
    a-=turn*(.5+.5*cos(tau*u))
    rx=rx*(1-neck)+.015*neck
    ry=ry*(1-neck)+.019*neck
    phase=.76*sin(4.4*t)+.38*sin(7.3*t+1)
    pleat=.27*cos(4*a+phase)+.13*cos(6*a-.63*phase)+.060*sin(8*a-.85*phase)
    relief=.008*bell(t,.21+.048*sin(2*a),.040)-.005*bell(t,.255+.043*sin(2*a),.036)
    relief+=.0036*cos(tau*16*u)*(1-smooth((t-.065)/.047))
    radial=1+pleat*(1-neck)
    z=hem+(top-hem)*t+.011*sin(2*a+phase)*sin(pi*t)
    if t==1:
        z=top-.0045*cos(a)**2
    return Vector(((rx*radial+relief*(1-neck))*cos(a),
                   (ry*radial+relief*(1-neck))*sin(a),z))


def hang_cardigan(point):
    # A cross-course moves as a unit. The sleeves stay sewn to the side seams
    # as the upper yoke follows the hook and the lower body twists under it.
    x,y,z=point
    high=1.481
    neck=smooth((z-(high-.15))/.125)
    yaw=1.40+.17*sin(3*z)+(.17-.17*sin(3*z))*neck
    cx=-.106-.006*sin(5*z)
    cy=.018+.010*sin(5*z)
    cx+=(-.093-cx)*neck
    cy+=(-.007-cy)*neck
    p=Vector((cx+x*cos(yaw)-y*sin(yaw),cy+x*sin(yaw)+y*cos(yaw),z))
    across=Vector((.894,.448,0))
    towards=Vector((.448,-.894,0))
    center=Vector((cx,cy,z))
    u=(p-center).dot(across)
    gather=.31*(1-neck)
    p-=across*gather*u
    # The lower hanging ends swing forward under the folded front.
    p+=towards*.068*(1-smooth((z-.42)/.26))
    p+=across*(.022*(1-neck))
    ease=bell(z,.79,.108)*smooth((-.015-p.y)/.042)
    p+=Vector((-.057,.019,0))*ease
    p.z-=.004*(1-smooth((z-.46)/.20))
    shaft=Vector((.9972,.0751,0))
    tip=Vector((-.093,-.007,high))
    over=max(0,(p-tip).dot(shaft))
    over=.021*tanh(over/.021)
    run=3.6*over*smooth((z-high+.145)/.134)
    p+=shaft*run
    p.z-=run*.986
    # The hanging shoulders open across the peg below the load-bearing ridge.
    width=.85*bell(z,1.367,.115)*(1-smooth((z-1.428)/.046))
    p+=across*min(0,p.dot(across)+.064)*width*(1-smooth((p.dot(across)+.095)/.040))
    p.x-=.008*bell(z,1.20,.054)
    return p


def hood(pattern,grid,rows,left,right,bottom,top):
    """Piece the hood into both shoulders and run its crown seam to the peg.
    The turned face opening hangs free below the back of the neck."""
    net={}
    towards=Vector((.448,-.894,0))
    for j in range(bottom,top+1):
        v=(rows[j]-rows[bottom])/(rows[top]-rows[bottom])
        center=sum((pattern.verts[grid[col,j]] for col in range(65)),Vector())/65
        for i in range(left,right+1):
            k=grid[i,j]
            if i in (left,right) or j==top:
                net[i,j]=k
                continue
            u=(i-left)/(right-left)
            reach=sin(pi*u)**1.2*sin(pi*(1-v)/2)
            p=pattern.verts[k].copy()
            outward=p-center
            outward.z=0
            p+=outward.normalized()*(.054*reach)
            p-=towards*(.014*reach)
            p.z-=.045*reach**1.7
            net[i,j]=pattern.vertex(p)
    for j in range(bottom,top):
        for i in range(left,right):
            face=[net[i,j],net[i+1,j],net[i+1,j+1],net[i,j+1]]
            uv=[(col*.36/64,pattern.verts[k].z) for col,k in zip((i,i+1,i+1,i),face)]
            pattern.face(face,'Knitted hood',1 if j==bottom else 0,uv)


def rolled_front(pattern,grid,rows,n):
    """Continuous turned front bands. They broaden into the shawl/point collar."""
    for side in (0,n):
        edge=[grid[side,j] for j in range(len(rows))]
        rings=[]
        for j,(t,k) in enumerate(zip(rows,edge)):
            tangent=(pattern.verts[grid[1 if side==0 else n-1,j]]-pattern.verts[k]).normalized()
            up=(pattern.verts[edge[min(j+1,len(rows)-1)]]-pattern.verts[edge[max(0,j-1)]]).normalized()
            outward=tangent.cross(up).normalized()*(1 if side==0 else -1)
            # The trim turns around the outside of the opening like a bound edge.
            collar=bell(t,.79,.15)
            width=.007+.003*smooth((t-.35)/.19)+.012*collar
            width*=1-.62*smooth((t-.89)/.085)
            if t>.974:
                break
            ring=[k]
            for f in (.28,.60,1):
                bend=pi*.44*f
                p=pattern.verts[k]+width*(-tangent*sin(bend)+outward*(1-cos(bend)))
                ring.append(pattern.vertex(p))
            rings.append(ring)
        for j,(low,high) in enumerate(zip(rings,rings[1:])):
            for i in range(len(low)-1):
                face=[low[i],high[i],high[i+1],low[i+1]]
                uv=[(i*.003,pattern.verts[low[i]].z),(i*.003,pattern.verts[high[i]].z),
                    ((i+1)*.003,pattern.verts[high[i+1]].z),((i+1)*.003,pattern.verts[low[i+1]].z)]
                pattern.face(face if side==0 else face[::-1],'Collar and front bands',1,uv if side==0 else uv[::-1])


def cardigan_sleeves(pattern,grid,arm_rows,holes,envelope):
    first,last=arm_rows
    cuffs=[]
    for arm,(lo,hi) in enumerate(holes):
        border=([(i,first) for i in range(lo,hi)]+[(hi,j) for j in range(first,last)]+
                [(i,last) for i in range(hi,lo,-1)]+[(lo,j) for j in range(last,first,-1)])
        prev=[grid[key] for key in border]
        origin=sum((pattern.verts[i] for i in prev),Vector())/len(prev)
        sign=1 if arm==0 else -1
        out=Vector((sign,0,0))
        side=Vector((0,sign,0))
        ends=[(.077,.021,.386),(-.095,-.017,.542)]
        end=Vector(ends[arm])
        angles=[atan2((2*i-hi-lo)/(hi-lo),(2*j-last-first)/(last-first)) for i,j in border]
        # Model the shoulder head, elbow bend, a cluster of gathered folds, and
        # the smaller cylindrical cuff. Extra courses at the cuff form its welt.
        stations=[.035,.075,.12,.175,.24,.30,.36,.42,.48,.54,.60,.655,.70,.735,
                  .77,.795,.82,.845,.87,.89,.903,.911,.923,.944,.967,.989,1]
        for t in stations:
            bend=min(1,t/.19)*pi/2
            turn=.065
            down=Vector((0,0,-1))
            v_axis=out*sin(bend)-down*cos(bend)
            direction=out*cos(bend)+down*sin(bend)
            p=origin+turn*(out*sin(bend)+down*(1-cos(bend)))
            drop=max(0,(t-.19)/.81)
            if drop:
                p=p.lerp(end,drop)
                p.y+=.010*sin(pi*drop)*sign
            radius=.034*(1+.12*sin(pi*t)-.19*smooth((t-.87)/.038))
            points=[]
            for a,(i,j) in zip(angles,border):
                local_phase=5.1*t+.9*sin(4.3*t)
                shape=.13*cos(3*a+local_phase)+.071*cos(5*a-.5*local_phase)
                # Elbow creases travel diagonally around the sleeve. The folds
                # open up at the back of the elbow and close on its inside.
                elbow=(.014*bell(t,.47+.093*cos(a+.25),.047)-.007*bell(t,.535+.092*cos(a+.4),.041))
                gathering=(.016*bell(t,.79+.040*sin(2*a),.035)-.0065*bell(t,.84+.035*sin(2*a),.029))
                cuff=t>=.911
                if cuff:
                    shape*=.40
                    shape+=.062*cos(9*a)
                r=radius*(1+shape)+elbow+gathering+.0019*bell(t,.913,.008)
                off=pattern.verts[grid[i,j]]-origin
                mix=smooth(t/.22)
                v=p+direction*off.dot(out)*(1-mix)
                v+=v_axis*(off.z*(1-mix)+r*cos(a)*(.93-.10*t)*mix)
                v+=side*(off.dot(side)*(1-mix)+r*sin(a)*mix)
                v.z+=mix*t*(.004*sin(2*a+2*t)+.006*cos(a))
                if arm==1:
                    v.z+=.052*cos(a+.6)*smooth((t-.70)/.30)
                points.append(v)
            # The sleeve is sewn to its armhole above the elbow and has ease
            # along the side seam. Preserve that gap through the first bend.
            shift=0
            for v in points:
                hit=envelope.ray_cast(v+out*.55,-out,1.1)[0]
                if hit is not None:
                    shift=max(shift,(hit-v).dot(out)+.022)
            now=[pattern.vertex(v+out*(shift*smooth(t/.18))) for v in points]
            for i in range(len(prev)):
                k=(i+1)%len(prev)
                pattern.face([prev[i],prev[k],now[k],now[i]],'Right sleeve' if arm==0 else 'Left sleeve',
                             1 if cuff else 0,
                             [(j*.21/len(prev),pattern.verts[v].z) for j,v in
                              zip((i,i+1,i+1,i),(prev[i],prev[k],now[k],now[i]))])
            prev=now
        cuffs.append(prev)
    return cuffs


def draft(knit):
    pattern=Pattern()
    if not knit:
        from scene.entities.work_overshirt import draft_shirt
        return draft_shirt(pattern)
    n=64
    rows=[0,.007,.023,.048,.071,.084,.095,.115,.14,.17,.20,.235,.27,.31,.35,.39,
          .43,.47,.51,.55,.59,.63,.67,.70,.728,.756,.784,.812,.84,.87,.90,.93,.955,.975,.99,1]
    # The cardigan sleeves share the armholes and fall to front and rear.
    holes=[(12,20),(44,52)]
    arm_rows=(rows.index(.728),rows.index(.812))
    grid={(i,j):pattern.vertex(cardigan_point(t,i/n)) for j,t in enumerate(rows) for i in range(n+1)}
    full=[(grid[i,j],grid[i+1,j],grid[i+1,j+1],grid[i,j+1]) for j in range(len(rows)-1) for i in range(n)]
    envelope=BVHTree.FromPolygons(pattern.verts,full)
    hood_lo,hood_hi=8,44
    hood_bottom,hood_top=rows.index(.84),rows.index(.99)
    for j in range(len(rows)-1):
        for i in range(n):
            if hood_bottom<=j<hood_top and hood_lo<=i<hood_hi:
                continue
            if arm_rows[0]<=j<arm_rows[1] and any(lo<=i<hi for lo,hi in holes):
                continue
            piece='Back panel' if n//4<=i<3*n//4 else ('Left front' if i<n//4 else 'Right front')
            if j>=hood_top and hood_lo<=i<hood_hi:
                piece='Knitted hood'
            face=full[j*n+i]
            uv=[(col*.36/n+.044*sin(pi*rows[row]),pattern.verts[k].z+.015*sin(col*tau/n)) for col,row,k in zip((i,i+1,i+1,i),(j,j,j+1,j+1),face)]
            pattern.face(face,piece,1 if j<5 else 0,uv)
    rolled_front(pattern,grid,rows,n)
    cuffs=cardigan_sleeves(pattern,grid,arm_rows,holes,envelope)
    # Sew the small shoulder saddle across the hook, reducing the course count
    # as the folded fabric turns over the tip.
    hook=Vector((0,0,1.474))
    high=1.481
    prev=[grid[i,len(rows)-1] for i in range(n+1)]
    pins=list(prev)
    for factor in (.72,.70,.66):
        now=[]
        for k in prev[::2]:
            p=pattern.verts[k].lerp(hook,1-factor)
            p.z=high+.002-.0012*((p.y-hook.y)/.014)**2
            now.append(pattern.vertex(p))
        for k in range(0,len(prev)-1,4):
            a,b,c,d,e=prev[k:k+5]
            f,g,h=now[k//2:k//2+3]
            for loop in ([a,b,g,f],[b,c,d,g],[d,e,h,g]):
                pattern.face(loop,'Shoulder saddle')
        pins+=now
        prev=now
    center=pattern.vertex((hook.x,hook.y,high+.0022))
    pins.append(center)
    for i in range(0,len(prev)-1,2):
        pattern.face([center,prev[i],prev[i+1],prev[i+2]],'Shoulder saddle')
    pattern.verts=[hang_cardigan(v) for v in pattern.verts]
    hood(pattern,grid,rows,hood_lo,hood_hi,hood_bottom,hood_top)
    across=Vector((.894,.448,0))
    for p in pattern.verts:
        p+=across*(.43*max(0,-.106-p.dot(across))*smooth((p.z-1.05)/.17))
    # Limit attachment to the strip immediately over the round tip.
    pins=[k for k in pins if abs(pattern.verts[k].y-(-.007))<.0095]
    return pattern,pins,cuffs


def garment(ctx,knit,obstacles):
    pattern,pins,cuffs=draft(knit)
    name='Long folded knit' if knit else 'Jacket body'
    mats=([fabric('Grey cardigan',(.42,.390,.372),True),fabric('Cardigan rib bands',(.36,.331,.313),True)]
          if knit else [fabric('Cream overshirt',(.72,.65,.49),False),fabric('Folded cotton bands',(.639,.558,.396),False),fabric('Felled yoke seam',(.54,.47,.35),False)])
    # The knit compresses where the yoke rests on the peg.
    def loft_weight(point):
        return 1 - .80*smooth((point.z-1.33)/.070)

    obj,remap=pattern.shell(ctx.mesh, name, mats, .0027 if knit else .0010,
                            uv_name='Knitting courses', uv_pitch=(.0033,.0024),
                            thickness_weight=loft_weight if knit else None)
    load_strip=[remap[i] for i in pins]
    obj.vertex_groups.new(name='Peg contact').add(load_strip,1,'REPLACE')
    # Solve the exact sewn pattern at its bending-neutral surface; the closed
    # inner and outer skins share its deformation at all seams and open rims.
    carrier=obj.copy()
    carrier.data=obj.data.copy()
    carrier.name=name+' neutral surface'
    carrier.modifiers.clear()
    ctx.collection.objects.link(carrier)
    try:
        settle(carrier,obstacles,isolate=True,frames=4 if knit else 3,pins=load_strip,
               self_collision=True,quality=9,mass=.052 if knit else .037,
               bending=6.0 if knit else 14.0,thickness=.0016 if knit else .0011)
        coords=[0.]*(3*len(carrier.data.vertices))
        carrier.data.vertices.foreach_get('co',coords)
        obj.data.vertices.foreach_set('co',coords)
        obj.data.update()
    finally:
        mesh=carrier.data
        bpy.data.objects.remove(carrier,do_unlink=True)
        bpy.data.meshes.remove(mesh)
    for idx,loop in enumerate(cuffs):
        obj.vertex_groups.new(name=f'Cuff opening {idx+1}').add([remap[i] for i in loop],1,'REPLACE')
    seat_on_peg(obj,obstacles[2 if knit else 4])
    if not knit:
        # Seat the button on the outside of the distal (photo-right) cuff.
        ring=[obj.data.vertices[remap[i]].co.copy() for i in cuffs[0]]
        face=Vector((.448,-.894,0))
        across=Vector((.894,.448,0))
        p=sum(ring,Vector())/len(ring)
        lateral=[v.dot(across) for v in ring]
        p+=across*(min(lateral)+.23*(max(lateral)-min(lateral))-p.dot(across))
        p.z+=.024
        tree=BVHTree.FromObject(obj,bpy.context.evaluated_depsgraph_get())
        hit,normal,_,_=tree.ray_cast(p+face*.04,-face,.080)
        if hit is None:
            hit,normal,_,_=tree.find_nearest(p)
        p=hit
        if normal.dot(face)<0:
            normal.negate()
        button=spin(ctx,'Cuff button',0,0,[(.0054,-.0016),(.0066,-.0012),(.0068,.0010),
                    (.0058,.002),(.0044,.0011)],swatch('Horn',(.31,.26,.17),.45),20)
        button.rotation_euler=normal.to_track_quat('Z','Y').to_euler()
        # A domed button spans several millimetres of curved fabric. Seat
        # its whole underside against the cuff along the surface normal.
        bpy.context.view_layer.update()
        evaluated=button.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
        rotation=button.rotation_euler.to_matrix()
        verts=[p+rotation@v.co for v in evaluated.vertices]
        faces=[tuple(poly.vertices) for poly in evaluated.polygons]
        def touches(height):
            surface=BVHTree.FromPolygons([v+height*normal for v in verts],faces)
            return bool(tree.overlap(surface))
        lower,upper=0.,.008
        for _ in range(16):
            height=(lower+upper)/2
            if touches(height):
                lower=height
            else:
                upper=height
        button.location=p+normal*(upper+.000008)+obj.location
    return obj
