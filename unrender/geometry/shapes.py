"""Planar perimeters and quad sweeps in object-local coordinates."""
import math
from numbers import Real

from mathutils import Vector

from . import quad


def rounded_rect(width, height, radius, steps=6):
    """Return a centred XY perimeter, counterclockwise from the upper right."""
    if steps < 1 or not 0 <= radius <= min(width, height) / 2:
        raise ValueError("Invalid rounded rectangle dimensions or corner steps")
    points = []
    for sx, sy, angle in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)):
        for k in range(steps + 1):
            a = math.radians(angle + 90 * k / steps)
            points.append((sx * (width / 2 - radius) + radius * math.cos(a),
                           sy * (height / 2 - radius) + radius * math.sin(a)))
    return points


def _rings(path, radii, sides, loop, rotate):
    if len(path) < (3 if loop else 2) or sides < 3 or len(radii) != len(path):
        raise ValueError("Supply a radius per path point and at least three sides")
    if not loop and sides % 2:
        raise ValueError("Quad caps on an open sweep require an even number of sides")
    previous_axis = (path[1] - path[0]).normalized()
    radial = previous_axis.orthogonal().normalized() if rotate else None
    rings = []
    for i, (point, radius) in enumerate(zip(path, radii)):
        before = path[i-1] if i or loop else point
        after = path[(i+1) % len(path)] if loop or i+1 < len(path) else point
        axis = (after - before).normalized()
        if rotate:
            radial = previous_axis.rotation_difference(axis) @ radial
            binormal = axis.cross(radial).normalized()
        else:
            if radial is None:
                radial = axis.orthogonal().normalized()
            radial = (radial - axis * radial.dot(axis)).normalized()
            binormal = axis.cross(radial)
        rings.append([point + radius * (radial * math.cos(j*math.tau/sides)
                                        + binormal * math.sin(j*math.tau/sides))
                      for j in range(sides)])
        previous_axis = axis
    return rings


def tube(collection, name, centers, radii, material=None, sides=10, levels=1, loop=False):
    """Sweep variable radii, rotating the radial frame with each tangent change."""
    path = list(map(Vector, centers))
    radii = [radii] * len(path) if isinstance(radii, Real) else list(radii)
    return quad.skin(collection, name, _rings(path, radii, sides, loop, True),
                     material=material, levels=levels, loop=loop)


def bead(collection, name, points, radius, material=None, *, closed=False, sides=6, levels=0):
    """Sweep a constant-radius cord by projecting its radial onto each tangent plane."""
    path = list(map(Vector, points))
    return quad.skin(collection, name, _rings(path, [radius] * len(path), sides, closed, False),
                     material=material, levels=levels, loop=closed)


def spline_centerline(points, loop=False):
    """Sample a uniform cubic B-spline twice per span, clamping open endpoints."""
    pts = list(map(Vector, points))
    if len(pts) < (3 if loop else 2):
        raise ValueError("Too few spline control points")
    if not loop:
        pts = [pts[0], pts[0]] + pts + [pts[-1], pts[-1]]
    result = []
    for i in range(len(pts) if loop else len(pts)-3):
        a, b, c, d = (pts[(i+j) % len(pts)] for j in range(4))
        for t in (0, .5):
            result.append((a*(1-t)**3 + b*(3*t**3-6*t*t+4) +
                           c*(-3*t**3+3*t*t+3*t+1) + d*t**3) / 6)
    if not loop:
        result.append(pts[-1])
    return result


def welt(collection, name, points, radius, material=None, loop=True):
    """Follow a subdivided upholstery perimeter with an eight-sided sewn cord."""
    path = spline_centerline(points, loop)
    path = [p for i, p in enumerate(path) if i == 0 or (p-path[i-1]).length > 1e-7]
    return bead(collection, name, path, radius, material, closed=loop, sides=8, levels=1)
