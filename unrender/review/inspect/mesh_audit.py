"""Count cage/evaluated mesh topology and optional intersecting face pairs in Z-up world metres."""
from itertools import combinations

import bmesh
import bpy
from mathutils.bvhtree import BVHTree
from unrender.pipeline.common import from_args
from .scene import meshes, world_tree, write


def topology(mesh, intersections):
    bm = bmesh.new()
    try:
        bm.from_mesh(mesh)
        pending = set(bm.verts)
        components = 0
        while pending:
            stack = [pending.pop()]
            while stack:
                v = stack.pop()
                for edge in v.link_edges:
                    other = edge.other_vert(v)
                    if other in pending:
                        pending.remove(other)
                        stack.append(other)
            components += 1
        count = len(bm.faces)
        quads = sum(len(f.verts) == 4 for f in bm.faces)
        row = dict(faces=count, quads=quads, quad_share=quads/count if count else None,
                   components=components, open_edges=sum(e.is_boundary for e in bm.edges),
                   nonmanifold_edges=sum(not e.is_manifold for e in bm.edges),
                   inconsistent_edges=sum(e.is_manifold and not e.is_contiguous for e in bm.edges),
                   nonmanifold_vertices=sum(not v.is_manifold for v in bm.verts),
                   zero_area_faces=sum(f.calc_area() < 1e-16 for f in bm.faces),
                   signed_volume_local=bm.calc_volume(signed=True))
    finally:
        bm.free()
    if intersections:
        faces = [p.vertices[:] for p in mesh.polygons]
        tree = BVHTree.FromPolygons([v.co for v in mesh.vertices], faces)
        row['self_intersections'] = sum(j > i and set(faces[i]).isdisjoint(faces[j])
                                        for i, j in tree.overlap(tree))
    return row


def audit_mesh(obj, depsgraph, *, intersections=False):
    return dict(cage=topology(obj.data, intersections),
                evaluated=topology(obj.evaluated_get(depsgraph).data, intersections))


def run(a):
    scene, _, _ = from_args(a)
    graph = bpy.context.evaluated_depsgraph_get()
    objects = meshes(scene, a.collection)
    if a.objects:
        by_name = {o.name: o for o in objects}
        objects = [by_name[name] for name in a.objects]
    result = {'objects': {o.name: audit_mesh(o, graph, intersections=a.intersections) for o in objects}}
    if a.intersections:
        trees = {obj: world_tree(obj, graph) for obj in objects}
        pairs = []
        for obj, other in combinations(objects, 2):
            count = len(trees[obj].overlap(trees[other]))
            if count:
                pairs.append(dict(objects=[obj.name, other.name], evaluated_face_pairs=count))
        result['intersecting_pairs'] = pairs
    return write(a.out, result)
