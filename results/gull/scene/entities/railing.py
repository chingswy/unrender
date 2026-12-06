"""Hollow rails seated in socket liners, with pierced flat stays and fillet welds."""
import math
from mathutils import Vector
from unrender.geometry import quad
from unrender.core.objects import mesh_object
from scene.entities.post import install
from scene.layout import BAY, RADII, RAIL_X, RAIL_Z, SHAFT


def tube(col, mat, i,z,r):
    a,b = SHAFT/2-.022, BAY-SHAFT/2+.022
    wall = .0023 if i == 1 else .0017
    profile = [(a+.001,r),(b-.001,r),(b,r-.00045),(b,r-wall+.0004),
               (b-.0007,r-wall),(a+.0007,r-wall),(a,r-wall+.0004),(a,r-.00045)]
    rings = [[(x,rad*math.cos(j*math.tau/32),z+rad*math.sin(j*math.tau/32))
              for j in range(32)] for x,rad in profile]
    return install(quad.skin(col,f'Tube {i}',rings,loop=True,levels=0,material=mat))


def stay(col,mat,x,name):
    # Flat bar broadside to the walkway, cut around each of the three through
    # tubes. Both sides of the bar carry a short circumferential weld.
    w,d = .028,.028
    bottom = RAIL_Z[-1]-.088
    verts,faces=[],[]
    def add(p):
        verts.append(p)
        return len(verts)-1
    def side(y):
        rows=[]
        for z,r in zip(RAIL_Z[:0:-1],RADII[:0:-1]):
            mid_hi = (z+RAIL_Z[2-len(rows)])*.5
            if not rows:
                lo=[add((x-w,y,bottom)),add((x+w,y,bottom))]
            else:
                lo=rows[-1][1]
            hi=[add((x-w,y,mid_hi)),add((x+w,y,mid_hi))]
            rect=[*lo,*hi[::-1]]
            ring=rect
            for n,k in [(8,1.17),(16,1.04),(32,1.012)]:
                nxt=[add((x+r*k*math.cos(a),y,z+r*k*math.sin(a)))
                     for a in (-.75*math.pi+j*math.tau/n for j in range(n))]
                quad.bridge_rings(faces,ring,nxt)
                ring=nxt
            rows.append((lo,hi,ring))
        last=rows[-1][1]
        top=[add((x+dx,y,RAIL_Z[0]-math.sqrt(RADII[0]**2-w*w))) for dx in (-w,w)]
        middle=[add((x+t*w,y,RAIL_Z[0]-math.sqrt(RADII[0]**2-(t*w)**2)))
                for t in (-.6,-.2,.2,.6)]
        quad.close_ring(verts,faces,[*last,top[1],*middle[::-1],top[0]])
        return [rows[0][0],*(row[1] for row in rows),top],[row[2] for row in rows],[top[0],*middle,top[1]]
    # The holes are bored along the tube axis X. Build initially in that plane,
    # then map the width to Y and the thickness to X for a transverse plate.
    a,holes_a,top_a=side(-d)
    b,holes_b,top_b=side(d)
    for left,right in zip(holes_a,holes_b):
        quad.bridge_rings(faces,left,right)
    for i in range(len(a)-1):
        for j in range(2):
            faces.append((a[i][j],a[i+1][j],b[i+1][j],b[i][j]))
    faces.append((*a[0],*b[0][::-1]))
    for i in range(len(top_a)-1):faces.append((top_a[i],top_a[i+1],top_b[i+1],top_b[i]))
    verts=[(x+y,p-x,z) for p,y,z in verts]
    # Upper edge is fish-mouthed to the underside of the handrail.
    bar=quad.cage(col,name,verts,faces,levels=0,material=mat)
    bar.data.polygons.foreach_set('use_smooth',[False]*len(faces))
    out=[install(bar)]
    for j,(z,r) in enumerate(zip(RAIL_Z[1:],RADII[1:]),2):
        for sign in (-1,1):
            rings=[]
            for s,k in [(0,1.14),(.0009,1.13),(.0038,1.025),(.004,1.0),(0,1.0)]:
                rings.append([(x+sign*(d+s),r*k*math.cos(a),z+r*k*math.sin(a))
                              for a in (i*math.tau/24 for i in range(24))])
            out.append(install(quad.skin(col,f'{name} weld {j} {sign:+d}',rings,loop=True,
                                         levels=0,material=mat)))
    # Fillets follow the saddle around the sides of the upper bar.
    for sign in (-1,1):
        rings=[]
        for y in [-w,-.75*w,-.5*w,0,.5*w,.75*w,w]:
            h=RAIL_Z[0]-math.sqrt(RADII[0]**2-y*y)
            rings.append([(x+sign*(d+dx),y,h+dz) for dx,dz in
                          [(-.0002,.0004),(.0035,.0004),(.002,-.0016),(0,-.0035)]])
        out.append(install(quad.skin(col,name+' saddle weld',rings,levels=0,material=mat)))
    return out


def run_mesh(col,name,parts):
    """One linkable copy of the complete local cage, retaining its material slots."""
    vertices,faces,indices,smooth,materials=[],[],[],[],[]
    for part in parts:
        mesh=part.data
        start=len(vertices)
        vertices.extend(v.co[:] for v in mesh.vertices)
        faces.extend(tuple(start+i for i in f.vertices) for f in mesh.polygons)
        slots=[]
        for material in mesh.materials:
            if material not in materials:materials.append(material)
            slots.append(materials.index(material))
        indices.extend(slots[f.material_index] for f in mesh.polygons)
        smooth.extend(f.use_smooth for f in mesh.polygons)
    obj=mesh_object(col,name,vertices,faces)
    for mat in materials:obj.data.materials.append(mat)
    obj.data.polygons.foreach_set('material_index',indices)
    obj.data.polygons.foreach_set('use_smooth',smooth)
    return install(obj)


def build(ctx,*,repeat=True):
    col,mat=ctx['Rail bay'],ctx.materials['metal']
    objects=[tube(col,mat,i,z,r) for i,(z,r) in enumerate(zip(RAIL_Z,RADII),1)]
    # The first upright is very close to the photographed socket. The far end
    # is unseen there and places the tie at the inset in the elevation studies.
    for x,name in [(SHAFT/2+.065,'Near stay'),(BAY-SHAFT/2-.202,'Far stay')]:
        objects.extend(stay(col,mat,x,name))
    if not repeat:return objects
    run=ctx['Rail run']
    copies=[]
    for label,parts,stations in [('Promenade pier',ctx['Post'].objects,range(-22,23)),
                                 ('Promenade span',objects,range(-22,22))]:
        first=run_mesh(run,label,parts)
        origin=first.location.copy()
        for k in stations:
            if k==0:continue
            if k==stations.start:
                obj=first
            else:
                obj=first.copy()
                run.objects.link(obj)
            obj.location=origin+Vector(RAIL_X*(k*BAY))
            copies.append(obj)
    return objects+copies
