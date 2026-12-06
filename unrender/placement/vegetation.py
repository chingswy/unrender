"""Rooted leaf prototypes and deterministic scattering in world XY metres (Z up).

Prototype mesh coordinates are local to the root or waterline. Prototype collections
can stay unlinked from the scene. Every placed object has its own editable transform.
"""
from bisect import bisect_left
from collections import defaultdict
import math
import random

import bpy
from mathutils import Matrix, Vector, geometry
from mathutils.bvhtree import BVHTree

from unrender.geometry import quad
from unrender.environment import water


def _blade(rows, height, width, bend, twist, yaw, steps):
    """Append a folded strip to a shared mesh. Three vertices span each leaf section."""
    if height <= 0 or width <= 0 or steps < 3:
        raise ValueError('Expected a positive blade height and width and at least three spans')
    verts, faces = rows
    base = len(verts)
    for i in range(steps+1):
        t = i/steps
        # Bend is tip displacement in heights. A strongly arched tip can descend.
        x, z = height*bend*t*t, height*(t-.52*abs(bend)*t**3)
        angle = yaw + twist*t
        half = .5*width*(.42+.85*math.sin(math.pi*t)**.75)*(1-.985*t**2)
        mid = Vector((x*math.cos(yaw), x*math.sin(yaw), z))
        side = Vector((-math.sin(angle), math.cos(angle), 0))*half
        keel = Vector((math.cos(angle), math.sin(angle), 0))*.23*half
        verts.extend((mid-side, mid+keel, mid+side))
        if i:
            k = base + 3*(i-1)
            faces.extend(((k,k+1,k+4,k+3),(k+1,k+2,k+5,k+4)))



def _leaf_mesh(collection, name, rows, steps, material):
    obj = quad.cage(collection, name, *rows, levels=0, material=material)
    # U crosses the folded midrib, V follows each independent blade from root to tip.
    mesh = obj.data
    uv = mesh.uv_layers.new(name='Blade')
    coords = [(i % 3 / 2, (i // 3 % (steps+1)) / steps) for i in range(len(mesh.vertices))]
    uv.data.foreach_set('uv', [x for loop in mesh.loops for x in coords[loop.vertex_index]])
    return obj

def blade(collection, name, *, height=1., width=.04, bend=.28, twist=.25, steps=8, material=None):
    """Single two-sided, tapered blade with a midrib fold. Twist is in radians."""
    rows = ([], [])
    _blade(rows, height, width, bend, twist, 0., steps)
    return _leaf_mesh(collection, name, rows, steps, material)


def leaf_fan(collection, name, leaves, *, steps=8, material=None):
    """One linkable mesh of rooted blades. Each row is (height, width, bend, twist, yaw)."""
    rows = ([], [])
    for h, w, b, t, yaw in leaves:
        _blade(rows, h, w, b, t, yaw, steps)
    if not rows[0]:
        raise ValueError('A fan needs at least one leaf')
    return _leaf_mesh(collection, name, rows, steps, material)


class _Footprint:
    """Sample a simple polygon uniformly by triangle area, including concave outlines."""
    def __init__(self, polygon):
        p = [Vector(v[:2]) for v in polygon]
        if len(p) > 1 and p[0] == p[-1]:
            p.pop()
        if len(p) < 3 or any(a == b for a, b in zip(p,p[1:]+p[:1])):
            raise ValueError('Supply a simple footprint with at least three distinct corners')
        self.triangles = []
        self.weights = []
        self.area = 0.
        for indices in geometry.tessellate_polygon([p]):
            a,b,c = (p[i] for i in indices)
            area = abs((b-a).cross(c-a))*.5
            if area:
                self.triangles.append((a,b,c))
                self.area += area
                self.weights.append(self.area)
        if self.area == 0:
            raise ValueError('Footprint has no area')

    def sample(self, rng):
        a,b,c = self.triangles[bisect_left(self.weights, rng.random()*self.area)]
        u,v = math.sqrt(rng.random()), rng.random()
        return a*(1-u) + b*(u*(1-v)) + c*(u*v)

    def contains(self, p):
        return any(geometry.intersect_point_tri_2d(p,a,b,c) for a,b,c in self.triangles)


def _prototypes(items):
    items = list(items)
    if not items or any(obj.type != 'MESH' for obj in items):
        raise ValueError('Supply at least one mesh prototype with a local root origin')
    return items


def _instance(collection, source, point, rotation, scale):
    obj = source.copy()
    obj.parent = None
    obj.animation_data_clear()
    obj.hide_render = obj.hide_viewport = False
    collection.objects.link(obj)
    obj.matrix_world = Matrix.LocRotScale(point, rotation, scale)
    return obj


def clump(collection, prototypes, *, polygon=None, waterline=None, density, height=(.4, .8),
          wind=(1., 0.), lean=0., clumping=.5, radius=.20, seed=0, z=0.):
    """Scatter mesh instances at roots. A polygon takes roots/m² at z; an XYZ line roots/m.

    height is a uniform range of upright heights in metres. lean is radians toward
    the XY wind vector, independent of a fan's random yaw. clumping in [0,1] is
    the fraction drawn around centres of radius (metres). Waterline roots interpolate
    the polyline's original Z, including when clustered along its arc.
    """
    sources = _prototypes(prototypes)
    if (polygon is None) == (waterline is None):
        raise ValueError('Supply one footprint or one waterline')
    if density < 0 or not 0 <= clumping <= 1 or radius <= 0 or not 0 < height[0] <= height[1]:
        raise ValueError('Check density, height range, cluster fraction and radius')
    direction = Vector((wind[0], wind[1], 0))
    if lean and not direction.length:
        raise ValueError('A nonzero lean needs a wind direction')
    tilt = Matrix.Rotation(lean, 3, Vector((0,0,1)).cross(direction.normalized())) if lean else Matrix.Identity(3)
    peak = [max(v.co.z for v in s.data.vertices) if s.data.vertices else 0 for s in sources]
    if min(peak) <= 0:
        raise ValueError('Each rooted prototype must extend above its local origin')
    rng = random.Random(seed)
    if polygon is not None:
        footprint = _Footprint(polygon)
        measure = footprint.area
        def root(center):
            if center is not None:
                for _ in range(64):
                    p = center + Vector((rng.gauss(0,radius),rng.gauss(0,radius)))
                    if footprint.contains(p):
                        return p
            return footprint.sample(rng)
        def locate(p):
            return (p.x,p.y,z)
    else:
        points = [Vector(p) for p in waterline]
        if len(points) < 2 or any(len(p) != 3 for p in points):
            raise ValueError('A waterline needs at least two XYZ points')
        cumulative, measure = [], 0.
        for a,b in zip(points,points[1:]):
            length = (b-a).length
            if length == 0:
                raise ValueError('Consecutive waterline points coincide')
            measure += length
            cumulative.append(measure)
        def root(center):
            if center is not None:
                # Reflect the draw at each endpoint to avoid piles at clipped endpoints.
                return measure - abs((center+rng.gauss(0,radius))%(2*measure)-measure)
            return rng.random()*measure
        def locate(d):
            i = bisect_left(cumulative,d)
            lo = cumulative[i-1] if i else 0.
            return points[i].lerp(points[i+1],(d-lo)/(cumulative[i]-lo))
    count = round(measure*density)
    centers = [root(None) for _ in range(max(1,round(count/8)))] if clumping and count else []
    placed = []
    for _ in range(count):
        p = locate(root(rng.choice(centers) if centers and rng.random()<clumping else None))
        i = rng.randrange(len(sources))
        gain = rng.uniform(*height)/peak[i]
        heading = Matrix.Rotation(rng.uniform(0,math.tau),3,'Z')
        placed.append(_instance(collection,sources[i],p,(tilt @ heading).to_quaternion(),(gain,)*3))
    return placed


def scatter_surface(collection, prototypes, surface, polygon, *, count, spacing=0.,
                    heading=(0., math.tau), scale=(1., 1.), seed=0, offset=0.,
                    animated=False, follow_normal=False):
    """Scatter on the upper evaluated mesh inside a world XY polygon.

    spacing is minimum horizontal origin separation in metres. heading is a range
    of yaw angles in radians about +Z. scale is a uniform range of multipliers on
    local mesh coordinates. Animated surfaces use water.ride at the same XY.
    Returns the placed copies; an infeasible placement raises before linking any.
    """
    sources = _prototypes(prototypes)
    if (not isinstance(count,int) or count < 0 or spacing < 0 or heading[0]>heading[1]
            or not 0 < scale[0] <= scale[1] or surface.type != 'MESH'):
        raise ValueError('Check surface, count, spacing, heading and scale range')
    region = _Footprint(polygon)
    if not count:
        return []
    graph = bpy.context.evaluated_depsgraph_get()
    target = surface.evaluated_get(graph)
    # Cast world-vertical rays in mesh space, preserving correct normals under nonuniform scale.
    world = target.matrix_world
    inv = world.inverted()
    normal_matrix = inv.to_3x3().transposed()
    down = (inv.to_3x3() @ Vector((0,0,-1))).normalized()
    top = max((world @ Vector(c)).z for c in target.bound_box) + 1
    tree = BVHTree.FromObject(surface,graph)
    rng = random.Random(seed)
    grid = defaultdict(list)
    plan = []
    for _ in range(max(512, count*100)):
        p = region.sample(rng)
        if spacing:
            x,y = math.floor(p.x/spacing), math.floor(p.y/spacing)
            if any((p-q).length < spacing for i in range(x-1,x+2) for j in range(y-1,y+2)
                   for q in grid.get((i,j), ())):
                continue
        hit, normal, _, _ = tree.ray_cast(inv @ Vector((p.x,p.y,top)),down)
        if hit is None:
            continue
        if spacing:
            grid[x,y].append(p)
        plan.append((world @ hit,(normal_matrix @ normal).normalized()))
        if len(plan) == count:
            break
    if len(plan) != count:
        raise ValueError(f'Placed {len(plan)} of {count} roots; check mesh coverage and minimum spacing')
    placed = []
    for point,normal in plan:
        source = rng.choice(sources)
        rotation = Matrix.Rotation(rng.uniform(*heading),3,'Z').to_quaternion()
        gain = rng.uniform(*scale)
        if follow_normal and not animated:
            rotation = Vector((0,0,1)).rotation_difference(normal) @ rotation
        if not animated:
            point += normal*offset
        obj = _instance(collection,source,point,rotation,(gain,)*3)
        if animated:
            water.ride(obj,surface,offset_m=offset,follow_normal=follow_normal)
        placed.append(obj)
    return placed
