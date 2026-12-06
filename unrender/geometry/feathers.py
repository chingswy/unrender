"""Feather geometry and surface grooming for Blender 5.1. Local +Y is root to tip, +Z outside.

Adapted from the spine, swept asymmetric barb surfaces and overlapping guide rows in
Laze's blender3d/references/feather-and-hair.md and examples/feather/build.py (Blender 3.3).
Here a small quad grid per vane has optional open splits; folded rows may follow a
curved surface in 3D. Dense contour tracts share one mesh through Geometry Nodes.
"""
from bisect import bisect_right
import math
import random

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree

from . import curves


def _ramp(values, t):
    """Evenly spaced samples, from root to tip or across a row."""
    if isinstance(values, (float,int)):
        return values
    p = max(0., min(1., t))*(len(values)-1)
    i = int(p)
    return values[i] + (values[min(i+1,len(values)-1)]-values[i])*(p-i)


def prototype(collection, name, *, left=(.02,.83,1.,.82,.47,.01),
              right=(.02,.56,.64,.48,.25,.01), width=.19, bare=.11,
              sweep=.75, bend=.02, bow=.026, camber=.16, splits=(), steps=20,
              paint=None, material=None):
    """Make a unit-length feather. Independent width profiles give relative half-vane sizes.

    width is the maximum full-width scale. bend is lateral tip sweep, bow is
    longitudinal arch, camber is cross curvature. splits are (side ±1, fraction
    along vane) pairs. paint(t, edge_fraction, side) gives linear RGB; side=0
    denotes the shaft. UV.v labels shaft stations and stays constant along a swept barb.
    """
    if not 0 < bare < 1 or width <= 0 or steps < 5:
        raise ValueError('Expected a positive width, bare fraction in (0,1) and at least five spans')
    for profile in (left,right):
        if len(profile) < 2 or min(profile) < 0 or max(profile) <= 0:
            raise ValueError('Each vane needs a nonnegative width profile')
    cuts = {-1:set(), 1:set()}
    for side,fraction in splits:
        if side not in cuts or not 0 < fraction < 1:
            raise ValueError('A split needs side ±1 and a fraction strictly inside the vane')
        cuts[side].add(max(1,min(steps-1,round(fraction*steps))))
    verts, faces, coords, colors = [], [], [], []
    groups = {}
    def add(p,t,u,side):
        verts.append(p)
        coords.append((.5+.5*side*u,t))
        rgb = paint(t,u,side) if paint else (.75,.72,.67)
        colors.append((*rgb,1.))
        return len(verts)-1
    def spine(t):
        return Vector((bend*t*t,t,bow*math.sin(math.pi*t)))
    # Calamus and rachis are one continuous capped tapered tube.
    tube = []
    for t in (0.,bare*.22,bare*.85,bare,*(bare+(1-bare)*f for f in (.18,.36,.58,.77,.92,1.))):
        r = width*(.006+.035*(1-t)**1.25)
        row = []
        for j in range(8):
            a = math.tau*j/8
            row.append(add(spine(t)+Vector((r*math.cos(a),0,r*.78*math.sin(a))),t,0,0))
        tube.append(row)
    for a,b in zip(tube,tube[1:]):
        for j in range(8):
            k=(j+1)%8
            faces.append((a[j],b[j],b[k],a[k]))
    for row in (tube[0],tube[-1][::-1]):
        # The two flat ends use a strip of three quads each.
        faces.extend(tuple(row[i] for i in ids) for ids in ((0,1,2,3),(0,3,4,7),(7,4,5,6)))
    groups['Calamus'] = sum(tube[:4],[])
    groups['Rachis'] = sum(tube[3:],[])
    for side,profile in ((-1,left),(1,right)):
        start = len(verts)
        last = None
        for i in range(steps+1):
            f = i/steps
            t = bare+(1-bare)*f
            span = .5*width*max(.002,_ramp(profile,f))
            def lane(u, gap=0.):
                p=spine(t)
                p.x += side*span*u
                p.y += min(sweep*span,.74*(1-t))*u*(.70+.30*u) + gap*u**2
                p.z += span*(camber*math.sin(math.pi*u)-.12*u*u)
                return add(p,t,u,side)
            split = i in cuts[side]
            row = [lane(u, -.16/steps if split else 0.) for u in (0,.32,.69,1.)]
            if last is not None:
                for j in range(3):
                    face=(last[j],last[j+1],row[j+1],row[j])
                    faces.append(face if side>0 else face[::-1])
            # Inner vane stays continuous. Duplicating the outer columns makes a real notch.
            last = row[:2]+[lane(u,.16/steps) for u in (.69,1.)] if split else row
        groups['Left vane' if side < 0 else 'Right vane'] = range(start,len(verts))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts,[],faces)
    mesh.update()
    mesh.polygons.foreach_set('use_smooth',[True]*len(faces))
    uv = mesh.uv_layers.new(name='Barbs')
    uv.data.foreach_set('uv',[v for loop in mesh.loops for v in coords[loop.vertex_index]])
    attr = mesh.color_attributes.new(name='Plumage',type='FLOAT_COLOR',domain='POINT')
    attr.data.foreach_set('color',[x for c in colors for x in c])
    obj = bpy.data.objects.new(name,mesh)
    collection.objects.link(obj)
    if material:
        mesh.materials.append(material)
    for group,indices in groups.items():
        obj.vertex_groups.new(name=group).add(list(indices),1.,'REPLACE')
    obj['vane_width'] = max(.5*width*(_ramp(left,i/steps)+_ramp(right,i/steps)) for i in range(steps+1))
    return obj


def material(name, *, barbs=108, contrast=.10, barb_sweep=0.):
    """Use the Plumage point colors and Barbs UV to shade subpixel barb ridges and pigment."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    tree = mat.node_tree
    nodes, link = tree.nodes, tree.links.new
    p = nodes.get('Principled BSDF')
    p.inputs['Roughness'].default_value=.72
    p.inputs['Sheen Weight'].default_value=.18
    color = nodes.new('ShaderNodeVertexColor')
    color.layer_name='Plumage'
    uv = nodes.new('ShaderNodeUVMap')
    uv.uv_map='Barbs'
    channel=nodes.new('ShaderNodeSeparateXYZ')
    link(uv.outputs[0],channel.inputs[0])
    wave=nodes.new('ShaderNodeMath')
    wave.operation='MULTIPLY'
    station = channel.outputs['Y']
    if barb_sweep:
        # The barbs advance towards the feather tip on either side of the shaft.
        signed = nodes.new('ShaderNodeMath')
        signed.operation = 'MULTIPLY_ADD'
        link(channel.outputs['X'],signed.inputs[0])
        signed.inputs[1].default_value = 2.
        signed.inputs[2].default_value = -1.
        span = nodes.new('ShaderNodeMath')
        span.operation = 'ABSOLUTE'
        link(signed.outputs[0],span.inputs[0])
        phase = nodes.new('ShaderNodeMath')
        phase.operation = 'MULTIPLY_ADD'
        link(span.outputs[0],phase.inputs[0])
        phase.inputs[1].default_value = -barb_sweep
        link(station,phase.inputs[2])
        station = phase.outputs[0]
    link(station,wave.inputs[0])
    wave.inputs[1].default_value=math.tau*barbs
    sine=nodes.new('ShaderNodeMath')
    sine.operation='SINE'
    link(wave.outputs[0],sine.inputs[0])
    gain=nodes.new('ShaderNodeMath')
    gain.operation='MULTIPLY_ADD'
    link(sine.outputs[0],gain.inputs[0])
    gain.inputs[1].default_value=contrast*.5
    gain.inputs[2].default_value=1-contrast*.5
    tint=nodes.new('ShaderNodeVectorMath')
    tint.operation='SCALE'
    link(color.outputs['Color'],tint.inputs[0])
    link(gain.outputs[0],tint.inputs['Scale'])
    link(tint.outputs[0],p.inputs['Base Color'])
    bump=nodes.new('ShaderNodeBump')
    bump.inputs['Distance'].default_value=.000012
    bump.inputs['Strength'].default_value=.14
    link(sine.outputs[0],bump.inputs['Height'])
    link(bump.outputs['Normal'],p.inputs['Normal'])
    return mat


def _frame(direction, normal):
    n=Vector(normal).normalized()
    d=Vector(direction)
    d=d-n*d.dot(n)
    if min(n.length,d.length)<1e-7:
        raise ValueError('A feather needs an outward normal and a nonparallel flow')
    d.normalize()
    return Matrix((d.cross(n),d,n)).transposed()


def fan(collection, name, master, *, root, count, length, width, angles, spread=0.,
        pitch=0., lift=0., direction=(0,1,0), normal=(0,0,1), parent=None):
    """Fan linked rectrices from a local landmark with independent editable poses.

    spread is the distance between the outer roots across the fan. Length, width,
    pitch, lift and angles accept ramps across the fan. Angles are in radians.
    """
    if count < 1 or spread < 0:
        raise ValueError('Supply a positive feather count and nonnegative root spread')
    basis = _frame(direction, normal)
    root = Vector(root)
    parts = []
    for i in range(count):
        t = i/(count-1) if count > 1 else .5
        h, w = _ramp(length,t), _ramp(width,t)
        if min(h,w) <= 0:
            raise ValueError('Fan feathers need positive dimensions')
        loc = root + basis.col[0]*((t-.5)*spread) + basis.col[2]*_ramp(lift,t)
        facing = basis @ Matrix.Rotation(_ramp(angles,t),3,'Z') @ Matrix.Rotation(_ramp(pitch,t),3,'X')
        scale = w/master['vane_width']
        ob = master.copy()
        collection.objects.link(ob)
        ob.name = f'{name} {i+1:02d}'
        ob.parent = parent
        ob.matrix_basis = Matrix.LocRotScale(loc,facing.to_quaternion(),(scale,h,scale))
        parts.append(ob)
    return parts


def row(collection, name, master, surface, guide, *, direction, count, length, width,
        fan=(0.,0.), lift=0., path=None):
    """Root feathers along an arc-length guide on an evaluated shell, parented in its local frame.

    guide is a local XYZ polyline, or a Blender curve (converted to surface space).
    direction is a local vector or (fraction, root, normal) -> vector. length,
    width and fan (radians) are scalar or evenly spaced ramps. The default shares
    the prototype mesh. Optional path(fraction, distance, root, tangent, normal)
    returns (centre, outward normal) in shell space, allowing fitted, individually
    editable flight feathers or overhanging tips. distance is in local metres.
    """
    if count < 1:
        raise ValueError('A feather row needs a positive count')
    graph=bpy.context.evaluated_depsgraph_get()
    surf=BVHTree.FromObject(surface,graph)
    if getattr(guide,'type',None)=='CURVE':
        inv=surface.matrix_world.inverted()
        guide=[inv @ Vector(p) for p in curves.centerline(guide)]
    guide=list(map(Vector,guide))
    distance=sum((b-a).length for a,b in zip(guide,guide[1:]))
    roots=curves.sample(guide,stations=[distance*(i/(count-1) if count>1 else .5) for i in range(count)])
    out=[]
    for i,p in enumerate(roots):
        f=i/(count-1) if count>1 else .5
        root,normal,_,_=surf.find_nearest(Vector(p))
        desired=direction(f,root,normal) if callable(direction) else direction
        basis=_frame(desired,normal)
        tangent=Quaternion(normal,_ramp(fan,f)) @ basis.col[1]
        basis=_frame(tangent,normal)
        h,w=_ramp(length,f),_ramp(width,f)
        if min(h,w)<=0:
            raise ValueError('Feather lengths and widths must be positive')
        cross=w/master['vane_width']
        ob=master.copy()
        ob.name=f'{name} {i+1:02d}'
        collection.objects.link(ob)
        ob.parent=surface
        if path is None:
            ob.matrix_basis=Matrix.LocRotScale(root+normal*lift,basis.to_quaternion(),(cross,h,cross))
        else:
            # Transport cross-sections along a fitted rail. Interpolate a small fixed
            # set of frames for the vane and shaft together, preserving their seams.
            rail=[path(f,h*j/16,root,tangent,normal) for j in range(17)]
            rail=[(Vector(c),Vector(n).normalized()) for c,n in rail]
            frames=[_frame(rail[min(j+1,16)][0]-rail[max(0,j-1)][0],n) for j,(_,n) in enumerate(rail)]
            ob.data=master.data.copy()
            ob.location=root
            for v in ob.data.vertices:
                x,y,z=v.co
                k=min(16.,max(0.,y*16))
                j=min(15,int(k))
                a=k-j
                c=rail[j][0].lerp(rail[j+1][0],a)
                across=frames[j].col[0].lerp(frames[j+1].col[0],a).normalized()
                outer=rail[j][1].lerp(rail[j+1][1],a).normalized()
                v.co=c-root+across*(x*cross)+outer*(z*cross+lift)
            ob.data.update()
        out.append(ob)
    return out


def _surface_samples(surface, count, mask, rng):
    """Area-weighted object-local surface samples with interpolated smooth normals."""
    graph=bpy.context.evaluated_depsgraph_get()
    mesh=surface.evaluated_get(graph).data
    mesh.calc_loop_triangles()
    triangles=list(mesh.loop_triangles)
    uv = mesh.uv_layers.active
    areas=[]
    total=0.
    for tri in triangles:
        total+=tri.area
        areas.append(total)
    if not total:
        raise ValueError('Groom surface has zero area')
    kept=0
    for _ in range(max(1000,count*100)):
        if kept==count:
            break
        tri=triangles[bisect_right(areas,rng.random()*total)]
        a,b,c=[mesh.vertices[j] for j in tri.vertices]
        u,v=math.sqrt(rng.random()),rng.random()
        weights=1-u,u*(1-v),u*v
        p=sum((v.co*w for v,w in zip((a,b,c),weights)),Vector())
        n=sum((v.normal*w for v,w in zip((a,b,c),weights)),Vector()).normalized()
        if rng.random()<mask(p,n):
            kept+=1
            binding = (sum((uv.data[k].uv*w for k,w in zip(tri.loops,weights)),Vector((0.,0.)))
                       if uv else None)
            yield p,n,binding
    if kept!=count:
        raise ValueError('Density mask could not supply the requested number of roots')


def guide_flow(guides, *, falloff):
    """Interpolate oriented local polylines using nearest-segment, inverse-distance weights."""
    if not guides or falloff<=0:
        raise ValueError('Supply flow guides and a positive blending distance')
    segments=[]
    for guide in guides:
        track=[]
        for a,b in zip(guide,guide[1:]):
            a,b=Vector(a),Vector(b)
            v=b-a
            if v.length_squared:
                track.append((a,v,v.length_squared,v.normalized()))
        if not track:
            raise ValueError('A flow guide needs distinct stations')
        segments.append(track)
    def sample(p,n):
        direction=Vector()
        for track in segments:
            nearest=math.inf
            for a,v,length2,tangent in track:
                t=max(0.,min(1.,(p-a).dot(v)/length2))
                d2=(a+t*v-p).length_squared
                if d2<nearest:
                    nearest,local=d2,tangent
            direction+=local/(nearest+falloff*falloff)**2
        tangent=direction-n*n.dot(direction)
        return tangent.normalized() if tangent.length>1e-8 else n.orthogonal().normalized()
    return sample


def _bind_down(hair, surface, uv_name, bindings, desired):
    """Convert evaluated groom coordinates to the rest space used by Blender's UV binding."""
    data = hair.data
    data.surface_uv_map = uv_name
    attr = data.attributes.new('surface_uv_coordinate','FLOAT2','CURVE')
    attr.data.foreach_set('vector',[a for uv in bindings for a in uv])
    surface.add_rest_position_attribute = True
    deform = bpy.data.node_groups.new(hair.name+' attachment','GeometryNodeTree')
    for io in ('INPUT','OUTPUT'):
        deform.interface.new_socket(name='Geometry',in_out=io,socket_type='NodeSocketGeometry')
    attach = deform.nodes.new('GeometryNodeDeformCurvesOnSurface')
    deform.links.new(deform.nodes.new('NodeGroupInput').outputs[0],attach.inputs[0])
    deform.links.new(attach.outputs[0],deform.nodes.new('NodeGroupOutput').inputs[0])
    hair.modifiers.new('Follow skin','NODES').node_group = deform

    # The node maps each strand from the original cage to the evaluated surface.
    # Measure that local affine transform with a root and its XYZ basis, then
    # invert it once so adding the modifier keeps the sculpted groom in place.
    desired = np.asarray(desired,dtype=np.float32).reshape(-1,4,3)
    roots = desired[:,:1]
    step = .01
    probes = roots + step*np.vstack((np.zeros(3),np.eye(3))).astype(np.float32)
    data.position_data.foreach_set('vector',probes.ravel())
    data.update_tag()
    graph = bpy.context.evaluated_depsgraph_get()
    deformed = np.empty_like(probes)
    hair.evaluated_get(graph).data.position_data.foreach_get('vector',deformed.ravel())
    axes = (deformed[:,1:]-deformed[:,:1])/step
    rest = roots + (desired-deformed[:,:1]) @ np.linalg.inv(axes)
    data.position_data.foreach_set('vector',np.ascontiguousarray(rest).ravel())
    data.update_tag()


def contour(collection, name, master, surface, *, flow, mask, count, length, width,
            seed=0, down=0., radius=.00005, offset=0., pitch=(.035,.11)):
    """Seed linked contour feathers on the evaluated shell with optional native Curves down.

    flow(p,n) and mask(p,n) use object-local coordinates. mask returns acceptance
    probability. Length/width are uniform ranges in metres. down gives a strand's
    length as a fraction of its feather. offset is the root elevation in metres;
    pitch is a range of lift angles in radians. Both tracts inherit the shell transform.
    A shell with an active UV map binds native hair roots through Blender's Deform
    Curves on Surface node. Rebuild the feather instances after editing the rest cage.
    """
    if (count<1 or down<0 or radius<=0 or pitch[0]>pitch[1] or not 0<length[0]<=length[1]
            or not 0<width[0]<=width[1]):
        raise ValueError('Check count, positive size ranges and down settings')
    rng=random.Random(seed)
    roots,rotations,scales=[],[],[]
    strands,radii,bindings=[],[],[]
    for p,n,binding in _surface_samples(surface,count,mask,rng):
        tangent=_frame(flow(p,n),n).col[1]
        tangent=Quaternion(n,rng.uniform(-.13,.13)) @ tangent
        basis=_frame(tangent,n)
        h,w=rng.uniform(*length),rng.uniform(*width)
        roots.append(p+n*(offset-w*.06))
        q=Quaternion(basis.col[0],rng.uniform(*pitch)) @ basis.to_quaternion()
        rotations.append(q.to_euler())
        scales.append((w/master['vane_width'],h,w/master['vane_width']))
        if down:
            if binding is not None:
                bindings.append(binding)
            long=h*down*rng.uniform(.7,1.3)
            side=basis.col[0]*rng.uniform(-.14,.14)
            for t in (0.,.24,.60,1.):
                strands.append(p+t*long*(tangent+side*t+n*(.19+.12*t)))
                radii.append(radius*(1-.97*t))
    mesh=bpy.data.meshes.new(name)
    mesh.from_pydata(roots,[],[])
    for label,values in (('groom_rotation',rotations),('groom_scale',scales)):
        attr=mesh.attributes.new(label,'FLOAT_VECTOR','POINT')
        attr.data.foreach_set('vector',[a for v in values for a in v])
    obj=bpy.data.objects.new(name,mesh)
    collection.objects.link(obj)
    obj.parent=surface
    group=bpy.data.node_groups.new(name,'GeometryNodeTree')
    for io in ('INPUT','OUTPUT'):
        group.interface.new_socket(name='Geometry',in_out=io,socket_type='NodeSocketGeometry')
    node,link=group.nodes.new,group.links.new
    source=node('GeometryNodeObjectInfo')
    source.inputs['Object'].default_value=master
    source.inputs['As Instance'].default_value=True
    inst=node('GeometryNodeInstanceOnPoints')
    link(node('NodeGroupInput').outputs['Geometry'],inst.inputs['Points'])
    link(source.outputs['Geometry'],inst.inputs['Instance'])
    for label,port in (('groom_rotation','Rotation'),('groom_scale','Scale')):
        att=node('GeometryNodeInputNamedAttribute')
        att.data_type='FLOAT_VECTOR'
        att.inputs['Name'].default_value=label
        link(att.outputs['Attribute'],inst.inputs[port])
    link(inst.outputs['Instances'],node('NodeGroupOutput').inputs['Geometry'])
    obj.modifiers.new('Contour feather instances','NODES').node_group=group
    hair=None
    if down:
        data=bpy.data.hair_curves.new(name+' down')
        data.add_curves([4]*count)
        data.position_data.foreach_set('vector',[a for p in strands for a in p])
        attr=data.attributes.new('radius','FLOAT','POINT')
        attr.data.foreach_set('value',radii)
        data.surface=surface
        hair=bpy.data.objects.new(data.name,data)
        collection.objects.link(hair)
        hair.parent=surface
        if bindings:
            evaluated = surface.evaluated_get(bpy.context.evaluated_depsgraph_get())
            _bind_down(hair,surface,evaluated.data.uv_layers.active.name,bindings,strands)
    return obj,hair


def rounded_outline(t, u, cap=.12, end_width=.67):
    """Return (shaft station, signed half-width) for a rounded feather outline.

    t runs from root (0) to apex (1), and u from one margin (-1) to the other
    (1). cap is the fractional length of the end curve. end_width is the
    retained fraction of the full web width at the distal section.
    """
    root = .08+.92*math.sin(min(1.,t/.36)*math.pi/2)
    taper = max(0.,(t-.55)/.45)
    width = root*(1-(1-end_width)*taper*taper)
    # The shaft projects beyond the margins. Curving the terminal cross-section
    # preserves a rounded end even when only a few pixels cover the feather.
    setback = cap*(1-math.sqrt(1-.98*u*u))
    return t*(1-setback*t*t), u*width


def closed_vane(collection, name, surface, pigment, material, *, spans=14, levels=1,
                lanes=(-1., -.60, -.10, 0., .10, .60, 1.)):
    """Closed all-quad feather with an arched upper web and a continuous thin underside.

    surface(t, u) returns (point in metres, outward normal, thickness in metres)
    for a longitudinal station and signed web fraction. Supply finite end widths.
    pigment(t, u) is linear RGB. Each feather remains independently editable.
    lanes sets the signed web fractions sampled across each section, from -1 to 1.
    """
    from . import quad

    if spans < 2:
        raise ValueError('Use at least two spans along a closed vane')
    verts, faces, colors, texcoords = [], [], [], []
    lanes = tuple(lanes)
    if len(lanes)<3 or lanes[0]!=-1 or lanes[-1]!=1 or not all(a<b for a,b in zip(lanes,lanes[1:])):
        raise ValueError('Vane lanes must increase from -1 to 1')
    n = len(lanes)
    for j in range(spans+1):
        t = j/spans
        section = [surface(t,u) for u in lanes]
        tones = [pigment(t,u) for u in lanes]
        for underside in (False, True):
            for u, (pos,normal,thickness), tone in zip(lanes,section,tones):
                if thickness <= 0:
                    raise ValueError('A closed vane needs positive thickness')
                verts.append(Vector(pos) - Vector(normal).normalized()*thickness*int(underside))
                colors.append((*tone, 1.))
                texcoords.append(((1+u)/2, t))
        a = 2*n*j
        if j in (0, spans):
            faces.extend((a+k, a+k+1, a+n+k+1, a+n+k) for k in range(n-1))
        if j == spans:
            continue
        b = a+2*n
        for offset in (0, n):
            faces.extend((a+offset+k, b+offset+k, b+offset+k+1, a+offset+k+1)
                         for k in range(n-1))
        for k in (0, n-1):
            faces.append((a+k, a+n+k, b+n+k, b+k))
    obj = quad.cage(collection, name, verts, faces, levels=levels, material=material)
    mesh = obj.data
    attr = mesh.color_attributes.new(name='Plumage', type='FLOAT_COLOR', domain='POINT')
    attr.data.foreach_set('color', np.asarray(colors, dtype=np.float32).ravel())
    uv = mesh.uv_layers.new(name='Barbs')
    uv.data.foreach_set('uv', [v for loop in mesh.loops for v in texcoords[loop.vertex_index]])
    return obj
