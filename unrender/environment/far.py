"""Registered Z-up terrain strips, textured shoreline planes and distance-dependent haze."""
import numpy as np

from unrender.core.projection import project, unproject


def fit_extinction(distance_m, contrast):
    """Fit C(d) = C0 exp(-beta*d) to positive contrast samples. Returns beta in 1/m."""
    d, c = np.asarray(distance_m, float), np.asarray(contrast, float)
    if d.ndim != 1 or d.shape != c.shape or len(d) < 2 or np.ptp(d) == 0 or np.any(c <= 0):
        raise ValueError('Need positive comparable contrasts at two or more distinct distances')
    slope, intercept = np.polyfit(d, np.log(c), 1)
    return max(0., -float(slope)), float(np.exp(intercept))


def textured_material(name, image, *, air=(.5, .6, .7), extinction=0., capture_depth=0., capture_origin=None,
                      uncovered_color=None):
    """Linear aerial perspective on a projected sRGB appearance. Distances are world metres.
    
    Use capture_origin for per-point dehazing relative to the original camera, or a fixed capture_depth.
    With uncovered_color, use texture alpha as coverage over a constant scene-linear RGB.
    """
    import bpy
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    tree = mat.node_tree
    node, link = tree.nodes.new, tree.links.new
    tex = node('ShaderNodeTexImage')
    tex.image = bpy.data.images.load(str(image), check_existing=True)
    tex.extension = 'EXTEND'
    out = tex.outputs['Color']
    if uncovered_color is not None:
        tex.extension = 'CLIP'
        tex.image.alpha_mode = 'CHANNEL_PACKED'
        mix = node('ShaderNodeMixRGB')
        mix.inputs[1].default_value = (*uncovered_color, 1)
        link(tex.outputs['Alpha'], mix.inputs[0])
        link(out, mix.inputs[2])
        out = mix.outputs[0]
    if extinction:
        # L(d) = air + (L_photo - air) * exp[-beta*(d-d_capture)].
        distance = node('ShaderNodeCameraData').outputs['View Distance']
        offset = node('ShaderNodeMath')
        offset.operation = 'SUBTRACT'
        link(distance, offset.inputs[0])
        if capture_origin is None:
            offset.inputs[1].default_value = capture_depth
        else:
            original = node('ShaderNodeVectorMath')
            original.operation = 'DISTANCE'
            link(node('ShaderNodeNewGeometry').outputs['Position'], original.inputs[0])
            original.inputs[1].default_value = capture_origin
            link(original.outputs['Value'], offset.inputs[1])
        decay = node('ShaderNodeMath')
        decay.operation = 'MULTIPLY'
        link(offset.outputs[0], decay.inputs[0])
        decay.inputs[1].default_value = -extinction
        trans = node('ShaderNodeMath')
        trans.operation = 'EXPONENT'
        link(decay.outputs[0], trans.inputs[0])
        delta = node('ShaderNodeVectorMath')
        delta.operation = 'SUBTRACT'
        link(out, delta.inputs[0])
        delta.inputs[1].default_value = air
        restore = node('ShaderNodeVectorMath')
        restore.operation = 'MULTIPLY_ADD'
        link(delta.outputs[0], restore.inputs[0])
        link(trans.outputs[0], restore.inputs[1])
        restore.inputs[2].default_value = air
        out = restore.outputs[0]
    emission = node('ShaderNodeEmission')
    link(out, emission.inputs['Color'])
    link(emission.outputs[0], tree.nodes.get('Material Output').inputs['Surface'])
    return mat


def _surface(collection, name, spec, vertices, faces, material, uv_bounds=None):
    import bpy
    vertices = np.asarray(vertices)
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices.tolist(), [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    if material:
        mesh.materials.append(material)
    w, h = spec['resolution']
    x0, y0, x1, y1 = uv_bounds or (0, 0, w, h)
    xy = (project(spec, vertices) + .5 - (x0, y0)) / (x1-x0, y1-y0)
    xy[:, 1] = 1-xy[:, 1]
    uv = mesh.uv_layers.new()
    uv.data.foreach_set('uv', xy[[loop.vertex_index for loop in mesh.loops]].astype('f').ravel())
    return obj


def ridge(collection, name, spec, trace, distance_m, foot_z, material, *, foothill_m=0, rows=8,
          uv_bounds=None, preserve_columns=True):
    """Ridge through photo pixel centres at axial depths in m. A level foot recedes toward the camera.
    
    Keep slope rows in their registered image columns. Set preserve_columns=False for parallel
    world-space slopes where their lateral occlusion is wanted.
    """
    crest = unproject(spec, trace, distance_m)
    if rows < 1 or foothill_m < 0 or np.any(crest[:, 2] < foot_z):
        raise ValueError('Invalid slope depth, row count or foot above crest')
    forward = -np.asarray(spec['camera_to_world'])[:2, 2]
    forward = forward / np.linalg.norm(forward)
    foot = crest.copy()
    foot[:, :2] -= foothill_m * forward
    foot[:, 2] = foot_z
    if preserve_columns:
        # A foothill from a neighbouring column can protrude above a sharp notch. Intersect
        # each horizontal station line at the foot with the plane of its own image column.
        matrix = np.asarray(spec['camera_to_world'])
        nx = (np.asarray(trace)[:,0] + .5 - spec['cx']) / spec['fx']
        normals = matrix[:3,0] + nx[:,None] * matrix[:3,2]
        lateral = np.array([forward[1], -forward[0], 0])
        denominator = normals @ lateral
        if np.any(np.abs(denominator) < 1e-8):
            raise ValueError('Ridge columns run parallel to the foot station')
        residual = np.sum(normals * (foot - matrix[:3,3]), axis=1)
        foot -= (residual / denominator)[:,None] * lateral
    n = len(crest)
    verts = np.concatenate([crest*(1-t) + foot*t for t in np.linspace(0, 1, rows+1)])
    faces = [(i, i+n, i+n+1, i+1) for j in range(rows) for i in range(j*n, (j+1)*n-1)]
    return _surface(collection, name, spec, verts, faces, material, uv_bounds)


def plane(collection, name, spec, bounds, distance_m, material, *, uv_bounds=None, top_edge=None):
    """Textured plane in pixel-edge bounds at axial depth in m. Optional ordered (x,y) centres trim its top."""
    x, y, xx, yy = bounds
    if top_edge is None:
        corners = np.array([(x,y), (x,yy), (xx,yy), (xx,y)]) - .5
        return _surface(collection, name, spec, unproject(spec, corners, distance_m),
                        [(0,1,2,3)], material, uv_bounds)
    curve = np.asarray(top_edge, float)
    if len(curve) < 2 or np.any(np.diff(curve[:,0]) <= 0):
        raise ValueError('The upper edge must run left to right')
    xs = np.r_[x-.5, curve[(curve[:,0] > x-.5) & (curve[:,0] < xx-.5),0], xx-.5]
    heights = np.maximum(y-.5, np.interp(xs, *curve.T))
    if np.any(heights >= yy-.5):
        raise ValueError('Upper edge crosses the bottom of the plane')
    pairs = np.stack((np.column_stack((xs, heights)), np.column_stack((xs, np.full_like(xs, yy-.5)))), axis=1)
    faces = [(i,i+1,i+3,i+2) for i in range(0,2*(len(xs)-1),2)]
    return _surface(collection, name, spec, unproject(spec, pairs.reshape(-1,2), distance_m),
                    faces, material, uv_bounds)


def aerial_surface(material, *, air, extinction):
    """Mix the primary-ray surface radiance with homogeneous airlight over its metric ray length.

    Returns the extinction socket (inverse metres). Set that socket to zero in an
    isolated studio. Secondary rays keep the original closure and indirect lighting.
    """
    if extinction < 0:
        raise ValueError('Extinction must be nonnegative')
    tree = material.node_tree
    output = next(n for n in tree.nodes if n.type == 'OUTPUT_MATERIAL' and n.is_active_output)
    surface = output.inputs['Surface']
    original = surface.links[0].from_socket
    path = tree.nodes.new('ShaderNodeLightPath')
    depth = tree.nodes.new('ShaderNodeMath')
    depth.operation = 'MULTIPLY'
    tree.links.new(path.outputs['Ray Length'], depth.inputs[0])
    depth.inputs[1].default_value = extinction
    depth.name = 'Air extinction per metre'
    trans = tree.nodes.new('ShaderNodeMath')
    trans.operation = 'POWER'
    trans.inputs[0].default_value = float(np.exp(-1))
    tree.links.new(depth.outputs[0], trans.inputs[1])
    haze = tree.nodes.new('ShaderNodeMath')
    haze.operation = 'SUBTRACT'
    haze.inputs[0].default_value = 1
    tree.links.new(trans.outputs[0], haze.inputs[1])
    camera = tree.nodes.new('ShaderNodeMath')
    camera.operation = 'MULTIPLY'
    tree.links.new(haze.outputs[0], camera.inputs[0])
    tree.links.new(path.outputs['Is Camera Ray'], camera.inputs[1])
    scatter = tree.nodes.new('ShaderNodeEmission')
    scatter.inputs['Color'].default_value = (*air, 1)
    mix = tree.nodes.new('ShaderNodeMixShader')
    tree.links.new(camera.outputs[0], mix.inputs[0])
    tree.links.new(original, mix.inputs[1])
    tree.links.new(scatter.outputs[0], mix.inputs[2])
    tree.links.new(mix.outputs[0], surface)
    return depth.inputs[1]
