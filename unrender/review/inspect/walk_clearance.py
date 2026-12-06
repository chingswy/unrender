"""Check a piecewise-linear camera walk in a static Z-up scene. Input world poses, output clearance in metres and enclosure ray misses."""
import bpy
from mathutils import Matrix
from unrender.pipeline.common import from_args
from .scene import meshes, read, world_tree, write


def walk_clearance(objects, enclosure, poses, camera_frame, graph, *, grid=(33, 25), max_m=1e30):
    nx, ny = grid
    if min(nx, ny) < 2 or max_m <= 0 or not poses:
        raise ValueError('Supply poses, a grid of at least 2 by 2, and a positive ray distance')
    trees = {o.name: world_tree(o, graph) for o in set(objects) | set(enclosure) if len(o.evaluated_get(graph).data.polygons)}
    room = [trees[o.name] for o in enclosure if o.name in trees]
    if not room:
        raise ValueError('Enclosure requires mesh faces')
    tr, br, bl, tl = camera_frame
    directions = [tl.lerp(tr, x/(nx-1)).lerp(bl.lerp(br, x/(nx-1)), y/(ny-1)).normalized()
                  for y in range(ny) for x in range(nx)]
    rows = []
    poses = [Matrix(p) for p in poses]
    for i, pose in enumerate(poses):
        eye = pose.translation
        distance, name = min((tree.find_nearest(eye)[3], name) for name, tree in trees.items())
        rotation = pose.to_3x3()
        missed = sum(not any(tree.ray_cast(eye, rotation @ d, max_m)[0] is not None for tree in room)
                     for d in directions)
        rows.append(dict(frame=i, eye_m=list(eye), nearest_surface=name, clearance_m=distance,
                         rays_without_enclosure=missed))
    steps = [(b.translation-a.translation).length for a, b in zip(poses, poses[1:])]
    minimum = min(r['clearance_m'] for r in rows)
    max_step = max(steps, default=0)
    return dict(frames=rows, frame_count=len(rows), path_length_m=sum(steps), max_step_m=max_step,
                min_clearance_m=minimum, continuous_lower_bound_m=minimum-max_step/2,
                rays_per_frame=len(directions), rays_without_enclosure=sum(r['rays_without_enclosure'] for r in rows))


def run(a):
    scene, _, _ = from_args(a)
    if scene.camera.data.type != 'PERSP':
        raise ValueError('Walk rays require a perspective camera')
    return write(a.out, walk_clearance(meshes(scene), meshes(scene, a.enclosure), read(a.poses),
                                       scene.camera.data.view_frame(scene=scene), bpy.context.evaluated_depsgraph_get(),
                                       grid=a.grid, max_m=a.max_m))


def rigid_path_clearance(scene, objects, *, speed_limits, closed=False):
    """Check an animated eye against rigid evaluated surfaces at every frame.

    Object-to-speed mapping in m/s bounds every point on each rigid mesh,
    including rotation. The camera translates linearly between frame centres.
    Geometry can be instanced by sharing a mesh, and rigid transforms may mirror.
    The returned bound covers the continuous interval between exposures. Set
    closed=True for a loop with a linear last-to-first interval.
    """
    import math
    from mathutils.bvhtree import BVHTree
    graph = bpy.context.evaluated_depsgraph_get()
    fps = scene.render.fps / scene.render.fps_base
    first, last = scene.frame_start, scene.frame_end
    saved_frame, saved_subframe = scene.frame_current, scene.frame_subframe
    rows = []
    try:
        scene.frame_set(first)
        surfaces = []
        for obj in objects:
            limit = speed_limits[obj]
            if limit < 0 or not math.isfinite(limit):
                raise ValueError(f'Invalid surface speed for {obj.name}')
            ev = obj.evaluated_get(graph)
            transform = ev.matrix_world
            basis = transform.to_3x3()
            gram = basis.transposed() @ basis
            if max(abs(gram[i][j] - (i == j)) for i in range(3) for j in range(3)) > .0001:
                raise ValueError(f'Apply nonrigid scale on {obj.name} before measuring metres')
            mesh = ev.to_mesh()
            try:
                if mesh and len(mesh.polygons):
                    tree = BVHTree.FromPolygons([v.co.copy() for v in mesh.vertices],
                                                [p.vertices[:] for p in mesh.polygons])
                    surfaces.append((obj, tree, limit, transform.inverted() if limit == 0 else None))
            finally:
                ev.to_mesh_clear()
        if not surfaces:
            raise ValueError('Select at least one evaluated surface')
        previous_eye = None
        previous_groups = {}
        minimum_bound = math.inf
        length = max_step = 0.
        frames = list(range(first, last + 1))
        for frame in frames + ([first] if closed else []):
            scene.frame_set(frame)
            eye = scene.camera.evaluated_get(graph).matrix_world.translation.copy()
            groups = {}
            for obj, tree, limit, fixed_inverse in surfaces:
                inverse = fixed_inverse if fixed_inverse is not None else obj.evaluated_get(graph).matrix_world.inverted()
                cap = groups[limit][0] if limit in groups else 1e30
                point, _, _, distance = tree.find_nearest(inverse @ eye, cap)
                if point is not None:
                    groups[limit] = (distance, obj.name)
            distance, name = min(groups.values())
            if previous_eye is not None:
                step = (eye - previous_eye).length
                length += step
                max_step = max(step, max_step)
                # The closest time sample is at most half an interval away.
                minimum_bound = min(minimum_bound, *(min(previous_groups[v][0], groups[v][0])
                                    - (step + v/fps)/2 for v in groups))
            previous_eye, previous_groups = eye, groups
            rows.append(dict(frame=frame-first, eye_m=list(eye), nearest=name, clearance_m=distance,
                             by_max_speed_m_s={str(k):v for k,v in groups.items()}))
        if closed:
            rows.pop()  # the wrap interval counts toward length, the repeated exposure does not
        return dict(frames=rows, closed=closed, surface_count=len(surfaces), fps=fps, path_m=length, max_step_m=max_step,
                    minimum_m=min(row['clearance_m'] for row in rows),
                    continuous_lower_bound_m=minimum_bound if len(rows)>1 else rows[0]['clearance_m'])
    finally:
        scene.frame_set(saved_frame, subframe=saved_subframe)
