"""Quad control cages with a Subdivision Surface modifier (see references/methods/topology.md).

From the penguin cake. Rings are lists of (x, y, z); ring sizes may halve between
neighbours (2:1 reduction keeps all faces quads). Ends are capped with quads.
"""
import math

import bmesh
from mathutils import Vector

from unrender.core.objects import mesh_object


def cage(collection, name, vertices, faces, *, levels=2, material=None):
    """Mesh object from vertices and quad faces, normals recalculated, smooth, subdivided."""
    obj = mesh_object(collection, name, [tuple(v) for v in vertices], faces)
    mesh = obj.data
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    mesh.polygons.foreach_set('use_smooth', [True] * len(mesh.polygons))
    if material:
        mesh.materials.append(material)
    if levels:
        mod = obj.modifiers.new('Subdivision', 'SUBSURF')
        mod.levels = mod.render_levels = levels
    return obj


def bridge_rings(faces, lower, upper):
    """Quads between two closed rings of equal size, or of sizes 2n and n."""
    if len(lower) == len(upper):
        for i in range(len(lower)):
            j = (i + 1) % len(lower)
            faces.append((lower[i], lower[j], upper[j], upper[i]))
        return
    if len(lower) < len(upper):
        lower, upper = upper, lower
    assert len(lower) == 2 * len(upper) and len(lower) % 4 == 0
    for i in range(0, len(lower), 4):
        a, b, c, d, e = (lower[(i + k) % len(lower)] for k in range(5))
        u, v, w = (upper[(i // 2 + k) % len(upper)] for k in range(3))
        faces.extend(((a, b, v, u), (b, c, d, v), (d, e, w, v)))


def close_ring(verts, faces, rim):
    """Cap a closed ring with quads, halving it inward; poles end up at the centre."""
    center = sum((Vector(verts[i]) for i in rim), Vector()) / len(rim)
    while len(rim) >= 12 and len(rim) % 4 == 0:
        inner = []
        for i in rim[::2]:
            inner.append(len(verts))
            verts.append(center.lerp(Vector(verts[i]), .62))
        bridge_rings(faces, rim, inner)
        rim = inner
    if len(rim) == 4:
        faces.append(rim)
    else:
        pole = len(verts)
        verts.append(center)
        for j in range(0, len(rim), 2):
            faces.append((rim[j], rim[(j + 1) % len(rim)], rim[(j + 2) % len(rim)], pole))


def skin(collection, name, rings, *, loop=False, reverse=False, levels=2, material=None):
    """Closed quad mesh through rings; capped at both ends unless loop (a torus)."""
    verts, faces, borders = [], [], []
    for ring in rings:
        borders.append(list(range(len(verts), len(verts) + len(ring))))
        verts.extend(ring)
    for a, b in zip(borders, borders[1:]):
        bridge_rings(faces, a, b)
    if loop:
        bridge_rings(faces, borders[-1], borders[0])
    else:
        close_ring(verts, faces, borders[0][::-1])
        close_ring(verts, faces, borders[-1])
    if reverse:
        faces = [tuple(reversed(f)) for f in faces]
    return cage(collection, name, verts, faces, levels=levels, material=material)


def lathe(collection, name, profile, *, segments=32, aspect=1, deform=None, levels=2,
          material=None, center=(0, 0, 0), rotation=(0, 0, 0)):
    """Revolve (radius, z[, segments]) rows about Z. Radii are pre-scaled so the
    subdivided ring keeps the given radius. deform(a, r, z, x, y) -> (x, y, z).
    center and Euler rotation (radians) place the object without moving local vertices."""
    rings = []
    for values in profile:
        r, z = values[:2]
        count = values[2] if len(values) == 3 else segments
        gain = 3 / (2 + math.cos(math.tau / count)) if levels else 1
        ring = []
        for i in range(count):
            a = i * math.tau / count
            x, y = r * math.sin(a), -r * math.cos(a) * aspect
            x, y, h = deform(a, r, z, x, y) if deform else (x, y, z)
            ring.append((x * gain, y * gain, h))
        rings.append(ring)
    obj = skin(collection, name, rings, levels=levels, material=material)
    obj.location = center
    obj.rotation_euler = rotation
    return obj


def box_cage(collection, name, size, *, levels=2, material=None):
    """Axis-aligned box cage centred at the origin (use bevels or support loops for sharp edges)."""
    sx, sy, sz = (s / 2 for s in size)
    v = [(x, y, z) for z in (-sz, sz) for y in (-sy, sy) for x in (-sx, sx)]
    f = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    return cage(collection, name, v, f, levels=levels, material=material)
