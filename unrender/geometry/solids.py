"""Many small hard-surface solids batched into one mesh per (name, material). From the tunnel.

    b = Batch()
    b.box('Shelf', 'oak', x0, x1, y0, y1, z0, z1)
    b.span('Skirting', 'paint', y0, y1, [(x, z), ...])   # closed X/Z profile extruded along Y
    objects = b.finish(collection, {'oak': mat, 'paint': mat2})
"""
import math

import bpy
from mathutils import Vector

from unrender.core.objects import mesh_object


class Batch:
    def __init__(self, cuts=(), *, transform=None):
        """Split spans at Y stations, then optionally map each vertex to world XYZ."""
        self.cuts = sorted(cuts)
        self.transform = transform
        self.parts = {}

    def solid(self, name, mat, vertices, faces):
        verts, polys = self.parts.setdefault((name, mat), ([], []))
        base = len(verts)
        if self.transform is not None:
            vertices = map(self.transform, vertices)
        verts.extend(tuple(v) for v in vertices)
        polys.extend(tuple(base + i for i in f) for f in faces)

    def span(self, name, mat, y0, y1, profile):
        """Closed X/Z profile (counter-clockwise seen from -Y) extruded from y0 to y1."""
        n = len(profile)
        cuts = [y0] + [y for y in self.cuts if y0 < y < y1] + [y1]
        verts = [(x, y, z) for y in cuts for x, z in profile]
        faces = [tuple(range(n)), tuple(range(len(verts) - 1, len(verts) - n - 1, -1))]
        for j in range(len(cuts) - 1):
            for i in range(n):
                a, b = j * n + i, j * n + (i + 1) % n
                faces.append((a, a + n, b + n, b))
        self.solid(name, mat, verts, faces)

    def loft(self, name, mat, rings):
        """Closed solid through aligned rings of equal size."""
        n = len(rings[0])
        last = (len(rings) - 1) * n
        faces = [tuple(reversed(range(n))), tuple(range(last, last + n))]
        for start in range(0, last, n):
            for i in range(n):
                a, b = start + i, start + (i + 1) % n
                faces.append((a, b, b + n, a + n))
        self.solid(name, mat, [p for ring in rings for p in ring], faces)

    def prism_x(self, name, mat, x0, x1, yz):
        """Y/Z outline extruded along X."""
        area = sum(y * zz - yy * z for (y, z), (yy, zz) in zip(yz, yz[1:] + yz[:1]))
        outline = yz if area > 0 else yz[::-1]
        self.loft(name, mat, [[(x, y, z) for y, z in outline] for x in sorted((x0, x1))])

    def rod(self, name, mat, start, end, radius, sides=12):
        a, b = Vector(start), Vector(end)
        axis = (b - a).normalized()
        u = axis.orthogonal().normalized() * radius
        v = axis.cross(u)
        circle = [u * math.cos(math.tau * i / sides) + v * math.sin(math.tau * i / sides) for i in range(sides)]
        self.loft(name, mat, [[c + d for d in circle] for c in (a, b)])

    def box(self, name, mat, x0, x1, y0, y1, z0, z1):
        self.span(name, mat, y0, y1, [(x0, z0), (x1, z0), (x1, z1), (x0, z1)])

    def finish(self, collection, materials):
        objects = []
        for (name, mat), (verts, faces) in self.parts.items():
            obj = mesh_object(collection, name, verts, faces)
            if materials.get(mat):
                obj.data.materials.append(materials[mat])
            objects.append(obj)
        return objects


def repeat(first, pitch, lo, hi):
    """Stations first + k * pitch inside [lo, hi]."""
    return [first + i * pitch for i in range(math.ceil((lo - first) / pitch), math.floor((hi - first) / pitch) + 1)]


def instance(collection, cache, family, name, factory):
    """Linked copy of one shared mesh per family; factory(name) builds the first."""
    if family in cache:
        obj = cache[family].copy()
        obj.name = name
        collection.objects.link(obj)
    else:
        obj = factory(name)
        obj.data.name = family
        cache[family] = obj
    return obj


def collection_instance(collection, source, name, location):
    """Place a linked assembly with its source collection's instance offset."""
    obj = bpy.data.objects.new(name, None)
    obj.instance_type = 'COLLECTION'
    obj.instance_collection = source
    collection.objects.link(obj)
    obj.location = location
    return obj
