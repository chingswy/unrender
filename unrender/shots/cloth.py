"""Guide and simulate a Blender cloth proxy, then transfer its displacement to a dense cage."""
import numpy as np
from mathutils.bvhtree import BVHTree


def surface_binding(points, triangles, samples):
    """Closest neutral triangle and barycentrics for each sample on the finished cage."""
    # Keep the cage's native precision when computing distances on a folded ply.
    points = np.asarray(points)
    triangles = np.asarray(triangles)
    samples = np.asarray(samples)
    if points.ndim != 2 or points.shape[1] != 3 or not np.isfinite(points).all():
        raise ValueError('Expected finite XYZ proxy coordinates')
    if (triangles.ndim != 2 or triangles.shape[1] != 3 or not len(triangles)
            or not np.issubdtype(triangles.dtype, np.integer)
            or triangles.min() < 0 or triangles.max() >= len(points)):
        raise ValueError('Expected triangles indexing the supplied proxy vertices')
    if not len(samples):
        return np.empty((0, 3), dtype=int), np.empty((0, 3))
    if samples.ndim != 2 or samples.shape[1] != 3 or not np.isfinite(samples).all():
        raise ValueError('Expected finite XYZ sample coordinates')
    tree = BVHTree.FromPolygons(points, triangles, all_triangles=True)
    hits = [tree.find_nearest(p) for p in samples]
    ids = triangles[[h[2] for h in hits]]
    a, b, c = (points[ids[:, i]] for i in range(3))
    u, v, r = b-a, c-a, np.array([h[0] for h in hits])-a
    def dot(x, y):
        return (x*y).sum(axis=1)

    uu, vv, uv = dot(u, u), dot(v, v), dot(u, v)
    det = np.maximum(uu*vv-uv*uv, 1e-22)
    t = (dot(r, u)*vv-dot(r, v)*uv)/det
    s = (dot(r, v)*uu-dot(r, u)*uv)/det
    weights = np.clip(np.stack([1-t-s, t, s], axis=1), 0, 1)
    return ids, weights/weights.sum(axis=1)[:, None]


def interpolate(points, mapping):
    """Transfer positions or displacements through triangle or lattice weights."""
    indices, weights = mapping
    return (np.asarray(points)[indices]*weights[:, :, None]).sum(axis=1)


def animate_poses(obj, guides):
    """Key a fresh proxy with guide XYZ arrays in its local space on Blender frames 1..N."""
    guides = np.asarray(guides, dtype=np.float32)
    if guides.ndim != 3 or not len(guides) or guides.shape[1:] != (len(obj.data.vertices), 3):
        raise ValueError('Supply one XYZ per proxy vertex in every guide frame')
    if obj.data.shape_keys or not np.isfinite(guides).all():
        raise ValueError('Expected a fresh proxy and finite guide coordinates')
    obj.shape_key_add(name='Basis')
    for f, xyz in enumerate(guides):
        key = obj.shape_key_add(name=f'Guide {f:02d}')
        key.data.foreach_set('co', xyz.ravel())
        for at, value in ((f, 0), (f+1, 1), (f+2, 0)):
            key.value = value
            key.keyframe_insert(data_path='value', frame=at)


def guided_cloth(obj, weights, colliders, *, frames, mass, bend, air, gap, quality,
                 stretch, shear, bending_damping):
    """Add a guided Cloth modifier scoped to a collider collection.

    The proxy has a Basis and one animated target per frame from animate_poses.
    weights is one pin weight per proxy vertex. Advance scene frames 1..frames
    consecutively to sample the evaluated mesh. The caller owns these scene objects.
    """
    weights = np.asarray(weights)
    if weights.shape != (len(obj.data.vertices),) or frames < 1 or colliders is None:
        raise ValueError('Supply one weight per vertex, a collider collection and a positive frame count')
    if not obj.data.shape_keys or not obj.data.shape_keys.key_blocks.get('Basis'):
        raise ValueError('Key the proxy guides before attaching cloth')
    if not np.isfinite(weights).all() or np.any((weights < 0) | (weights > 1)):
        raise ValueError('Pin weights must be finite values between zero and one')
    pin = obj.vertex_groups.new(name='Attachment and distributed shape memory')
    for i, weight in enumerate(weights):
        pin.add([i], float(weight), 'REPLACE')
    mod = obj.modifiers.new('Gravity, stretch, bend and contact', 'CLOTH')
    cfg = mod.settings
    cfg.rest_shape_key = obj.data.shape_keys.key_blocks['Basis']
    cfg.quality, cfg.mass, cfg.bending_stiffness, cfg.air_damping = quality, mass, bend, air
    cfg.tension_stiffness = cfg.compression_stiffness = stretch
    cfg.shear_stiffness = shear
    cfg.bending_damping = bending_damping
    cfg.use_dynamic_mesh = True
    cfg.vertex_group_mass = pin.name
    cfg.pin_stiffness = 1
    col = mod.collision_settings
    col.collection = colliders
    col.use_collision = col.use_self_collision = True
    col.distance_min = col.self_distance_min = gap
    col.collision_quality = 4
    mod.point_cache.frame_start, mod.point_cache.frame_end = 1, frames
    return mod
