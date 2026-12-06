"""Raised road paint. Local XY is the road plane in metres, +Y down the road and +Z out of it."""
import numpy as np


def paint(name, color, *, wear=.12, undercoat=(.085, .08, .075), grain_m=.022):
    """Linear RGB paint with sparse worn spots and sub-mm bump; use real road colour underneath."""
    import bpy
    if not 0 <= wear <= 1 or grain_m <= 0:
        raise ValueError('Expected wear in [0,1] and positive grain size')
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    tree = mat.node_tree
    node, link = tree.nodes.new, tree.links.new
    bsdf = tree.nodes.get('Principled BSDF')
    bsdf.inputs['Roughness'].default_value = .8
    tex = node('ShaderNodeTexNoise')
    tex.inputs['Scale'].default_value = 1/grain_m
    geom = node('ShaderNodeNewGeometry')
    link(geom.outputs['Position'], tex.inputs[0])
    ramp = node('ShaderNodeValToRGB')
    a, b = ramp.color_ramp.elements
    a.position, b.position = .50, .70
    a.color = (*color, 1)
    b.color = (*[(1-wear)*x + wear*y for x,y in zip(color,undercoat)], 1)
    link(tex.outputs['Fac'], ramp.inputs[0])
    link(ramp.outputs[0], bsdf.inputs['Base Color'])
    bump = node('ShaderNodeBump')
    bump.inputs['Distance'].default_value = .0003
    link(tex.outputs['Fac'], bump.inputs['Height'])
    link(bump.outputs['Normal'], bsdf.inputs['Normal'])
    return mat


def outlines(collection, name, loops, material, *, origin=(0,0,0), thickness=.001):
    """Fill closed XY outlines, including oppositely wound holes; origin is on the road surface."""
    import bpy
    if thickness <= 0:
        raise ValueError('Paint thickness must be positive')
    data = bpy.data.curves.new(name, 'CURVE')
    data.dimensions = '2D'
    data.fill_mode = 'BOTH'
    data.extrude = thickness/2
    for loop in loops:
        pts = np.asarray(loop)
        if pts.ndim != 2 or pts.shape[1] != 2 or len(pts) < 3:
            raise ValueError('Each outline needs at least three XY points')
        spline = data.splines.new('POLY')
        spline.points.add(len(pts)-1)
        spline.points.foreach_set('co', np.column_stack((pts, np.zeros(len(pts)), np.ones(len(pts)))).ravel())
        spline.use_cyclic_u = True
    obj = bpy.data.objects.new(name, data)
    collection.objects.link(obj)
    obj.location = (origin[0], origin[1], origin[2]+thickness/2)
    data.materials.append(material)
    return obj


def dashes(collection, name, length, width, dash, gap, material, **placement):
    """Straight dashed stripe starting at local (0,0), clipped exactly to length metres."""
    if min(length, width, dash) <= 0 or gap < 0:
        raise ValueError('Invalid dash dimensions')
    loops = []
    for y in np.arange(0, length, dash+gap):
        end = min(length, y+dash)
        loops.append([(-width/2,y),(width/2,y),(width/2,end),(-width/2,end)])
    return outlines(collection, name, loops, material, **placement)


def chevron(collection, name, width, rise, band, material, **placement):
    """V marking with tip toward +Y; band is its thickness measured along Y in metres."""
    x = width/2
    return outlines(collection, name, [[(-x,0),(0,rise),(x,0),(x,band),(0,rise+band),(-x,band)]],
                    material, **placement)


def trace(mask, size_m, *, tolerance_px=.6):
    """Rectified binary glyph to metric loops, preserving counters; image top maps to +Y."""
    import cv2
    mask = np.uint8(np.asarray(mask) != 0)
    contours, _ = cv2.findContours(mask, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
    h, w = mask.shape
    result = []
    for contour in contours:
        p = cv2.approxPolyDP(contour, tolerance_px, True).reshape(-1, 2)
        if len(p) >= 3:
            result.append(((p + .5) * (size_m[0]/w, -size_m[1]/h) +
                           (-size_m[0]/2, size_m[1])).tolist())
    return result


def font_text(collection, name, text, font_path, size_m, material, *, origin=(0,0,0), thickness=.001):
    """Installed-font glyphs fitted to width and length in road metres, centred on origin in XY."""
    import bpy
    from mathutils import Vector
    data = bpy.data.curves.new(name, 'FONT')
    if font_path:
        data.font = bpy.data.fonts.load(str(font_path), check_existing=True)
    data.body, data.extrude = text, thickness/2
    obj = bpy.data.objects.new(name, data)
    collection.objects.link(obj)
    bpy.context.view_layer.update()
    corners = np.array([tuple(Vector(v)) for v in obj.bound_box])
    low, high = corners.min(axis=0), corners.max(axis=0)
    if min(high[:2]-low[:2]) <= 0:
        raise ValueError('Text has empty bounds')
    sx, sy = np.asarray(size_m)/(high[:2]-low[:2])
    obj.scale = (sx, sy, 1)
    obj.location = (origin[0]-(low[0]+high[0])*sx/2, origin[1]-(low[1]+high[1])*sy/2,
                    origin[2]+thickness/2)
    data.materials.append(material)
    return obj


def coverage_map(material, image, size_m, *, undercoat, xy_min=(0, 0)):
    """Mix substrate and paint using linear traced coverage. Local XY bounds in m, image top toward +Y."""
    import bpy
    tree = material.node_tree
    node, link = tree.nodes.new, tree.links.new
    coords = node('ShaderNodeTexCoord')
    uv = node('ShaderNodeVectorMath')
    uv.operation = 'MULTIPLY_ADD'
    link(coords.outputs['Object'], uv.inputs[0])
    w, h = size_m
    if min(w, h) <= 0:
        raise ValueError('Coverage map needs positive physical width and length')
    uv.inputs[1].default_value = (1/w, 1/h, 0)
    uv.inputs[2].default_value = (-xy_min[0]/w, -xy_min[1]/h, 0)
    tex = node('ShaderNodeTexImage')
    tex.image = bpy.data.images.load(str(image), check_existing=True)
    tex.image.colorspace_settings.name = 'Non-Color'
    tex.extension = 'CLIP'
    link(uv.outputs['Vector'], tex.inputs[0])
    base = tree.nodes.get('Principled BSDF').inputs['Base Color']
    mix = node('ShaderNodeMixRGB')
    mix.inputs[1].default_value = (*undercoat, 1)
    if base.is_linked:
        link(base.links[0].from_socket, mix.inputs[2])
    else:
        mix.inputs[2].default_value = base.default_value
    link(tex.outputs['Color'], mix.inputs[0])
    link(mix.outputs[0], base)
    return material


def raster_paint(collection, name, mask, size_m, material, *, origin=(0,0,0), thickness=.001):
    """Closed metric paint mesh from a rectified binary stroke mask, including counters and worn gaps."""
    import bpy
    mask = np.asarray(mask, dtype=bool)
    if mask.ndim != 2 or not mask.any() or min(size_m) <= 0 or thickness <= 0:
        raise ValueError('Expected a nonempty 2D mask and positive paint dimensions')
    h,w = mask.shape
    # Scanline runs share vertices at changes of width. Complex touching contours never
    # require an n-gon fill, and a long straight stroke uses just one quad per row.
    padded = np.pad(mask, ((1,1),(1,1)))
    boundaries = [np.flatnonzero(row[1:] != row[:-1]) for row in padded]
    vertex_ids, vertices, top, outside = {}, [], [], set()
    def vertex(x,y):
        key = (x,y)
        if key not in vertex_ids:
            vertex_ids[key] = len(vertices)
            vertices.append(((x/w-.5)*size_m[0], (1-y/h)*size_m[1], thickness))
        return vertex_ids[key]
    def face(ids):
        top.append(ids)
        for a,b in zip(ids, ids[1:]+ids[:1]):
            if (b,a) in outside:
                outside.remove((b,a))
            else:
                outside.add((a,b))
    for y, ends in enumerate(boundaries[1:-1]):
        for left,right in zip(ends[::2], ends[1::2]):
            edges = []
            for other in (boundaries[y],boundaries[y+2]):
                inside = other[(other>left)&(other<right)]
                edges.append([left,*inside,right])
            upper,lower = edges
            i=j=0
            while i+1<len(upper) or j+1<len(lower):
                a,b=vertex(upper[i],y),vertex(lower[j],y+1)
                u=upper[i+1] if i+1<len(upper) else w+1
                v=lower[j+1] if j+1<len(lower) else w+1
                ids=[a,b]
                if v<=u:
                    j+=1
                    ids.append(vertex(v,y+1))
                if u<=v:
                    i+=1
                    ids.append(vertex(u,y))
                face(ids)
    n=len(vertices)
    faces=top+[[i+n for i in reversed(f)] for f in top]
    faces.extend((b,a,a+n,b+n) for a,b in outside)
    mesh=bpy.data.meshes.new(name)
    mesh.from_pydata(vertices+[(x,y,0) for x,y,z in vertices],[],faces)
    mesh.update()
    obj=bpy.data.objects.new(name,mesh)
    collection.objects.link(obj)
    obj.location=origin
    mesh.materials.append(material)
    return obj
