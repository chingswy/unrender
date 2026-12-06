"""Gravity curves and linked arrays. World XYZ, Z up, distances and section radii in metres."""
import math
import numpy as np


def suspension(start, end, *, sag=None, through=None, kind='catenary', segments=128):
    """Sample a catenary or parabola through endpoints and one interior point, or mid-chord vertical sag."""
    a, b = np.asarray(start, float), np.asarray(end, float)
    chord = b-a
    length = np.linalg.norm(chord[:2])
    if length == 0 or segments < 2 or (sag is None) == (through is None):
        raise ValueError('Need a horizontal span, two or more segments, and exactly one sag constraint')
    fraction = .5
    if through is not None:
        p = np.asarray(through, float) - a
        fraction = p[:2] @ chord[:2] / length**2
        if not 0 < fraction < 1 or np.linalg.norm(p[:2]-fraction*chord[:2]) > 1e-6*length:
            raise ValueError('Interior point must lie in the vertical span plane between supports')
        sag = fraction*chord[2] - p[2]
    if sag < 0 or kind not in ('parabola', 'catenary'):
        raise ValueError('Expected nonnegative sag and a supported curve type')
    t = np.unique(np.r_[np.linspace(0, 1, segments+1), fraction])
    points = a + t[:, None]*chord
    if sag == 0:
        return points
    if kind == 'parabola':
        points[:, 2] -= sag*t*(1-t)/(fraction*(1-fraction))
    else:
        # q = L/(2a). Endpoint height difference determines the horizontal shift.
        def elevation(q, u):
            shift = math.asinh((chord[2]/length)*q/math.sinh(q))
            return length/q * np.sinh(q*u) * np.sinh(q*(u-1) + shift)
        lo, hi = 0., 1.
        target = fraction*chord[2] - sag
        while elevation(hi, fraction) > target:
            hi *= 2
            if hi > 512:
                raise ValueError('Sag exceeds numeric range')
        for _ in range(70):
            q = (lo+hi)/2
            if elevation(q, fraction) > target:
                lo = q
            else:
                hi = q
        points[:, 2] = a[2] + elevation((lo+hi)/2, t)
    return points


def sample(points, *, spacing=None, stations=None, start=0, horizontal=False):
    """Interpolate a world polyline at metres of arc length (or plan length), starting at the first vertex."""
    if getattr(points, 'type', None) == 'CURVE':
        points = centerline(points)
    p = np.asarray(points, dtype=float)
    if p.ndim != 2 or p.shape[1] != 3 or len(p) < 2 or (spacing is None) == (stations is None):
        raise ValueError('Expected XYZ polyline and either spacing or stations')
    ds = np.linalg.norm(np.diff(p[:, :2] if horizontal else p, axis=0), axis=1)
    if np.any(ds == 0):
        raise ValueError('Consecutive stations coincide')
    arc = np.r_[0., np.cumsum(ds)]
    if spacing is not None:
        if spacing <= 0 or start < 0:
            raise ValueError('Expected positive spacing and nonnegative start')
        stations = np.arange(start, arc[-1]+1e-9*spacing, spacing)
    stations = np.asarray(stations, dtype=float)
    if np.any(stations < 0) or np.any(stations > arc[-1]+1e-8):
        raise ValueError('Station lies outside curve')
    return np.stack([np.interp(stations, arc, col) for col in p.T], axis=-1)


def centerline(obj, spline_index=0):
    """Evaluate one Blender poly/Bezier/NURBS spline at its render resolution, in world XYZ metres."""
    import bpy
    if obj.type != 'CURVE' or not 0 <= spline_index < len(obj.data.splines):
        raise ValueError('Choose an existing spline on a curve object')
    data = obj.data.copy()
    probe = bpy.data.objects.new('Curve centreline probe', data)
    evaluated = None
    try:
        for index in reversed(range(len(data.splines))):
            if index != spline_index:
                data.splines.remove(data.splines[index])
        data.dimensions = '3D'
        data.bevel_mode = 'ROUND'
        data.bevel_depth = data.extrude = data.offset = 0
        spline = data.splines[0]
        if data.render_resolution_u:
            spline.resolution_u = data.render_resolution_u
        bpy.context.scene.collection.objects.link(probe)
        graph = bpy.context.evaluated_depsgraph_get()
        evaluated = probe.evaluated_get(graph)
        mesh = evaluated.to_mesh()
        # Blender emits vertices in parameter order in its un-bevelled wire mesh.
        matrix = obj.evaluated_get(graph).matrix_world
        xyz = [tuple(matrix @ vertex.co) for vertex in mesh.vertices]
        if len(xyz) < 2:
            raise ValueError('Spline is degenerate')
        if spline.use_cyclic_u:
            xyz.append(xyz[0])
        return np.array(xyz)
    finally:
        if evaluated is not None:
            evaluated.to_mesh_clear()
        bpy.data.objects.remove(probe, do_unlink=True)
        bpy.data.curves.remove(data)


def instances(collection, prototype, points, **sampling):
    """Place linked copies at arc-length stations, preserving authored orientation and scale."""
    objects = []
    for p in sample(points, **sampling):
        obj = prototype.copy()
        collection.objects.link(obj)
        matrix = prototype.matrix_world.copy()
        matrix.translation = p
        obj.matrix_world = matrix
        objects.append(obj)
    return objects


def tubes(collection, name, paths, radius, material=None, *, bevel_resolution=3):
    """Batched circular bevels along one or more world-space polylines; radius is physical, in metres."""
    import bpy
    if radius <= 0:
        raise ValueError('Radius must be positive')
    data = bpy.data.curves.new(name, 'CURVE')
    data.dimensions = '3D'
    data.bevel_depth, data.bevel_resolution = radius, bevel_resolution
    data.use_fill_caps = True
    for path in paths:
        path = np.asarray(path, float)
        if len(path) < 2:
            raise ValueError('A tube requires at least two vertices')
        spline = data.splines.new('POLY')
        spline.points.add(len(path)-1)
        spline.points.foreach_set('co', np.column_stack((path, np.ones(len(path)))).ravel())
    obj = bpy.data.objects.new(name, data)
    collection.objects.link(obj)
    if material:
        data.materials.append(material)
    return obj


def hangers(collection, name, upper, lower, spacing, radius, material=None, *, start=0):
    """Vertical rods at uniform horizontal arc stations on curves sharing a plan alignment."""
    p = sample(upper, spacing=spacing, start=start, horizontal=True)
    q = sample(lower, spacing=spacing, start=start, horizontal=True)
    if p.shape != q.shape or not np.allclose(p[:, :2], q[:, :2], atol=1e-5) or np.any(p[:, 2] < q[:, 2]):
        raise ValueError('Upper and lower curves must share plan alignment and height ordering')
    return tubes(collection, name, [[a,b] for a,b in zip(p,q) if a[2] > b[2]], radius, material)
