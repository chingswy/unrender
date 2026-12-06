"""Carved granite pier. All construction coordinates are metres below its cap."""
import math
import numpy as np
from mathutils import Vector
from unrender.geometry import quad
from scene.layout import CAP_SIDE, CENTER, DATA, FLOOR, RADII, RAIL_Z, SHAFT

HALF = SHAFT / 2
TOP = -.085
SOCKET_DEPTH = .032
# Each socket occupies a separate course on the axial face of the shaft.
LEVELS = [FLOOR, *(sum(pair)/2 for pair in zip(RAIL_Z[::-1], RAIL_Z[-2::-1])), TOP]


def install(obj):
    obj.location = CENTER
    obj.rotation_euler.z = DATA['yaw']
    return obj


def panel_rings():
    # Counterclockwise as seen on paper with Z up. The three shoulder heights
    # come from the rectified photo. Below the crop the study supplies the sill.
    center = -.005
    top = [(-.159,-.36), (-.159,-.326), (-.122,-.326), (-.122,-.287),
           (-.082,-.287), (-.082,-.249), (.082,-.249), (.082,-.287),
           (.122,-.287), (.122,-.326), (.159,-.326), (.159,-.36)]
    top = np.array([(x+center,z) for x,z in top])
    path = [top[0]]
    for a,b,c in zip(top,top[1:],top[2:]):
        start = b + .011*(a-b)/np.linalg.norm(a-b)
        end = b + .011*(c-b)/np.linalg.norm(c-b)
        for t in np.linspace(0,1,5):
            path.append((1-t)**2*start + 2*t*(1-t)*b + t*t*end)
    path.append(top[-1])
    path = np.array(path)
    u = np.r_[0,np.cumsum(np.linalg.norm(np.diff(path,axis=0),axis=1))]
    u /= u[-1]
    bottom = np.column_stack((center + (u-.5)*.318,np.full(len(path),-.741)))
    # Four vertical spans on the sides share edge vertices with the socket courses.
    def perimeter(upper, lower):
        mix = lambda a,b,t: (1-t)*a+t*b
        return np.array([*upper, *(mix(upper[-1],lower[-1],t) for t in (.25,.5,.75)),
                         *lower[::-1], *(mix(lower[0],upper[0],t) for t in (.25,.5,.75))])
    trace = perimeter(path,bottom)
    # Map each edge of the carving to its corresponding edge of the face.
    # Keep the upper grid outside each returning shoulder. A small arclength
    # term separates vertices along the vertical tangents.
    x = .985*(path[:,0]-center)*SHAFT/.318 + .015*(u-.5)*SHAFT
    face = perimeter(np.column_stack((x,np.full(len(x),TOP))),
                     np.column_stack((x,np.full(len(x),FLOOR))))
    n = len(path)
    face[n:n+3,1] = LEVELS[-2:0:-1]
    face[-3:,1] = LEVELS[1:-1]
    delta = np.roll(trace,-1,axis=0)-trace
    delta /= np.linalg.norm(delta,axis=1)[:,None]
    normal = np.column_stack((-delta[:,1],delta[:,0]))
    prev = np.roll(normal,1,axis=0)
    outward = (normal+prev)/(1+(normal*prev).sum(axis=1))[:,None]
    rings = [(face,0), (trace+.0025*outward,0), (trace+.0015*outward,.0028),
             (trace-.0007*outward,.006), (trace-.0024*outward,.0011)]
    return rings,n


def shaft(collection, material):
    vertices, faces, indices = [], [], {}
    def vertex(p):
        key = tuple(round(float(v),8) for v in p)
        if key not in indices:
            indices[key] = len(vertices)
            vertices.append(key)
        return indices[key]
    def face(points):
        faces.append(tuple(vertex(p) for p in points))
    def plane(rows, y):
        return [vertex((x,y,z)) for x,z in rows]

    rings,n = panel_rings()
    ids = [plane(rows,-HALF+depth) for rows,depth in rings]
    for a,b in zip(ids,ids[1:]):
        quad.bridge_rings(faces,a,b)
    # Fill the inset with horizontal quad strips. Keep the photographed edge
    # curved, including its short vertical tangents between the shoulders.
    inside,depth = rings[-1]
    upper,lower = inside[:n],inside[n+3:2*n+3][::-1]
    rows = []
    for j in range(5):
        row = (1-j/4)*upper + (j/4)*lower
        if 0 < j < 4:
            row[0],row[-1] = inside[-j],inside[n+j-1]
        rows.append(plane(row,-HALF+depth))
    def strip(a,b):
        faces.extend((a[i],a[i+1],b[i+1],b[i]) for i in range(len(a)-1))
    for a,b in zip(rows,rows[1:]):
        strip(a,b)
    # Bridge all front rim vertices around the top, bottom and plain lake face.
    x = rings[0][0][:n,0]
    for z in (TOP,FLOOR):
        strip([vertex((u,-HALF,z)) for u in x],[vertex((u,HALF,z)) for u in x])
    for z,z1 in zip(LEVELS,LEVELS[1:]):
        strip([vertex((u,HALF,z)) for u in x],[vertex((u,HALF,z1)) for u in x])
    # Each port is a real blind bore. The transition from four rectangle
    # corners to 32 circular vertices stays entirely in the flat face.
    for sign in (-1,1):
        for lo,hi,z,r in zip(LEVELS,LEVELS[1:],RAIL_Z[::-1],RADII[::-1]):
            ring = [vertex((sign*HALF,y,h)) for y,h in
                    [(-HALF,lo),(HALF,lo),(HALF,hi),(-HALF,hi)]]
            for count,radius,depth in [(8,r*2.0,0),(16,r*1.55,0),(32,r*1.06,0),
                                       (32,r*1.04,-SOCKET_DEPTH)]:
                nxt = [vertex((sign*(HALF+depth),radius*math.cos(a),z+radius*math.sin(a)))
                       for a in (-.75*math.pi+i*math.tau/count for i in range(count))]
                quad.bridge_rings(faces,ring,nxt)
                ring = nxt
            quad.close_ring(vertices,faces,ring)
    obj = quad.cage(collection,'Pier shaft',vertices,faces,levels=0,material=material)
    obj.data.polygons.foreach_set('use_smooth',[False]*len(obj.data.polygons))
    return install(obj)


def build(ctx):
    col = ctx['Post']
    stone = ctx.materials['stone']
    objects = [shaft(col,stone)]
    # Follow the bearing courses out to the underside of the lip, including
    # the upward return of the drip kerf. The last face is the foot bearing.
    profile = [(TOP,.402),(-.083,.418),(-.073,.418),(-.070,.428),
               (-.053,.433),(-.050,.439),(-.049,.448),(-.045,.451),
               (-.045,.455),(-.049,.457),(-.048,.460),(-.044,.466),
               (-.041,.477),(-.036,.487),(-.030,.496),(-.025,CAP_SIDE),
               (-.0016,CAP_SIDE),(0,.497)]
    rings = []
    for z,w in profile:
        h = w/2
        e = .0014
        rings.append([(x,y,z) for x,y in [(-h+e,-h),(h-e,-h),(h,-h+e),(h,h-e),
                                         (h-e,h),(-h+e,h),(-h,h-e),(-h,-h+e)]])
    # An inscribed four-corner grid keeps the flat top and bottom free of a fan.
    verts = [p for ring in rings for p in ring]
    faces = []
    for j in range(len(rings)-1):
        quad.bridge_rings(faces,list(range(j*8,j*8+8)),list(range(j*8+8,j*8+16)))
    for base in (0,len(verts)-8):
        for a in (0,2,4,6):
            p = Vector(verts[base+a])+Vector(verts[base+(a+1)%8])
            p *= .5
            verts.append((p.x*.7,p.y*.7,p.z))
        quad.bridge_rings(faces,list(range(base,base+8)),list(range(len(verts)-4,len(verts))))
        faces.append(tuple(range(len(verts)-4,len(verts))))
    obj = quad.cage(col,'Cap and drip',verts,faces,levels=0,material=stone)
    obj.data.polygons.foreach_set('use_smooth',[False]*len(faces))
    objects.append(install(obj))
    for sign in (-1,1):
        for i,(z,r) in enumerate(zip(RAIL_Z,RADII),1):
            rings = []
            for d,k in [(-.003,1.035),(0,1.035),(0,1.17),(.0016,1.19),
                        (.005,1.18),(.008,1.11),(.008,1.028),(.006,1.019),(-.003,1.019)]:
                rings.append([(sign*(HALF+d),r*k*math.cos(a),z+r*k*math.sin(a))
                              for a in (j*math.tau/32 for j in range(32))])
            obj = quad.skin(col,f'Socket {sign:+d} level {i}',rings,loop=True,levels=0,
                            material=ctx.materials['metal'])
            objects.append(install(obj))
    return objects
