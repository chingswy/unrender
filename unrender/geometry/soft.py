"""Seat meshes on evaluated supports and freeze deterministic cloth simulations."""
from contextlib import contextmanager
from math import ceil

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree


def _geometry(obj, graph):
    ev = obj.evaluated_get(graph)
    mesh = ev.to_mesh()
    try:
        return ([ev.matrix_world @ v.co for v in mesh.vertices],
                [tuple(p.vertices) for p in mesh.polygons])
    finally:
        ev.to_mesh_clear()


def surface_tree(objects):
    """BVH of the evaluated, world-space surfaces of objects."""
    graph = bpy.context.evaluated_depsgraph_get()
    verts, polys = [], []
    for obj in objects:
        points, faces = _geometry(obj, graph)
        base = len(verts)
        verts.extend(points)
        polys.extend([base + i for i in face] for face in faces)
    return BVHTree.FromPolygons(verts, polys)


def _unit(axis):
    up = Vector(axis)
    if up.length == 0:
        raise ValueError("The seating axis must be nonzero")
    return up.normalized()


def _translate(obj, axis, distance):
    if obj.parent:
        axis = (obj.parent.matrix_world @ obj.matrix_parent_inverse).to_3x3().inverted() @ axis
    # Keep the displacement at Python precision until Blender stores the result.
    obj.location = tuple(v + d * distance for v, d in zip(obj.location, axis))


def drop(obj, supports, clearance=0.0, *, axis=(0, 0, 1), contact_band=.01):
    """Lower along negative world axis to the smallest gap under the low vertex band, in metres."""
    if contact_band <= 0:
        raise ValueError("The contact band must be positive")
    up = _unit(axis)
    bpy.context.view_layer.update()
    tree = surface_tree(supports)
    points, _ = _geometry(obj, bpy.context.evaluated_depsgraph_get())
    bottom = min(p.dot(up) for p in points)
    gaps = []
    for p in points:
        height = p.dot(up)
        if height < bottom + contact_band:
            hit = tree.ray_cast(p + up * 1e-4, -up)[0]
            if hit is not None:
                gaps.append(height - hit.dot(up))
    if not gaps:
        return 0.0
    distance = min(gaps) - clearance
    _translate(obj, up, -distance)
    return distance


@contextmanager
def _collisions(scene, colliders, thickness, isolate):
    visibility = []
    created = []
    previous = {}
    completed = False
    try:
        if isolate:
            for obj in scene.objects:
                enabled = obj in colliders
                for mod in obj.modifiers:
                    if mod.type == 'COLLISION' and mod.show_viewport != enabled:
                        visibility.append((mod, mod.show_viewport))
                        mod.show_viewport = enabled
            bpy.context.view_layer.update()
        for obj in colliders:
            if any(m.type == 'COLLISION' for m in obj.modifiers):
                previous[obj] = obj.collision.thickness_outer
            else:
                created.append((obj, obj.modifiers.new('Collision', 'COLLISION')))
            obj.collision.thickness_outer = thickness
        yield
        completed = True
    finally:
        if isolate or not completed:
            for mod, old in visibility:
                mod.show_viewport = old
            for obj, old in previous.items():
                obj.collision.thickness_outer = old
            for obj, mod in created:
                obj.modifiers.remove(mod)
            bpy.context.view_layer.update()


def settle(cloth, colliders, *, frames=80, pins=(), mass=0.3, bending=0.5, thickness=0.004,
           self_collision=True, quality=8, isolate=False):
    """Simulate from frame one, apply cloth, then rewind. Pins are mesh vertex indices.

    By default collision modifiers persist for later simulations. With isolate=True
    only the supplied supports participate and their previous settings are restored.
    """
    if frames < 1 or quality < 1 or thickness <= 0:
        raise ValueError("Positive frame count, quality and thickness are required")
    scene = bpy.context.scene
    with _collisions(scene, tuple(dict.fromkeys(colliders)), thickness, isolate):
        mod = cloth.modifiers.new('Cloth', 'CLOTH')
        group = None
        try:
            s = mod.settings
            s.quality, s.mass, s.bending_stiffness = quality, mass, bending
            if pins:
                group = cloth.vertex_groups.new(name='pins')
                group.add(list(pins), 1.0, 'REPLACE')
                s.vertex_group_mass = group.name
            c = mod.collision_settings
            c.use_collision, c.distance_min = True, thickness
            c.use_self_collision, c.self_distance_min = self_collision, thickness
            mod.point_cache.frame_start, mod.point_cache.frame_end = 1, frames
            for frame in range(1, frames + 1):
                scene.frame_set(frame)
            with bpy.context.temp_override(object=cloth, active_object=cloth, selected_objects=[cloth]):
                if 'FINISHED' not in bpy.ops.object.modifier_apply(modifier=mod.name):
                    raise RuntimeError(f"Could not freeze cloth on {cloth.name}")
        except Exception:
            cloth.modifiers.remove(mod)
            if group is not None:
                cloth.vertex_groups.remove(group)
            raise
        finally:
            scene.frame_set(1)
    return cloth


def seat_on_peg(obj, peg, *, axis=(0, 0, 1), lift_limit=.020, drop_limit=.014,
                step=.00025, clearance=.000004, iterations=12):
    """Move a frozen garment to first sampled shell contact along negative world axis.

    If initially intersecting, lift until clear. Bracket contact on descent and
    bisect, leaving clearance above the bracket. Return signed travel along axis
    in metres. A failed bracket leaves the garment in place.
    """
    if min(lift_limit, drop_limit, step) <= 0 or iterations < 1 or clearance < 0:
        raise ValueError("Use positive search limits and step, and nonnegative clearance")
    up = _unit(axis)
    bpy.context.view_layer.update()
    graph = bpy.context.evaluated_depsgraph_get()
    verts, faces = _geometry(obj, graph)
    support, support_faces = _geometry(peg, graph)
    tree = BVHTree.FromPolygons(support, support_faces)
    # Faces outside the swept support interval cannot reach the peg.
    floor = min(p.dot(up) for p in support) - lift_limit - step
    ceiling = max(p.dot(up) for p in support) + drop_limit + step
    heights = [p.dot(up) for p in verts]
    nearby = [f for f in faces if max(heights[i] for i in f) >= floor
              and min(heights[i] for i in f) <= ceiling]
    used = sorted({i for face in nearby for i in face})
    remap = {old: new for new, old in enumerate(used)}
    faces = [tuple(remap[i] for i in face) for face in nearby]
    verts = [verts[i] for i in used]

    if not faces:
        raise ValueError(f"No peg contact found for {obj.name}")

    def touches(d):
        shifted = [(v.x + up.x*d, v.y + up.y*d, v.z + up.z*d) for v in verts]
        return bool(tree.overlap(BVHTree.FromPolygons(shifted, faces)))

    upper = 0.
    while touches(upper):
        if upper >= lift_limit:
            raise ValueError(f"No clear starting position for {obj.name}")
        upper = min(lift_limit, upper + 2*step)
    lower = upper
    for _ in range(ceil(drop_limit / step)):
        lower = max(upper - drop_limit, lower - step)
        if touches(lower):
            break
    else:
        raise ValueError(f"No peg contact found for {obj.name}")
    for _ in range(iterations):
        mid = (upper + lower) * .5
        if touches(mid):
            lower = mid
        else:
            upper = mid
    _translate(obj, up, upper + clearance)
    bpy.context.view_layer.update()
    return upper + clearance
