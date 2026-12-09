"""Render the six material plates, Select, Add Lamp and Relight at the registered camera.

Frame numbers are zero-based. --ids publishes the red-byte masks and spatial metadata.
Build retains production indices 7..12 for clay, base, light, gloss, dirt and photo.
"""
import argparse
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import bpy
from mathutils import Matrix, Vector

import stage
from frames import link_frame, publish_still
from unrender.pipeline import render
from unrender.shots.motion import drag, span
from unrender.shots.overlay import BOX_EDGES, OrientedBox, bounds, clamp_point, project_point

FPS = 30


# ---------- easing and camera helpers ----------

def lerp(a, b, t):
    return a + (b - a)*t


def relight_end_pose(cam):
    """From the registered P0 camera, return P1 world location, Euler rotation and lens (mm)."""
    pose = cam.matrix_world
    forward = -pose.col[2].to_3d().normalized()
    return pose.translation + .25*forward, cam.rotation_euler.copy(), cam.data.lens


def camera_record(cam):
    return dict(matrix_world=[list(row) for row in cam.matrix_world], lens_mm=cam.data.lens,
                sensor_width_mm=cam.data.sensor_width, sensor_height_mm=cam.data.sensor_height,
                sensor_fit=cam.data.sensor_fit, shift_x=cam.data.shift_x, shift_y=cam.data.shift_y)


def look_at(cam, eye, target, lens_mm=None, roll=0.0):
    eye, target = Vector(eye), Vector(target)
    q = (target - eye).to_track_quat('-Z', 'Y')
    cam.matrix_world = Matrix.Translation(eye) @ q.to_matrix().to_4x4() @ Matrix.Rotation(roll, 4, 'Z')
    if lens_mm is not None:
        if bpy.context.scene.get('bedroom_phone'):
            # Keep the phone's real focal length and aperture; vary the gate for the framing.
            cam.data.lens = 5.96
            cam.data.sensor_width = 5.96*36.0/lens_mm
        else:
            cam.data.lens = lens_mm
            cam.data.sensor_width = 36.0
    cam.data.dof.focus_distance = (target - eye).length


# ---------- object groups ----------

def by_names(group, prefixes):
    return [o for o in group.objects if o.name.startswith(tuple(prefixes))]


# ---------- desk shot ----------

DESK_ITEMS = [
    # key, label, object name prefixes
    ('cushion', 'Linen cushion', ('Desktop cushion', 'Cushion sewn welt')),
    ('umbrella', 'Folded umbrella', ('Folded umbrella', 'Umbrella', 'Canopy tie')),
    ('plant', 'Potted cutting', ('Planter', 'Visible potting soil', 'Woody stem', 'Wilted leaf')),
    ('tray', 'Brass-handled tray', ('Tray base', 'Brass stanchion', 'Tray handle')),
    ('folio0', 'Folio', ('Flat folio layer',)),
    ('stone', 'Stone block', ('Small block',)),
    ('ball', 'Ball', ('Small ball',)),
]
DESK_FRAME = [
    ('top', 'Walnut desktop', ('Rounded desktop', 'Dark edge band')),
    ('control', 'Height control', ('Control bracket', 'Control paddle')),
    ('rails', 'Underframe', ('Underframe rails', 'Head bracket')),
    ('stage', 'Lift stage', ('Upper lift stage',)),
    ('collar', 'Guide collar', ('Lift guide collar',)),
    ('column', 'Lift column', ('Outer lift column',)),
    ('foot', 'T foot', ('T foot',)),
]


def desk_parts(groups):
    desk = groups['desk']
    parts = {}
    for key, label, prefixes in DESK_ITEMS + DESK_FRAME:
        objs = by_names(desk, prefixes)
        if key == 'folio0':
            folios = sorted(objs, key=lambda o: o.matrix_world.translation.z)
            for i, o in enumerate(folios):
                parts[f'folio{i}'] = (f'Folio {i + 1}', [o])
            continue
        parts[key] = (label, objs)
    # The lead and plug stay put: they run to the floor socket.
    return parts


class DeskRig:
    """Desk explosion, chair rollback and registered camera used by Structure."""
    # Close framing of the desk, in metres and 36 mm-equivalent lens.
    CLOSE_EYE = (1.78, 1.52, 1.32)
    CLOSE_TARGET = (1.00, .33, .69)
    CLOSE_LENS = 34.0

    def __init__(self, scene, groups):
        self.scene, self.groups = scene, groups
        self.cam = scene.camera
        self.parts = desk_parts(groups)
        self.chair = groups['office'].root
        self.chair_start = self.chair.location.copy()
        self.chair_heading = self.chair.rotation_euler.z
        self.photo = self.cam.matrix_world.copy()
        # Restore the original transform channels directly. A round trip through
        # matrix_world decomposes the camera's rotation and changes its last bits.
        self.photo_location = self.cam.location.copy()
        self.photo_scale = self.cam.scale.copy()
        self.rotation_attr = {'QUATERNION':'rotation_quaternion', 'AXIS_ANGLE':'rotation_axis_angle'}.get(
            self.cam.rotation_mode, 'rotation_euler')
        self.photo_rotation = tuple(getattr(self.cam, self.rotation_attr))
        self.focus = self.cam.data.dof.focus_distance
        self.focal = self.cam.data.lens
        self.gate = self.cam.data.sensor_width
        self.forward = -self.photo.col[2].to_3d().normalized()
        track = self.forward.to_track_quat('-Z', 'Y')
        self.roll = (track.inverted() @ self.photo.to_quaternion()).to_euler().z
        # Heights are world metres. The relative order of stacked folios and of the
        # ball on the stone is the same in the exploded and assembled configurations.
        self.lift = {
            'foot': 0, 'column': .05, 'collar': .10, 'stage': .15,
            'rails': .21, 'control': .21, 'top': .30,
        }
        item_keys = [k for k in self.parts if k not in self.lift]
        for i, k in enumerate(item_keys):
            self.lift[k] = .40 + .03*i
        self.delay = {key: 5*i/(len(item_keys)-1) for i, key in enumerate(reversed(item_keys))}
        for i, key in enumerate(('top', 'control', 'rails', 'stage', 'collar', 'column')):
            self.delay[key] = 6 + 2*i

        # Insert one identity transform per moving key at the existing assembly
        # origin. Children within a key inherit once, including all tray hardware.
        desk = groups['desk']
        basis = desk.root.matrix_world
        self.up = basis.inverted().to_3x3() @ Vector((0, 0, 1))
        self.carriers = {}
        for key in self.delay:
            carrier = bpy.data.objects.new('Desk motion / ' + key, None)
            desk.collection.objects.link(carrier)
            carrier.parent = desk.root
            members = set(self.parts[key][1])
            for obj in members:
                if obj.parent in members:
                    continue
                if obj.parent != desk.root:
                    parent = obj.parent.matrix_world if obj.parent else Matrix.Identity(4)
                    obj.matrix_parent_inverse = basis.inverted() @ parent @ obj.matrix_parent_inverse
                obj.parent = carrier
            self.carriers[key] = carrier

    def height(self, key, f):
        delay = self.delay[key]
        release = 84 + delay
        return_start = 142 + 14*(1 - delay/16)
        return self.lift[key]*span(f, release, release + 24)*(1 - span(f, return_start, return_start + 16))

    def pose(self, f):
        # Roll back between the feet, then curve along the aisle beside the bed.
        # These cubic Bézier controls are world-space offsets from the chair socket.
        t = span(f, 6, 44)
        u = 1 - t
        offset = (Vector((-.15, .34, 0)) * (3*u*u*t)
                  + Vector((-.39, .69, 0)) * (3*u*t*t)
                  + Vector((-.092, .979, 0)) * t**3)
        self.chair.location = self.chair_start + offset
        self.chair.rotation_euler.z = self.chair_heading - math.radians(8)*span(f, 14, 44)

        for key, carrier in self.carriers.items():
            carrier.location = self.up*self.height(key, f)

class Selection:
    def select_parts(self, parts):
        self.parts = dict(parts)
        self.ids = {key: i for i, key in enumerate(self.parts, 1)}
        bpy.context.view_layer.update()
        self.full_bounds = {key: bounds(objs) for key, (_, objs) in self.parts.items()}

    def anchors(self):
        out = {}
        for key, (label, objs) in self.parts.items():
            visible = [obj for obj in objs if not obj.hide_render]
            lo, hi = bounds(visible) if visible else self.full_bounds[key]
            top = (lo + hi)*.5
            top.z = hi.z
            p = clamp_point(project_point(self.scene, top))
            # The rack's top is just above the photo crop; keep its tag on that edge.
            out[key] = dict(label=label, **p,
                            size_mm=[round(v*1000) for v in sorted(hi - lo, reverse=True)])
        return out


class SelectShot(Selection):
    frames = 75
    # Frame, displacement (degrees or mm), velocity per frame. The cursor
    # releases at the last knot, with the same velocity on both sides.
    settle = dict(frequency=.35, decay=.19, fade=(11, 15))
    swivel_drag = ((8, 0, 0), (13, 4.2, 1.8), (18, 14.3, 1.55),
                   (22, 20.4, 2.0), (26, 29.8, 1.9), (29, 35, 1.8))
    rack_drag = ((41, 0, 0), (45, 26, 12.5), (50, 111, 14), (53, 149, 13.5),
                 (57, 231, 12.5), (59, 250, 6.4))
    # Material points in assembly coordinates, measured on the evaluated
    # walnut upper back rim and the exposed side of the shaft above the cloth.
    grips = {'lounge': (-.19405092, .40982559, .66181350),
             'rack': (-.00542508, -.02024662, 1.15999985)}

    def __init__(self, scene, groups):
        from state import furnish
        self.scene, self.cam = scene, scene.camera
        self.room = furnish(scene, groups)
        self.select_parts({'lounge': ('Lounge chair', groups['lounge'].objects),
                           'rack': ('Coat rack', groups['rack'].objects)})
        self.boxes = {key: OrientedBox(objs, lambda root=groups[key].root: root.matrix_world)
                      for key, (_, objs) in self.parts.items()}

    def pose(self, f):
        self.degrees = drag(f, self.swivel_drag, **self.settle)
        self.mm = drag(f, self.rack_drag, **self.settle)
        self.room.set_swivel(self.degrees)
        self.room.set_rack(self.mm/1000)

    def events(self):
        return dict(fps=FPS, frames=self.frames, grab_points='grab_points.json',
                    **{key: dict(grab=knots[0][0], release=knots[-1][0], settle=knots[-1][0]+15)
                       for key, knots in [('lounge', self.swivel_drag), ('rack', self.rack_drag)]})

    def grab_points(self):
        result = {}
        for key, local in self.grips.items():
            world = self.boxes[key].pose() @ Vector(local)
            result[key] = project_point(self.scene, world)
        return result

    def obb(self, frame):
        boxes = {key: box.project(self.scene) for key, box in self.boxes.items()}
        boxes['lounge']['degrees'] = self.degrees
        boxes['rack']['mm'] = self.mm
        return boxes


class LampRoomShot(Selection):
    def __init__(self, scene, groups):
        from state import furnish
        self.scene, self.cam = scene, scene.camera
        scene.render.fps, scene.render.fps_base = FPS, 1.0
        self.room = furnish(scene, groups, swivel=35, rack=.25, lamp=True)
        lamp = self.room.lamp
        self.lamp_box = OrientedBox(lamp.objects, lambda: Matrix.Translation(lamp.base))

    def anchors(self):
        items = super().anchors()
        for key, item in items.items():
            lo, hi = self.full_bounds[key]
            item['size_mm'] = (self.lamp_box.size_mm if key == 'lamp' else
                               [round(v*1000) for v in hi - lo])
        return items


class AddLampShot(LampRoomShot):
    frames = 100

    @staticmethod
    def held_from(frame):
        if 1 <= frame <= 14:
            return 0
        if 85 <= frame <= 99:
            return 84
        return None

    def __init__(self, scene, groups):
        super().__init__(scene, groups)
        lamp = self.room.lamp
        self.select_parts({'lamp': ('Paper floor lamp', lamp.objects)})

    def pose(self, f):
        self.room.lamp.reveal(span(f, 14, 84))

    def obb(self, frame):
        return {'lamp': dict(self.lamp_box.project(self.scene), reveal=span(frame, 14, 84))}


class RelightShot(LampRoomShot):
    frames = 170

    def __init__(self, scene, groups):
        super().__init__(scene, groups)
        from relight import Relight
        self.rig = Relight(scene, self.room.lamp)
        self.start = self.cam.location.copy()
        self.end, _, _ = relight_end_pose(self.cam)
        bedside = by_names(groups['cabinet'], ('Lamp glass block', 'Lamp foot'))
        self.select_parts({'lamp': ('Paper floor lamp', self.room.lamp.objects),
                           'bedside': ('Bedside lamp', bedside)})

    def pose(self, f):
        self.cam.location = self.start.lerp(self.end, span(f, 0, self.frames - 1))
        day = 1 - span(f, 10, 55) + span(f, 94, 155)
        self.rig.daylight(day)
        # A switched practical reaches operating power within a few film frames.
        self.rig.lantern(20*span(f, 66, 72))
        self.rig.bedside(3.5*span(f, 80, 88))

    def sampling(self, frame, override):
        # Retain the registered daylight cut. Bring up the sample budget during
        # the dark hold so the first practical has converged guides at ignition.
        c = self.scene.cycles
        c.samples = override if override is not None else 16 + round(112*span(frame, 55, 66))
        c.adaptive_min_samples = min(64, c.samples//2) if c.samples > 16 else 0
        render.guided_oidn(self.scene, enabled=c.use_denoising)
        # The illuminated spiral resolves into 1–2 px lines. A wider pixel
        # footprint suppresses subpixel crawling as the camera passes them.
        c.pixel_filter_type = 'BLACKMAN_HARRIS'
        c.filter_width = lerp(1.5, 2.4, span(frame, 55, 66))


SHOTS = dict(select=SelectShot, addlamp=AddLampShot, relight=RelightShot)
BUILD_STATES = dict(enumerate(('clay', 'base', 'light', 'gloss', 'dirt', 'photo'), start=7))


def render_build(out, samples, size, frames):
    """Render the material sequence on the registered camera."""
    for f in frames:
        name = BUILD_STATES[f]
        scene, module = stage.build('camera' if name == 'photo' else name, samples, size)
        path = out/f'{name}.png'
        publish_still(module.render_still, scene, path)
        print(f'FRAME {f} done ({name})', flush=True)


# ---------- rendering ----------

def index_output(scene, objects_by_id, directory):
    """Write exact red bytes from Cycles' unfiltered object-index pass, including hair."""
    engine = scene.render.engine
    try:
        scene.render.engine = 'CYCLES'
        for obj in scene.objects:
            obj.pass_index = objects_by_id.get(obj.name, 0)
        scene.view_layers[0].use_pass_object_index = True
        tree = bpy.data.node_groups.new('Showcase item labels', 'CompositorNodeTree')
        tree.interface.new_socket(name='Image', in_out='OUTPUT', socket_type='NodeSocketColor')
        src = tree.nodes.new('CompositorNodeRLayers')
        tree.links.new(src.outputs['Image'], tree.nodes.new('NodeGroupOutput').inputs['Image'])
        scale = tree.nodes.new('ShaderNodeMath')
        scale.operation = 'DIVIDE'
        scale.inputs[1].default_value = 255
        tree.links.new(src.outputs['Object Index'], scale.inputs[0])
        red = tree.nodes.new('CompositorNodeCombineColor')
        tree.links.new(scale.outputs[0], red.inputs[0])
        file = tree.nodes.new('CompositorNodeOutputFile')
        file.directory, file.file_name = str(directory.resolve()), ''
        file.format.media_type = 'IMAGE'
        file.format.file_format, file.format.color_mode, file.format.color_depth = 'PNG', 'RGB', '8'
        file.format.color_management = 'OVERRIDE'
        file.format.view_settings.view_transform = 'Raw'
        file.format.view_settings.look = 'None'
        file.save_as_render = True
        file.file_output_items.new('RGBA', '####')
        tree.links.new(red.outputs[0], file.inputs[0])
        return tree
    finally:
        scene.render.engine = engine


def write_json(path, data):
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(data, separators=(',', ':')) + '\n')
    tmp.replace(path)


def write_frame_records(path, records, **header):
    data = json.loads(path.read_text()) if path.exists() else dict(frames={})
    data.update(header)
    data['frames'].update(records)
    write_json(path, data)


def main():
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('shot', choices=sorted([*SHOTS, 'build']))
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--frames', help='inclusive A:B range or comma-separated frame numbers')
    p.add_argument('--step', type=int, default=1)
    p.add_argument('--samples', type=int)
    p.add_argument('--res', type=int, default=1920)
    p.add_argument('--layer', default='camera')
    p.add_argument('--ids', action='store_true')
    p.add_argument('--metadata-out', type=Path, help='optional separate directory for ids and anchors')
    p.add_argument('--metadata-only', action='store_true', help='write spatial metadata without rendering')
    a = p.parse_args(argv)

    samples = a.samples if a.samples is not None else (24 if a.shot == 'build' else 16)
    size = (a.res, a.res*9//16)
    first, last = (min(BUILD_STATES), max(BUILD_STATES)) if a.shot == 'build' else (0, SHOTS[a.shot].frames - 1)
    if a.step < 1:
        p.error("--step must be positive")
    frames = range(first, last + 1, a.step)
    if a.frames and ':' in a.frames:
        x, y = a.frames.split(':')
        frames = range(int(x), int(y) + 1, a.step)
    elif a.frames:
        frames = [int(n) for n in a.frames.split(',')]
    if not frames or min(frames) < first or max(frames) > last:
        p.error(f'Expected frames within {first}:{last}')
    if a.shot == 'build':
        render_build(a.out, samples, size, frames)
        return
    scene, module = stage.build(a.layer, samples, size=size)
    render.independent_frames(scene)
    shot = SHOTS[a.shot](scene, module.groups)
    rgb = a.out/'rgb'
    if not a.metadata_only:
        rgb.mkdir(parents=True, exist_ok=True)
    metadata = a.metadata_out or a.out
    metadata.mkdir(parents=True, exist_ok=True)
    if hasattr(shot, 'events'):
        write_json(metadata/'events.json', shot.events())
    anchors_path = metadata/'anchors.json'
    anchors = json.loads(anchors_path.read_text()) if anchors_path.exists() else {}
    objects_by_id = {}
    if hasattr(shot, 'ids') and (not a.metadata_only or a.ids):
        for key, (label, objs) in shot.parts.items():
            for o in objs:
                objects_by_id[o.name] = shot.ids[key]
        (metadata/'ids.json').write_text(json.dumps(
            {k: dict(id=i, label=shot.parts[k][0]) for k, i in shot.ids.items()}, indent=1))
    indices = None
    if a.ids and not a.metadata_only:
        indices = index_output(scene, objects_by_id, metadata/'ids')
        scene.render.dither_intensity = 0
        scene.compositing_node_group = indices
    phone = module.__name__ and scene.get('bedroom_phone')
    draw = module.render_still if phone else render.still
    cameras, boxes, grips = {}, {}, {}
    rendered = set()
    for f in frames:
        if indices is not None or (a.metadata_only and a.ids):
            scene.frame_set(f)
        shot.pose(f)
        if a.shot == 'relight':
            shot.sampling(f, a.samples)
        bpy.context.view_layer.update()
        if hasattr(shot, 'obb'):
            boxes[str(f)] = shot.obb(f)
        if hasattr(shot, 'grab_points'):
            grips[str(f)] = shot.grab_points()
        if a.shot == 'relight':
            cameras[str(f)] = camera_record(scene.camera)
        if a.metadata_only:
            if a.ids and hasattr(shot, 'anchors'):
                anchors[str(f)] = shot.anchors()
            continue
        dst = rgb/f'{f:04d}.png'
        hold = shot.held_from(f) if isinstance(shot, AddLampShot) else None
        if hold in rendered:
            source = f'{hold:04d}.png'
            link_frame(rgb/source, dst)
            if indices is not None:
                link_frame(metadata/'ids'/source, metadata/'ids'/dst.name)
        else:
            publish_still(draw, scene, dst)
            rendered.add(f)
        if hasattr(shot, 'anchors'):
            anchors[str(f)] = shot.anchors()
            write_json(anchors_path, anchors)
        print(f'FRAME {f} done', flush=True)
    if a.metadata_only and a.ids and hasattr(shot, 'anchors'):
        write_json(anchors_path, anchors)
    if cameras:
        write_frame_records(metadata/'camera.json', cameras, fps=FPS, resolution=list(size),
                            projection='perspective, row-major camera-to-world, local -Z forward and +Y up')
    if boxes:
        write_frame_records(metadata/'obb.json', boxes, fps=FPS, edges=BOX_EDGES,
                            projection='top-left normalized x/y, positive camera-axis depth in metres; '
                                       'use corners_unclipped with viewport clipping to draw edges',
                            order='lower then upper z, each (-x,-y) (+x,-y) (+x,+y) (-x,+y)',
                            size_order=['width','depth','height'])
    if grips:
        write_frame_records(metadata/'grab_points.json', grips, fps=FPS, resolution=list(size),
                            projection='top-left normalized x/y, positive camera-axis depth in metres')


if __name__ == '__main__':
    main()
