"""Editable animal control cages. Coordinates and full section widths/heights are local metres.

Use X across the animal, Y down its length, Z up. Build the body, neck and head
as a single shell. Appendage builders work in the local frame of their attachment.
"""
from dataclasses import dataclass
import math

import bpy
from mathutils import Matrix, Vector

from . import quad, shapes


@dataclass(frozen=True)
class Section:
    """Measured centre, two full diameters and superellipse exponent (2 = ellipse).

    An optional plane normal overrides the local spine tangent, e.g. for sections
    measured on horizontal slices through a neck. Keep normals consistently ordered.
    """
    center: tuple
    width: float
    height: float
    profile: float = 2.
    normal: tuple | None = None


def shell(collection, name, stations, *, across=(1, 0, 0), sides=12, levels=2, material=None):
    """Loft a capped quad shell along a spine with a parallel-transported lateral axis."""
    stations = list(stations)
    points = [Vector(s.center) for s in stations]
    if len(points) < 2 or sides < 4 or sides % 2:
        raise ValueError('Supply at least two sections and an even side count of four or more')
    if any((b-a).length < 1e-9 for a, b in zip(points, points[1:])):
        raise ValueError('Consecutive section centres coincide')
    previous = None
    lateral = Vector(across)
    rings = []
    end_frames = []
    for i, (s, p) in enumerate(zip(stations, points)):
        if min(s.width, s.height, s.profile) <= 0:
            raise ValueError('Section diameters and profile must be positive')
        axis = (Vector(s.normal) if s.normal is not None else
                points[min(i+1, len(points)-1)] - points[max(i-1, 0)])
        if axis.length < 1e-9:
            raise ValueError('Section needs a nonzero normal')
        axis.normalize()
        if previous is not None:
            lateral = previous.rotation_difference(axis) @ lateral
        lateral = lateral - axis * lateral.dot(axis)
        if lateral.length < 1e-8:
            lateral = axis.orthogonal()
        lateral.normalize()
        vertical = axis.cross(lateral)
        if i in (0, len(points)-1):
            end_frames.append((p, lateral.copy(), vertical.copy(), s))
        ring = []
        for j in range(sides):
            a = math.tau*j/sides
            c, t = math.cos(a), math.sin(a)
            x = .5*s.width*math.copysign(abs(c)**(2/s.profile), c)
            y = .5*s.height*math.copysign(abs(t)**(2/s.profile), t)
            ring.append(p + lateral*x + vertical*y)
        rings.append(ring)
        previous = axis
    obj = quad.skin(collection, name, rings, levels=levels, material=material)
    # One longitudinal strip and two separate cap islands. Using the same surface
    # UV on the evaluated cage allows native Blender hair roots to follow a pose.
    mesh = obj.data
    uv = mesh.uv_layers.new(name='Shell')
    rim_count = len(rings)*sides
    second_cap = rim_count + (len(mesh.vertices)-rim_count)//2
    for poly in mesh.polygons:
        ids = list(poly.vertices)
        first, last = min(ids)//sides, max(ids)//sides
        if last < len(rings) and last == first+1:
            seam = max(j%sides for j in ids)-min(j%sides for j in ids) > 1
            coords = [(.72*(sides if seam and j%sides == 0 else j%sides)/sides,
                       .02+.96*(j//sides)/(len(rings)-1)) for j in ids]
        else:
            cap = int(min(ids) >= second_cap or sides <= min(ids) < rim_count)
            center, u, v, s = end_frames[cap]
            coords = []
            for j in ids:
                offset = mesh.vertices[j].co-center
                coords.append((.86+.23*offset.dot(u)/s.width,
                               .25+.5*cap+.23*offset.dot(v)/s.height))
        for index, coord in zip(poly.loop_indices, coords):
            uv.data[index].uv = coord
    return obj


def paired(collection, name, landmark, build, *, poses=None, parent=None):
    """Attach mirrored copies of local parts at ±X. Return side-keyed pivot empties.

    build(collection, name) returns one unparented object or a list in +X-side
    coordinates. poses['L' or 'R'] is an optional local 4x4 transform applied
    about that landmark before mirroring. Each pivot can be posed again later.
    """
    poses = poses or {}
    made = build(collection, name)
    parts = [made] if isinstance(made, bpy.types.Object) else list(made)
    if not parts or any(p.parent for p in parts):
        raise ValueError('Pair builder must supply unparented local parts')
    pivots = {}
    for side, sign in (('R', 1.), ('L', -1.)):
        pivot = bpy.data.objects.new(f'{name}.{side} pivot', None)
        collection.objects.link(pivot)
        pivot.empty_display_type = 'PLAIN_AXES'
        pivot.empty_display_size = .02
        pivot.parent = parent
        mirror = Matrix.Diagonal((sign, 1., 1., 1.))
        pivot.matrix_basis = mirror @ Matrix.Translation(landmark) @ poses.get(side, Matrix.Identity(4))
        for part in parts:
            if side == 'L':
                child = part.copy()
                collection.objects.link(child)
                child.name = part.name.removesuffix('.R') + '.L'
            else:
                child = part
                child.name += '.R'
            child.parent = pivot
        pivots[side] = pivot
    return pivots


def limb(collection, name, joints, radii, *, sides=8, levels=1, material=None):
    """A tapered closed tube. Bracket a knuckle with smaller radii to control its bulge."""
    joints, radii = list(joints), list(radii)
    if not radii or min(radii) <= 0 or any((Vector(b)-Vector(a)).length < 1e-9
                                            for a, b in zip(joints, joints[1:])):
        raise ValueError('Supply distinct joints and positive radii')
    return shapes.tube(collection, name, joints, radii, sides=sides, levels=levels, material=material)


def web(collection, name, toes, *, thickness, reach=.80, levels=1, material=None):
    """Closed membrane across ordered toe paths, with scallops between the toe tips.

    Toe paths run from distinct heel points to tips, ordered across a local XY sole.
    Thickness is along local Z. A web and its toe tubes can share the foot pivot.
    """
    if len(toes) < 2 or thickness <= 0 or not 0 < reach <= 1:
        raise ValueError('A web needs adjacent toe paths, positive thickness and reach in (0, 1]')
    paths = [list(map(Vector, t)) for t in toes]
    if any(len(path) < 2 for path in paths):
        raise ValueError('Each toe needs a heel and tip')

    def point(path, u):
        # Station by arc length so adjacent rays may have different joint counts.
        spans = [(b-a).length for a, b in zip(path, path[1:])]
        if min(spans) <= 0:
            raise ValueError('Coincident toe joints')
        d = u * sum(spans)
        for i, span in enumerate(spans):
            if d <= span:
                return path[i].lerp(path[i+1], d/span)
            d -= span
        return path[-1]

    rings = []
    for j in range(2*len(paths)-1):
        a, b = paths[j//2], paths[(j+1)//2]
        end = reach * (.83 if j % 2 else 1.)
        line = [point(a, t).lerp(point(b, t), .5) for t in (0., .38*end, .83*end, end)]
        dz = Vector((0, 0, thickness/2))
        rings.append([p+dz for p in line] + [p-dz for p in reversed(line)])
    # A strip-grid end cap avoids a pole on the paper-thin edge of the web.
    verts = [p for ring in rings for p in ring]
    faces = []
    for i in range(len(rings)-1):
        quad.bridge_rings(faces, range(8*i, 8*i+8), range(8*i+8, 8*i+16))
    for offset in (0, len(verts)-8):
        for i in range(3):
            faces.append(tuple(offset+k for k in (i, i+1, 6-i, 7-i)))
    return quad.cage(collection, name, verts, faces, levels=levels, material=material)


def tail_fan(collection, name, root, *, length, width, thickness, angles, levels=1, material=None):
    """Flat, capped vanes from a common root, aimed along local +Y. Angles in radians.

    width is the full width of one vane. The centre plane is slightly cambered.
    Parts keep independent pivot transforms for posing and linked control geometry.
    """
    if min(length, width, thickness) <= 0:
        raise ValueError('Fan dimensions must be positive')
    stations = [Section((0, length*t, thickness*z), width*w, thickness*h, 2.4)
                for t, z, w, h in ((0, 0, .18, .65), (.18, .22, .62, 1), (.62, .42, 1, .85),
                                   (.90, .25, .82, .60), (.99, 0, .28, .35), (1, 0, .07, .14))]
    parts = []
    for i, angle in enumerate(angles):
        if i == 0:
            part = shell(collection, name, stations, sides=8, levels=levels, material=material)
        else:
            part = parts[0].copy()
            collection.objects.link(part)
        part.name = f'{name} {i+1:02d}'
        part.location = root
        part.rotation_euler.z = angle
        parts.append(part)
    return parts


def sagittal_shell(collection, name, stations, *, half_spans=12, levels=2, relax=.12):
    """Loft one half in +X, mirror its quads and reuse vertices on the sagittal seam.

    Sections lie in planes containing X, with their centres on X=0. Half-square
    disk grids close the ends without a triangle fan. Diameters are in metres.
    """
    stations = list(stations)
    if len(stations) < 2 or half_spans < 4 or half_spans % 4:
        raise ValueError('Supply two or more sections and a multiple of four half-spans')
    arches = []
    for i, section in enumerate(stations):
        centre = Vector(section.center)
        if section.normal is None:
            before = Vector(stations[max(i-1,0)].center)
            after = Vector(stations[min(i+1,len(stations)-1)].center)
            normal = after-before
        else:
            normal = Vector(section.normal)
        if abs(centre.x) > 1e-9 or abs(normal.x) > 1e-9 or normal.length == 0:
            raise ValueError('Use centred sections with sagittal normals')
        if min(section.width, section.height, section.profile) <= 0:
            raise ValueError('Section diameters and profile must be positive')
        transverse = Vector((1, 0, 0))
        vertical = normal.normalized().cross(transverse)
        arch = []
        for j in range(half_spans+1):
            angle = math.pi*(j/half_spans-.5)
            c, s = math.cos(angle), math.sin(angle)
            x = abs(c)**(2/section.profile) if 0<j<half_spans else 0.
            z = math.copysign(abs(s)**(2/section.profile), s)
            arch.append(centre + .5*(section.width*x*transverse + section.height*z*vertical))
        arches.append(arch)

    obj = sagittal_rings(collection, name, arches, levels=levels)
    if relax:
        smooth = obj.modifiers.new('Relax fitted sections', 'LAPLACIANSMOOTH')
        smooth.lambda_factor = relax
        smooth.iterations = 2
        smooth.use_volume_preserve = True
        if levels:
            obj.modifiers.move(len(obj.modifiers)-1, 0)
    return obj


def sagittal_rings(collection, name, arches, *, levels=2):
    """Mirror positive-X section arches with endpoints on X=0 into a closed quad cage."""
    arches = [list(map(Vector, arch)) for arch in arches]
    half_spans = len(arches[0])-1 if arches else 0
    if len(arches)<2 or half_spans<4 or half_spans%4:
        raise ValueError('Use at least two arches with a multiple of four spans')
    half_grid = half_spans//4
    verts, faces, rings = [], [], []

    def vertex(point):
        verts.append(point)
        return len(verts)-1

    for arch in arches:
        if (len(arch)!=half_spans+1 or max(abs(arch[i].x) for i in (0,-1))>1e-9
                or any(p.x<=0 for p in arch[1:-1])):
            raise ValueError('Use equal positive-X arches ending on the sagittal plane')
        arch[0].x = arch[-1].x = 0.
        ring = [vertex(p) for p in arch]
        if rings:
            prev = rings[-1]
            faces.extend((prev[i], prev[i+1], ring[i+1], ring[i]) for i in range(half_spans))
        rings.append(ring)

    for rim in (rings[0], rings[-1]):
        centre = verts[rim[0]].lerp(verts[rim[-1]],.5)
        grid = {}
        for x in range(half_grid+1):
            for z in range(-half_grid, half_grid+1):
                r = max(x, abs(z))
                # The three outer square edges correspond to quarter/eighth arcs.
                if r == 0:
                    angle = 0.
                elif x >= abs(z):
                    angle = math.pi/4*z/x
                else:
                    angle = math.copysign(math.pi/2-math.pi/4*x/r, z)
                position = (angle/math.pi+.5)*half_spans
                lo = min(math.floor(position), half_spans-1)
                edge = verts[rim[lo]].lerp(verts[rim[lo+1]],position-lo)
                grid[x,z] = (rim[round(position)] if r==half_grid
                             else vertex(centre.lerp(edge,r/half_grid)))
        for x in range(half_grid):
            for z in range(-half_grid, half_grid):
                faces.append((grid[x,z], grid[x+1,z], grid[x+1,z+1], grid[x,z+1]))

    opposite = []
    for i, p in enumerate(verts[:]):
        opposite.append(i if p.x == 0 else vertex(Vector((-p.x, p.y, p.z))))
    faces += [tuple(opposite[i] for i in reversed(face)) for face in faces]
    return quad.cage(collection, name, verts, faces, levels=levels)
