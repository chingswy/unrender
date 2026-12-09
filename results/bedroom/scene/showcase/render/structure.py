"""Registered bedroom structure shot. Run in Blender with -- --out DIR [--ids]."""
import argparse
import json
import math
import shutil
import subprocess
from tempfile import TemporaryDirectory
from pathlib import Path
import sys
import time

import bpy
import numpy as np
import OpenImageIO as oiio
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Matrix, Vector
from mathutils.geometry import convex_hull_2d

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import stage
from shots import DESK_FRAME, DESK_ITEMS, DeskRig, look_at
from unrender.shots.motion import span

ROOM = [('bed', 'Bed'), ('cabinet', 'Bedside cabinet'), ('picture', 'Picture'),
        ('rack', 'Coat rack'), ('lounge', 'Lounge chair'), ('office', 'Office chair'), ('desk', 'Desk')]
ITEMS = ['notebooks' if key == 'folio0' else key for key, _, _ in DESK_ITEMS]
FRAME = [key for key, _, _ in DESK_FRAME]
REVEALS = {key: (14+15*i, 25+15*i) for i, (key, _) in enumerate(ROOM)}
REVEALS.update({key: (180+8*i, 188+8*i) for i, key in enumerate(ITEMS)})
LAST = 399
ARRIVAL = 379
# Centreline offsets clear the wainscot and the skirting at the surveyed origin.
CORNER = (.017, .012, .004)


def json_write(path, value):
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(value, separators=(',', ':'), allow_nan=False) + '\n')
    tmp.replace(path)


def evaluated_vertices(obj, graph):
    ev = obj.evaluated_get(graph)
    pts = np.empty((len(ev.data.vertices), 3), dtype=np.float32)
    ev.data.vertices.foreach_get('co', pts.ravel())
    matrix = np.array(ev.matrix_world)
    return pts @ matrix[:3, :3].T + matrix[:3, 3]


def metric_bounds(points, basis, fit_xy):
    """Measure in the assembly basis, or fit an upright OBB to a loose desk item."""
    local = points @ np.array(basis.to_3x3())
    if fit_xy:
        xy = local[:, :2]
        hull = xy[convex_hull_2d([Vector(v) for v in xy])]
        edges = np.roll(hull, 1, axis=0) - hull
        dirs = edges / np.maximum(np.linalg.norm(edges, axis=1, keepdims=True), 1e-12)
        perp = dirs[:, ::-1] * [-1, 1]
        wh = np.array([np.ptp(hull @ dirs.T, axis=0), np.ptp(hull @ perp.T, axis=0)])
        width, depth = sorted(wh[:, np.argmin(wh.prod(axis=0))], reverse=True)
    else:
        width, depth = np.ptp(local[:, :2], axis=0)
    return [round(v*1000) for v in (width, depth, np.ptp(local[:, 2]))]


def cage_coordinates(obj):
    """Face-varying distances to the authored edges survive render subdivision.

    Each triangle/quad stores perpendicular distances to its four supporting
    lines. Larger caps use a regular polygon chart, preserving perimeter edges
    without drawing the renderer's internal triangulation.
    """
    mesh = obj.data
    if mesh.uv_layers.get('Cage AB'):
        return
    coords = np.array([v.co[:] for v in mesh.vertices]) @ np.array(obj.matrix_world.to_3x3()).T
    values = np.full((len(mesh.loops), 6), 10., np.float32)
    for poly in mesh.polygons:
        start, n = poly.loop_start, poly.loop_total
        dst = values[start:start+n]
        pts = coords[list(poly.vertices)]
        if n <= 4:
            edges = np.roll(pts, -1, axis=0) - pts
            for i, (p, e) in enumerate(zip(pts, edges)):
                dst[:, i] = np.linalg.norm(np.cross(e, pts-p), axis=1)/max(np.linalg.norm(e), 1e-12)
            dst[:, 4:] = 0
        else:
            # Isolate the cap in UV space. The integer part encodes side count.
            theta = np.arange(n)*math.tau/n
            dst[:, 4] = n*4 + np.cos(theta)
            dst[:, 5] = np.sin(theta)
            scale = np.sqrt(max(poly.area, 1e-12)/math.pi)
            dst[:, :4] = scale
    for i, name in enumerate(('Cage AB', 'Cage CD', 'Cage cap')):
        uv = mesh.uv_layers.new(name=name, do_init=False)
        uv.uv.foreach_set('vector', values[:, 2*i:2*i+2].copy().ravel())
    for mod in obj.modifiers:
        if mod.type == 'SUBSURF':
            mod.uv_smooth = 'NONE'
    mesh.update()


class Surface:
    def __init__(self, scene):
        mat = bpy.data.materials.new('Structure / warm clay with authored edges')
        mat.use_nodes = True
        self.tree = mat.node_tree
        self.tree.nodes.clear()
        obj_attr = self.attribute
        pos = self.node('ShaderNodeNewGeometry').outputs['Position']
        x, y, z = self.xyz(pos)
        cam = self.node('ShaderNodeCameraData')
        self.pixel_angle = self.value(1/1450)
        pixel = self.math('MULTIPLY', cam.outputs['View Z Depth'], self.pixel_angle)
        self.wire = self.value(1)
        self.radius = self.value(0)
        self.grid_strength = self.value(0)
        distances = []
        for name in ('Cage AB', 'Cage CD', 'Cage cap'):
            uv = self.node('ShaderNodeUVMap')
            uv.uv_map = name
            distances.extend(self.xyz(uv.outputs[0])[:2])
        a, b, c, d, u, v = distances
        minimum = lambda a, b: self.math('MINIMUM', a, b)
        edge = minimum(minimum(a, b), minimum(c, d))
        # Signed distance to the nearest side of the n-gon in its cap chart.
        sides = self.math('MAXIMUM', 3, self.math('ROUND', self.math('DIVIDE', u, 4)))
        cx = self.math('SUBTRACT', u, self.math('MULTIPLY', sides, 4))
        angle = self.math('ARCTAN2', v, cx)
        step = self.math('DIVIDE', math.tau, sides)
        angle = self.math('SUBTRACT', self.math('FLOORED_MODULO', angle, step), self.math('MULTIPLY', step, .5))
        length = self.math('SQRT', self.math('ADD', self.math('MULTIPLY', cx, cx), self.math('MULTIPLY', v, v)))
        apothem = self.math('COSINE', self.math('MULTIPLY', step, .5))
        cap_edge = self.math('MULTIPLY', a, self.math('SUBTRACT', apothem, self.math('MULTIPLY', length, self.math('COSINE', angle))))
        edge = self.mix(self.math('GREATER_THAN', u, 2), edge, cap_edge)
        ink = self.ramp(self.math('DIVIDE', edge, pixel), 0, 1.2, 1, 0)
        ink = self.math('MULTIPLY', ink, self.wire)
        clay = self.mix(ink, (.57, .551, .529, 1), (.19, .182, .175, 1))

        def grid_line(period, half_width):
            def line_dist(coord):
                phase = self.math('FRACT', self.math('DIVIDE', coord, period))
                return self.math('MULTIPLY', period, minimum(phase, self.math('SUBTRACT', 1, phase)))
            dist = minimum(line_dist(x), line_dist(y))
            return self.ramp(self.math('DIVIDE', dist, pixel), 0, half_width, 1, 0)

        dist = self.node('ShaderNodeVectorMath')
        dist.operation = 'DISTANCE'
        self.set(dist.inputs[0], pos)
        dist.inputs[1].default_value = CORNER
        radial = self.ramp(self.math('SUBTRACT', self.radius, dist.outputs['Value']), -.12, .12, 0, 1)
        fade = self.ramp(cam.outputs['View Distance'], .8, 5.8, 1., .54)
        grid = self.math('MAXIMUM', self.math('MULTIPLY', .53, grid_line(.1, 1.9)), grid_line(1, 2.8))
        for factor in (obj_attr('structure_floor'), radial, fade, self.grid_strength):
            grid = self.math('MULTIPLY', grid, factor)
        clay = self.mix(grid, clay, (.055, .068, .077, 1))
        bsdf = self.node('ShaderNodeBsdfPrincipled')
        self.set(bsdf.inputs['Base Color'], clay)
        bsdf.inputs['Roughness'].default_value = .6
        gap = self.math('SUBTRACT', obj_attr('structure_cut'), z)
        band = self.math('LESS_THAN', gap, .0027)
        glow = self.node('ShaderNodeEmission')
        glow.inputs['Color'].default_value = (1, .105, .007, 1)
        glow.inputs['Strength'].default_value = 1.2
        cut_surface = self.shader(band, bsdf.outputs[0], glow.outputs[0])
        transparent = self.node('ShaderNodeBsdfTransparent').outputs[0]
        self.visible = self.math('GREATER_THAN', gap, 0)
        self.set(self.node('ShaderNodeOutputMaterial').inputs['Surface'],
                 self.shader(self.visible, transparent, cut_surface))
        scene.view_layers[0].material_override = None
        # Explicit slots work in both render engines, including linked meshes.
        for obj in scene.objects:
            if obj.type == 'MESH':
                obj.data.materials.clear()
                obj.data.materials.append(mat)

    def node(self, kind):
        return self.tree.nodes.new(kind)

    def set(self, socket, value):
        if isinstance(value, bpy.types.NodeSocket):
            self.tree.links.new(value, socket)
        else:
            socket.default_value = value

    def value(self, value):
        node = self.node('ShaderNodeValue')
        node.outputs[0].default_value = value
        return node.outputs[0]

    def math(self, op, a, b=0):
        node = self.node('ShaderNodeMath')
        node.operation = op
        self.set(node.inputs[0], a)
        self.set(node.inputs[1], b)
        return node.outputs[0]

    def xyz(self, source):
        node = self.node('ShaderNodeSeparateXYZ')
        self.set(node.inputs[0], source)
        return list(node.outputs)

    def attribute(self, name):
        node = self.node('ShaderNodeAttribute')
        node.attribute_type, node.attribute_name = 'OBJECT', name
        return node.outputs['Fac']

    def mix(self, fac, a, b):
        node = self.node('ShaderNodeMixRGB')
        self.set(node.inputs[0], fac)
        for socket, val in zip(list(node.inputs)[1:3], (a, b)):
            self.set(socket, (val, val, val, 1) if isinstance(val, (float, int)) else val)
        return node.outputs[0]

    def shader(self, factor, a, b):
        node = self.node('ShaderNodeMixShader')
        for socket, val in zip(node.inputs, (factor, a, b)):
            self.set(socket, val)
        return node.outputs[0]

    def ramp(self, val, lo, hi, start, end):
        node = self.node('ShaderNodeMapRange')
        node.interpolation_type = 'SMOOTHSTEP'
        for socket, value in zip(node.inputs, (val, lo, hi, start, end)):
            self.set(socket, value)
        return node.outputs[0]


def axes(scene):
    guides = []
    for i, (name, rgb) in enumerate(zip('XYZ', ((229, 72, 77), (70, 167, 88), (62, 99, 221)))):
        direction = Vector(tuple(int(axis == i) for axis in range(3)))
        bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=.0029, depth=.6)
        obj = bpy.context.object
        obj.name = 'Viewport axis ' + name
        obj.rotation_euler = direction.to_track_quat('Z', 'Y').to_euler()
        mat = bpy.data.materials.new(obj.name)
        mat.use_nodes = True
        tree = mat.node_tree
        emit = tree.nodes.new('ShaderNodeEmission')
        emit.inputs[0].default_value = (*[((c/255+.055)/1.055)**2.4 for c in rgb], 1)
        mix = tree.nodes.new('ShaderNodeMixShader')
        tree.links.new(tree.nodes.new('ShaderNodeBsdfTransparent').outputs[0], mix.inputs[1])
        tree.links.new(emit.outputs[0], mix.inputs[2])
        tree.links.new(mix.outputs[0], tree.nodes['Material Output'].inputs[0])
        obj.data.materials.append(mat)
        obj.visible_shadow = False
        guides.append((obj, direction, mix.inputs[0]))
    return guides


class Structure:
    def __init__(self, scene, groups):
        self.scene, self.cam = scene, scene.camera
        self.motion = DeskRig(scene, groups)
        for key in self.motion.carriers:
            if key.startswith('folio'):
                self.motion.lift[key] = self.motion.lift['folio0']
                self.motion.delay[key] = self.motion.delay['folio0']
        self.groups = groups
        self.graph = bpy.context.evaluated_depsgraph_get()
        self.parts = {key: (label, list(groups[key].objects)) for key, label in ROOM}
        self.parts.update({k: v for k, v in self.motion.parts.items() if not k.startswith('folio')})
        folios = [o for k, (_, obs) in self.motion.parts.items() if k.startswith('folio') for o in obs]
        self.parts['notebooks'] = ('Notebooks', folios)
        self.keys = [k for k, _ in ROOM] + ITEMS + FRAME
        self.ids = {k: i for i, k in enumerate(self.keys, 1)}
        self.owner = {obj: k for k in self.keys for obj in self.parts[k][1]}
        graph = bpy.context.evaluated_depsgraph_get()
        points = {obj: evaluated_vertices(obj, graph) for obj in self.owner}
        self.rest, self.sizes = {}, {}
        for k in self.keys:
            obs = self.parts[k][1]
            pts = np.vstack([points[o] for o in obs])
            self.rest[k] = pts.min(axis=0), pts.max(axis=0)
            root = groups[k if k in dict(ROOM) else 'desk'].root
            # The wall-mounted picture is modelled in the room basis with
            # its width along +Y. Use its own horizontal face direction.
            basis = root.matrix_world
            if k == 'picture':
                basis = basis @ Matrix.Rotation(math.pi/2, 4, 'Z')
            size_points = pts
            if k == 'desk':
                # Measure the desk itself; the loose contents carry their own tags.
                size_points = np.vstack([points[o] for o in obs if self.owner[o] not in ITEMS])
            self.sizes[k] = metric_bounds(size_points, basis, k in ITEMS)
        self.reveal_groups = {k: [] for k in REVEALS}
        for obj, k in self.owner.items():
            self.reveal_groups[k if k not in FRAME else 'desk'].append(obj)
        self.z_limits = {}
        for k, objs in self.reveal_groups.items():
            pts = np.vstack([points[o] for o in objs])
            self.z_limits[k] = pts[:, 2].min()-.003, pts[:, 2].max()+.003
        self.chair_rest = groups['office'].root.matrix_world.copy()

    def install_surface(self):
        for obj in self.scene.objects:
            if obj.type == 'MESH':
                cage_coordinates(obj)
                obj['structure_cut'] = 100.
                obj['structure_floor'] = float(obj.name == 'Floor')
        self.surface = Surface(self.scene)
        self.axes = axes(self.scene)

    def pose(self, f):
        motion, cam = self.motion, self.cam
        # Retiming W1 preserves the swept path and every carrier's clearance.
        if f < 180:
            phase = 6 + 38*np.clip((f-126)/54, 0, 1)
        elif f < 240:
            phase = 44
        elif f <= 300:
            phase = min(142, 84 + (f-240))
        elif f <= 330:
            phase = 142 + (f-300)
        else:
            phase = 44 - 38*np.clip((f-330)/(ARRIVAL-330), 0, 1)
        motion.pose(phase)
        # Orbit the P0 sightline, then blend to an orbit about the desktop.
        # The long eases overlap so the approach has no intermediate stop.
        drift = span(f, 14, 160)
        incoming = span(f, 115, 185)
        outgoing = span(f, 327, ARRIVAL)
        blend = incoming*(1-outgoing)
        eye0 = motion.photo.translation
        pivot = eye0 + motion.forward*2.70
        yaw = math.radians(4.6)*drift*(1-outgoing)
        rot = Matrix.Rotation(yaw, 3, 'Z')
        wide_eye = pivot + rot @ (eye0-pivot)
        orbit = math.radians(-6)*span(f, 157, 345)
        opened = span(f, 230, 266)*(1-span(f, 313, 349))
        target = Vector(motion.CLOSE_TARGET) + Vector((0, 0, -.08*opened))
        arm = Vector(motion.CLOSE_EYE) - Vector(motion.CLOSE_TARGET)
        desk_eye = target + Matrix.Rotation(orbit, 3, 'Z') @ (arm*(1+.25*opened))
        desk_eye.z = motion.CLOSE_EYE[2] + .16*opened
        eye = wide_eye.lerp(desk_eye, blend)
        if f <= 14 or f >= ARRIVAL:
            cam.location, cam.scale = motion.photo_location, motion.photo_scale
            setattr(cam, motion.rotation_attr, motion.photo_rotation)
            cam.data.lens, cam.data.sensor_width = motion.focal, motion.gate
            cam.data.dof.focus_distance = motion.focus
        else:
            # Broaden the gate during the room survey. The picture lies at the
            # edge of the registered photo; it needs room for its own scan.
            survey = span(f, 14, 52)*(1-span(f, 96, 176))
            wide_lens = 36*motion.focal/motion.gate*(1-.09*survey)
            look_at(cam, eye, pivot.lerp(target, blend),
                    (1-blend)*wide_lens + blend*(motion.CLOSE_LENS-13.1*opened),
                    roll=motion.roll*(1-blend))
        self.phase = phase
        self.cuts = {}
        for k, (start, end) in REVEALS.items():
            low, high = self.z_limits[k]
            self.cuts[k] = (100. if f >= end else low+(high-low)*span(f, start, end))
        if hasattr(self, 'surface'):
            for k, obs in self.reveal_groups.items():
                for obj in obs:
                    if obj['structure_cut'] != self.cuts[k]:
                        obj['structure_cut'] = float(self.cuts[k])
                        obj.update_tag()
            appear, fade = span(f, 0, 12), 1-span(f, ARRIVAL, LAST)
            self.surface.radius.default_value = 6*appear
            self.surface.grid_strength.default_value = fade*min(1, appear*4)
            self.surface.wire.default_value = fade
            self.surface.pixel_angle.default_value = cam.data.sensor_width/cam.data.lens/1920
            for obj, direction, opacity in self.axes:
                obj.location = Vector(CORNER) + direction*(.30*appear)
                obj.scale.z = max(.00001, appear)
                opacity.default_value = fade*min(1, appear*4)
        bpy.context.view_layer.update()

    def anchor(self, key):
        lo, hi = self.rest[key]
        point = Vector(((lo[0]+hi[0])/2, (lo[1]+hi[1])/2, hi[2]))
        motion = self.motion
        if key == 'office':
            point = self.groups['office'].root.matrix_world @ self.chair_rest.inverted() @ point
        elif key in ITEMS + FRAME:
            carrier = 'folio3' if key == 'notebooks' else key
            if carrier in motion.delay:
                point.z += motion.height(carrier, self.phase)
        cut_key = 'desk' if key in FRAME else key
        point.z = min(point.z, self.cuts[cut_key])
        p = world_to_camera_view(self.scene, self.cam, point)
        return dict(label=self.parts[key][0], x=p.x, y=1-p.y, depth=p.z, size_mm=self.sizes[key])

    def pixel_depth(self, leaf, x, y, fallback):
        # Reproject the selected mask pixel onto its evaluated visible mesh.
        cam = self.cam
        width = cam.data.sensor_width/cam.data.lens
        render = self.scene.render
        aspect = render.resolution_y/render.resolution_x
        direction = cam.matrix_world.to_3x3() @ Vector(((x-.5)*width, (.5-y)*width*aspect, -1))
        eye = cam.matrix_world.translation
        closest = float('inf')
        for obj in self.parts[self.keys[leaf-1]][1]:
            ev = obj.evaluated_get(self.graph)
            inv = ev.matrix_world.inverted()
            origin = inv @ eye
            ray = (inv.to_3x3() @ direction).normalized()
            while True:
                hit, location, _, _ = ev.ray_cast(origin, ray)
                if not hit:
                    break
                world = ev.matrix_world @ location
                if world.z <= obj['structure_cut']:
                    closest = min(closest, (eye-world).dot(cam.matrix_world.col[2].to_3d()))
                    break
                origin = location + ray*1.e-5
        return closest if math.isfinite(closest) else fallback

    def camera(self):
        cam = self.cam
        return dict(matrix_world=[list(row) for row in cam.matrix_world], lens_mm=cam.data.lens,
                    sensor_width_mm=cam.data.sensor_width, sensor_fit='HORIZONTAL',
                    projection='perspective; row-major camera-to-world; +X right, +Y up, -Z forward; centred; normalized anchors top-left; depth metres')

    def events(self):
        carriers = {}
        for key in [*ITEMS, *FRAME]:
            if key == 'foot':
                carriers[key] = dict(stationary=True)
                continue
            carrier_key = 'folio0' if key == 'notebooks' else key
            delay = self.motion.delay[carrier_key]
            release = 240 + delay
            assemble = 300 + 14*(1-delay/16)
            carriers[key] = dict(explode=[release, release+24], assemble=[assemble, assemble+16],
                                 lift_mm=round(self.motion.lift[carrier_key]*1000))
        return dict(carriers=carriers, fps=30, first=0, last=LAST, reveals={
            k: dict(start=s, end=e, label=self.parts[k][0]) for k, (s, e) in REVEALS.items()},
            phases=dict(grid_draw=[0,12], drift=[14,160], approach=[115,185], chair_out=[126,180],
                        explode=[240,280], exploded_hold=[280,300], assemble=[300,330],
                        return_to_photo=[327,ARRIVAL], chair_back=[330,ARRIVAL], guides_fade=[ARRIVAL,LAST]))


class SelectionRender:
    """A one-sample EEVEE pass uses the same world-height clip as the beauty."""
    def __init__(self, scene, shot):
        self.scene = scene
        self.slots = {}
        for obj in scene.objects:
            if obj.type != 'MESH':
                continue
            key = shot.owner.get(obj)
            leaf = shot.ids[key] if key else 0
            parent = shot.ids['desk'] if leaf >= shot.ids['desk'] else leaf
            obj.color = (leaf/255, parent/255, 0, 1)
            self.slots[obj.data] = obj.data.materials[0]
            if 'structure_cut' not in obj:
                obj['structure_cut'] = 100.
        mat = self.material = bpy.data.materials.new('Structure / exact selection')
        mat.use_nodes = True
        tree = mat.node_tree
        info = tree.nodes.new('ShaderNodeObjectInfo')
        emit = tree.nodes.new('ShaderNodeEmission')
        tree.links.new(info.outputs['Color'], emit.inputs[0])
        pos = tree.nodes.new('ShaderNodeNewGeometry')
        xyz = tree.nodes.new('ShaderNodeSeparateXYZ')
        tree.links.new(pos.outputs['Position'], xyz.inputs[0])
        attr = tree.nodes.new('ShaderNodeAttribute')
        attr.attribute_type, attr.attribute_name = 'OBJECT', 'structure_cut'
        test = tree.nodes.new('ShaderNodeMath')
        test.operation = 'GREATER_THAN'
        tree.links.new(attr.outputs['Fac'], test.inputs[0])
        tree.links.new(xyz.outputs['Z'], test.inputs[1])
        mix = tree.nodes.new('ShaderNodeMixShader')
        tree.links.new(test.outputs[0], mix.inputs[0])
        tree.links.new(tree.nodes.new('ShaderNodeBsdfTransparent').outputs[0], mix.inputs[1])
        tree.links.new(emit.outputs[0], mix.inputs[2])
        tree.links.new(mix.outputs[0], tree.nodes['Material Output'].inputs[0])

    def render(self, path):
        scene = self.scene
        view = scene.view_settings
        old = scene.eevee.taa_render_samples, view.view_transform, scene.eevee.use_raytracing
        try:
            scene.eevee.taa_render_samples, view.view_transform, scene.eevee.use_raytracing = 1, 'Raw', False
            for mesh in self.slots:
                mesh.materials[0] = self.material
            scene.render.filepath = str(path)
            bpy.ops.render.render(write_still=True)
        finally:
            for mesh, mat in self.slots.items():
                mesh.materials[0] = mat
            scene.eevee.taa_render_samples, view.view_transform, scene.eevee.use_raytracing = old


def read_mask(path):
    img = bpy.data.images.load(str(path.resolve()), check_existing=False)
    try:
        img.colorspace_settings.name = 'Non-Color'
        w, h = img.size
        arr = np.empty(w*h*4, dtype=np.float32)
        img.pixels.foreach_get(arr)
        return np.rint(arr.reshape(h,w,4)[::-1,:,0]*255).astype(np.uint8)
    finally:
        bpy.data.images.remove(img)


def visible_anchors(shot, f, mask):
    anchors = {}
    for key in shot.keys:
        if f <= REVEALS['desk' if key in FRAME else key][0]:
            continue
        row = shot.anchor(key)
        if mask is not None:
            hit = mask >= shot.ids['desk'] if key == 'desk' else mask == shot.ids[key]
            # Prefer a pixel one step inside the visible surface for a stable
            # depth ray at silhouettes. Keep thin parts selectable.
            core = hit.copy()
            core[1:-1, 1:-1] &= (hit[:-2, 1:-1] & hit[2:, 1:-1] &
                                  hit[1:-1, :-2] & hit[1:-1, 2:])
            ys, xs = np.nonzero(core if core.any() else hit)
            if len(xs) == 0:
                continue
            # Attach to actual visible geometry, even when its OBB top is
            # clipped by the frame or belongs to a separate occluded component.
            h, w = mask.shape
            target = int(np.argmin((xs+.5-w*row['x'])**2 + (ys+.5-h*row['y'])**2))
            xx, yy = xs[target], ys[target]
            row['x'], row['y'] = (xx+.5)/w, (yy+.5)/h
            row['depth'] = shot.pixel_depth(int(mask[yy, xx]), row['x'], row['y'], row['depth'])
        anchors[key] = row
    return anchors


def display_guides(path):
    """Restore display-referred UI colours after AgX, retaining rendered coverage.

    The four measured full-coverage endpoints are the only coloured surfaces.
    Neutral clay spans at most five code levels across channels. Preserve it
    and use the rendered chroma to carry the antialiasing and guide fades.
    """
    image = oiio.ImageBuf(str(path))
    spec = image.spec()
    if spec.get_string_attribute('StructurePalette') == 'sRGB':
        return
    data = image.get_pixels(oiio.UINT8)
    values = data.astype(np.int16)
    spread = values.max(axis=2)-values.min(axis=2)
    coloured = spread > 8
    if not coloured.any():
        return
    pixels = values[coloured].astype(np.float32)
    r, g, b = pixels.T
    # Between the reddish X axis and the orange scan use their G/B separation.
    orange = np.clip(((g-b)/np.maximum(r-b, 1)-.09)/.13, 0, 1)
    native = np.array([(202,87,83), (85,155,90), (70,115,193), (221,111,65)])
    target = np.array([(229,72,77), (70,167,88), (62,99,221), (255,91,20)])
    weights = np.zeros((len(pixels),4), np.float32)
    dominant = np.argmax(pixels,axis=1)
    weights[:,0] = (dominant == 0)*(1-orange)
    weights[:,3] = (dominant == 0)*orange
    weights[:,1] = dominant == 1
    weights[:,2] = dominant == 2
    ranges = np.ptp(native,axis=1)-8
    strength = np.clip((spread[coloured]-8)/(weights @ ranges), 0, 1)
    adjusted = pixels + (weights @ (target-native))*strength[:,None]
    data[coloured] = np.rint(adjusted).clip(0,255).astype(np.uint8)
    spec.attribute('StructurePalette','sRGB')
    spec.attribute('png:compressionLevel',2)
    with TemporaryDirectory(dir=path.parent) as tmp:
        staged = Path(tmp)/path.name
        writer = oiio.ImageOutput.create(str(staged))
        if not (writer.open(str(staged),spec) and writer.write_image(data) and writer.close()):
            raise RuntimeError(writer.geterror())
        staged.replace(path)


def clay_handoff(path, width, reference, frame):
    """Finish on the actual registered, 24-sample material-pass plate."""
    if frame <= ARRIVAL:
        return
    if frame == LAST and width == 1920:
        shutil.copyfile(reference, path)
        return
    pct = 100*span(frame, ARRIVAL, LAST)
    with TemporaryDirectory(dir=path.parent) as tmp:
        blend = Path(tmp)/path.name
        subprocess.run(['magick', str(path), '(', str(reference), '-resize', f'{width}x{width*9//16}!', ')',
                        '-define', f'compose:args={pct:.8f}', '-compose', 'blend', '-composite',
                        '-depth', '8', 'PNG24:'+str(blend)], check=True)
        blend.replace(path)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--frames', default='0:399', help='Inclusive range, or comma-separated probe frames')
    p.add_argument('--res', type=int, default=1920)
    p.add_argument('--samples', type=int, default=16)
    p.add_argument('--clay-reference', type=Path, default=stage.INPUT_ROOT/'shots/build/clay.png')
    p.add_argument('--ids', action='store_true')
    args = p.parse_args(sys.argv[sys.argv.index('--')+1:])
    min_height = bpy.types.RenderSettings.bl_rna.properties['resolution_y'].hard_min
    if args.res*9//16 < min_height or args.samples < 1:
        p.error('Set a positive sample count and a width large enough for a Blender render')
    frames = []
    for group in args.frames.split(','):
        a, _, b = group.partition(':')
        frames.extend(range(int(a), int(b or a)+1))
    if not frames or min(frames) < 0 or max(frames) > LAST:
        p.error('Expected frames within 0:399')
    scene, module = stage.build('clay', args.samples, (args.res, args.res*9//16))
    shot = Structure(scene, module.groups)
    shot.install_surface()
    scene.render.engine = 'BLENDER_EEVEE'
    scene.render.use_persistent_data = False
    scene.render.image_settings.compression = 25
    scene.render.dither_intensity = 0
    scene.eevee.taa_render_samples = args.samples
    scene.eevee.use_raytracing = True
    scene.eevee.fast_gi_method = 'AMBIENT_OCCLUSION_ONLY'
    scene.eevee.fast_gi_distance = .45
    scene.eevee.fast_gi_resolution = '2'
    scene.eevee.shadow_ray_count = 4
    for light in bpy.data.lights:
        light.use_shadow_jitter = True
    out = args.out.resolve()
    (out/'rgb').mkdir(parents=True, exist_ok=True)
    scratch = TemporaryDirectory(prefix='.masks-', dir=out)
    mask_dir = out/'ids' if args.ids else Path(scratch.name)
    mask_dir.mkdir(exist_ok=True)
    ids = SelectionRender(scene, shot)
    catalogue = {k: dict(id=shot.ids[k], label=shot.parts[k][0], channel='red') for k in shot.keys}
    catalogue['desk'].update(channel='green', red_values=[shot.ids[k] for k in ['desk', *ITEMS, *FRAME]])
    json_write(out/'ids.json', catalogue)
    json_write(out/'events.json', shot.events())
    records = {}
    for kind in ('camera','anchors'):
        path = out/(kind+'.json')
        records[kind] = json.loads(path.read_text()) if path.exists() else {}
    for frame in frames:
        start = time.monotonic()
        scene.frame_set(frame)
        shot.pose(frame)
        name = f'{frame:04d}.png'
        module.render_still(scene, out/'rgb'/name)
        display_guides(out/'rgb'/name)
        clay_handoff(out/'rgb'/name, args.res, args.clay_reference, frame)
        ids.render(mask_dir/name)
        mask = read_mask(mask_dir/name)
        if not args.ids:
            (mask_dir/name).unlink()
        records['camera'][str(frame)] = shot.camera()
        records['anchors'][str(frame)] = visible_anchors(shot, frame, mask)
        for k, data in records.items():
            json_write(out/(k+'.json'), data)
        print(f'STRUCTURE {frame:04} {time.monotonic()-start:.3f}s', flush=True)


if __name__ == '__main__':
    main()
