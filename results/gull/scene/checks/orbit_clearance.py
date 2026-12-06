"""Check the continuous gull orbit against the evaluated lakeshore and wave envelope."""
from pathlib import Path
import sys

import bpy
import numpy as np
from mathutils.bvhtree import BVHTree

CASE = Path(__file__).resolve().parents[2]
LIB = next(p for p in (CASE, *CASE.parents) if (p/'unrender').is_dir())
sys.path[:0] = [str(CASE), str(LIB)]
from unrender.pipeline.common import argv, build_case
from unrender.review.inspect.bounds import projected_margins, world_vertices
from unrender.review.inspect.scene import meshes, write
from unrender.pipeline.render import visible_objects
from scene.lake.lake_water import gravity_waves
from scene.shots import orbit


def check():
    scene, specs, _ = build_case(CASE, 'photo', samples=1, upto='camera')
    orbit.setup(scene)
    poses = []
    for frame in range(scene.frame_start, scene.frame_end + 2):
        scene.frame_set(frame)
        poses.append(scene.camera.matrix_world.copy())
    scene.frame_set(scene.frame_start)
    graph = bpy.context.evaluated_depsgraph_get()
    eyes = np.array([p.translation[:] for p in poses])
    travel = np.linalg.norm(np.diff(eyes, axis=0), axis=1)
    visible = visible_objects(scene)
    afloat = visible_objects(scene, ['Flock', 'Boats'])
    amplitude = sum(w[2] for w in gravity_waves(CASE/'scene/data/lake'))
    nearest = np.full(len(eyes), .60)
    names = ['beyond search radius'] * len(eyes)
    counts = dict(instances=0, nearby=0)
    for item in graph.object_instances:
        obj = item.object
        owner = item.parent.original if item.is_instance and item.parent else obj.original
        if owner not in visible or obj.type not in ('MESH', 'CURVES', 'CURVE'):
            continue
        counts['instances'] += 1
        transform = item.matrix_world.copy()
        matrix = np.asarray(transform)
        corners = np.asarray(obj.bound_box) @ matrix[:3,:3].T + matrix[:3,3]
        lo, hi = corners.min(0), corners.max(0)
        # The water mesh and floating hulls move vertically only. Inflate the
        # frame-one bounds by the peak-to-peak height of all gravity modes.
        moving = obj.original in afloat or obj.name == 'Water surface'
        if moving:
            lo[2] -= 2*amplitude
            hi[2] += 2*amplitude
        delta = np.maximum(0, np.maximum(lo-eyes, eyes-hi))
        candidates = np.flatnonzero(np.linalg.norm(delta, axis=1) < nearest)
        if not len(candidates):
            continue
        if moving:
            raise ValueError(f'Animated surface enters the clearance search: {obj.name}')
        mesh = obj.to_mesh()
        try:
            if mesh is None or not mesh.polygons:
                continue
            counts['nearby'] += 1
            tree = BVHTree.FromPolygons([transform @ v.co for v in mesh.vertices],
                                       [p.vertices[:] for p in mesh.polygons])
            for i in candidates:
                hit, _, _, dist = tree.find_nearest(poses[i].translation, nearest[i])
                if hit is not None:
                    nearest[i], names[i] = dist, obj.name
        finally:
            obj.to_mesh_clear()
    if nearest.min() >= .60:
        raise ValueError('Closest surface was outside the exact search radius')
    # Linear position keys bound every intermediate point by half a step from
    # one of the checked endpoints. Include the last-to-first segment.
    continuous = np.minimum(nearest[1:], nearest[:-1]) - travel/2
    margins = {}
    for label, objects in [('gull', meshes(scene, 'Gull')), ('cap', [scene.objects['Cap and drip']])]:
        points = world_vertices(objects, graph)
        # Clusters of thousands of vanes have many coincident cage vertices.
        # A world-space point cloud suffices for the projected extrema.
        rows = projected_margins(points, scene.camera, poses, specs['photo']['resolution'], graph)
        margins[label] = min(r['minimum_px'] for r in rows)
    return dict(frames=len(poses)-1, path_m=float(travel.sum()), max_step_m=float(travel.max()),
                minimum_sampled_m=float(nearest.min()), continuous_lower_bound_m=float(continuous.min()),
                nearest_surface=names[nearest.argmin()], destination_m=float(nearest[-1]),
                pose_closure_m=float(np.linalg.norm(eyes[0]-eyes[-1])),
                rotation_closure_rad=poses[0].to_quaternion().rotation_difference(poses[-1].to_quaternion()).angle,
                minimum_frame_margins_px=margins, gravity_wave_amplitude_bound_m=amplitude, counts=counts,
                sampled_lower_bounds_m=nearest[:-1].tolist(), ceiling_for_distant_surfaces_m=.60)


if __name__ == '__main__':
    write(argv()[0], check())
