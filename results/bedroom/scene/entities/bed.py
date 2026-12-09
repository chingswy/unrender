"""Bed frame, filled pillow envelopes and a single two-sided folded duvet."""
import math

import bpy
from mathutils import Vector
from .sleep_loft import add_fill, support_lining
from unrender.geometry import quad, soft
from unrender.geometry.shapes import rounded_rect
from .sleep_geometry import bead, finish

LINEN = ('Oat upholstered linen',(.50,.448,.389))
WELT = ('Dark headboard welt',(.085,.070,.070))
CHARCOAL = ('Charcoal pillow ticking',(.076,.073,.078))
SHEET = ('Fitted sheet',(.43,.398,.37))
GREY = ('Smoke duvet face',(.245,.238,.243))
REVERSE = ('Charcoal duvet reverse',(.113,.108,.119))
FOOT = ('Recessed dark glide',(.065,.050,.045))


def panel_axis(size, radius, straight_sections):
    """Three stations on each half-corner preserve the six-segment sewn radius."""
    half = size / 2
    tangent = half - radius
    return ([-half + radius*i/3 for i in range(3)]
            + [-tangent + 2*tangent*i/straight_sections for i in range(straight_sections+1)]
            + [tangent + radius*i/3 for i in range(1,4)])


def padded(c,name,rows,color,upright=False):
    """Bridge the measured profiles and close both panels with a tangent-aligned grid."""
    verts,faces = [],[]
    rings = []
    cap_start = []
    for layer,(depth,w,h,r) in enumerate(rows):
        xs,ys = panel_axis(w,r,4),panel_axis(h,r,2)
        nx,ny = len(xs)-1,len(ys)-1
        perimeter = ([(i,0) for i in range(nx)] + [(nx,j) for j in range(ny)]
                     + [(i,ny) for i in range(nx,0,-1)] + [(0,j) for j in range(ny,0,-1)])
        cap = layer in (0,len(rows)-1)
        lattice = [(i,j) for j in range(ny+1) for i in range(nx+1)] if cap else perimeter
        indices = {}
        for i,j in lattice:
            x,y = xs[i],ys[j]
            dx,dy = abs(x)-(w/2-r),abs(y)-(h/2-r)
            if dx>1e-10 and dy>1e-10:
                # Map a corner square onto a quarter disk. Its straight inner
                # boundaries coincide with the rows and columns of the broad face.
                angle = math.pi/4*dy/dx if dx>=dy else math.pi/2-math.pi/4*dx/dy
                span = max(dx,dy)
                x = math.copysign(w/2-r+span*math.cos(angle),x)
                y = math.copysign(h/2-r+span*math.sin(angle),y)
            indices[i,j] = len(verts)
            verts.append((x*(1-.021*(y/h+.5)**2),depth,y+.460) if upright else
                         (x,y-.004-.009*(y/h+.5),depth))
        rings.append([indices[k] for k in perimeter])
        if cap:
            cap_start.append(len(faces))
            for j in range(ny):
                for i in range(nx):
                    faces.append((indices[i,j],indices[i+1,j],indices[i+1,j+1],indices[i,j+1]))
    for lower,upper in zip(rings,rings[1:]):
        quad.bridge_rings(faces,lower,upper)
    obj=quad.cage(c.collection,name,verts,faces,levels=0)
    for start in cap_start:
        for face in obj.data.polygons[start:start+nx*ny]:
            face.use_smooth=False
    return finish(c,obj,name,color)


def foundation(c):
    stages=[(.039,1.495,1.845,.078),(.042,1.518,1.869,.084),
            (.051,1.538,1.890,.092),(.069,1.548,1.902,.100),
            (.199,1.548,1.902,.100),(.222,1.542,1.891,.096),
            (.236,1.522,1.870,.091),(.239,1.503,1.851,.087)]
    stages += [(.239,1.342,1.670,.049),(.233,1.328,1.656,.047),
               (.052,1.328,1.656,.047),(.039,1.342,1.670,.049)]
    rings = []
    for z,w,h,r in stages:
        rings.append([(x,y-.004-.076*(y/h+.5),z) for x,y in rounded_rect(w,h,r)])
    rail = quad.skin(c.collection,'Upholstered rails',rings,loop=True,levels=0)
    finish(c,rail,rail.name,LINEN)
    for face in rail.data.polygons:
        if abs(face.normal.z)>.999: face.use_smooth=False
    timber=('Foundation timber',(.246,.161,.099))
    for x in (-.650,0,.650):
        finish(c,c.box('Slat bearer',(x,-.042,.181),(.039,1.707,.064),.003),
               'Slat bearer',timber)
    for j in range(12):
        y=-.839+j*(1.60/11)
        finish(c,c.box('Support slat',(0,y,.2245),(1.346,.082,.023),.002),
               'Support slat',timber)
    return rail


def pillow(c,cx,supports):
    nx,ny = 24,16
    verts,faces = [],[]
    # Two panels joined at a four-sided seam, a fuller rear half propped on the headboard.
    for top in (False,True):
        for j in range(ny+1):
            v = 2*j/ny-1
            for i in range(nx+1):
                u = 2*i/nx-1
                x = .293*u*(.960+.040*v*v)
                y = .154*v*(.955+.045*u*u)
                fullness = max(0,(1-u*u)*(1-v*v))**.62
                dart = .0035*math.sin(26*u+8*v)*math.exp(-((abs(v)-.77)/.19)**2)*fullness
                seam = .450+.034*v+.006*math.sin(4*u+v)+.004*u*v
                if top:
                    z = seam+.112*fullness+dart+.024*fullness*(v+.35)
                else:
                    z = max(.373, seam-.100*fullness)
                verts.append((cx+x,y+.718,z))
    pitch = nx+1
    count = pitch*(ny+1)
    for j in range(ny):
        for i in range(nx):
            a = j*pitch+i
            face = (a,a+1,a+1+pitch,a+pitch)
            faces.extend([face[::-1],tuple(k+count for k in face)])
    ring = list(range(nx+1))+[j*pitch+nx for j in range(1,ny+1)]
    ring += [ny*pitch+i for i in reversed(range(nx))]
    ring += [j*pitch for j in reversed(range(1,ny))]
    # A narrow sewn boxing strip avoids coincident front and back boundary vertices.
    for k in ring:
        x,y,z = verts[k]; verts[k] = (x,y,z-.0018)
        x,y,z = verts[k+count]; verts[k+count] = (x,y,z+.0018)
    for k,a in enumerate(ring):
        b = ring[(k+1)%len(ring)]
        faces.append((a,b,b+count,a+count))
    obj = finish(c,c.mesh('Pillow',verts,faces,smooth=True),'Pillow',CHARCOAL)
    for support in supports:
        if not any(m.type=='COLLISION' for m in support.modifiers):
            support.modifiers.new('Pillow contact','COLLISION')
        support.collision.thickness_outer=.002
    sim = obj.modifiers.new('Settle filled ticking','CLOTH')
    sim.settings.quality=6
    sim.settings.mass=.012
    sim.settings.use_pressure=True
    sim.settings.uniform_pressure_force=3.8
    sim.settings.bending_stiffness=.75
    sim.collision_settings.distance_min=.002
    sim.point_cache.frame_start,sim.point_cache.frame_end=1,6
    s=bpy.context.scene
    for frame in range(1,7):
        s.frame_set(frame)
    with bpy.context.temp_override(object=obj,active_object=obj,selected_objects=[obj]):
        bpy.ops.object.modifier_apply(modifier=sim.name)
    s.frame_set(1)
    sub=obj.modifiers.new('Pillow panel smoothing','SUBSURF')
    sub.levels=sub.render_levels=1
    soft.drop(obj,supports[:1],clearance=.0002)
    obj.location.z += .054
    return obj, [k+count for k in ring], count


def seat_pillow(c,obj,seam_ids,panel_vertices,blanket):
    """Let the fill load a broad contact patch on the settled, folded blanket."""
    bpy.context.view_layer.update()
    tree=soft.surface_tree([blanket])
    matrix=obj.matrix_world.copy()
    inv=matrix.inverted()
    gaps=[]
    bottom=list(obj.data.vertices)[:panel_vertices]
    for vertex in bottom:
        p=matrix@vertex.co
        hit=tree.ray_cast(p+Vector((0,0,.2)),Vector((0,0,-1)),.5)[0]
        if hit is not None:
            gaps.append(p.z-hit.z)
    if gaps:
        compression=max(0,min(gaps)+.016)
        for vertex in obj.data.vertices:
            vertex.co.z-=compression
        for vertex in bottom:
            p=matrix@vertex.co
            hit=tree.ray_cast(p+Vector((0,0,.2)),Vector((0,0,-1)),.5)[0]
            if hit is not None and p.z<hit.z+.0005:
                vertex.co.z=(inv@hit).z+.0005
    bpy.context.view_layer.update()
    evaluated=obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    path=[evaluated.data.vertices[k].co+obj.location for k in seam_ids]
    bead(c,'Pillow sewn edge',path,.0013,CHARCOAL,closed=True)



def bend(d, radius):
    if d <= 0:
        return d,0
    angle = min(d/radius,math.pi/2)
    return radius*math.sin(angle), radius*(1-math.cos(angle))+max(0,d-radius*math.pi/2)


def duvet(c,supports):
    nx = 56
    # A continuous strip runs from the foot around a U-bend at the head, then
    # returns footwards on its charcoal reverse. The last row is the free folded edge.
    nbody, nbend, nflap = 52,4,16
    verts,faces,pins,reverse_faces,flat_uv = [],[],[],[],[]
    for j in range(nbody+nbend+nflap+1):
        for i in range(nx+1):
            u = 2*i/nx-1
            flatx = .903*u
            head = .849-.009*u*u+.004*math.sin(3.3*u)
            tip = .170+.058*flatx+.016*math.sin(5*u)
            if j<=nbody:
                t = j/nbody
                y = (-1.025+.108*abs(u)**12+.017*math.sin(6*u+.5))*(1-t)+head*t
                layer = 0
            elif j<=nbody+nbend:
                a = math.pi*(j-nbody)/nbend
                y = head+.012*math.sin(a)
                layer = .012*(1-math.cos(a))
            else:
                t = (j-nbody-nbend)/nflap
                y = head*(1-t)+tip*t
                layer = .024+.006*math.sin(2.8*u+.8)*t
            # Bend around the closest point of a rounded mattress footprint.
            # The signed-distance normal rotates continuously through the foot corners.
            corner=.092
            headward=min(1,max(0,(y+.15)/.48))
            side0=.703+.004*math.sin(4*y+.2)
            if u<0:
                # The softer head-end fold needs a narrower shoulder to clear the cabinet niche.
                side0+=.011*headward-.013*(1-headward)
            qx=abs(flatx)-side0+corner
            qy=-y-.850+corner
            ax,ay=max(0,qx),max(0,qy)
            radial=math.hypot(ax,ay)
            d=radial+min(max(qx,qy),0)-corner
            wx,wy=(ax/radial,ay/radial) if radial else (1,0)
            horiz,down=bend(d,.057)
            retreat=max(0,d-horiz)
            x=flatx-math.copysign(wx*retreat,flatx)
            yp=y+wy*retreat
            ex=max(0,(abs(flatx)-.646)/.257)
            ey=max(0,(-y-.776)/.264)
            z=.391-down+layer
            flat_uv.append(((flatx+.95)/1.90,(y+1.08)/2.0))
            waves=(.009*math.sin(12*x+6*y+.9*math.sin(5*y))+
                   .005*math.sin(19*x-10*y+2*math.cos(3*x))+
                   .003*math.cos(30*x+12*y))
            z += waves*(.64+.36*ex)+.008*math.sin(24*y+4*u)*ex
            x += math.copysign(1,x)*ex*(.009*math.sin(20*y+2.1*u)+.005*math.sin(36*y))
            yp += ey*(.009*math.sin(24*x+7*y)+.005*math.cos(15*x))
            verts.append((x,yp,z))
            if j==nbody and abs(u)<.63:
                pins.append(len(verts)-1)
        if j:
            for i in range(nx):
                k = (j-1)*(nx+1)+i
                faces.append((k,k+1,k+nx+2,k+nx+1))
                if j>nbody+nbend//2:
                    reverse_faces.append(len(faces)-1)
    obj=finish(c,c.mesh('Duvet with foot drop',verts,faces,smooth=True),'Duvet with foot drop',GREY)
    finish(c,obj,obj.name,REVERSE)
    for k in reverse_faces:
        obj.data.polygons[k].material_index=1
    soft.settle(obj,supports,frames=7,pins=pins,quality=7,mass=.018,
                bending=.98,thickness=.0028,self_collision=True)
    sub=obj.modifiers.new('Smooth cloth folds','SUBSURF')
    sub.levels=sub.render_levels=2
    add_fill(obj,(nbody+1)*(nx+1),(nbody+nbend)*(nx+1),flat_uv)
    thick=obj.modifiers.new('Quilted loft and bound hems','SOLIDIFY')
    thick.thickness=.009
    thick.offset=0
    thick.use_even_offset=False
    support_lining(obj,supports[0])
    # Stitch the label to the evaluated foot hem so it follows the final cloth.
    # Keep both label stitches at their measured pattern coordinates when
    # changing the sewing grid. Interpolate along the frozen foot hem.
    def hem_point(fraction):
        station=fraction*nx
        k=math.floor(station)
        return obj.data.vertices[k].co.lerp(obj.data.vertices[k+1].co,station-k)
    a=hem_point(5/48)
    lip=hem_point(5.76/48)-a
    reach=(-.019,-.022,-.005)
    d=Vector(reach)
    origin=a+Vector((0,.002,.002))
    tab=c.mesh('Folded foot label',[origin,origin+lip,origin+lip+d,origin+d],[(0,1,2,3)])
    finish(c,tab,tab.name,('Black woven label',(.018,.016,.020)))
    hem=tab.modifiers.new('Label thickness','SOLIDIFY')
    hem.thickness=.0017
    return obj


def build(c):
    for x in (-.67,.67):
        for y in (-.82,.82):
            foot=c.cylinder('Recessed bed foot',x,y,0,.051,.046,.041)
            finish(c,foot,foot.name,FOOT)
    rail=foundation(c)
    head=padded(c,'Headboard',[(.871,1.464,.806,.044),(.872,1.508,.850,.050),
                   (.878,1.539,.879,.054),(.891,1.550,.890,.058),
                   (.960,1.550,.890,.058),(.973,1.540,.880,.053),
                   (.978,1.516,.856,.047)],LINEN,True)
    rim=rounded_rect(1.540,.881,.054)
    bead(c,'Headboard perimeter piping',[(x*(1-.021*(y/.881+.5)**2),.879,y+.460) for x,y in rim],.0028,WELT,closed=True)
    stitch=[]
    for i in range(449):
        x=-.658+1.316*i/448
        stitch.append((x,.8704,.743+(.00225 if i%2 else -.00225)))
    bead(c,'Continuous zigzag embroidery',stitch,.00088,WELT,sides=4)
    for x in (-.660,.660):
        terminal=[(x+(.00185 if i%2 else -.00185),.8703,.734+.0020*i) for i in range(11)]
        bead(c,'Stitch end bar',terminal,.00093,WELT,sides=6)
    mattress=padded(c,'Mattress',[(.236,1.444,1.698,.069),(.241,1.466,1.732,.079),
                    (.255,1.495,1.762,.087),(.331,1.499,1.766,.089),
                    (.353,1.488,1.751,.085),(.364,1.459,1.724,.077),
                    (.365,1.432,1.701,.070)],SHEET)
    pillows=[pillow(c,x,[mattress,head]) for x in (-.306,.306)]
    blanket=duvet(c,[mattress,rail,head,*[p[0] for p in pillows]])
    for obj,seam_ids,count in pillows:
        seat_pillow(c,obj,seam_ids,count,blanket)
    return c.objects
