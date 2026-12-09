"""Closed upholstery cages, edge welts and turned hardware shared by the two seats."""
import math

import bpy
from mathutils import Vector
from unrender.geometry import quad, shapes


def material(name, color, roughness=.48, metal=0):
    mat = bpy.data.materials.get(name)
    if mat:
        return mat
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*color, 1)
    mat.use_nodes = True
    shader = mat.node_tree.nodes['Principled BSDF']
    shader.inputs['Base Color'].default_value = mat.diffuse_color
    shader.inputs['Roughness'].default_value = roughness
    shader.inputs['Metallic'].default_value = metal
    return mat


def skin(ctx, name, rings, mat, level=2, loop=False):
    return ctx.finish(quad.skin(ctx.collection, name, rings, levels=level, loop=loop, material=mat), name)


def lathe(ctx, name, profile, mat, sides=16, level=1):
    return ctx.finish(quad.lathe(ctx.collection, name, profile, segments=sides,
                                  levels=level, material=mat), name)


def repeat(ctx, prototype, name, pos, angle=0):
    obj = prototype.copy()
    ctx.finish(obj, name)
    obj.location = pos
    obj.rotation_euler.z = angle
    return obj


def round_section(halfwidth, halfheight):
    # Supporting diagonals keep a cast rectangular section with a small corner radius.
    return [(x*halfwidth, y*halfheight) for x,y in
            [(-.84,-1),(.84,-1),(1,-.78),(1,.78),(.84,1),(-.84,1),(-1,.78),(-1,-.78)]]


def star(ctx, radius, phase, office, paint, trim, tread):
    hubtop = .132 if office else .090
    hubbase = .065 if office else .046
    r = .034 if office else .031
    lathe(ctx, 'Cast five-way socket', [(r*.87,hubbase),(r,hubbase+.003),
          (r,hubtop-.014),(r*.83,hubtop-.004),(r*.58,hubtop)], paint)
    sections = ([(.016,.087,.021,.019),(.033,.088,.023,.019),
                 (.071,.086,.021,.018),(radius-.018,.070,.0135,.016),
                 (radius-.003,.069,.013,.015),(radius,.069,.012,.014)]
                if office else
                [(.012,.073,.020,.021),(.034,.073,.019,.021),(.071,.070,.017,.019),
                 (radius-.025,.041,.011,.014),(radius-.008,.038,.011,.014),
                 (radius,.038,.010,.013)])
    rings = [[(x,y,z+dz) for y,dz in round_section(hw,hh)] for x,z,hw,hh in sections]
    ray = skin(ctx, 'Tapered star ray', rings, paint)
    if not office:
        ray.data.materials.append(trim)
        # The fourth-to-fifth section edge follows the polished top of each ray.
        for f in ray.data.polygons[:(len(rings)-1)*8]:
            if f.index % 8 == 4:
                f.material_index = 1
    def glide():
        ob = lathe(ctx,'Levelling glide',[(.011,0),(.014,0),(.015,.002),
                (.015,.004),(.014,.0055),(.011,.006),(.011,.009),
                (.008,.010),(.008,.024),(.011,.025),(.011,.033)],paint)
        ob.data.materials.append(trim)
        for f in ob.data.polygons:
            if .0015 < f.center.z < .0055:
                f.material_index = 1
        return [(ob,Vector((0,0,0)))]
    def caster():
        # Each shroud spans two independently treaded wheels. The skirt ends above the floor.
        parts=[]
        pin=lathe(ctx,'Caster swivel stem',[(.007,.039),(.008,.040),(.008,.059),
                                             (.010,.060),(.010,.067)],trim)
        parts.append((pin,Vector((0,0,0))))
        # Across-axle profiles have a flat tread centre and a rounded hub insert.
        wheel=lathe(ctx,'Caster tyre',[(.013,-.007),(.020,-.007),(.024,-.005),
                    (.024,.005),(.020,.007),(.014,.007)],tread,24,2)
        wheel.data.materials.append(paint)
        for face in wheel.data.polygons:
            if abs(face.center.z)>.0067:
                face.material_index=1
        wheel.rotation_euler.x=math.pi/2
        twin=repeat(ctx,wheel,'Caster tyre',(0,0,0))
        # After subdivision this axle height puts the two tread centres on the floor.
        parts.extend([(wheel,Vector((.004,-.016,.023833334))),
                      (twin,Vector((.004,.016,.023833334)))])
        # A closed arched fender over the wheels, open below the axle.
        rings=[]
        for deg in [0,3,14,34,60,90,120,146,166,177,180]:
            a=math.radians(deg)
            pts=[]
            for y,dr in round_section(.024,.0022):
                rad=.027+dr
                pts.append((.004+rad*math.cos(a),y,.019+rad*math.sin(a)))
            rings.append(pts)
        hood=skin(ctx,'Caster fender',rings,paint,1)
        parts.append((hood,Vector()))
        return parts
    feet=caster() if office else glide()
    for k in range(5):
        a=math.radians(phase+72*k)
        arm=ray if k==0 else repeat(ctx,ray,'Tapered star ray',(0,0,0))
        arm.rotation_euler.z=a
        for proto,offset in feet:
            foot=proto if k==0 else repeat(ctx,proto,proto.name,(0,0,0))
            heading=math.radians([18,8,29,3,34][k]) if office else a
            foot.rotation_euler.z=heading
            foot.location=(radius*math.cos(a)+offset.x*math.cos(heading)-offset.y*math.sin(heading),
                           radius*math.sin(a)+offset.x*math.sin(heading)+offset.y*math.cos(heading),offset.z)


def perimeter(nx,ny):
    n=nx*ny
    return (list(range(nx))+[j*nx+nx-1 for j in range(1,ny)]+
            list(range(n-2,n-nx-1,-1))+[j*nx for j in range(ny-2,0,-1)])


def panel(ctx, name, bottom, top, nx, ny, mat, edge_rows=(), edge_mats=(), level=2, openings=()):
    """Joined twin grids. Extra edge rows are (depth fraction, outward rounding, material index)."""
    n=nx*ny
    verts=[Vector(p) for p in bottom+top]
    faces=[]
    edges={}
    for j in range(ny-1):
        for i in range(nx-1):
            if (i,j) in openings:
                continue
            k=j*nx+i
            face=(k,k+1,k+1+nx,k+nx)
            faces.extend([tuple(reversed(face)),tuple(n+v for v in face)])
            if openings:
                for a,b in zip(face,face[1:]+face[:1]):
                    if (b,a) in edges:
                        del edges[b,a]
                    else:
                        edges[a,b]=True
    border=perimeter(nx,ny)
    if openings:
        following=dict(edges.keys())
        border=[next(iter(following))]
        while following[border[-1]]!=border[0]:
            border.append(following[border[-1]])
        assert len(border)==len(edges)
    rings=[border]
    for t,rounding,idx in edge_rows:
        ring=[]
        for j,k in enumerate(border):
            along=verts[border[(j+1)%len(border)]]-verts[border[j-1]]
            normal=along.cross(verts[k+n]-verts[k]).normalized()
            ring.append(len(verts))
            verts.append(verts[k].lerp(verts[k+n],t)+normal*rounding)
        rings.append(ring)
    rings.append([v+n for v in border])
    start=len(faces)
    for a,b in zip(rings,rings[1:]):
        quad.bridge_rings(faces,a,b)
    obj=ctx.finish(quad.cage(ctx.collection,name,verts,faces,levels=level,material=mat),name)
    for m in edge_mats:obj.data.materials.append(m)
    if edge_mats:
        for i,idx in enumerate([r[2] for r in edge_rows]+[0]):
            for f in obj.data.polygons[start+i*len(border):start+(i+1)*len(border)]:
                f.material_index=idx
    return obj


def welt(ctx, name, points, radius, mat, loop=True):
    return ctx.finish(shapes.welt(ctx.collection, name, points, radius, mat, loop), name)
