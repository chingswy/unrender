"""Project Blender world-space anchors and rigid oriented boxes for screen overlays."""
import bpy
import numpy as np
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector


def project_point(scene, world):
    """Return unclipped, top-left normalized x/y and signed axial depth in scene units."""
    point = world_to_camera_view(scene, scene.camera, world)
    return dict(x=point.x, y=1-point.y, depth=point.z)


def clamp_point(point):
    """Clamp an overlay anchor to the viewport while retaining its depth."""
    return dict(x=max(0, min(1, point['x'])), y=max(0, min(1, point['y'])), depth=point['depth'])


def bounds(objs):
    """Return world-axis bounds for a nonempty collection of Blender objects."""
    pts = [o.matrix_world @ Vector(c) for o in objs for c in o.bound_box]
    lo = Vector([min(p[i] for p in pts) for i in range(3)])
    hi = Vector([max(p[i] for p in pts) for i in range(3)])
    return lo, hi


BOX_EDGES = [[0,1], [1,2], [2,3], [3,0], [4,5], [5,6], [6,7], [7,4],
             [0,4], [1,5], [2,6], [3,7]]


class OrientedBox:
    """Fit evaluated geometry in a rigid metric frame supplied by a matrix callback."""

    def __init__(self, objects, pose):
        self.pose = pose
        inverse = pose().inverted()
        dg = bpy.context.evaluated_depsgraph_get()
        lo, hi = np.full(3, np.inf), np.full(3, -np.inf)
        for obj in objects:
            ev = obj.evaluated_get(dg)
            mesh = ev.to_mesh()
            if mesh is None:
                continue
            try:
                xyz = np.empty((len(mesh.vertices), 3), np.float32)
                mesh.vertices.foreach_get('co', xyz.ravel())
                if len(xyz):
                    m = np.array(inverse @ ev.matrix_world)
                    xyz = xyz @ m[:3,:3].T + m[:3,3]
                    lo = np.minimum(lo, xyz.min(axis=0))
                    hi = np.maximum(hi, xyz.max(axis=0))
            finally:
                ev.to_mesh_clear()
        if not np.isfinite(lo).all():
            raise ValueError('An oriented box needs at least one evaluated vertex')
        self.size_mm = np.rint((hi - lo)*1000).astype(int).tolist()
        self.corners = [Vector((x,y,z)) for z in (lo[2],hi[2]) for x,y in
                        ((lo[0],lo[1]), (hi[0],lo[1]), (hi[0],hi[1]), (lo[0],hi[1]))]

    def project(self, scene):
        matrix = self.pose()
        corners = [project_point(scene, matrix @ p) for p in self.corners]
        pivot = project_point(scene, matrix.translation)
        return dict(corners=[clamp_point(p) for p in corners], corners_unclipped=corners,
                    pivot=clamp_point(pivot), pivot_unclipped=pivot, size_mm=self.size_mm)
