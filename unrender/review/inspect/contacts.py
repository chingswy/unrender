"""Measure signed vertical gaps (subject underside minus support top, metres) and directed world-space rays."""
from statistics import median

import bpy
from mathutils import Vector
from unrender.pipeline.common import from_args
from .scene import meshes, read, world_tree, write


def gaps(subject, support, xy_world_m, depsgraph, *, tolerance_m=0, cell_area_m2=None):
    if tolerance_m < 0 or (cell_area_m2 is not None and cell_area_m2 <= 0):
        raise ValueError('Tolerance must be nonnegative and the sample cell area positive')
    top, base = (world_tree(obj, depsgraph) for obj in (subject, support))
    corners = [ev.matrix_world @ Vector(p) for obj in (subject, support)
               for ev in [obj.evaluated_get(depsgraph)] for p in ev.bound_box]
    low, high = min(p.z for p in corners), max(p.z for p in corners)
    pad = max(1, high-low)
    values = []
    for x, y in xy_world_m:
        foot = top.ray_cast((x, y, low-pad), (0, 0, 1))[0]
        seat = base.ray_cast((x, y, high+pad), (0, 0, -1))[0]
        values.append(foot.z-seat.z if foot is not None and seat is not None else None)
    hits = [v for v in values if v is not None]
    contact = sum(abs(v) <= tolerance_m for v in hits)
    penetrating = sum(v < -tolerance_m for v in hits)
    result = dict(gap_m=values, samples=len(values), hits=len(hits), misses=len(values)-len(hits),
                  min_m=min(hits, default=None), median_m=median(hits) if hits else None,
                  max_m=max(hits, default=None), tolerance_m=tolerance_m,
                  contact_samples=contact, penetrating_samples=penetrating)
    if cell_area_m2 is not None:
        result.update(contact_area_m2=contact*cell_area_m2, penetration_area_m2=penetrating*cell_area_m2)
    return result


def surface_tracks(scene, support, xy_world_m, frames):
    """World Z at each XY on the evaluated upper surface, ordered by frame then point.

    A missed vertical ray is None. The support may be transformed, animated or
    deformed. Restore the scene's original evaluation time after sampling.
    """
    xy = list(xy_world_m)
    original = scene.frame_current, scene.frame_subframe
    graph = bpy.context.evaluated_depsgraph_get()
    rows = []
    try:
        for frame in frames:
            scene.frame_set(frame)
            obj = support.evaluated_get(graph)
            matrix = obj.matrix_world
            local = matrix.inverted()
            top = max((matrix @ Vector(corner)).z for corner in obj.bound_box) + 1
            down = local.to_3x3() @ Vector((0, 0, -1))
            row = []
            for x, y in xy:
                hit, position, _, _ = obj.ray_cast(local @ Vector((x, y, top)), down)
                row.append((matrix @ position).z if hit else None)
            rows.append(row)
    finally:
        scene.frame_set(original[0], subframe=original[1])
    return rows


def ray_hits(objects, probes, depsgraph):
    trees = {obj.name: world_tree(obj, depsgraph) for obj in objects}
    result = []
    for probe in probes:
        origin = Vector(probe['origin_m'])
        direction = Vector(probe['direction'])
        if not direction.length:
            raise ValueError('A probe needs a nonzero world direction')
        direction.normalize()
        limit = probe.get('max_m', 1e30)
        if limit <= 0:
            raise ValueError('Maximum ray length must be positive')
        hit, point, normal, face, obj, _ = bpy.context.scene.ray_cast(depsgraph, origin, direction, distance=limit)
        if hit and obj.name in trees:
            result.append(dict(object=obj.name, point_m=list(point), normal=list(normal),
                               face=face, distance_m=(point-origin).length))
            continue
        hits = []
        for name, tree in trees.items():
            point, normal, face, distance = tree.ray_cast(origin, direction, limit)
            if point is not None:
                hits.append((distance, name, dict(object=name, point_m=list(point), normal=list(normal),
                                                   face=face, distance_m=distance)))
        result.append(min(hits)[2] if hits else None)
    return result


def run(a):
    if any((a.subject, a.support, a.xy)) and not all((a.subject, a.support, a.xy)):
        raise ValueError('Supply --subject, --support and --xy together')
    if not (a.xy or a.rays):
        raise ValueError('Supply XY contact samples or directed rays')
    scene, _, _ = from_args(a)
    graph = bpy.context.evaluated_depsgraph_get()
    result = {}
    if a.xy:
        result['gaps'] = gaps(scene.objects[a.subject], scene.objects[a.support], read(a.xy), graph,
                              tolerance_m=a.tolerance_m, cell_area_m2=a.cell_area_m2)
    if a.rays:
        result['rays'] = ray_hits(meshes(scene, a.collection), read(a.rays), graph)
    return write(a.out, result)
